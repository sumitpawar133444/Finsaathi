import { describe, expect, it } from 'vitest';

import { Downsampler, FRAME_SAMPLES, FrameChunker, floatToPcm16, pcm16ToFloat } from './pcm';

describe('Downsampler', () => {
  it('averages 48 kHz down to 16 kHz, three samples to one', () => {
    const down = new Downsampler(48_000);
    expect(Array.from(down.push(new Float32Array([0.3, 0.6, 0.9, -0.3, -0.6, -0.9])))).toEqual([
      expect.closeTo(0.6, 6),
      expect.closeTo(-0.6, 6),
    ]);
  });

  it('carries leftover samples into the next block, so nothing is lost at the edges', () => {
    const down = new Downsampler(48_000);
    expect(down.push(new Float32Array([1, 1, 1, 1])).length).toBe(1);
    expect(down.push(new Float32Array([1, 1])).length).toBe(1);
  });

  it('keeps 44.1 kHz audio at the right length', () => {
    const down = new Downsampler(44_100);
    let total = 0;
    for (let i = 0; i < 10; i += 1) total += down.push(new Float32Array(4_410)).length;
    expect(total).toBeGreaterThanOrEqual(15_999);
    expect(total).toBeLessThanOrEqual(16_000);
  });

  it('passes 16 kHz through unchanged', () => {
    expect(Array.from(new Downsampler(16_000).push(new Float32Array([0.25, -0.5])))).toEqual([0.25, -0.5]);
  });
});

describe('16-bit PCM', () => {
  it('clamps and scales samples to signed 16-bit', () => {
    expect(Array.from(floatToPcm16(new Float32Array([0, 1, -1, 2, -2, 0.5])))).toEqual([0, 32767, -32768, 32767, -32768, 16384]);
  });

  it('reads little-endian bytes from the gateway', () => {
    const bytes = new Uint8Array([0x00, 0x40, 0x00, 0xc0, 0xff, 0x7f]).buffer;
    const samples = Array.from(pcm16ToFloat(bytes));
    expect(samples[0]).toBeCloseTo(0.5);
    expect(samples[1]).toBeCloseTo(-0.5);
    expect(samples[2]).toBeCloseTo(1, 3);
  });
});

describe('FrameChunker', () => {
  it('emits 100 ms frames of 1600 samples, each in its own buffer', () => {
    const chunker = new FrameChunker();
    expect(chunker.push(new Int16Array(1_000))).toEqual([]);
    const frames = chunker.push(new Int16Array(2_500).fill(7));
    expect(frames).toHaveLength(2);
    expect(frames.every((frame) => frame.length === FRAME_SAMPLES && frame.byteOffset === 0)).toBe(true);
    expect(frames[0].buffer).not.toBe(frames[1].buffer);
    expect(frames[1][0]).toBe(7);
  });
});
