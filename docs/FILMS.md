# The films

Four films and the picture at the top of the [README](../README.md) show what the processor does and what it finds. A film is one SVG file
that moves by itself: no program, no player, nothing from elsewhere. It plays wherever a picture can stand, in the colours of a light or a dark
page. To see one alone and larger, open its file in a browser.

Nothing in them is drawn by hand. Every number, colour and position is computed when the film is drawn, by the models in `python/btpsd` that are
tested against the Verilog, and [`test_films.py`](../python/tests/test_films.py) checks what the films say.

| Film | Length | What it shows | Drawn by |
|---|---:|---|---|
| [1. Inside the FFT](#1-inside-the-fft) | 41 s | one second of signal on its way through the eight memories, on the clock of the Verilog | `_film_fft.py` |
| [2. How a bispectrum grows](#2-how-a-bispectrum-grows) | 36 s | the same three waves in step and out of step; averaging as a chain of arrows | `_film_bispectrum.py` |
| [3. The trispectrum, plate by plate](#3-the-trispectrum-plate-by-plate) | 50 s | a heartbeat as a lattice in space; four waves as one place in it | `_film_trispectrum.py` |
| [4. The whole cube](#4-the-whole-cube) | 29 s | the pairs of Gaussian noise, the 48 images of one coupling, and the part that is enough | `_film_cube.py` |
| [The picture at the top](#the-picture-at-the-top) | 42 s | seven signals with their power spectrum, bispectrum and trispectrum | `make_hero.py` |

---

## 1. Inside the FFT

<picture><source media="(prefers-color-scheme: dark)" srcset="films/fft_dark.svg"><img src="films/fft_light.svg" width="100%" alt="One second of signal fills eight memories; one butterfly in slow motion; after three passes and 207 clock cycles six bright words are left, the spectrum."></picture>

| Time | What happens | In the Verilog ([FFT.md](FFT.md), section 5) |
|---|---|---|
| 0 to 9 s | 512 samples go into eight memories of 64 words, one row after the other. A dot marks the first sample of every row: it stands in another memory each time | word `a = 64 a2 + 8 a1 + a0` goes to bank `(a2 + a1 + a0) mod 8`, row `8 a2 + a1` |
| 9 to 10 s | the first pass begins at full speed: one butterfly per clock cycle, 0.05 s in the film. The frames are the eight words that it reads | `iss_v`, `iss_b` = 0 to 18 |
| 10 to 20 s | butterfly 19 in slow motion: crossbar, first stage, three turns, two more stages, seven turns, and back to the same places. The thin frames are butterflies 20 to 30, which start in the meantime | the 12 cycles of `LAT`, one after the other |
| 20 to 30 s | the rest at full speed: 64 butterflies per pass, and four waiting cycles after the first pass | `STALL` = 4; `done` after 207 cycles |
| 30 to 41 s | the six bright words fly to their frequencies | frequency `k` is at `a = 64 (k mod 8) + 8 ((k >> 3) mod 8) + (k >> 6)` |

**What to look for.** A radix-8 butterfly needs eight words at once, and a memory gives one per cycle. In the first pass the eight words lie 64
samples apart. If every row began in memory 0, all eight would lie in the same memory. Every row begins in another one, so they lie in eight different
memories, in all three passes, and one butterfly can start in every clock cycle.

Then watch the words go dark. A butterfly sorts its eight words by the remainder of the frequency divided by 8. The three waves and their mirror
images at the negative frequencies have only the remainders 0, 2 and 6, so three of eight words stay bright and five go dark. The next two passes
do the same with the other two digits of the frequency, until every line of the spectrum is a single word.

**Where it comes from.** The signal is `cos` waves of 6, 10 and 16 Hz with the amplitudes 1, 0.8 and 0.6, scaled to 95 % of the range of 12-bit words. All three
have whole numbers of periods in the second, so no window is needed and a line is one word wide; with the Hann window of the estimator it is three words
wide. The words after each pass come from the fixed-point model (`r8fft.py`), and the film stops being drawn if they are not the words of the
cycle-level model of `fft512_mem.v`. The colour is the magnitude of a word against the largest one after the same pass.

---

## 2. How a bispectrum grows

<picture><source media="(prefers-color-scheme: dark)" srcset="films/bispectrum_dark.svg"><img src="films/bispectrum_light.svg" width="100%" alt="Three waves in step and out of step: every half second adds an arrow; in step they make a straight line and one bright spot stays in the map, out of step they curl up and nothing stays."></picture>

| Time | What to look at |
|---|---|
| 0 to 7 s | the two records: 6, 10 and 16 Hz, in step above, out of step below. The bell on the paper is the window of the segment that is being transformed |
| 7 to 15 s | the dial: every segment gives the arrow `X(6) X(10) X*(16)`. Its angle is the phase at 6 Hz plus the phase at 10 Hz minus the phase at 16 Hz |
| 15 to 24 s | the chain of arrows. The way along all of them always has the length of the radius, so the end lies on the circle when they make a straight line |
| 24 to 31 s | the map: the same for every pair of frequencies up to 24 Hz. After one arrow every point has the reach 1; after 64 only what keeps step is left |
| 31 to 36 s | the power spectra: they are the same, because they do not know the phases |

**What to look for.** One segment tells nothing: a single arrow is always a straight line, so the whole map is bright. Averaging is what makes a
bispectrum. The reach of a point that does not keep step falls as `1 / sqrt(K)` with the number `K` of arrows, and that is the fog that clears.

**Where it comes from.** 512 samples per second, segments of 512 samples (one second) that overlap by half, Hann window, 12-bit spectra. The phases of the
waves walk at random, 0.9 radians in one second; in step, the third phase is the sum of the other two. The *reach* is the length of the sum of the arrows over
the sum of their lengths, `abs(sum z) / sum abs(z)`, and the colour is its square. The bicoherence in the rest of this repository divides by the powers of the
waves instead; both are 1 when all arrows point the same way.

---

## 3. The trispectrum, plate by plate

<picture><source media="(prefers-color-scheme: dark)" srcset="films/trispectrum_dark.svg"><img src="films/trispectrum_light.svg" width="100%" alt="The trispectrum of a heartbeat as a turning pile of seven plates; four waves in step; three frequencies as a place in space; the pile of plates read one by one; the same waves out of step leave it empty."></picture>

| Time | What to look at |
|---|---|
| 0 to 12 s | an electrocardiogram and its trispectrum on seven floors, at 1 to 7 times the heart rate. Every multiple keeps step with all the others, so the lattice of the bispectrum goes on upwards |
| 12 to 21 s | four waves of 3, 7, 12 and 22 Hz. On the dial the angles of the first three are put one after the other: they always end where the fourth one points |
| 21 to 30 s | what a place in the cube means: 12 Hz along, 7 Hz across, 3 Hz up. The fourth frequency is the sum, 22 Hz, and needs no axis of its own |
| 30 to 45 s | the cube of the same record, one plate for every hertz of `f3`. The gap in the pile climbs, and the plate below it stands at the right. Six places light up, one for each order of the three frequencies |
| 45 to 50 s | the same four waves out of step: the same power spectrum, and not one bright cell in the whole cube |

**What to look for.** The bispectrum of these four waves is empty: no two of them add up to a third. Only an average of four values sees that they belong
together. [TRISPECTRUM.md](TRISPECTRUM.md) has the definitions, and the picture at the top shows both side by side.

**Where it comes from.** The heartbeat is record 100 of the MIT-BIH Arrhythmia Database from 2:07 on, 45.5 s at 90 samples per second; the colour is the squared
tricoherence above the level that independent phases exceed in one of 100 cases, from a tenth on. The four waves have the amplitudes 1, 0.8, 0.55 and 0.4, their phases walk as
in film 2, and the record is 100 s long at 512 samples per second. There the colour is the magnitude of the trispectrum against its largest value, wherever the four keep
step more firmly than independent phases do in one of 10 000 cases (a cube has thousands of cells, so one in 100 would leave some by chance). A bright place
is a cell of full size with weaker neighbours: that is the Hann window.

---

## 4. The whole cube

<picture><source media="(prefers-color-scheme: dark)" srcset="films/cube_dark.svg"><img src="films/cube_light.svg" width="100%" alt="A turning cube of all three frequencies: the three planes of pairs in Gaussian noise are taken off; four waves in step leave 48 images; a tetrahedron, one part in 72 of the cube, holds one of them."></picture>

| Time | What to look at |
|---|---|
| 0 to 6 s | Gaussian noise: the average of four values is not zero. It stands on three planes, where two of the frequencies are each other's mirror image |
| 6 to 12 s | the three pair terms are taken off, one plane each. What is left is the trispectrum, and Gaussian noise has none |
| 12 to 20 s | the four waves of film 3 over all signs. Every plate that holds something holds six images, and there are eight such plates: 48 images of one coupling |
| 20 to 29 s | the tetrahedron in magenta is one part in 72 of the cube and holds one image of every coupling. For a 512-point FFT that is 1 908 168 products instead of 134 217 728 |

**What to look for.** The first two chapters are the reason why a trispectrum is more than a triple product: without the three pair terms, noise would look like a
coupling. The last two are the reason why it can be computed at all.

**Where it comes from.** The noise is a record of 25 600 samples, transformed in 32-point segments; a cell is drawn where the fourth moment is above one half of the
product of the four amplitudes. The film stops being drawn if a pair term takes off anything but its own plane, or if anything is left at the end. The 48 images
come from the four waves of film 3 at 64 samples per second, tested against chance in the same way. A single steady wave leaves marks of its own on the three
planes, because it is not Gaussian; cells within 4 Hz of a plane are left out here (no image is nearer than 10 Hz). The counts are those of
[TRISPECTRUM.md](TRISPECTRUM.md), section 2: `inner_count(512)` and `512^3`. The tetrahedron covers the couplings whose highest frequency is below half the
sampling rate.

---

## The picture at the top

<picture><source media="(prefers-color-scheme: dark)" srcset="figures/hero_dark.svg"><img src="figures/hero_light.svg" width="100%" alt="Seven signals over chart paper with their power spectrum, bispectrum and, in the last three, trispectrum."></picture>

Seven scenes of six seconds: an electrocardiogram, an electroencephalogram, three waves in step and out of step, four waves in step and out of step, and the
electrocardiogram in space. The spectra are computed from the samples before the pen and drawn again every two seconds, the trispectrum once per scene. The blue
line is the 12-bit model, the thin one is double precision.

---

## How they are made

```bash
python python/scripts/make_films.py                 # all four, light and dark: docs/films/
python python/scripts/make_films.py fft             # one of them
python python/scripts/film_to_mp4.py docs/films/fft_light.svg fft.mp4      # for a talk; needs Playwright and ffmpeg
```

- **One picture, plain CSS.** [`_motion.py`](../python/scripts/_motion.py) keeps a timeline: everything that moves is a group with one property (a shift, a turn, a
  stretch, an opacity) and its values at some moments. The browser interpolates between them, and the same rule in Python can stop a film at any
  moment; that is how the tests look at it.
- **Exact three dimensions without a 3-D program.** The plates are horizontal and are seen from above at a slant. Then a turn of the whole space is a turn of every plate in
  its own plane, followed by a squeeze that never changes: a plain `rotate` moves everything, at any angle, and no plate ever has to be sorted before
  another. Only the tetrahedron has slanted faces; for these the film holds the exact shape several times per second.
- **The same everywhere.** The lettering is stored as outlines, so no font is needed. The files are text, and `make reproduce` gets the same bytes again.
- **Less motion.** If your system asks for less motion, a film stands still at one telling moment.

The films are under the [MIT License](../LICENSE) like everything that was made for this repository; the recordings in them have their own licences
([data/recordings](../data/recordings/README.md)).
