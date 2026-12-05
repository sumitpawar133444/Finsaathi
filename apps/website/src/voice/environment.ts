// What live voice needs from the browser: a socket, the microphone and a speaker. Tests swap the whole thing
// (setLiveVoiceEnvironment), since jsdom has no Web Audio.

import { Downsampler, FrameChunker, floatToPcm16, pcm16ToFloat } from './pcm';

/** Microphone capture. Frames are 100 ms of 16 kHz, 16-bit mono PCM. */
export interface Capture {
  stop(): void;
}

/** Plays the agent's voice gaplessly; `flush` silences it at once (the user spoke over it). */
export interface Player {
  play(pcm: ArrayBuffer, sampleRate: number): void;
  flush(): void;
  close(): void;
}

export interface LiveVoiceEnvironment {
  supported(): boolean;
  openSocket(url: string, protocols: string[]): WebSocket;
  /** Rejects when the microphone is refused. */
  startCapture(onFrame: (frame: Int16Array) => void): Promise<Capture>;
  /** `onIdle` runs whenever the last queued audio finishes or is flushed. */
  createPlayer(onIdle: () => void): Player;
}

// Echo cancellation keeps Saathi's own voice out of the microphone (so it can't interrupt itself); noise
// suppression and gain control help in hospital corridors.
const MICROPHONE: MediaStreamConstraints = {
  audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true, channelCount: 1 },
};

class WebAudioPlayer implements Player {
  private readonly context = new AudioContext();
  private readonly sources = new Set<AudioBufferSourceNode>();
  private nextStart = 0;

  constructor(private readonly onIdle: () => void) {}

  play(pcm: ArrayBuffer, sampleRate: number): void {
    const samples = pcm16ToFloat(pcm);
    if (samples.length === 0) return;
    void this.context.resume();
    const buffer = this.context.createBuffer(1, samples.length, sampleRate);
    buffer.getChannelData(0).set(samples);
    const source = this.context.createBufferSource();
    source.buffer = buffer;
    source.connect(this.context.destination);
    const start = Math.max(this.context.currentTime + 0.02, this.nextStart);
    source.start(start);
    this.nextStart = start + buffer.duration;
    this.sources.add(source);
    source.onended = () => {
      this.sources.delete(source);
      if (this.sources.size === 0) this.onIdle();
    };
  }

  flush(): void {
    for (const source of this.sources) {
      source.onended = null;
      try {
        source.stop();
      } catch {
        // Already stopped.
      }
    }
    this.sources.clear();
    this.nextStart = 0;
    this.onIdle();
  }

  close(): void {
    this.flush();
    void this.context.close();
  }
}

async function startBrowserCapture(onFrame: (frame: Int16Array) => void): Promise<Capture> {
  const stream = await navigator.mediaDevices.getUserMedia(MICROPHONE);
  const context = new AudioContext();
  try {
    await context.audioWorklet.addModule('/voice/pcm-capture.js');
  } catch (error) {
    stream.getTracks().forEach((track) => track.stop());
    void context.close();
    throw error;
  }
  const source = context.createMediaStreamSource(stream);
  const node = new AudioWorkletNode(context, 'pcm-capture');
  // Kept in the rendered graph through a muted gain, so the worklet runs without playing the microphone back.
  const mute = context.createGain();
  mute.gain.value = 0;
  const downsampler = new Downsampler(context.sampleRate);
  const chunker = new FrameChunker();
  node.port.onmessage = (event: MessageEvent<Float32Array>) => {
    for (const frame of chunker.push(floatToPcm16(downsampler.push(event.data)))) onFrame(frame);
  };
  source.connect(node);
  node.connect(mute);
  mute.connect(context.destination);
  return {
    stop() {
      node.port.onmessage = null;
      source.disconnect();
      node.disconnect();
      stream.getTracks().forEach((track) => track.stop());
      void context.close();
    },
  };
}

const browser: LiveVoiceEnvironment = {
  supported: () =>
    typeof window !== 'undefined' &&
    typeof WebSocket !== 'undefined' &&
    typeof AudioContext !== 'undefined' &&
    typeof AudioWorkletNode !== 'undefined' &&
    !!navigator.mediaDevices?.getUserMedia,
  openSocket: (url, protocols) => new WebSocket(url, protocols),
  startCapture: startBrowserCapture,
  createPlayer: (onIdle) => new WebAudioPlayer(onIdle),
};

let current: LiveVoiceEnvironment = browser;

export function liveVoiceEnvironment(): LiveVoiceEnvironment {
  return current;
}

/** Tests only: replace the browser, or put it back with null. */
export function setLiveVoiceEnvironment(environment: LiveVoiceEnvironment | null): void {
  current = environment ?? browser;
}
