import { act } from '@testing-library/react';

import type { LiveVoiceEnvironment } from '../voice/environment';

// jsdom has no Web Audio, so the microphone, the speaker and the voice gateway's socket are fakes; the protocol is the
// gateway's (gemini/voice-gateway/bridge.py).

export class FakeSocket {
  binaryType = '';
  readyState = 0;
  sent: (string | ArrayBuffer)[] = [];
  closedWith: number | null = null;
  onmessage: ((event: { data: unknown }) => void) | null = null;
  onclose: ((event: { code: number }) => void) | null = null;

  constructor(
    readonly url: string,
    readonly protocols: string[],
  ) {}

  send(data: string | ArrayBuffer) {
    this.sent.push(data);
  }

  close(code = 1000) {
    this.readyState = 3;
    this.closedWith = code;
  }

  // --- the server's side ---
  accept() {
    this.readyState = 1;
    this.json({ type: 'ready', session_id: 's1', vad: 'auto', output: { sample_rate: 24000 } });
  }

  json(message: unknown) {
    act(() => this.onmessage?.({ data: JSON.stringify(message) }));
  }

  audio(bytes: number) {
    act(() => this.onmessage?.({ data: new ArrayBuffer(bytes) }));
  }

  hangUp(code: number) {
    this.readyState = 3;
    act(() => this.onclose?.({ code }));
  }

  controls(): unknown[] {
    return this.sent.filter((item): item is string => typeof item === 'string').map((item) => JSON.parse(item) as unknown);
  }

  frames(): number {
    return this.sent.filter((item) => item instanceof ArrayBuffer).length;
  }
}

export class FakeBrowser implements LiveVoiceEnvironment {
  sockets: FakeSocket[] = [];
  played: { bytes: number; rate: number }[] = [];
  flushes = 0;
  micAllowed = true;
  available = true;
  private onFrame: ((frame: Int16Array) => void) | null = null;

  supported = () => this.available;

  openSocket = (url: string, protocols: string[]) => {
    const socket = new FakeSocket(url, protocols);
    this.sockets.push(socket);
    return socket as unknown as WebSocket;
  };

  startCapture = async (onFrame: (frame: Int16Array) => void) => {
    if (!this.micAllowed) throw new DOMException('denied', 'NotAllowedError');
    this.onFrame = onFrame;
    return { stop: () => (this.onFrame = null) };
  };

  createPlayer = (onIdle: () => void) => ({
    play: (pcm: ArrayBuffer, rate: number) => this.played.push({ bytes: pcm.byteLength, rate }),
    flush: () => {
      this.flushes += 1;
      onIdle();
    },
    close: () => undefined,
  });

  /** 100 ms of microphone audio, silent unless `amplitude` (of 32767) is given. */
  speak(amplitude = 0) {
    this.onFrame?.(new Int16Array(1600).fill(amplitude));
  }

  get socket(): FakeSocket {
    return this.sockets[this.sockets.length - 1];
  }
}
