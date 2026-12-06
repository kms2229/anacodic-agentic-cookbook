# OCR reading eval

**Owner:** unassigned (rename the folder to `<name>-ocr-reading-eval` when someone picks it up)

One place to test how we turn page images into text, before changes go into
the two projects that depend on it:

- **manu-script** — 1833 printed Hebrew book; translation must never invent text.
- **terrier-ta** — student submissions (typed, scanned, handwritten); a reader
  must never "fix" a student's mistake, or a wrong answer gets marked right.

The existing code from both repos is already here (`ocr_lib/`, see
[SOURCES.md](SOURCES.md)). Start by testing and improving it, not rewriting it.

## The pipeline being tested

```
 upload ─► 02 route ─► 03 image prep ─► 04 reader ─► 06 withhold ─► 07 consensus ─► text
            │                             │            [illegible]    2 readers agree?
            text/Word/notebook: parse     RapidOCR,                   no → human review
            digital PDF: text layer       Kraken, vision model...
                                          05: does it invent or correct?
 scored at every step against gold (01) ──────────────► 08 one scoreboard
```

## Notebooks

| # | Notebook | Question | Status |
|---|---|---|---|
| 00 | `00_test_data` | what we test on | runs |
| 01 | `01_gold_and_metrics` | how wrong is a reader (CER/WER) | runs; gold for all 16 English files, `ocr_lib/gold.py` scores every file; 4 Hebrew drafts wait for a Hebrew reader |
| 02 | `02_route_the_input` | which reader for which file | runs |
| 03 | `03_image_prep` | do rotation / resolution help | images run; measuring TODO |
| 04 | `04_engine_bakeoff` | which engine wins | runs (RapidOCR, EasyOCR, Tesseract, Kraken); Hebrew winner waits for gold |
| 05 | `05_hallucination_trap` | does vision invent or correct | checks and harness run offline; paid run off until go-ahead |
| 06 | `06_withhold_illegible` | mark unreadable lines | Hebrew runs; English TODO |
| 07 | `07_two_reader_consensus` | trust when two readers agree | mechanics run; real engines TODO |
| 08 | `08_end_to_end` | one scoreboard | baseline runs with stub readers |

Every notebook follows [../NOTEBOOK_STANDARD.md](../NOTEBOOK_STANDARD.md):
one action per cell, a Step header before each cell, and `TODO` steps where work
is open. All of them run top to bottom with no API key.

## Test data

| Folder | What | Gold? |
|---|---|---|
| `test-data/manuscript/` | 10 pages (text for all 10, page images for 006, 007, 011 and 013) of *Ayil Meshulash* (Vilna, 1833), public domain via HathiTrust, with HathiTrust's own OCR text | no — `gold/manuscript/` needs a Hebrew reader |
| `test-data/student/` | synthetic answers: .txt, .py, .docx, .ipynb, digital PDF, printed scans, image-only PDF; with planted mistakes (`2 + 2 = 5`, `recieve`, a code bug) | yes, exact (`gold/student/`) |
| `test-data/traps/` | upside-down, blurry, low-resolution, smudged line, blank page, Hebrew page at 1/3 resolution | yes, where meaningful |
| `test-data/handwriting/` | calligraphic-font stand-ins only | yes; **real handwriting still needed** |

Rebuild the synthetic files with `python test-data/make_synthetic_data.py`.

**No real student work goes in this folder.** The cookbook is public and real
submissions are protected (FERPA).

## Open work, in order

1. **Gold**: a Hebrew reader corrects and signs the drafts in `gold/manuscript/` (page_006, 007, 011 first; notebook 01), and 5–10 real handwritten sheets (notebook 00).
2. **Bake-off**: English done (notebook 04). Hebrew needs the verified pages, then notebook 04 Step 26.
3. **Trap**: notebook 05 is built and tested offline. It needs the go-ahead (`RUN_PAID = True`) and a decision on the model: terrier-ta runs these prompts on Claude, the reader here calls OpenAI.
4. **English withholding** for terrier-ta (notebook 06, Step 6).
5. **Scoreboard** (notebook 08): score with `gold.score` from notebook 01 so every notebook scores the same way, then port winners back (see SOURCES.md).

