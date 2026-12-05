// A live voice conversation with Saathi through the voice gateway (WS /ws/voice, gemini/voice-gateway). The
// microphone streams 100 ms frames; the agent's voice plays as it arrives and stops the moment the user talks over it.
// Push-to-talk (vad=manual) is the fallback for very noisy places: only what is said while holding is sent. The
// token travels as a subprotocol, never in the URL. While an approval waits for its spoken confirmation, the gateway
// checks the user's next words against it on the server and answers with an `approval` message.

import { useCallback, useEffect, useRef, useState } from 'react';

import { getAccessToken, refreshSession, secondsUntilExpiry } from '../api/client';
import type { ApprovalStatus, SpokenCheck } from '../api/types';
import { config } from '../lib/config';
import { liveVoiceEnvironment, type Capture, type Player } from './environment';
import { useLiveVoiceConsent } from './liveVoiceConsent';
import { OUTPUT_RATE } from './pcm';

export type VoiceStatus = 'idle' | 'connecting' | 'live' | 'ended';
export type VoiceProblem = 'unsupported' | 'consent' | 'microphone' | 'signIn' | 'unavailable' | 'dropped' | 'failed';
export type TranscriptLine = { id: number; role: 'user' | 'agent'; text: string; final: boolean; interrupted?: boolean };
export type VoiceApproval = SpokenCheck & { approval_id: string; status: ApprovalStatus };

const NOT_SIGNED_IN = 4401;
const NOT_CONFIGURED = 1013;

type Session = {
  socket: WebSocket | null;
  capture: Capture | null;
  player: Player | null;
  pushToTalk: boolean;
  holding: boolean;
  ready: boolean;
  outputRate: number;
  ended: boolean;
  retried: boolean;
  /** When the last microphone frame clearly louder than the background arrived (performance.now()). */
  voiceAt: number | null;
  /** The background level, followed slowly, so a noisy corridor does not count as speech. */
  floor: number;
  speaking: boolean;
  measured: boolean;
};

const MIN_SPEECH_LEVEL = 0.012;
const SPEECH_OVER_FLOOR = 3;
const MAX_LATENCY_MS = 15000;

/** RMS of one 16-bit frame, 0 to 1. */
export function frameLevel(frame: Int16Array): number {
  let sum = 0;
  for (const sample of frame) sum += sample * sample;
  return frame.length ? Math.sqrt(sum / frame.length) / 32768 : 0;
}

/** Follows the background level: down at once, up slowly. */
export function nextFloor(floor: number, level: number): number {
  return level < floor ? level : floor + (level - floor) * 0.01;
}

export function voiceSocketUrl(pushToTalk: boolean, origin: string = config.voiceOrigin): string {
  const url = new URL(origin || window.location.origin);
  url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:';
  url.pathname = '/ws/voice';
  url.search = pushToTalk ? '?vad=manual' : '';
  return url.toString();
}

let nextLineId = 1;

/** Adds a transcript piece: partial pieces extend the speaker's open line; a final one replaces it with the full text. */
export function addTranscript(lines: TranscriptLine[], role: TranscriptLine['role'], text: string, final: boolean) {
  const open = lines.findLastIndex((line) => line.role === role && !line.final);
  if (open < 0) return [...lines, { id: nextLineId++, role, text, final }];
  const line = lines[open];
  const updated = { ...line, text: final ? text : line.text + text, final };
  return [...lines.slice(0, open), updated, ...lines.slice(open + 1)];
}

function closeInterrupted(lines: TranscriptLine[]): TranscriptLine[] {
  const open = lines.findLastIndex((line) => line.role === 'agent' && !line.final);
  if (open < 0) return lines;
  return [...lines.slice(0, open), { ...lines[open], final: true, interrupted: true }, ...lines.slice(open + 1)];
}

async function freshToken(): Promise<string | null> {
  const token = getAccessToken();
  const left = token ? secondsUntilExpiry(token) : null;
  if (token && (left === null || left > 30)) return token;
  return (await refreshSession()) ? getAccessToken() : null;
}

