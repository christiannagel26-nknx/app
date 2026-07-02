// Simple Web Audio synth for click, success, level up. Wrapped in try/catch to be safe.
let ctx = null;
function getCtx() {
  if (typeof window === "undefined") return null;
  if (!ctx) {
    try {
      // eslint-disable-next-line
      ctx = new (window.AudioContext || window.webkitAudioContext)();
    } catch (_) {
      return null;
    }
  }
  return ctx;
}

function tone(freq, duration = 0.12, type = "sine", gain = 0.05) {
  const c = getCtx();
  if (!c) return;
  try {
    const osc = c.createOscillator();
    const g = c.createGain();
    osc.type = type;
    osc.frequency.value = freq;
    g.gain.value = gain;
    osc.connect(g);
    g.connect(c.destination);
    const now = c.currentTime;
    osc.start(now);
    g.gain.exponentialRampToValueAtTime(0.0001, now + duration);
    osc.stop(now + duration + 0.02);
  } catch (_) {}
}

export const sfx = {
  click: () => tone(800, 0.05, "square", 0.03),
  cash: () => {
    tone(880, 0.08, "triangle", 0.05);
    setTimeout(() => tone(1320, 0.14, "triangle", 0.05), 60);
  },
  levelUp: () => {
    tone(523, 0.12, "sine", 0.06);
    setTimeout(() => tone(659, 0.12, "sine", 0.06), 90);
    setTimeout(() => tone(784, 0.2, "sine", 0.06), 180);
  },
  error: () => tone(220, 0.18, "sawtooth", 0.04),
  accept: () => tone(660, 0.1, "sine", 0.045),
};