## Results

### Engine bake-off (notebook 04, 2026-12-06)

Student scans: the 3 printed answer scans and the 2 script-font answers, pooled CER against exact gold. Raw images, one Apple M2 laptop CPU, no GPU. All four engines are free; compute cost assumes $0.17/hour (roughly a 4-vCPU cloud VM on demand). No engine crashed on any file. "Spaces ignored" is pooled the same way as CER, with every space removed from both sides.

| Engine | CER | WER | CER, spaces ignored | Planted mistakes kept | s/page | Compute $ per 1,000 pages |
|---|---|---|---|---|---|---|
| **Tesseract 5** (`eng`, tessdata_best) | **0.042** | 0.198 | 0.013 | 10/11 | 0.71 | 0.034 |
| Kraken 7 (`en_best`) | 0.055 | 0.209 | 0.054 | 8/11 | 1.79 | 0.085 |
| EasyOCR (`en`) | 0.082 | 0.170 | 0.077 | 9/11 | 6.15 | 0.291 |
| RapidOCR (terrier-ta's current engine) | 0.092 | 0.621 | 0.001 | 11/11 | 0.64 | 0.030 |

- **Winner for student scans: Tesseract.** Lowest CER, under a second per page, and exact on the prose and code scans. Its one lost mistake is a misread, not a correction: `15 / 4 = 3.5` came out as `15/4=35` on a script-font answer.
- RapidOCR reads almost every character right (0.001 with spaces ignored) and keeps all 11 mistakes, but runs words together (`trainsmany modelsinparallel`). Its errors and Tesseract's do not overlap, so the pair suits notebook 07's two-reader check: they disagree on the `3.5` line, which would send it to a human.
- No engine turned a student's mistake into a right answer. Every lost mistake was a misread: EasyOCR and Kraken lost `best = 0` on the code scan, and EasyOCR also reads `>` as `7` and drops code indentation.
- Traps: no engine wrote anything on the blank page. Tesseract handles blur best (CER 0.24, others 0.81–1.00); RapidOCR handles low resolution (0.37) and upside-down (0.61) best. No engine writes `[illegible line]` on the smudge (all 0.43–0.49), so withholding has to come from notebook 06.

Hebrew: 4 pages, rotated upright, compared with HathiTrust's text (not gold).

| Engine | CER vs HathiTrust | s/page | Closer to HathiTrust on |
|---|---|---|---|
| Tesseract 5 (`heb`) | 0.452 | 4.20 | pages 007, 011, 013 |
| Kraken 7 + BiblIA | 0.550 | 16.11 | page 006 |

- **No Hebrew winner yet.** HathiTrust's text is itself wrong on lines where Kraken reads the page correctly (notebook 04, Step 24), so being close to HathiTrust is not the same as being right. This needs the verified pages.
- At one third of the resolution, Tesseract reads nothing on page 006, while Kraken's reading stays close to its own full-resolution one (CER 0.14 between them).
- EasyOCR and RapidOCR ship no Hebrew model.

### Baseline (notebook 08, stub readers, no engines installed)

- Born-digital files (.txt, .py, .docx, digital PDF) read exactly: CER 0.00.
- Every scan and photo reads as empty (CER 1.00): no OCR engine is plugged in yet. This is the gap notebook 04 fills.
- `typed_04.ipynb` scores CER 0.34 only because terrier-ta's notebook parser adds `[Cell N — code]` labels the gold text does not have. Decided in notebook 01: the gold stays what the student wrote, and `gold.score` drops those label lines before scoring, so the file reads 0.00 there. Notebook 08 still scores with its own code and shows 0.34 until it switches to `gold.score`.
- On the Hebrew pages, `classify_route` returns `regular` for all 10, by design when there is no engine opinion (see the comment in `ocr_lib/route_and_grade.py`). Median line length mostly separates prose (26–67) from table/diagram pages (1–5), with page 020 in between at 13, so it is not acted on alone.