export function useLiveVoice({ onApproval }: { onApproval?: (check: VoiceApproval) => void } = {}) {
  const consent = useLiveVoiceConsent();
  const approvalListener = useRef(onApproval);
  useEffect(() => {
    approvalListener.current = onApproval;
  });
  const [status, setStatus] = useState<VoiceStatus>('idle');
  const [problem, setProblem] = useState<VoiceProblem | null>(null);
  const [pushToTalk, setPushToTalkState] = useState(false);
  const [holding, setHolding] = useState(false);
  const [agentSpeaking, setAgentSpeaking] = useState(false);
  const [hearing, setHearing] = useState(false);
  const [lines, setLines] = useState<TranscriptLine[]>([]);
  const [latencyMs, setLatencyMs] = useState<number | null>(null);
  const session = useRef<Session | null>(null);

  const teardown = useCallback((s: Session) => {
    s.ended = true;
    s.capture?.stop();
    s.player?.close();
    if (s.socket && s.socket.readyState <= WebSocket.OPEN) s.socket.close(1000);
    if (session.current === s) session.current = null;
    setHolding(false);
    setAgentSpeaking(false);
    setHearing(false);
  }, []);

  const start = useCallback(
    async (withPushToTalk: boolean = pushToTalk, retried = false): Promise<void> => {
      if (session.current) return;
      setProblem(null);
      const environment = liveVoiceEnvironment();
      if (!environment.supported()) {
        setProblem('unsupported');
        return;
      }
      if (!(await consent.ask())) {
        setProblem('consent');
        return;
      }
      const s: Session = {
        socket: null,
        capture: null,
        player: null,
        pushToTalk: withPushToTalk,
        holding: false,
        ready: false,
        outputRate: OUTPUT_RATE,
        ended: false,
        retried,
        voiceAt: null,
        floor: 1,
        speaking: false,
        measured: false,
      };
      session.current = s;
      setStatus('connecting');
      try {
        s.capture = await environment.startCapture((frame) => {
          if (s.ready && s.socket?.readyState === WebSocket.OPEN && (!s.pushToTalk || s.holding)) {
            s.socket.send(frame.buffer as ArrayBuffer);
            // The reply's latency is timed here, from the end of the user's speech as this device heard it to the
            // first audio back; the gateway's own end-of-speech signal can arrive together with the reply.
            const level = frameLevel(frame);
            s.floor = nextFloor(s.floor, level);
            if (!s.speaking && level > Math.max(MIN_SPEECH_LEVEL, s.floor * SPEECH_OVER_FLOOR)) {
              s.voiceAt = performance.now();
            }
          }
        });
      } catch {
        teardown(s);
        setProblem('microphone');
        setStatus('ended');
        return;
      }
      const token = await freshToken();
      if (s.ended) return;
      if (!token) {
        teardown(s);
        setProblem('signIn');
        setStatus('ended');
        return;
      }
      s.player = environment.createPlayer(() => {
        s.speaking = false;
        setAgentSpeaking(false);
      });
      const socket = environment.openSocket(voiceSocketUrl(withPushToTalk), ['saathi.bearer', token]);
      socket.binaryType = 'arraybuffer';
      s.socket = socket;

      socket.onmessage = (event: MessageEvent<ArrayBuffer | string>) => {
        if (s.ended) return;
        if (typeof event.data !== 'string') {
          if (!s.speaking && s.voiceAt !== null) {
            const waited = performance.now() - s.voiceAt;
            if (waited >= 0 && waited < MAX_LATENCY_MS) {
              setLatencyMs(Math.round(waited));
              s.measured = true;
            }
            s.voiceAt = null;
          }
          s.speaking = true;
          s.player?.play(event.data, s.outputRate);
          setAgentSpeaking(true);
          return;
        }
        let message: Record<string, unknown>;
        try {
          message = JSON.parse(event.data) as Record<string, unknown>;
        } catch {
          return;
        }
        switch (message.type) {
          case 'ready': {
            const output = message.output as { sample_rate?: number } | undefined;
            s.outputRate = output?.sample_rate ?? OUTPUT_RATE;
            s.ready = true;
            setStatus('live');
            break;
          }
          case 'audio_format':
            if (typeof message.sample_rate === 'number') s.outputRate = message.sample_rate;
            break;
          case 'vad':
            setHearing(message.state === 'speech_start');
            break;
          case 'transcript':
            if (typeof message.text === 'string' && (message.role === 'user' || message.role === 'agent')) {
              const role = message.role;
              const text = message.text;
              setLines((current) => addTranscript(current, role, text, message.final === true));
            }
            break;
          case 'interrupted':
            s.player?.flush();
            setLines(closeInterrupted);
            break;
          case 'turn_complete': {
            // The gateway's figure only when this device could not time the turn (e.g. typed text).
            const timing = message.timing as { speech_end_to_first_audio_ms?: number | null } | null | undefined;
            const server = timing?.speech_end_to_first_audio_ms;
            if (!s.measured && typeof server === 'number' && server > 0) setLatencyMs(server);
            s.measured = false;
            break;
          }
          case 'approval':
            if (typeof message.approval_id === 'string') approvalListener.current?.(message as unknown as VoiceApproval);
            break;
          case 'error':
            if (message.code === 'live_session_failed') setProblem('failed');
            break;
        }
      };

      socket.onclose = (event: CloseEvent) => {
        if (s.ended) return;
        const wasReady = s.ready;
        teardown(s);
        setStatus('ended');
        if (event.code === NOT_SIGNED_IN) {
          if (!s.retried) {
            void refreshSession().then((ok) => (ok ? start(s.pushToTalk, true) : setProblem('signIn')));
          } else {
            setProblem('signIn');
          }
        } else if (event.code === NOT_CONFIGURED) {
          setProblem('unavailable');
        } else if (event.code === 1011 || event.code === 4400) {
          setProblem('failed');
        } else {
          setProblem(wasReady ? 'dropped' : 'unavailable');
        }
      };
    },
    [consent, pushToTalk, teardown],
  );

  const stop = useCallback(() => {
    const s = session.current;
    if (!s) return;
    if (s.socket?.readyState === WebSocket.OPEN) s.socket.send(JSON.stringify({ type: 'close' }));
    teardown(s);
    setStatus('ended');
  }, [teardown]);

  const holdStart = useCallback(() => {
    const s = session.current;
    if (!s || !s.pushToTalk || s.holding || s.socket?.readyState !== WebSocket.OPEN) return;
    // Talking over Saathi: stop its voice here at once rather than waiting for the server to say so.
    s.player?.flush();
    s.holding = true;
    s.socket.send(JSON.stringify({ type: 'activity_start' }));
    setHolding(true);
  }, []);

  const holdEnd = useCallback(() => {
    const s = session.current;
    if (!s || !s.holding) return;
    s.holding = false;
    if (s.socket?.readyState === WebSocket.OPEN) s.socket.send(JSON.stringify({ type: 'activity_end' }));
    setHolding(false);
  }, []);

  /** Push-to-talk is fixed for a connection, so switching during a conversation reconnects. */
  const setPushToTalk = useCallback(
    (on: boolean) => {
      setPushToTalkState(on);
      if (session.current) {
        teardown(session.current);
        void start(on);
      }
    },
    [start, teardown],
  );

  useEffect(
    () => () => {
      if (session.current) teardown(session.current);
    },
    [teardown],
  );

  const userText = lines
    .filter((line) => line.role === 'user' && line.text.trim())
    .map((line) => line.text.trim())
    .join(' ');

  return {
    supported: liveVoiceEnvironment().supported(),
    status,
    problem,
    pushToTalk,
    setPushToTalk,
    holding,
    holdStart,
    holdEnd,
    agentSpeaking,
    hearing,
    lines,
    latencyMs,
    userText,
    start,
    stop,
  };
}

export type LiveVoice = ReturnType<typeof useLiveVoice>;
