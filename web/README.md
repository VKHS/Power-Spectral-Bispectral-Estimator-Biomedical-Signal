# The estimator in JavaScript, and the page around it

| File | Content |
|---|---|
| `estimator.js` | the estimator: FFT, merge, window, power spectrum, bispectrum, bicoherence and its noise level, and the same in double precision; no dependency, for Node.js and for the browser |
| `files.js` | readers for CSV and text, WAV and EDF |
| `page.html`, `style.css`, `app.js` | the page |
| `fonts/` | the lettering of the figures (a subset of Routed Gothic) and STIX Two Text, with their licence |

`python python/scripts/make_demo.py` writes all of them and four recordings into one file, `docs/demo/index.html`.

```js
const E = require("./web/estimator.js");

const { x } = E.toFullScale(samples);                    // remove the mean, scale by a power of two into [-1, 1)
const psd = E.psdFixed(x, { wl: 12, window: "hann" });   // psd.P: 1024 integers, psd.P[k] * psd.scale: power
const gain = E.spectralGain(x, { wl: 12 });
const frames = E.frames(x, { wl: 12, gain });            // windowed 512-point spectra
const B = E.bispectrum(frames, 32);                      // B.re, B.im: the integers of the Verilog
const { b2, noise } = E.coupling(frames, 64);            // squared bicoherence and its mean for noise
```

`python/tests/test_demo.py` compares every output with the Python model, word for word, for six signals and five settings; it needs Node.js.
