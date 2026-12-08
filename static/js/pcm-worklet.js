// Runs on the audio thread: the microphone at the device's rate in, 16 kHz mono 16-bit PCM out,
// posted in half-second blocks. Each output sample is the mean of the input samples it covers,
// which keeps most of the aliasing out of the speech band. "flush" posts what is left.

const OUT_RATE = 16000;
const BLOCK = 8000;

class PcmTap extends AudioWorkletProcessor {
  constructor() {
    super();
    this.step = sampleRate / OUT_RATE;   // input samples per output sample
    this.pos = 0; this.sum = 0; this.count = 0;
    this.buf = new Int16Array(BLOCK); this.n = 0;
    this.port.onmessage = (e) => { if (e.data === "flush") this.post(); };
  }

  post() {
    if (!this.n) return;
    const out = this.buf.slice(0, this.n);
    this.port.postMessage(out.buffer, [out.buffer]);
    this.n = 0;
  }

  process(inputs) {
    const ch = inputs[0] && inputs[0][0];
    if (!ch) return true;
    for (let i = 0; i < ch.length; i++) {
      this.sum += ch[i]; this.count++; this.pos++;
      if (this.pos >= this.step) {
        this.pos -= this.step;
        const v = this.sum / this.count;
        this.sum = 0; this.count = 0;
        this.buf[this.n++] = Math.max(-32768, Math.min(32767, Math.round(v * 32767)));
        if (this.n === BLOCK) this.post();
      }
    }
    return true;
  }
}

registerProcessor("pcm-tap", PcmTap);
