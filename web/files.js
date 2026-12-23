/* Readers for the files that a visitor opens: numbers in a text file, WAV, EDF. Each takes an ArrayBuffer and returns
 * { rate, channels: [{ name, unit?, rate?, read() }] }; read() gives the samples, rate is 0 if the file does not tell. */
(function (root, make) {
  if (typeof module === "object" && module.exports) module.exports = make();
  else root.btpsdFiles = make();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  function readText(bytes) {
    const lines = new TextDecoder().decode(bytes).split(/\r?\n/).filter((l) => l.trim() && !/^\s*[#%]/.test(l));
    const sample = lines[lines.length >> 1] || "", mark = [";", "\t", ","].find((c) => sample.includes(c)); // otherwise blanks
    const cut = (l) => (mark ? l.split(mark) : l.trim().split(/\s+/)).map((t) => t.trim().replace(/^["']|["']$/g, ""));
    const number = (t) => (t ? Number(mark === ";" ? t.replace(",", ".") : t) : NaN); // 1,5;2,5 has decimal commas
    let names = null;
    while (lines.length && cut(lines[0]).every((t) => Number.isNaN(number(t)))) { // names, perhaps a second line with units
      const line = cut(lines.shift());
      names = names || line;
    }
    const table = lines.map((l) => cut(l).map(number)), width = Math.max(0, ...table.slice(0, 50).map((r) => r.length));
    let channels = Array.from({ length: width }, (_, c) => ({ name: (names && names[c]) || `Column ${c + 1}`, read: () => table.map((r) => r[c]) }))
      .filter((_, c) => table.filter((r) => Number.isFinite(r[c])).length > 0.9 * table.length);
    let rate = 0;
    if (channels.length > 1) { // a first column that rises evenly is the time
      const t = channels[0].read(), d = (t[t.length - 1] - t[0]) / (t.length - 1);
      if (d > 0 && t.every((v, i) => Math.abs(v - t[0] - i * d) < 2.5 * d)) {
        rate = (/\bms\b|milli/i.test(channels[0].name) ? 1000 : 1) / d;
        if (d === 1) rate = 0; // sample numbers, not seconds
        channels = channels.slice(1);
      }
    }
    return { rate: rate && +rate.toPrecision(5), channels };
  }

  function readWav(bytes) {
    const v = new DataView(bytes), tag = (o) => String.fromCharCode(...new Uint8Array(bytes, o, 4));
    if (tag(0) !== "RIFF" || tag(8) !== "WAVE") throw new Error("It is not a WAV file.");
    let o = 12, fmt = null;
    for (; o + 8 <= bytes.byteLength; o += 8 + v.getUint32(o + 4, true) + (v.getUint32(o + 4, true) & 1)) {
      if (tag(o) === "fmt ") fmt = { float: v.getUint16(o + 8, true) === 3, n: v.getUint16(o + 10, true), rate: v.getUint32(o + 12, true), bits: v.getUint16(o + 22, true) };
      if (tag(o) === "data") break;
    }
    if (!fmt || o + 8 > bytes.byteLength) throw new Error("It has no samples.");
    const size = fmt.bits / 8, at = o + 8, count = Math.floor(Math.min(v.getUint32(o + 4, true), bytes.byteLength - at) / size / fmt.n);
    const get = { 8: (p) => v.getUint8(p) - 128, 16: (p) => v.getInt16(p, true), 24: (p) => (v.getInt8(p + 2) << 16) | v.getUint16(p, true),
      32: (p) => (fmt.float ? v.getFloat32(p, true) : v.getInt32(p, true)) }[fmt.bits];
    if (!get) throw new Error(`Samples of ${fmt.bits} bits are not supported.`);
    return { rate: fmt.rate, channels: Array.from({ length: fmt.n }, (_, c) => ({ name: `Channel ${c + 1}`, read: () => Float64Array.from({ length: count }, (_x, i) => get(at + (i * fmt.n + c) * size)) })) };
  }

  function readEdf(bytes) {
    const text = (o, n) => String.fromCharCode(...new Uint8Array(bytes, o, n)).trim(), ns = +text(252, 4), records = +text(236, 8), duration = +text(244, 8);
    if (!(ns > 0) || !(duration > 0)) throw new Error("Its header is not that of an EDF file.");
    let o = 256;
    const field = (n) => { const out = Array.from({ length: ns }, (_, i) => text(o + i * n, n)); o += ns * n; return out; };
    const label = field(16), _t = field(80), unit = field(8), pmin = field(8).map(Number), pmax = field(8).map(Number), dmin = field(8).map(Number), dmax = field(8).map(Number), _f = field(80), per = field(8).map(Number);
    const head = +text(184, 8), record = per.reduce((a, b) => a + b, 0), v = new DataView(bytes), n = Math.min(records > 0 ? records : Infinity, Math.floor((bytes.byteLength - head) / 2 / record));
    let first = 0;
    const channels = label.map((name, c) => {
      const offset = first, scale = (pmax[c] - pmin[c]) / (dmax[c] - dmin[c]);
      first += per[c];
      return { name, unit: unit[c], rate: per[c] / duration, read: () => Float64Array.from({ length: n * per[c] }, (_, i) => {
        const r = Math.floor(i / per[c]);
        return (v.getInt16(head + 2 * (r * record + offset + (i - r * per[c])), true) - dmin[c]) * scale + pmin[c];
      }) };
    }).filter((c) => !/annotations/i.test(c.name));
    return { rate: channels.length ? channels[0].rate : 0, channels };
  }

  return { readText, readWav, readEdf };
});
