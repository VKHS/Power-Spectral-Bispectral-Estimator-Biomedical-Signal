/* The estimator of this repository in JavaScript: the same integers as python/btpsd and as the Verilog in rtl/.
 *
 *   const E = require("./estimator.js");                         // or load it in a page and use window.btpsd
 *   const { x } = E.toFullScale(samples);                        // remove the mean, scale by a power of two into [-1, 1)
 *   const psd = E.psdFixed(x, { wl: 12, window: "hann" });       // psd.P: 1024 integers; psd.P[k] * psd.scale: power
 *   const F = E.frames(x, { wl: 12, gain: 4 });                  // windowed 512-point spectra, half overlapped
 *   const B = E.bispectrum(F, 32);                               // B.re, B.im: integers, row f1, column f2
 *
 * python/tests/test_demo.py compares every output with the Python model, word for word. */
(function (root, make) {
  if (typeof module === "object" && module.exports) module.exports = make();
  else root.btpsd = make();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  const N = 512, SEG = 1024;
  /* Rotator ROM: for r = 0 .. 128 (units of pi / 512) a rotation is x (a - jb) inv / 2^14 */
  const ROM = {
    a: [
      1,128,64,64,32,32,32,128,62,16,16,16,64,255,32,32,32,9,127,8,8,127,128,7,32,32,63,63,63,128,16,16,251,34,129,32,125,
      31,249,4,31,31,31,15,15,127,31,31,56,63,63,63,3,3,3,193,64,8,8,8,8,5,5,5,135,64,64,9,9,9,32,32,32,132,33,65,2,63,63,
      113,15,56,56,56,7,7,7,56,56,28,129,8,216,14,191,3,3,47,47,47,56,7,32,32,193,12,12,40,40,5,5,5,79,6,95,20,8,8,128,127,
      31,31,136,17,32,32,32,32,1],
    b: [
      0,1,1,1,1,1,1,5,3,1,1,1,5,20,3,3,3,1,15,1,1,16,17,1,5,5,10,11,11,23,3,3,50,7,28,7,28,7,60,1,8,8,8,4,4,36,9,9,17,20,20,
      20,1,1,1,68,23,3,3,3,3,2,2,2,56,27,27,4,4,4,15,15,15,63,16,32,1,32,32,60,8,31,31,31,4,4,4,33,33,17,80,5,137,9,124,2,2,
      32,32,32,39,5,23,23,144,9,9,31,31,4,4,4,65,5,80,17,7,7,113,114,28,28,127,16,31,31,31,31,1],
    inv: [
      16384,128,256,256,512,512,512,128,264,1022,1022,1022,255,64,510,510,510,1808,128,2032,2032,128,127,2318,506,506,257,
      256,256,126,1006,1006,64,472,124,500,128,516,64,3972,512,512,512,1056,1056,124,508,508,280,248,248,248,5184,5184,5184,
      80,241,1918,1918,1918,1918,3040,3040,3040,112,236,236,1664,1664,1664,464,464,464,112,447,226,7328,232,232,128,964,256,
      256,256,2032,2032,2032,252,252,500,108,1736,64,984,72,4544,4544,288,288,288,240,1904,416,416,68,1092,1092,324,324,
      2560,2560,2560,160,2096,132,624,1540,1540,96,96,392,392,88,702,368,368,368,368,11584],
  };
  const INV_FRAC = 14;
  const FD = { taps: [512, -869, 2608, 2608, -869, 512], start: -2, frac: 12 }; // half-bin filter of Eq. 6
  const WIN_FRAC = 10; // window taps W(d), d = -2 .. 2, times 2^10
  const WINDOWS = {
    rect: [0, 0, 1024, 0, 0],
    hann: [0, -256, 512, -256, 0],
    hamming: [0, -236, 553, -236, 0],
    blackman: [41, -256, 430, -256, 41],
  };

  /* ---- fixed-point primitives: right shift with round half up, saturation to a word ---- */
  const P2 = Array.from({ length: 54 }, (_, i) => Math.pow(2, i));
  const shr = (v, s) => (s === 0 ? v : Math.floor((v + P2[s - 1]) / P2[s])); // exact below 2^53
  const sat = (v, max) => (v > max ? max : v < -max - 1 ? -max - 1 : v);

  /* ---- 512-point FFT: three passes of 64 radix-8 butterflies in place, scaled by 1/512 ---- */
  const PASS = [0, 1, 2].map((p) => {
    const adr = new Int32Array(N), quad = new Int8Array(N), rot = new Int16Array(N), ccw = new Int8Array(N);
    for (let b = 0; b < 64; b++) {
      const hi = b >> 3, lo = b & 7;
      for (let m = 0; m < 8; m++) {
        const i = 8 * b + m;
        adr[i] = p === 0 ? 64 * m + 8 * hi + lo : p === 1 ? 64 * hi + 8 * m + lo : 64 * hi + 8 * lo + m;
        const q = (p === 0 ? 2 * b * m : p === 1 ? 16 * lo * m : 0) % 1024;
        [quad[i], rot[i], ccw[i]] = octant(q);
      }
    }
    return { adr, quad, rot, ccw };
  });
  const OUT = Int32Array.from({ length: N }, (_, a) => ((a >> 6) & 7) + 8 * ((a >> 3) & 7) + 64 * (a & 7));

  function octant(q) {
    const r = q % 256, flip = r > 128 ? 1 : 0;
    return [(Math.floor(q / 256) + flip) % 4, flip ? 256 - r : r, flip];
  }

  const R = new Float64Array(2); // result of rotate()
  function rotate(xr, xi, quad, r, ccw, max) {
    const a = ROM.a[r], b = ccw ? -ROM.b[r] : ROM.b[r], inv = ROM.inv[r];
    const zr = shr((xr * a + xi * b) * inv, INV_FRAC), zi = shr((xi * a - xr * b) * inv, INV_FRAC);
    const yr = quad === 0 ? zr : quad === 1 ? zi : quad === 2 ? -zr : -zi;
    const yi = quad === 0 ? zi : quad === 1 ? -zr : quad === 2 ? -zi : zr;
    R[0] = sat(yr, max);
    R[1] = sat(yi, max);
  }

  const S8 = [128, 256, 384].map((q) => octant(q)); // W8, W8^2 = -j, W8^3
  const ar = new Float64Array(8), ai = new Float64Array(8), br = new Float64Array(8), bi = new Float64Array(8);

  function dft8(max) { // ar, ai -> ar, ai in natural order, scaled by 1/8
    for (let i = 0; i < 4; i++) {
      br[i] = sat(shr(ar[i] + ar[i + 4], 1), max);
      bi[i] = sat(shr(ai[i] + ai[i + 4], 1), max);
      const dr = sat(shr(ar[i] - ar[i + 4], 1), max), di = sat(shr(ai[i] - ai[i + 4], 1), max);
      if (i === 0) rotate(dr, di, 0, 0, 0, max);
      else rotate(dr, di, S8[i - 1][0], S8[i - 1][1], S8[i - 1][2], max);
      br[i + 4] = R[0];
      bi[i + 4] = R[1];
    }
    for (let base = 0; base < 2; base++) {
      const o = 4 * base;
      const c0r = sat(shr(br[o] + br[o + 2], 1), max), c0i = sat(shr(bi[o] + bi[o + 2], 1), max);
      const c2r = sat(shr(br[o] - br[o + 2], 1), max), c2i = sat(shr(bi[o] - bi[o + 2], 1), max);
      const c1r = sat(shr(br[o + 1] + br[o + 3], 1), max), c1i = sat(shr(bi[o + 1] + bi[o + 3], 1), max);
      const e3r = sat(shr(br[o + 1] - br[o + 3], 1), max), e3i = sat(shr(bi[o + 1] - bi[o + 3], 1), max);
      const c3r = sat(e3i, max), c3i = sat(-e3r, max); // times -j
      ar[base] = sat(shr(c0r + c1r, 1), max);
      ai[base] = sat(shr(c0i + c1i, 1), max);
      ar[base + 4] = sat(shr(c0r - c1r, 1), max);
      ai[base + 4] = sat(shr(c0i - c1i, 1), max);
      ar[base + 2] = sat(shr(c2r + c3r, 1), max);
      ai[base + 2] = sat(shr(c2i + c3i, 1), max);
      ar[base + 6] = sat(shr(c2r - c3r, 1), max);
      ai[base + 6] = sat(shr(c2i - c3i, 1), max);
    }
  }

  const mr = new Float64Array(N), mi = new Float64Array(N);
  /** 512 real words from `x[start]` on -> words of the spectrum (1/512) at `at` in `outRe`, `outIm`. */
  function fftFixed(x, start, wl, outRe, outIm, at) {
    const max = P2[wl - 1] - 1;
    for (let n = 0; n < N; n++) mr[n] = x[start + n];
    mi.fill(0);
    for (const { adr, quad, rot, ccw } of PASS) {
      for (let i = 0; i < N; i += 8) {
        for (let m = 0; m < 8; m++) {
          ar[m] = mr[adr[i + m]];
          ai[m] = mi[adr[i + m]];
        }
        dft8(max);
        for (let m = 0; m < 8; m++) {
          rotate(ar[m], ai[m], quad[i + m], rot[i + m], ccw[i + m], max);
          mr[adr[i + m]] = R[0];
          mi[adr[i + m]] = R[1];
        }
      }
    }
    for (let a = 0; a < N; a++) {
      outRe[at + OUT[a]] = mr[a];
      outIm[at + OUT[a]] = mi[a];
    }
  }

  /* ---- into the estimator ---- */
  /** Mean removed and scaled by a power of two, so that the largest value lies in [1/2, 1): { x, k }. */
  function toFullScale(samples) {
    const n = samples.length;
    let sum = 0, peak = 0;
    for (let i = 0; i < n; i++) sum += samples[i];
    const mean = sum / n, x = new Float64Array(n);
    for (let i = 0; i < n; i++) {
      x[i] = samples[i] - mean;
      peak = Math.max(peak, Math.abs(x[i]));
    }
    const k = peak > 0 ? -Math.floor(Math.log2(peak)) - 1 : 0, f = Math.pow(2, k);
    for (let i = 0; i < n; i++) x[i] *= f;
    return { x, k };
  }

  /** Values in [-1, 1) -> words of `wl` bits. */
  function words(x, wl) {
    const s = P2[wl - 1], out = new Float64Array(x.length);
    for (let i = 0; i < x.length; i++) out[i] = sat(Math.floor(x[i] * s + 0.5), s - 1);
    return out;
  }

  const log2ceil = (n) => Math.ceil(Math.log2(n));

  /** Window as a short convolution on `len` bins of a spectrum at `at`; the result is multiplied by 2^gain. */
  function convolve(re, im, at, len, window, gain, max) {
    const w = WINDOWS[window];
    if (!w) throw new Error("unknown window: " + window);
    const r = new Float64Array(len), i = new Float64Array(len);
    if (window === "rect") {
      for (let k = 0; k < len; k++) {
        r[k] = sat(re[at + k] * P2[gain], max);
        i[k] = sat(im[at + k] * P2[gain], max);
      }
    } else {
      const s = WIN_FRAC - gain;
      for (let k = 0; k < len; k++) {
        let sr = 0, si = 0;
        for (let d = -2; d <= 2; d++) {
          const c = w[d + 2];
          if (!c) continue;
          const j = at + ((k - d + len) % len);
          sr += c * re[j];
          si += c * im[j];
        }
        r[k] = sat(shr(sr, s), max);
        i[k] = sat(shr(si, s), max);
      }
    }
    re.set(r, at);
    im.set(i, at);
  }

  /* ---- power spectrum: chunks of 512, half-bin merge to 1024 bins, window, square, average ---- */
  function psdFixed(x, { wl = 12, window = "hann" } = {}) {
    const q = words(x, wl), C = Math.floor(q.length / N), S = C - 1, max = P2[wl - 1] - 1;
    if (S < 1) throw new Error("the estimator needs at least 1024 samples");
    const Ar = new Float64Array(C * N), Ai = new Float64Array(C * N);
    for (let c = 0; c < C; c++) fftFixed(q, c * N, wl, Ar, Ai, c * N);
    const acc = new Float64Array(SEG), Xr = new Float64Array(SEG), Xi = new Float64Array(SEG);
    const Dr = new Float64Array(N), Di = new Float64Array(N);
    for (let s = 0; s < S; s++) {
      const a = s * N, b = a + N;
      for (let m = 0; m < N; m++) {
        const sign = m & 1 ? -1 : 1;
        Xr[2 * m] = sat(shr(Ar[a + m] + Ar[b + m], 1), max);
        Xi[2 * m] = sat(shr(Ai[a + m] + Ai[b + m], 1), max);
        Dr[m] = sign * (Ar[a + m] - Ar[b + m]);
        Di[m] = sign * (Ai[a + m] - Ai[b + m]);
      }
      for (let m = 0; m < N; m++) { // odd bins: six taps on the alternated difference, times -j (-1)^m
        let sr = 0, si = 0;
        for (let t = 0; t < FD.taps.length; t++) {
          const j = (m + FD.start + t + N) % N;
          sr += FD.taps[t] * Dr[j];
          si += FD.taps[t] * Di[j];
        }
        const sign = m & 1 ? -1 : 1;
        Xr[2 * m + 1] = sat(shr(sign * si, FD.frac + 1), max);
        Xi[2 * m + 1] = sat(shr(-sign * sr, FD.frac + 1), max);
      }
      convolve(Xr, Xi, 0, SEG, window, 0, max);
      for (let k = 0; k < SEG; k++) acc[k] += Xr[k] * Xr[k] + Xi[k] * Xi[k];
    }
    const shift = log2ceil(S), P = new Float64Array(SEG);
    for (let k = 0; k < SEG; k++) P[k] = shr(acc[k], shift);
    return { P, S, shift, scale: (1024 * P2[shift]) / (S * P2[2 * wl - 2]) };
  }

  /* ---- bispectrum: windowed 512-point spectra, product of three words, average ---- */
  /** Windowed spectra of half-overlapped frames, `wl`-bit words of the scale 2^gain / 512. */
  function frames(x, { wl = 12, window = "hann", gain = 0 } = {}) {
    const q = words(x, wl), S = 1 + Math.floor((q.length - N) / 256), max = P2[wl - 1] - 1;
    if (S < 1) throw new Error("the estimator needs at least 512 samples");
    const re = new Float64Array(S * N), im = new Float64Array(S * N);
    for (let s = 0; s < S; s++) {
      fftFixed(q, s * 256, wl, re, im, s * N);
      convolve(re, im, s * N, N, window, gain, max);
    }
    return { re, im, S, wl, gain };
  }

  /** Largest gain with which no word of the windowed spectra leaves the range. */
  function spectralGain(x, { wl = 12, window = "hann" } = {}) {
    const F = frames(x, { wl, window, gain: 0 });
    let peak = 0;
    for (let i = 0; i < F.re.length; i++) peak = Math.max(peak, Math.abs(F.re[i]), Math.abs(F.im[i]));
    return Math.max(0, Math.min(WIN_FRAC - 1, Math.floor(Math.log2(P2[wl - 1] / (peak + 1)))));
  }

  /** B(f1, f2) = average of F(f1) F(f2) F*(f1 + f2) over the frames, for f1, f2 < size: integers in `re`, `im`. */
  function bispectrum(F, size) {
    const re = new Float64Array(size * size), im = new Float64Array(size * size), shift = log2ceil(F.S);
    for (let f1 = 0; f1 < size; f1++) {
      for (let f2 = 0; f2 <= f1; f2++) { // B(f1, f2) = B(f2, f1)
        let sr = 0, si = 0;
        for (let o = 0; o < F.re.length; o += N) {
          const a = F.re[o + f1], b = F.im[o + f1], c = F.re[o + f2], d = F.im[o + f2], e = F.re[o + f1 + f2], g = F.im[o + f1 + f2];
          const pr = shr(a * c - b * d, F.wl - 1), pi = shr(a * d + b * c, F.wl - 1);
          sr += pr * e + pi * g;
          si += pi * e - pr * g;
        }
        re[f1 * size + f2] = re[f2 * size + f1] = shr(sr, shift);
        im[f1 * size + f2] = im[f2 * size + f1] = shr(si, shift);
      }
    }
    return { re, im, S: F.S, shift, size };
  }

  /** Coupling in the spectra `F` (words or floating point) for f1, f2 < size: the squared bicoherence `b2`, 0 .. 1, and
   *  `noise`, its mean for frames of the same strength whose phases are independent. Such noise exceeds -ln(p) * noise
   *  with probability p, also when a few strong frames dominate; 0.947 allows for the overlap of the frames. */
  function coupling(F, size) {
    const b2 = new Float64Array(size * size), noise = new Float64Array(size * size);
    for (let f1 = 0; f1 < size; f1++) {
      for (let f2 = 0; f2 <= f1; f2++) {
        let sr = 0, si = 0, p12 = 0, p3 = 0, pp = 0;
        for (let o = 0; o < F.re.length; o += N) {
          const a = F.re[o + f1], b = F.im[o + f1], c = F.re[o + f2], d = F.im[o + f2], e = F.re[o + f1 + f2], g = F.im[o + f1 + f2];
          const pr = a * c - b * d, pi = a * d + b * c, m12 = pr * pr + pi * pi, m3 = e * e + g * g;
          sr += pr * e + pi * g;
          si += pi * e - pr * g;
          p12 += m12;
          p3 += m3;
          pp += m12 * m3;
        }
        const d2 = p12 * p3;
        b2[f1 * size + f2] = b2[f2 * size + f1] = d2 > 0 ? (sr * sr + si * si) / d2 : 0;
        noise[f1 * size + f2] = noise[f2 * size + f1] = d2 > 0 ? pp / d2 / 0.947 : 1;
      }
    }
    return { b2, noise };
  }

  /** Squared bicoherence alone. */
  const bicoherence = (F, size) => coupling(F, size).b2;

  /** The product F(f1) F(f2) F*(f1 + f2) of every frame, exact: [re, im, re, im, ...]. */
  function products(F, f1, f2) {
    const out = new Float64Array(2 * F.S);
    for (let s = 0; s < F.S; s++) {
      const o = s * N, a = F.re[o + f1], b = F.im[o + f1], c = F.re[o + f2], d = F.im[o + f2], e = F.re[o + f1 + f2], g = F.im[o + f1 + f2];
      const pr = a * c - b * d, pi = a * d + b * c;
      out[2 * s] = pr * e + pi * g;
      out[2 * s + 1] = pi * e - pr * g;
    }
    return out;
  }

  /** Squared bicoherence that noise exceeds with probability `p` at the largest of `points` points, for `S` frames. */
  const noiseLevel = (S, points = 1, p = 0.05) => -Math.log(1 - Math.pow(1 - p, 1 / points)) / (0.947 * S);

  /* ---- the same quantities in double precision, for comparison ---- */
  function fft(re, im) { // radix 2, in place
    const n = re.length;
    for (let i = 1, j = 0; i < n; i++) {
      let bit = n >> 1;
      for (; j & bit; bit >>= 1) j ^= bit;
      j ^= bit;
      if (i < j) {
        [re[i], re[j]] = [re[j], re[i]];
        [im[i], im[j]] = [im[j], im[i]];
      }
    }
    for (let len = 2; len <= n; len <<= 1) {
      const h = len >> 1;
      for (let k = 0; k < h; k++) {
        const c = Math.cos((-2 * Math.PI * k) / len), s = Math.sin((-2 * Math.PI * k) / len);
        for (let i = k; i < n; i += len) {
          const j = i + h, tr = re[j] * c - im[j] * s, ti = re[j] * s + im[j] * c;
          re[j] = re[i] - tr;
          im[j] = im[i] - ti;
          re[i] += tr;
          im[i] += ti;
        }
      }
    }
  }

  const COS = { rect: [1, 0, 0], hann: [0.5, 0.5, 0], hamming: [0.54, 0.46, 0], blackman: [0.42, 0.5, 0.08] };
  const taper = (window, L) => Float64Array.from({ length: L }, (_, n) => {
    const [a0, a1, a2] = COS[window];
    return a0 - a1 * Math.cos((2 * Math.PI * n) / L) + a2 * Math.cos((4 * Math.PI * n) / L);
  });

  /** Welch average of windowed 1024-point periodograms, on the scale of psdFixed().P * scale. */
  function psdDouble(x, { window = "hann" } = {}) {
    const S = Math.floor(x.length / N) - 1, w = taper(window, SEG), P = new Float64Array(SEG);
    if (S < 1) throw new Error("the estimator needs at least 1024 samples");
    for (let s = 0; s < S; s++) {
      const re = new Float64Array(SEG), im = new Float64Array(SEG);
      for (let n = 0; n < SEG; n++) re[n] = x[s * N + n] * w[n];
      fft(re, im);
      for (let k = 0; k < SEG; k++) P[k] += (re[k] * re[k] + im[k] * im[k]) / (S * SEG);
    }
    return P;
  }

  /** frames() in double precision. */
  function framesDouble(x, { window = "hann" } = {}) {
    const S = 1 + Math.floor((x.length - N) / 256), w = taper(window, N), re = new Float64Array(S * N), im = new Float64Array(S * N);
    for (let s = 0; s < S; s++) {
      const r = new Float64Array(N), i = new Float64Array(N);
      for (let n = 0; n < N; n++) r[n] = x[s * 256 + n] * w[n];
      fft(r, i);
      re.set(r, s * N);
      im.set(i, s * N);
    }
    return { re, im, S };
  }

  /** Signal-to-difference ratio of two spectra over their first half, in dB. */
  function sqnr(ref, val, scale = 1) {
    let s = 0, e = 0;
    for (let k = 0; k < ref.length / 2; k++) {
      s += ref[k] * ref[k];
      e += (ref[k] - val[k] * scale) ** 2;
    }
    return e > 0 ? 10 * Math.log10(s / e) : Infinity;
  }

  return { N, SEG, ROM, FD, WINDOWS, WIN_FRAC, toFullScale, words, fftFixed, psdFixed, psdDouble, frames, framesDouble, spectralGain,
    bispectrum, coupling, bicoherence, products, noiseLevel, fft, sqnr };
});
