// Audio formats for the voice gateway (WS /ws/voice): it takes 16 kHz, 16-bit little-endian mono PCM in frames of
// 20-100 ms and sends back 16-bit little-endian mono PCM, 24 kHz unless it says otherwise.

export const INPUT_RATE = 16_000;
export const OUTPUT_RATE = 24_000;
/** 100 ms at 16 kHz. */
export const FRAME_SAMPLES = 1_600;

/** Resamples microphone audio (usually 44.1 or 48 kHz) to 16 kHz by averaging, carrying leftovers between calls. */
export class Downsampler {
  private pending = new Float32Array(0);
  private readonly ratio: number;

  constructor(fromRate: number, toRate: number = INPUT_RATE) {
    this.ratio = fromRate / toRate;
  }

  push(input: Float32Array): Float32Array {
    if (this.ratio === 1) return input.slice();
    const data = new Float32Array(this.pending.length + input.length);
    data.set(this.pending);
    data.set(input, this.pending.length);
    const count = Math.floor(data.length / this.ratio);
    const out = new Float32Array(count);
    for (let i = 0; i < count; i += 1) {
      const start = Math.floor(i * this.ratio);
      const end = Math.max(start + 1, Math.floor((i + 1) * this.ratio));
      let sum = 0;
      for (let j = start; j < end; j += 1) sum += data[j];
      out[i] = sum / (end - start);
    }
    this.pending = data.slice(Math.floor(count * this.ratio));
    return out;
  }
}

export function floatToPcm16(samples: Float32Array): Int16Array {
  const out = new Int16Array(samples.length);
  for (let i = 0; i < samples.length; i += 1) {
    const s = Math.max(-1, Math.min(1, samples[i]));
    out[i] = s < 0 ? Math.round(s * 0x8000) : Math.round(s * 0x7fff);
  }
  return out;
}

/** 16-bit little-endian PCM bytes to samples in [-1, 1]. */
export function pcm16ToFloat(bytes: ArrayBuffer): Float32Array {
  const view = new DataView(bytes);
  const out = new Float32Array(Math.floor(bytes.byteLength / 2));
  for (let i = 0; i < out.length; i += 1) out[i] = view.getInt16(i * 2, true) / 0x8000;
  return out;
}

/** Collects samples into fixed-size frames; each frame is a new array, so its buffer can be sent as it is. */
export class FrameChunker {
  private buffer: Int16Array;
  private filled = 0;

  constructor(private readonly size: number = FRAME_SAMPLES) {
    this.buffer = new Int16Array(size);
  }

  push(samples: Int16Array): Int16Array[] {
    const frames: Int16Array[] = [];
    let offset = 0;
    while (offset < samples.length) {
      const take = Math.min(this.size - this.filled, samples.length - offset);
      this.buffer.set(samples.subarray(offset, offset + take), this.filled);
      this.filled += take;
      offset += take;
      if (this.filled === this.size) {
        frames.push(this.buffer);
        this.buffer = new Int16Array(this.size);
        this.filled = 0;
      }
    }
    return frames;
  }
}
