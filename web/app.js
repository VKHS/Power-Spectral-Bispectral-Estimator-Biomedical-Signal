/* The page around estimator.js: a chart recorder, the two spectra, and the reader's own files. */
(function () {
  "use strict";
  const E = window.btpsd, { readText, readWav, readEdf } = window.btpsdFiles, $ = (id) => document.getElementById(id), MM = 6; // pixels per millimetre of paper

  const CHOICES = [
    { id: "heart", name: "Heart", merge: 2, chunks: 8, fmax: 22, speed: 25, sensitivity: 20, base: 0.77,
      paper: "ECG, lead MLII: 25 mm/s, 20 mm/mV",
      title: "Every heartbeat draws a lattice",
      text: "The spectrum of a heartbeat is a comb: one line at the heart rate and one at each multiple. The bispectrum asks whether two lines keep step with the line at their sum. Here they all belong to one wave shape, and the plane fills with a lattice." },
    { id: "mu", name: "Motor cortex", merge: 1, chunks: 32, double: true, fmax: 40, lowest: 3, speed: 30, sensitivity: 1 / 4, base: 0.5,
      paper: "EEG, electrode C3: 30 mm/s, 4 µV/mm",
      title: "One rhythm with two humps",
      text: "Over the motor cortex runs the mu rhythm, near 11.5 Hz. Its waves are arches rather than sines, and that shape takes a second wave of twice the frequency, in step with the first. The spectrum shows two humps; the marked pair, the rhythm with itself, shows that they are one." },
    { id: "eyes", name: "Eyes closed and open", merge: 1, chunks: 8, double: true, fmax: 40, lowest: 3, speed: 30, sensitivity: 1 / 3, base: 0.5,
      paper: "EEG: 30 mm/s, 3 µV/mm",
      title: "Closed eyes raise a line",
      text: "When the eyes close, the alpha rhythm near 10 Hz rises out of the spectrum; when they open, it sinks again. Move the bar under the paper to see both. The marked pair asks whether a wave of twice the frequency keeps step with the rhythm. In this recording none does." },
    { id: "sleep", name: "Deep sleep", merge: 1, chunks: 16, fmax: 20, speed: 15, sensitivity: 1 / 10, base: 0.5,
      paper: "EEG in deep sleep, C4-A1: 15 mm/s, 10 µV/mm",
      title: "Slow waves carry the night",
      text: "In deep sleep, slow waves below 4 Hz carry most of the power. The plane shows little more than noise: over 80 seconds, these waves lock to no other frequency." },
    { id: "locked", name: "Waves in step", merge: 1, chunks: 16, fmax: 24, speed: 30, sensitivity: 5, base: 0.5,
      paper: "Three artificial waves, 6, 10 and 16 Hz: 30 mm/s",
      title: "In step: one point lights up",
      text: "Three waves and a little noise. Their phases wander, but the phase of the third is always the sum of the other two, and one point of the plane lights up. Now compare with the next signal." },
    { id: "free", name: "Waves out of step", merge: 1, chunks: 16, fmax: 24, speed: 30, sensitivity: 5, base: 0.5,
      paper: "Three artificial waves, 6, 10 and 16 Hz: 30 mm/s",
      title: "Out of step: the point is gone",
      text: "The same three frequencies at the same strength. The power spectrum cannot tell this signal from the previous one. The bispectrum can: the third wave now has a phase of its own, and the point is gone." },
    { id: "own", name: "Your own file", merge: 1, chunks: 16, base: 0.5,
      title: "Your signal, in the same arithmetic",
      text: "Move along the recording with the bar under the paper. A high left edge of the spectrum is often drift of the electrode. A bright point in the plane means that three waves keep step; look at the arrows to see how well." },
  ];
  const WORD_LENGTHS = [8, 9, 10, 11, 12, 13, 14, 15, 16], CHUNKS = [4, 8, 16, 32], SIZE = 64;

  const state = { signal: null, pos: 0, running: true, wl: 12, window: "hann", gain: "auto", chunks: 8, point: null, chosen: false };
  let result = null, cost = 0, last = 0, due = 0, dirty = true, ink = {}, floor = -60, roof = 0;

  /* ---- signals ---- */
  function decode(base64) {
    const s = atob(base64), out = new Int16Array(s.length / 2);
    for (let i = 0; i < out.length; i++) out[i] = s.charCodeAt(2 * i) | (s.charCodeAt(2 * i + 1) << 8);
    return out;
  }

  function threeWaves(locked) { // phases that wander; the third one follows the sum of the others, or its own way
    let a = locked ? 20241 : 20242;
    const uniform = () => { // mulberry32
      a = (a + 0x6d2b79f5) | 0;
      let t = Math.imul(a ^ (a >>> 15), 1 | a);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
    const normal = () => Math.sqrt(-2 * Math.log(1 - uniform())) * Math.cos(2 * Math.PI * uniform());
    const rate = 128, n = rate * 240, out = new Float32Array(n), p = [0, 1, 2];
    for (let i = 0; i < n; i++) {
      for (let k = 0; k < 3; k++) p[k] += 0.075 * (k === 2 ? 1.414 : 1) * normal();
      const t = (2 * Math.PI * i) / rate, third = locked ? p[0] + p[1] + 0.8 : p[2];
      out[i] = Math.cos(6 * t + p[0]) + Math.cos(10 * t + p[1]) + 0.9 * Math.cos(16 * t + third) + 0.2 * normal();
    }
    return { rate, unit: "", data: out, events: [] };
  }

  function load(choice) {
    if (choice.data) return choice;
    const s = SIGNALS[choice.id];
    if (s) {
      const codes = decode(s.codes);
      const middle = Float32Array.from(codes).sort()[codes.length >> 1]; // the paper is centred on the median
      Object.assign(choice, { rate: s.rate, unit: s.unit, events: s.events, data: Float32Array.from(codes, (v) => (v - middle) * s.lsb) });
    } else Object.assign(choice, threeWaves(choice.id === "locked"));
    return choice;
  }

  const span = () => state.chunks * E.N * state.signal.merge; // samples that are analysed
  const seconds = (v) => `${Math.floor(v / 60)}:${String(Math.floor(v % 60)).padStart(2, "0")}`;

  function select(id) {
    const choice = CHOICES.find((c) => c.id === id);
    $("own").hidden = id !== "own";
    document.querySelector(`#signals input[value="${id}"]`).checked = true;
    if (id === "own" && !choice.data) return; // the page keeps the last signal until there is a file
    state.signal = load(choice);
    state.chunks = choice.chunks;
    while (span() > choice.data.length && state.chunks > 2) state.chunks /= 2;
    state.pos = span();
    state.point = null;
    state.chosen = false;
    $("read-title").textContent = choice.title;
    $("read-text").textContent = choice.text;
    dial("chunks", CHUNKS, state.chunks, (v) => { state.chunks = v; state.pos = Math.max(state.pos, span()); });
    for (const input of $("chunks").querySelectorAll("input")) input.disabled = input.value * E.N * choice.merge > choice.data.length;
    $("overview").setAttribute("aria-valuemax", Math.round(choice.data.length / choice.rate));
    overview = null;
    dirty = true;
    due = 0;
  }

  /* ---- analysis: the estimator on the last chunks before the pen ---- */
  function analyse() {
    const s = state.signal, n = state.chunks * E.N, from = Math.min(Math.floor(state.pos), s.data.length) - span(), section = new Float64Array(n);
    for (let i = 0; i < n; i++) {
      let v = 0;
      for (let m = 0; m < s.merge; m++) v += s.data[from + i * s.merge + m];
      section[i] = v / s.merge;
    }
    const { x } = E.toFullScale(section), c = { wl: state.wl, window: state.window }, rate = s.rate / s.merge;
    const psd = E.psdFixed(x, c), ref = E.psdDouble(x, c), gain = state.gain === "auto" ? E.spectralGain(x, c) : 0;
    const F = E.frames(x, { ...c, gain }), { b2, noise } = E.coupling(F, SIZE), lowest = Math.max(3, Math.round(((s.lowest || 0) / rate) * 1024));
    let top = 0, line = lowest, word = 0;
    for (let k = 3; k < 512; k++) {
      top = Math.max(top, ref[k]);
      if (k > lowest && ref[k] > ref[line]) line = k;
    }
    for (let i = 0; i < F.re.length; i++) word = Math.max(word, Math.abs(F.re[i]), Math.abs(F.im[i]));
    result = { rate, psd, ref, gain, F, b2, noise, top, line, word, sqnr: E.sqnr(ref, psd.P, psd.scale) };
    if (!state.chosen && s.double) state.point = [0, 0].fill(Math.min(SIZE - 1, Math.round(line / 2))); // the strongest line with itself
    else if (!state.chosen) { // the pair that stands out most from the noise; it stays until another one is clearly better
      const z = (i, j) => b2[i * SIZE + j] / noise[i * SIZE + j];
      let best = null, value = 0;
      for (let i = 4; i < SIZE; i++) for (let j = 4; j <= i; j++) if (z(i, j) > value) [best, value] = [[i, j], z(i, j)];
      if (best && (!state.point || value > 1.25 * z(...state.point))) state.point = best;
    }
    if (!state.point) state.point = [24, 24];
  }

  /* ---- drawing ---- */
  function theme() {
    const css = getComputedStyle(document.documentElement);
    for (const k of ["paper", "mm", "cm", "ink", "quiet", "rule", "pen", "mark", "deep"]) ink[k] = css.getPropertyValue("--" + k).trim();
    ink.ramp = ramp([ink.paper, ink.pen, ink.deep]);
    overview = null;
    dirty = true;
  }

  function ramp(stops) { // 256 colours: paper, pen, deep
    const rgb = stops.map((h) => [1, 3, 5].map((i) => parseInt(h.slice(i, i + 2), 16)));
    return Array.from({ length: 256 }, (_, i) => {
      const t = i / 255, [a, b, u] = t < 0.55 ? [rgb[0], rgb[1], t / 0.55] : [rgb[1], rgb[2], (t - 0.55) / 0.45];
      return a.map((v, k) => Math.round(v + (b[k] - v) * u));
    });
  }

  function fit(canvas) {
    const r = Math.min(window.devicePixelRatio || 1, 3), w = canvas.clientWidth, h = canvas.clientHeight;
    if (canvas.width !== Math.round(w * r) || canvas.height !== Math.round(h * r)) {
      canvas.width = Math.round(w * r);
      canvas.height = Math.round(h * r);
    }
    const g = canvas.getContext("2d");
    g.setTransform(r, 0, 0, r, 0, 0);
    g.clearRect(0, 0, w, h);
    g.lineJoin = g.lineCap = "round";
    return { g, w, h };
  }

  function letter(g, text, x, y, { size = 15, align = "left", color = ink.ink, base = "alphabetic", halo = false } = {}) {
    g.font = `${size}px "Chart Lettering", "Trebuchet MS", sans-serif`;
    g.textAlign = align;
    g.textBaseline = base;
    if (halo) {
      g.strokeStyle = ink.paper;
      g.lineWidth = 5;
      g.strokeText(text, x, y);
    }
    g.fillStyle = color;
    g.fillText(text, x, y);
    return g.measureText(text).width;
  }

  function stroke(g, color, width, draw) {
    g.strokeStyle = color;
    g.lineWidth = width;
    g.beginPath();
    draw();
    g.stroke();
  }

  function drawStrip() {
    const { g, w, h } = fit($("strip")), s = state.signal, small = w < 700;
    const step = (s.speed * MM) / s.rate, pen = w - (small ? 44 : 84), base = Math.round(h * s.base);
    const at = (i) => pen - (state.pos - i) * step; // the paper moves to the left, the pen stands still
    const shift = -((state.pos * step) % (5 * MM));
    for (const [every, color, width] of [[MM, ink.mm, 1], [5 * MM, ink.cm, 1.2]]) {
      stroke(g, color, width, () => {
        for (let x = pen % every + (shift % every) - every; x < w + every; x += every) { g.moveTo(x, 0); g.lineTo(x, h); }
        for (let y = base % every; y < h; y += every) { g.moveTo(0, y); g.lineTo(w, y); }
      });
    }
    const start = at(Math.floor(state.pos) - span());
    if (start > 0) stroke(g, ink.pen, 2, () => { g.moveTo(start + 8, h - 26); g.lineTo(start, h - 26); g.lineTo(start, 26); g.lineTo(start + 8, 26); });
    const every = [0.5, 1, 2, 5, 10, 20, 30, 60].find((t) => t * s.speed * MM >= 150) || 60;
    for (let t = Math.ceil((state.pos - pen / step) / s.rate / every) * every; t * s.rate <= state.pos; t += every) {
      if (t >= 0) letter(g, every < 1 ? t.toFixed(1) : seconds(t), at(t * s.rate), h - 9, { align: "center", color: ink.quiet, halo: true });
    }
    const y = (i) => base - s.data[i] * s.sensitivity * MM, a = Math.max(0, Math.floor(state.pos - pen / step) - 1), b = Math.min(s.data.length - 1, Math.floor(state.pos));
    stroke(g, ink.ink, 1.7, () => { for (let i = a; i <= b; i++) g.lineTo(at(i), y(i)); });
    stroke(g, ink.ink, 3, () => { g.moveTo(w + 4, base); g.lineTo(pen, y(b)); }); // the arm of the pen
    g.fillStyle = ink.ink;
    g.beginPath();
    g.arc(pen, y(b), 4.5, 0, 7);
    g.fill();
    let left = 14;
    if (!small) left += letter(g, s.paper, left, 24, { halo: true }) + 34;
    const events = s.events.map(([i, name]) => [Math.max(at(i), left), at(i), name]).filter((e) => e[1] <= pen);
    events.forEach(([x, true_x, name], k) => {
      const next = events[k + 1];
      if (next && next[1] < x + 110) return;
      if (true_x > left) stroke(g, ink.ink, 2, () => { g.moveTo(true_x, 8); g.lineTo(true_x, 34); });
      letter(g, name, x + (true_x > left ? 9 : 0), 24, { size: 17, halo: true });
    });
  }

  let overview = null; // the envelope of the whole recording, drawn once
  function drawOverview() {
    const canvas = $("overview"), { g, w, h } = fit(canvas), s = state.signal, n = s.data.length;
    if (!overview) {
      const sorted = Float32Array.from({ length: 2000 }, (_, i) => Math.abs(s.data[Math.floor((i * n) / 2000)])).sort(), top = sorted[1980] || 1;
      overview = Array.from({ length: Math.floor(w) }, (_, x) => {
        let lo = Infinity, hi = -Infinity;
        for (let i = Math.floor((x * n) / w); i < Math.min(n, ((x + 1) * n) / w + 1); i++) { lo = Math.min(lo, s.data[i]); hi = Math.max(hi, s.data[i]); }
        return [lo, hi].map((v) => h / 2 - Math.max(-1, Math.min(1, v / top)) * (h / 2 - 5));
      });
    }
    const a = ((state.pos - span()) / n) * w, b = (state.pos / n) * w;
    g.globalAlpha = 0.2;
    g.fillStyle = ink.pen;
    g.fillRect(a, 0, b - a, h);
    g.globalAlpha = 1;
    stroke(g, ink.quiet, 1, () => overview.forEach(([hi, lo], x) => { g.moveTo(x + 0.5, hi); g.lineTo(x + 0.5, lo + 0.5); }));
    stroke(g, ink.pen, 3, () => { g.moveTo(b, 1); g.lineTo(b, h - 1); });
    stroke(g, ink.pen, 1.5, () => { g.moveTo(a, 1); g.lineTo(a, h - 1); });
    canvas.setAttribute("aria-valuenow", Math.round(state.pos / s.rate));
    canvas.setAttribute("aria-valuetext", `${seconds(state.pos / s.rate)} of ${seconds(n / s.rate)}`);
    $("clock").textContent = `${seconds(state.pos / s.rate)} of ${seconds(n / s.rate)}`;
  }

  function ticks(max, count) {
    const raw = max / count, p = Math.pow(10, Math.floor(Math.log10(raw))), step = [1, 2, 2.5, 5, 10].map((m) => m * p).find((v) => v >= raw * 0.999);
    return Array.from({ length: Math.floor(max / step + 1e-9) + 1 }, (_, i) => +(i * step).toPrecision(6));
  }

  const hertz = (v) => (v >= 100 ? v.toFixed(0) : v >= 10 ? v.toFixed(1) : v.toFixed(2));
  const pair = () => state.point.map((i) => (i * result.rate) / E.N).sort((a, b) => a - b); // [lower, higher] in Hz

  function drawSpectrum() {
    const { g, w, h } = fit($("spectrum")), r = result, L = 46, R = w - 6, T = 50, D = h - 32;
    const fmax = Math.min(state.signal.fmax || r.rate / 2, r.rate / 2), n = Math.min(511, Math.ceil((fmax / r.rate) * 1024));
    const db = (p) => (p > 0 ? 10 * Math.log10(p / r.top) : -99), low = db(Array.from(r.ref.slice(2, n)).sort((a, b) => a - b)[Math.floor(n / 50)]);
    if (low < floor + 1 || low > floor + 16) floor = Math.max(-70, Math.min(-20, 10 * Math.floor(low / 10 - 0.3))); // the axis stays while the curve fits
    roof = Math.max(0, Math.min(40, 10 * Math.ceil(db(r.psd.scale * Math.max(...r.psd.P.slice(3, n))) / 10 - 0.1))); // short words can lie above the true spectrum
    const X = (f) => L + (f / fmax) * (R - L), Y = (d) => T + ((Math.max(d, floor - 5) - roof) / (floor - roof)) * (D - T);
    for (let d = roof; d >= floor; d -= 10) stroke(g, ink.rule, d % 20 ? 0.5 : 1, () => { g.moveTo(L, Y(d)); g.lineTo(R, Y(d)); });
    for (let d = 20 * Math.floor(roof / 20); d >= floor; d -= 20) letter(g, d === 0 ? "0 dB" : d > 0 ? `+${d}` : `−${-d}`, L - 8, Y(d), { align: "right", base: "middle" });
    const tick = ticks(fmax, w < 520 ? 4 : 8);
    tick.forEach((f, i) => {
      stroke(g, ink.ink, 1.2, () => { g.moveTo(X(f), D); g.lineTo(X(f), D + 6); });
      letter(g, i === tick.length - 1 ? `${f} Hz` : `${f}`, Math.min(X(f), R - 22), h - 6, { align: "center" });
    });
    stroke(g, ink.ink, 1.2, () => { g.moveTo(L, D); g.lineTo(R, D); });
    const [lo, hi] = pair(), marks = lo === hi ? [[lo, "f1 = f2"], [2 * lo, "sum"]] : [[lo, "f1"], [hi, "f2"], [lo + hi, "sum"]];
    let used = -99;
    for (const [f, name] of marks) {
      if (f > fmax) continue;
      stroke(g, ink.mark, 1.6, () => { g.moveTo(X(f), T - 8); g.lineTo(X(f), D); });
      const x = Math.min(Math.max(X(f), L + 14, used + 40), R - 18);
      letter(g, name, x, T - 12, { align: "center", color: ink.mark, size: 16 });
      used = x + (name.length > 4 ? 14 : 0);
    }
    g.save();
    g.beginPath();
    g.rect(L, T - 2, R - L, D - T + 2);
    g.clip();
    stroke(g, ink.pen, 2.4, () => { for (let k = 1; k <= n; k++) g.lineTo(X((k * r.rate) / 1024), Y(db(r.psd.P[k] * r.psd.scale))); });
    stroke(g, ink.ink, 1, () => { for (let k = 1; k <= n; k++) g.lineTo(X((k * r.rate) / 1024), Y(db(r.ref[k]))); });
    g.restore();
    let x = R; // key, top right
    for (const [name, color, width] of [["double precision", ink.ink, 1], [`${state.wl}-bit words`, ink.pen, 2.4]]) {
      x -= letter(g, name, x, 12, { align: "right", base: "middle" }) + 8;
      stroke(g, color, width, () => { g.moveTo(x - 26, 12); g.lineTo(x, 12); });
      x -= 46;
    }
    $("cap-spectrum").textContent = `The average of ${r.psd.S} segments of 1024 samples, in words of ${state.wl} bits and in double precision. The marked lines are the pair chosen in the bispectrum, and its sum.`;
  }

  const plane = { L: 46, T: 8, side: 0 }, bitmap = document.createElement("canvas");
  bitmap.width = bitmap.height = SIZE;
  function drawPlane() {
    const { g, w, h } = fit($("plane")), r = result, { L, T } = plane, side = (plane.side = Math.min(w - L - 8, h - T - 34)), cell = side / SIZE;
    const image = bitmap.getContext("2d"), px = image.createImageData(SIZE, SIZE);
    for (let j = 0; j < SIZE; j++) {
      for (let i = 0; i < SIZE; i++) {
        const o = i * SIZE + j, level = Math.min(0.999, 4.6 * r.noise[o]), t = i < 2 || j < 2 ? 0 : Math.max(0, (r.b2[o] - level) / (1 - level)), c = ink.ramp[Math.min(255, Math.round(255 * Math.pow(t, 0.8)))];
        px.data.set([c[0], c[1], c[2], 255], 4 * ((SIZE - 1 - j) * SIZE + i));
      }
    }
    image.putImageData(px, 0, 0);
    g.imageSmoothingEnabled = false;
    g.drawImage(bitmap, L, T, side, side);
    stroke(g, ink.ink, 1.2, () => g.rect(L, T, side, side));
    const max = (SIZE * r.rate) / E.N, tick = ticks(max, 5), X = (f) => L + (f / max) * side, Y = (f) => T + side - (f / max) * side;
    tick.forEach((f, i) => {
      const unit = i === tick.length - 1 ? " Hz" : "";
      stroke(g, ink.ink, 1.2, () => { g.moveTo(X(f), T + side); g.lineTo(X(f), T + side + 6); g.moveTo(L, Y(f)); g.lineTo(L - 6, Y(f)); });
      letter(g, `${f}${unit}`, Math.min(X(f), L + side - (unit ? 22 : 0)), T + side + 24, { align: "center" });
      if (i) letter(g, `${f}`, L - 10, Math.max(Y(f), T + 8), { align: "right", base: "middle" });
    });
    const [i, j] = state.point, x = L + (i + 0.5) * cell, y = T + side - (j + 0.5) * cell;
    stroke(g, ink.mark, 1.4, () => { g.moveTo(x, y + 9); g.lineTo(x, T + side); g.moveTo(x - 9, y); g.lineTo(L, y); });
    stroke(g, ink.mark, 2.6, () => g.arc(x, y, 9, 0, 7));
  }

  function drawArrows() {
    const { g, w, h } = fit($("arrows")), r = result, [i, j] = state.point, R = Math.min(w, h) / 2 - 8, x = R + 10, y = h / 2;
    const p = E.products(r.F, i, j);
    let top = 0, sr = 0, si = 0;
    for (let k = 0; k < p.length; k += 2) { top = Math.max(top, Math.hypot(p[k], p[k + 1])); sr += p[k]; si += p[k + 1]; }
    stroke(g, ink.rule, 1.2, () => { g.arc(x, y, R, 0, 7); g.moveTo(x - R, y); g.lineTo(x + R, y); g.moveTo(x, y - R); g.lineTo(x, y + R); });
    if (top > 0) {
      g.globalAlpha = 0.6;
      stroke(g, ink.mark, 1.3, () => { for (let k = 0; k < p.length; k += 2) { g.moveTo(x, y); g.lineTo(x + (R * p[k]) / top, y - (R * p[k + 1]) / top); } });
      g.globalAlpha = 1;
      const a = Math.atan2(si, sr), n = R * Math.sqrt(r.b2[i * SIZE + j]), ex = x + n * Math.cos(a), ey = y - n * Math.sin(a);
      stroke(g, ink.ink, 5, () => { g.moveTo(x, y); g.lineTo(ex, ey); });
      if (n > 16) stroke(g, ink.ink, 5, () => { for (const d of [2.6, -2.6]) { g.moveTo(ex, ey); g.lineTo(ex + 14 * Math.cos(a + d), ey - 14 * Math.sin(a + d)); } });
    }
    $("cap-arrows").textContent = `One thin arrow for each of ${r.F.S} frames: the product of the three waves of the marked pair. The thick arrow is their mean, long when the waves keep step.`;
  }

  function writeNumbers() {
    const r = result, [lo, hi] = pair(), o = state.point[0] * SIZE + state.point[1], v = r.b2[o];
    const [one, all] = [1, (SIZE * SIZE) / 2].map((n) => -Math.log(1 - Math.pow(0.95, 1 / n)) * r.noise[o]); // 5 % limits for one pair and for the largest of all
    const verdict = `Noise alone stays below ${one.toFixed(2)} at a given pair, 19 times out of 20. Somewhere in the plane it ${all < 1 ? `gets as high as ${all.toFixed(2)}` : "can reach any value"}.`;
    const rows = [
      [state.signal.lowest ? `Strongest line above ${state.signal.lowest} Hz` : "Strongest line", `${hertz((r.line * r.rate) / 1024)} Hz`, state.signal.id === "heart" ? `${Math.round((60 * r.line * r.rate) / 1024)} per minute` : ""],
      ["Marked pair", `${hertz(lo)} + ${hertz(hi)} = ${hertz(lo + hi)} Hz`, ""],
      ["Squared bicoherence", v.toFixed(2), verdict],
      [`Accuracy of ${state.wl} bits`, `${r.sqnr.toFixed(1)} dB`, "power spectrum against double precision"],
      ["Largest spectral word", `${r.word} of ${Math.pow(2, state.wl - 1) - 1}`, r.gain ? `after a gain of ${Math.pow(2, r.gain)}` : "without gain"],
    ];
    $("numbers").replaceChildren(...rows.flatMap(([name, value, more]) => {
      const dt = document.createElement("dt"), dd = document.createElement("dd");
      dt.textContent = name;
      dd.textContent = value;
      if (more) dd.appendChild(document.createElement("small")).textContent = more;
      return [dt, dd];
    }));
  }

  /* ---- the clock ---- */
  function render(analysis) {
    if (analysis) {
      const t = performance.now();
      analyse();
      drawSpectrum();
      drawPlane();
      drawArrows();
      writeNumbers();
      cost = performance.now() - t;
    }
    drawStrip();
    drawOverview();
  }

  function step(dt) { // the paper runs for dt seconds
    const s = state.signal;
    state.pos += dt * s.rate;
    if (state.pos > s.data.length) state.pos = span();
  }

  function frame(now) {
    const dt = Math.min(0.1, (now - last) / 1000);
    last = now;
    if (state.running) step(dt);
    if (state.running || dirty) {
      const analysis = dirty || now >= due;
      if (analysis) due = now + Math.max(140, 7 * cost); // slow computers draw the spectra less often, the paper stays smooth
      dirty = false;
      render(analysis);
    }
    requestAnimationFrame(frame);
  }

  /* ---- controls ---- */
  function dial(id, values, value, change) {
    $(id).replaceChildren(...values.map((v) => {
      const label = document.createElement("label"), input = document.createElement("input");
      Object.assign(input, { type: "radio", name: id, value: v, checked: v === value });
      input.addEventListener("change", () => { change(v); dirty = true; });
      label.append(input, String(v));
      return label;
    }));
  }

  function run(on) {
    state.running = on;
    $("run").textContent = on ? "Pause" : "Run";
  }

  function move(pos) {
    state.pos = Math.max(span(), Math.min(state.signal.data.length, pos));
    dirty = true;
  }

  function choosePoint(i, j) {
    state.point = [i, j].map((v) => Math.max(2, Math.min(SIZE - 1, v)));
    state.chosen = true;
    dirty = true;
  }

  function wire() {
    $("signals").append(...CHOICES.map((c) => {
      const label = document.createElement("label"), input = document.createElement("input");
      Object.assign(input, { type: "radio", name: "signal", value: c.id });
      input.addEventListener("change", () => select(c.id));
      label.append(input, c.name);
      return label;
    }));
    dial("wl", WORD_LENGTHS, state.wl, (v) => { state.wl = v; });
    $("window").addEventListener("change", (e) => { state.window = e.target.value; dirty = true; });
    $("gain").addEventListener("change", (e) => { state.gain = e.target.value; dirty = true; });
    $("run").addEventListener("click", () => run(!state.running));

    const bar = $("overview"), seek = (e) => move(((e.clientX - bar.getBoundingClientRect().left) / bar.clientWidth) * state.signal.data.length + span() / 2);
    bar.addEventListener("pointerdown", (e) => { bar.setPointerCapture(e.pointerId); seek(e); });
    bar.addEventListener("pointermove", (e) => { if (e.buttons) seek(e); });
    bar.addEventListener("keydown", (e) => {
      const by = { ArrowRight: 1, ArrowUp: 1, ArrowLeft: -1, ArrowDown: -1, PageUp: 10, PageDown: -10 }[e.key];
      if (by) move(state.pos + by * state.signal.rate);
      else if (e.key === "Home") move(0);
      else if (e.key === "End") move(Infinity);
      else return;
      e.preventDefault();
    });

    const point = (e) => {
      const b = $("plane").getBoundingClientRect(), cell = plane.side / SIZE, i = Math.floor((e.clientX - b.left - plane.L) / cell), j = SIZE - 1 - Math.floor((e.clientY - b.top - plane.T) / cell);
      if (i >= 0 && j >= 0 && i < SIZE && j < SIZE) choosePoint(i, j);
    };
    $("plane").addEventListener("pointermove", point);
    $("plane").addEventListener("pointerdown", point);
    $("plane").addEventListener("keydown", (e) => {
      const d = { ArrowRight: [1, 0], ArrowLeft: [-1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] }[e.key];
      if (!d) return;
      e.preventDefault();
      choosePoint(state.point[0] + d[0], state.point[1] + d[1]);
    });

    $("file").addEventListener("change", (e) => { if (e.target.files[0]) open(e.target.files[0]); });
    addEventListener("dragover", (e) => { e.preventDefault(); document.body.classList.add("drop"); });
    addEventListener("dragleave", (e) => { if (!e.relatedTarget) document.body.classList.remove("drop"); });
    addEventListener("drop", (e) => {
      e.preventDefault();
      document.body.classList.remove("drop");
      if (e.dataTransfer.files[0]) open(e.dataTransfer.files[0]);
    });
    $("channel").addEventListener("change", () => use(file, +$("channel").value));
    $("rate").addEventListener("change", () => { if (file && +$("rate").value > 0) use({ ...file, rate: +$("rate").value }, +$("channel").value); });
    addEventListener("resize", () => { overview = null; dirty = true; });
    matchMedia("(prefers-color-scheme: dark)").addEventListener("change", theme);
  }

  /* ---- the reader's own file ---- */
  let file = null; // { name, rate, channels: [{ name, rate?, unit?, read() }] }

  async function open(f) {
    select("own");
    try {
      const bytes = await f.arrayBuffer(), read = /\.edf$/i.test(f.name) ? readEdf : /\.wav$/i.test(f.name) ? readWav : readText;
      const got = read(bytes);
      if (!got.channels.length) throw new Error("No column of numbers was found in this file.");
      file = { name: f.name, rate: got.rate || +$("rate").value || 250, channels: got.channels };
      $("channel").replaceChildren(...file.channels.map((c, i) => new Option(c.name, i)));
      $("channel").disabled = file.channels.length < 2;
      use(file, 0);
    } catch (err) {
      $("note").textContent = `${f.name} could not be read. ${err.message}`;
    }
  }

  function use(from, index) {
    const channel = from.channels[index], data = Float32Array.from(channel.read(), (v) => (Number.isFinite(v) ? v : 0)), rate = channel.rate || from.rate;
    file = { ...from, rate };
    $("channel").value = index;
    $("rate").value = +rate.toPrecision(7);
    if (data.length < 2 * E.N) {
      $("note").textContent = `${from.name} has ${data.length} samples in this channel. The estimator needs at least ${2 * E.N}.`;
      return;
    }
    const mean = data.reduce((a, b) => a + b, 0) / data.length;
    const middle = data.map((v) => v - mean), sorted = middle.map(Math.abs).sort(), top = sorted[Math.floor(0.995 * sorted.length)] || 1;
    const choice = CHOICES.find((c) => c.id === "own");
    Object.assign(choice, { data: middle, rate, unit: channel.unit || "", events: [], fmax: 0, sensitivity: 13 / top,
      speed: +((80 * rate) / E.N).toPrecision(2), paper: `${from.name}, ${channel.name}: ${+((80 * rate) / E.N).toPrecision(2)} mm/s` });
    $("note").textContent = "";
    select("own");
  }

  /* ---- start ---- */
  $("credits").innerHTML = CREDITS;
  wire();
  theme();
  select("heart");
  if (matchMedia("(prefers-reduced-motion: reduce)").matches) run(false);
  window.btpsdPage = { state, select, step, render, run, open, analysis: () => result }; // for tests and recordings
  document.fonts.load('16px "Chart Lettering"').finally(() => { dirty = true; requestAnimationFrame((t) => { last = t; frame(t); }); });
})();
