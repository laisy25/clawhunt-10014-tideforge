/* TIDEFORGE sound — tiny WebAudio synth, no audio files, no network. */
(function (global) {
  'use strict';
  let ctx = null;
  let enabled = true;

  function ensure() {
    if (ctx) return ctx;
    try {
      const AC = global.AudioContext || global.webkitAudioContext;
      if (!AC) return null;
      ctx = new AC();
    } catch (err) {
      ctx = null;
    }
    return ctx;
  }

  function init() {
    const c = ensure();
    if (c && c.state === 'suspended') {
      try { c.resume(); } catch (err) { /* ignore */ }
    }
  }

  function tone(freq, dur, type, gain, when, slideTo) {
    const c = ensure();
    if (!c || !enabled) return;
    try {
      const t0 = c.currentTime + (when || 0);
      const osc = c.createOscillator();
      const g = c.createGain();
      osc.type = type || 'sine';
      osc.frequency.setValueAtTime(freq, t0);
      if (slideTo) osc.frequency.exponentialRampToValueAtTime(slideTo, t0 + dur);
      g.gain.setValueAtTime(0.0001, t0);
      g.gain.exponentialRampToValueAtTime(gain || 0.06, t0 + 0.012);
      g.gain.exponentialRampToValueAtTime(0.0001, t0 + dur);
      osc.connect(g);
      g.connect(c.destination);
      osc.start(t0);
      osc.stop(t0 + dur + 0.02);
    } catch (err) { /* audio is best-effort */ }
  }

  const BANKS = {
    start: () => { tone(392, 0.12, 'triangle', 0.06); tone(523, 0.16, 'triangle', 0.06, 0.09); },
    click: () => { tone(660, 0.05, 'triangle', 0.04); },
    build: () => { tone(330, 0.08, 'square', 0.04); tone(494, 0.1, 'triangle', 0.05, 0.06); },
    upgrade: () => { tone(440, 0.08, 'triangle', 0.05); tone(660, 0.09, 'triangle', 0.05, 0.07); tone(880, 0.12, 'triangle', 0.05, 0.14); },
    sell: () => { tone(440, 0.09, 'triangle', 0.05); tone(294, 0.14, 'triangle', 0.05, 0.07); },
    kill: () => { tone(740, 0.06, 'triangle', 0.035, 0, 520); },
    leak: () => { tone(160, 0.22, 'sawtooth', 0.06, 0, 90); },
    wave: () => { tone(523, 0.1, 'triangle', 0.05); tone(659, 0.12, 'triangle', 0.05, 0.09); tone(784, 0.16, 'triangle', 0.05, 0.19); },
    call: () => { tone(587, 0.09, 'square', 0.035); tone(880, 0.12, 'square', 0.035, 0.08); },
    pause: () => { tone(330, 0.09, 'sine', 0.05); },
    resume: () => { tone(440, 0.09, 'sine', 0.05); },
    victory: () => { tone(523, 0.16, 'triangle', 0.06); tone(659, 0.16, 'triangle', 0.06, 0.14); tone(784, 0.18, 'triangle', 0.06, 0.28); tone(1047, 0.4, 'triangle', 0.06, 0.44); },
    defeat: () => { tone(220, 0.3, 'sawtooth', 0.06, 0, 110); tone(146, 0.5, 'sawtooth', 0.05, 0.22, 82); },
  };

  function play(kind) {
    if (!enabled) return;
    const fn = BANKS[kind];
    if (fn) fn();
  }

  function setEnabled(v) { enabled = Boolean(v); }
  function isEnabled() { return enabled; }

  global.TideforgeSound = { init, play, setEnabled, isEnabled };
})(typeof window !== 'undefined' ? window : globalThis);
