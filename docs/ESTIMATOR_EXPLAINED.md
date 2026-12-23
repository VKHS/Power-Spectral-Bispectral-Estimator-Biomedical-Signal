# The estimator explained: Figs. 3 and 17, Tables 1, 2 and 6

Five items of the paper describe its hardware at three scales. Fig. 3 shows the whole machine. Tables 1 and 2 show what its
128 registers do at every clock. Fig. 17 and Table 6 show how one network of shifts and adders does the work of all the
multipliers. This guide goes through them in that order, with eight sheets drawn for it.

| Item of the paper | Question it answers | Section | Sheets |
|---|---|---|---|
| Fig. 3 | Which blocks are there, and how do the samples travel through them? | [1](#1-fig-3-the-whole-estimator) | `fig46`, `fig47` |
| Tables 1 and 2 | Which word is in which register at which clock? | [2](#2-tables-1-and-2-the-register-sequences) | `fig48`, `fig49` |
| Fig. 17 | How do shifts and adders replace multipliers? | [3](#3-fig-17-the-shift-and-add-network) | `fig50` |
| Table 6 | Which rotations does the network perform, and what does each cost? | [4](#4-table-6-the-rotations) | `fig51`, `fig52`, `fig53` |

**Sources.** The printed contents are in `data/`: Tables 1, 2 and 6 as printed, and Fig. 17 read block by block and wire by
wire from the vector drawing in the PDF (`paper_fig17_blocks.csv`, `paper_fig17_wires.csv`). The rule behind Tables 1 and 2,
the multiples written into Fig. 17, the sums over Table 6 and the example rotation are worked out from these files by
`btpsd/regseq.py`, `btpsd/crunet.py` and `python/scripts/make_paper_figures.py`; the text says so where they appear.

> A. Khalili Sadaghiani, B. Forouzandeh, *High-performance power spectral/bispectral estimator for biomedical signal
> processing applications using novel memory-based FFT processor*, Integration, the VLSI Journal 99 (2024) 102241,
> [doi:10.1016/j.vlsi.2024.102241](https://doi.org/10.1016/j.vlsi.2024.102241).

---

## 1. Fig. 3: the whole estimator

![Fig. 3 of the paper, block by block](figures/fig46_estimator_explained.png)

The estimator cuts the signal into chunks of 512 samples. Two neighbouring chunks make a segment of 1024 samples, the segments
overlap by half, and the averaged power spectrum has 1024 bins. The drawing has three parts:

* **control** at the top: one counter and a barrel shifter decide where every word goes;
* **the FFT loop** in the middle: memory banks, registers, one radix-8 butterfly, registers, and back to the banks;
* **the filter chain** at the bottom, read from right to left: half-sample delay, window, square, average.

### 1.1 Block by block

The numbers are those on the sheet.

| No. | Block | Job | Detail |
|---:|---|---|---|
| 1 | Barrel shifter | hands every input sample to its bank | turned by the four lowest bits of the main counter |
| 2 | Banks `M_1` to `M_8` | hold the 512 words of a chunk, 64 in each bank | dual port: in every clock a bank gives one word and takes one |
| 3 | Registers `R0` to `R63` | collect words until complete butterflies are there | first register sequence, Table 1 |
| 4 | Radix-8 butterfly unit | combines eight words per clock | the only butterfly of the FFT; it is used in all three passes, because 512 = 8 x 8 x 8 |
| 5 | Registers `R64` to `R127` | put the results back into bank order | second register sequence, Table 2 |
| 6 | Last row of DEMUXs | next pass (to the banks) or finished spectrum (to `M_9`) | switched by `Controller_2` |
| 7 | Memory `M_9` | keeps the spectrum of the previous chunk | segments overlap by half, so every chunk is used twice |
| 8 | Radix-2 butterfly bank | even bins, `X(2n) = x1(n) + x2(n)` | Eq. (3) of the paper; the result goes back to `M_9` |
| 9 | Common multiplier unit | products for both filters | three wires lead to each filter: sample, coefficient, product |
| 10 | Fractional-delay filter | odd bins, `X(2n+1) = x1(n+1/2) - x2(n+1/2)` | six taps, Eqs. (4) and (6); `Coefficient_Bank 1`, `Controller_3` |
| 11 | Window filter | multiplies by the window, in the frequency domain | 1, 3 or 5 taps (Table 4); `Coefficient_Bank 2`, `Controller_4` |
| 12 | Square unit | `n^2 = 1 + 3 + ... + (2n - 1)` | an adder and a register, Eq. (26); `Controller_5` |
| 13 | Save/Add unit | adds up the squared segments | the scaling of the values replaces the division, Eq. (27); `Controller_6` |

The three green blocks (4, 8, 9) are drawn apart because they do three jobs. In hardware they are one unit, the central
rotational unit (CRU) of Fig. 17. The paper stacks them as one column; the sheet places the radix-8 butterfly first, in line
with the registers it serves.

### 1.2 One counter controls everything

| Bits of the 15-bit main counter | Name or use |
|---|---|
| 14 to 8 | pass counter (7 bits) |
| 7 to 0 | butterfly counter (8 bits) |
| 14 to 12, the three highest | choose the bank, `M_1` to `M_8` |
| 7 to 0, the eight lowest | select lines of the MUXs and DEMUXs, through eight AND and eight OR gates (`Controller_1`) |
| 3 to 0, the four lowest | how far the barrel shifter turns (Fig. 3 draws it 8 bits wide, the text says 15: `docs/PAPER_NOTES.md`, item 13) |

One counter value fixes every bank, every register and every switch of the loop.

### 1.3 From samples to spectrum in six steps

![Fig. 3 at work: six steps from samples to spectrum](figures/fig47_estimator_steps.png)

| Step | What happens | Blocks at work |
|---:|---|---|
| 1 | Load: the barrel shifter spreads 512 new samples over the eight banks | 1, 2 |
| 2 | Three passes: every word goes through the butterfly three times and returns to its bank after a pass | 2 to 6 |
| 3 | Keep: the last pass goes to `M_9`, where the spectrum of the previous chunk is waiting | 2 to 7 |
| 4 | Even bins: the radix-2 bank adds the two chunk spectra | 7, 8 |
| 5 | Odd bins: the six-tap filter delays both spectra by half a sample and takes the difference | 7, 9, 10 |
| 6 | Window, square, add: the finished segment joins the running sum | 9 to 13 |

Steps 4 and 5 are the reason for `M_9`. A 1024-point spectrum of a segment would need another stage of 512 butterflies. The
even bins are plain sums of the two chunk spectra; the odd bins lie halfway between the bins that the 512-point FFT has
computed, and a delay filter interpolates them.

The bar at the foot of the sheet shows how the paper shares out the CRU's time: 80 % busy, half of it with the FFT and half
with the two filters.

---

## 2. Tables 1 and 2: the register sequences

![Tables 1 and 2: how two register sequences feed one butterfly](figures/fig48_register_arrays.png)

### 2.1 Why the butterfly needs them

A bank gives one word per clock. A radix-8 butterfly needs eight words at once. In the pass that the two tables describe, the
eight words of a butterfly are 8 addresses apart (0, 8, 16, ..., 56), and all of them are in the same bank. Reading them
directly would take eight clocks per butterfly.

The registers solve this by collecting eight butterflies at the same time. During eight clocks every bank fills the eight
registers of its own channel. After that, eight complete butterflies are waiting, one per channel, and the butterfly unit takes
one of them in each clock. A second set of registers does the reverse on the way back. The paper states the result in one
sentence: 100 % utilisation of the butterfly needs two register sequences.

### 2.2 The tables as two arrays

Draw each table as an 8 x 8 array, one row per channel. Register `r` of a table is register `i = r mod 8` of channel
`k = floor(r / 8)`, both counted from 0; channel `k` belongs to bank `M_(k+1)`. Both tables then follow one rule (section 2.5
lists the entries that depart from it):

| | First group of 64 words | Second group |
|---|---|---|
| address | `a = 64 k + 8 i` | `4 a + 1`, in the first column `a + 1` |
| Table 1 (`R0` to `R63`) | enters at clock `i`: one **column** per clock | listed from clock 8 |
| Table 2 (`R64` to `R127`) | enters at clock `8 + k`: one **row** per clock | enters at clock `16 + i`: one **column** per clock |

An array that is written by columns and read by rows is a transposition. The first array turns "one word from each of the
eight banks" into "eight words of one butterfly". The second array turns the results back.

### 2.3 One word on its way

Take the word at address 152 = 64 x 2 + 8 x 3, so `k = 2` and `i = 3`.

| Clock | Where the word is |
|---:|---|
| 3 | leaves bank `M_3` and enters `R19` (Table 1) |
| 10 | goes through the butterfly with 128, 136, 144, 160, 168, 176 and 184; the result enters `R83` (Table 2) |
| 19 | returns to its bank, and `R83` takes the word 609 of the next group (Table 2) |

### 2.4 What follows for the speed

The groups overlap in time (part (c) of the sheet): while one group is in the butterfly, the next one fills the first array and
the previous one leaves the second. A new group of 64 words enters every eight clocks, which makes one butterfly per clock. A
pass of 512 words is eight groups, or 64 clocks.

### 2.5 The printed entries, register by register

![Tables 1 and 2 as printed, as a timeline](figures/fig49_register_timeline.png)

The timeline shows all 128 registers with the addresses exactly as printed. The staircase on the left (Table 1) and the blocks on
the right (Table 2) are the column and the row order of section 2.2. The clocks follow the rule in every row. Some addresses do
not; the small signed numbers on the sheet mark them:

| Table | Registers | Printed address against the rule |
|---:|---|---|
| 1 | `R47` to `R55` | 2 lower (`R47`: 374 for 376) |
| 1 | `R56` to `R63` | 4 lower (`R63`: 500 for 504) |
| 1 | `R12`, `R36`, second group | 389 for 385, 1152 for 1153 |
| 2 | `R86` to `R100` | 2 lower (`R86`: 174 for 176) |
| 2 | `R101` to `R127` | 8 higher (`R127`: 512 for 504), except `R113`: 340 for 392 |
| 2 | `R74`, `R104`, second group | 241 for 321, 1313 for 329 |

Within a run the entries keep their distance of 8, so each run comes from a single step at its start, 6 or 18 instead of 8
(`docs/PAPER_NOTES.md`, items 11 and 16).

Three points are open in the print:

* **Where the first group waits.** Table 1 lists the second group in all 64 registers from clock 8 on, but Table 2 shows the first
  group passing the butterfly row by row until clock 15. The rows that are not yet computed need a place in the meantime, for
  example a second set of registers.
* **How the results reach the second array.** Fig. 3 draws one 1:8 DEMUX per channel behind the butterfly, which hands on one word
  per clock. Table 2 fills the eight registers of a channel within one clock; eight direct lines from the butterfly would do this.
* **The unit of the later addresses.** Those of the second group reach 2001 and 2017, past the 512 words of a chunk.

---

## 3. Fig. 17: the shift-and-add network

![Fig. 17 redrawn wire by wire, with the multiple that each tree forms](figures/fig50_cru_network.png)

### 3.1 How to read it

A constant multiplication is a sum of shifted copies. For example `10 x = 8 x + 2 x`, which is `(x << 3) + (x << 1)`. Shifting by a
fixed number of places is only wiring. The cost lies in the adders, and in the switches that let several constants use the same
adders.

| Symbol | Meaning |
|---|---|
| `<<s` | the operand times `2^s` |
| REG | the operand times 1, kept in step with the shifted copies |
| `+`, or a number in a circle | an adder; the number stands at the end of a tree and is the multiple formed there (section 3.3) |
| violet trapezoid | a switch: a MUX takes one of two operands, a DEMUX sends its input to one of two places |
| green circle | output adder: joins the two products to `a x - b y` for the real and `a y + b x` for the imaginary part |
| Re, Im | the two output registers |

The input commutator on the left brings the operands, the output commutator on the right takes the results. Between them are
four sections that work side by side, with seven outputs each; the paper gives the unit up to sixteen inputs at the same time. The
sheet keeps the position of every block and every wire of the printed figure and adds the numbers in the circles.

### 3.2 What it contains

| Section | MUX | DEMUX | Shifts | Registers | Adders | Output adders, register pairs, DEMUXs |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 10 | 4 | 14 | 5 | 12 | 7 |
| 2 | 16 | 4 | 20 | 6 | 21 | 7 |
| 3 | 17 | 10 | 19 | 8 | 18 | 7 |
| 4 | 12 | 7 | 24 | 11 | 20 | 7 |
| all | 55 | 25 | 77 | 30 | 71 | 28 |

There is no multiplier in the network, and no shift is larger than 6 places.

### 3.3 What it computes

The adders form 43 trees. Each tree adds shifted copies, so every copy has a weight, a power of two, and the number in the last
circle of a tree is the sum of its weights:

| Section | All copies from one operand | Copies through several switches (dashed ring) |
|---:|---|---|
| 1 | 9, 10, 50, 297 | 10, 22, 33, 50 |
| 2 | 7, 16, 50, 240 | 6, 9, 11, 15, 24, 363 |
| 3 | 6, 10, 69, 127 | 3, 6, 12 |
| 4 | 3, 8, 9, 14, 16, 18, 34, 63, 68 | 7, 9, 10 |

* In 25 trees all copies come from one operand. Such a tree multiplies by exactly the number shown.
* In the other 18 trees the copies come through two to four different switches or lines of the input commutator. The number holds when
  all of them carry the same operand. With different operands the tree forms a sum of products: the dashed 10 of section 1 is
  `8 p + 2 q`, which is `10 x` for `p = q = x`.

Together these are 24 different numbers, and 19 of them are coefficients `a` or `b` of Table 6 (the others are 34, 68, 240, 297
and 363). The switches add more: they can pass the output of one tree to the next, so that the 3 and the 10 of section 3 make 30. The
paper does not list which path serves which angle.

The network is drawn without signs. The sheet therefore gives plain sums; a tree that subtracts (7 = 8 - 1) reaches further
constants with the same adders.

### 3.4 Loose ends of the drawing

Five pins have no wire in the print; the sheet rings them in pink: an output adder and an inner adder of section 2, a MUX of
section 3, an output adder and an inner adder of section 4. At three more places the lines can be read in two ways
(`crunet.READINGS`), and at one place two operands share a line. `docs/PAPER_NOTES.md`, item 17, lists all of them.

---

## 4. Table 6: the rotations

A twiddle factor turns a complex number by an angle. The CRU does it with small integers: a pair `a + jb` that points in the wanted
direction. Multiplying `x + jy` by it gives `(a x - b y) + j (a y + b x)`, which is turned by the wanted angle but also longer, by
the factor `|a + jb|`. A second set of shifts and adders, the radius scaling, brings the length back.

### 4.1 One row worked through

![One row of Table 6 at work: a rotation by 45 pi/512](figures/fig51_cru_rotation.png)

Row 45 of the table is the rotation by `45 pi/512`, or 15.82 degrees.

1. **The pair.** Several integer points lie within 0.01 rad of this direction, 7 + j2 and 11 + j3 among them. The table takes
   25 + j7. It points to 15.64 degrees, 0.003 rad away.
2. **The shifts.** 25 = 16 + 8 + 1 and 7 = 8 - 1. That is three adders, three shifts and two registers, the numbers that the
   table gives for this row.
3. **The numbers.** For 300 + j200 the products are `25 x 300 - 7 x 200 = 6 100` and `25 x 200 + 7 x 300 = 7 100`.
4. **The radius.** `|25 + j7| = 25.96`; the table rounds it to 26. Dividing by 26 gives 234.6 + j273.1. The exact rotation is
   234.1 + j274.2, so the result is 1.2 off on a vector of length 361, or 0.3 %.

The columns of the table, in the order of the print:

| Column | Meaning | Row 45 |
|---|---|---:|
| Angle | the wanted rotation, a multiple of `pi/512` up to `pi/4`; symmetry gives the rest of the circle | `45 pi/512` |
| Appro. angle | the integer pair `a + jb` | 25 + j7 |
| Radius Error | as printed; for this row it equals the angle error in rad | 0.003 |
| Number of MUXs | switches that choose the operands | 4 |
| Number of Adder | adders that sum the shifted copies | 3 |
| Shifting size | as printed; the paper does not say how it is counted | 13 |
| Shifting Number | shifted copies | 3 |
| Memory Buffer Number | registers for the unshifted copies | 2 |
| Radius scale: Adders, Shifting size, Number | the same counts for bringing the length back | 4, 20, 7 |
| Appr. Radius size | the length `\|a + jb\|`, rounded | 26 |

### 4.2 The 128 pairs in the plane

![Table 6 as geometry: 128 rotations, eleven values of a](figures/fig52_table6_pairs.png)

Each dot is one row of the table, and its direction from the origin is the angle it turns by. The dots stand in columns. The table
uses only eleven values of `a`, and four of them (25, 50, 100 and 127) serve 108 of the 128 rotations. All rotations of a column
need the same product `a x`, so they can share its shifts and adders. This is what lets one network serve all angles.

Hollow dots are the 26 rows whose printed pair and printed angle are more than 0.01 rad apart, 13 of them at `a = 127`
(`docs/PAPER_NOTES.md`, item 10).

### 4.3 What a rotation costs, and what sharing saves

![Table 6 as hardware: what a rotation costs, and what sharing saves](figures/fig53_table6_cost.png)

Table 6 counts each angle as if it had hardware of its own. A rotation takes 2 to 7 adders, 4.1 on average, and its radius
scaling 1 to 9, 6.4 on average. Bringing the length back is therefore the larger part. The cost grows with `a`: 5.5 adders on average
for `a = 127`, but 2.9 for `a = 25`. No rotation shifts more than six copies, the number the paper gives for the critical path.

Adding up the 128 rows and counting the blocks of Fig. 17 shows what the shared network saves:

| Resource | 128 separate rotations (sum of Table 6) | Fig. 17, inside + output stage | Ratio |
|---|---:|---:|---:|
| MUXs and DEMUXs | 550 | 80 + 28 = 108 | 5.1 |
| Adders | 529 | 71 + 28 = 99 | 5.3 |
| Shifts | 580 | 77 | 7.5 |
| Registers | 241 | 30 + 56 = 86 | 2.8 |

The sums cover the rotation columns; the radius scaling adds 814 adders and 1 093 shifts to the separate version. Sharing has a
price in time: the angles that are needed in the same clock must find free branches, and the paper's angle selector assigns them.

---

## 5. How the reference RTL of this repository relates to it

| Topic | Paper | `rtl/` |
|---|---|---|
| Eight words per clock for the butterfly | two register sequences between the banks and the butterfly | a bank map that puts the eight words of every butterfly into eight different banks, so no register sequences are needed (`docs/FFT.md`) |
| Rotations | the pairs of Table 6 on the network of Fig. 17 | 129 pairs from a generated ROM, multiplied by `a` and `b` (`cru_rotate.v`, `fig06`) |
| Filters | products from the shared CRU | state machines with their own multipliers (`psd_engine.v`) |

`docs/ARCHITECTURE.md`, section 6, has the full comparison, and `docs/HARDWARE.md` the measured cost of the RTL.

## 6. Reproduce

```bash
python3 python/scripts/make_paper_figures.py                  # fig46 to fig53
python3 python/scripts/make_paper_figures.py --only fig50     # one sheet
python3 python/scripts/extract_paper_fig17.py paper.pdf       # data/paper_fig17_*.csv from the article's PDF (needs pdfplumber)
python3 python/scripts/check_paper_data.py paper.pdf          # second reading: all ten tables and Fig. 17 against data/ (needs pymupdf)
python3 -m pytest python/tests/test_paper_items.py            # the numbers of this guide and of the sheets
```

```python
import sys; sys.path.insert(0, "python")
from btpsd import crunet, regseq

nl = crunet.netlist(crunet.load())          # Fig. 17: nets, directions, open pins
sorted(set(crunet.trees(nl).values()))      # the 24 multiples
crunet.operands(nl)                         # which operands each tree adds up, with their weights
regseq.runs(1)[19]                          # R19: address 152 from clock 3, 609 from clock 8
regseq.deviations(2)                        # registers of Table 2 whose address departs from the rule
```
