# Hebrew gold pages (drafts only: needs a Hebrew reader)

Until a page here is verified, every Hebrew accuracy number is an estimate.

**Status (2026-12-05):** drafts exist for page_006, page_007, page_011 and page_013 (step 1 below is
done: each `source_gold.txt` is a copy of HathiTrust's text). None is verified: `verified_by` is
empty, so `ocr_lib/gold.py` gives them no text and no notebook scores them. If a page is marked
verified but its text is still identical to HathiTrust's, notebook 01 prints a warning.

Tip for the reader: HathiTrust often reads a final mem (ם) as a samekh (ס), e.g. `עיגוליס` for
`עיגולים`. Check every word ending.

Layout (same as manu-script `eval/README.md`):

```
gold/manuscript/page_006/
    source_gold.txt   hand-corrected Hebrew transcription
    meta.json         {"verified_by": "...", "date": "YYYY-MM-DD", "language": "he", "notes": "..."}
```

How to add one:
1. Copy `test-data/manuscript/hathitrust_text/page_NNN.txt` to `page_NNN/source_gold.txt`.
2. A Hebrew reader corrects it line by line against `test-data/manuscript/images/page_NNN.jpg`
   (the image is stored upside down: rotate it 180° to read).
3. Fill in `meta.json`.

Start with: page_006 (two type sizes), page_007 (prose), page_011 (table).
