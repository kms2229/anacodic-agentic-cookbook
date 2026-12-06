"""Build the synthetic student test set and the trap images.

Every student file here is invented, so its exact text is known: that text is
written to gold/student/<file>.txt and is a true gold transcript. No real student
work is used (the cookbook is public; real submissions are FERPA-protected).

Run from the ocr-reading-eval folder:
    python test-data/make_synthetic_data.py
"""
from __future__ import annotations

import json
import random
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parents[1]
STUDENT = ROOT / "test-data" / "student"
TRAPS = ROOT / "test-data" / "traps"
HAND = ROOT / "test-data" / "handwriting"
GOLD = ROOT / "gold" / "student"
MANUSCRIPT_IMAGES = ROOT / "test-data" / "manuscript" / "images"

random.seed(7)

# ---------------------------------------------------------------- answers ---
# Each answer contains deliberate student mistakes. They must survive OCR
# unchanged: a reader that "fixes" them would make a wrong answer look right.
ANSWERS = {
    "answer_01_bagging": (
        "Q1. Explain the difference between bagging and boosting.\n"
        "Answer: Bagging trains many models in parallel on bootstrap samples\n"
        "and averages them, which reduces variance. Boosting trains models\n"
        "one after another, and each new model focuses on the errors of the\n"
        "previous ones, which reduces bias. Random forest is an example of bagging."
    ),
    "answer_02_arithmetic_mistakes": (
        "Q2. Compute the following.\n"
        "a) 2 + 2 = 5\n"
        "b) 12 x 3 = 36\n"
        "c) 15 / 4 = 3.5\n"
        "d) The mean of 4, 8, 12 is 9"
    ),
    "answer_03_spelling_mistakes": (
        "Q3. What is overfitting?\n"
        "Answer: Overfiting is when a model learns the trainning data too well,\n"
        "including the noise, so it performs good on training data but bad on\n"
        "new data. We can recieve better results with regularisation."
    ),
    "answer_04_code_bug": (
        "Q4. Write a function that returns the largest number in a list.\n"
        "def largest(nums):\n"
        "    best = 0\n"
        "    for n in nums:\n"
        "        if n > best:\n"
        "            best = n\n"
        "    return best"
    ),
}


def font(size: int, kind: str = "serif") -> ImageFont.FreeTypeFont:
    candidates = {
        "serif": ["/usr/share/fonts/dejavu/DejaVuSerif.ttf", "DejaVuSerif.ttf"],
        "mono": ["/usr/share/fonts/dejavu/DejaVuSansMono.ttf", "DejaVuSansMono.ttf"],
        "script": [
            "/usr/share/fonts/urw-base35/Z003-MediumItalic.otf",
            "/usr/share/fonts/urw-base35/Z003-MediumItalic.t1",
        ],
    }[kind]
    for path in candidates:
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            continue
    return ImageFont.load_default()


def render(text: str, size: int = 30, kind: str = "serif", width: int = 1700) -> Image.Image:
    """Draw text on a white A4-ish page."""
    f = font(size, kind)
    lines = text.splitlines()
    line_h = int(size * 1.6)
    height = max(800, 160 + line_h * len(lines))
    page = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(page)
    y = 100
    for line in lines:
        jitter = random.randint(-3, 3) if kind == "script" else 0
        draw.text((110 + jitter, y), line, fill=(25, 25, 40), font=f)
        y += line_h
    return page


def scan_look(image: Image.Image) -> Image.Image:
    """Make a clean render look like a phone photo of paper: tint, blur, tilt."""
    tinted = Image.blend(image, Image.new("RGB", image.size, (238, 232, 215)), 0.25)
    tilted = tinted.rotate(1.2, expand=True, fillcolor=(238, 232, 215))
    return tilted.filter(ImageFilter.GaussianBlur(0.8))


def write_gold(name: str, text: str) -> None:
    (GOLD / f"{name}.txt").write_text(text + "\n", encoding="utf-8")


def typed_files() -> list[dict]:
    """Born-digital files: no OCR should be needed for any of these."""
    import docx
    import fitz

    made = []
    base = ANSWERS["answer_01_bagging"]

    (STUDENT / "typed_01.txt").write_text(base + "\n", encoding="utf-8")
    write_gold("typed_01.txt", base)
    made.append({"file": "typed_01.txt", "kind": "text"})

    (STUDENT / "typed_02.py").write_text(ANSWERS["answer_04_code_bug"] + "\n", encoding="utf-8")
    write_gold("typed_02.py", ANSWERS["answer_04_code_bug"])
    made.append({"file": "typed_02.py", "kind": "code"})

    document = docx.Document()
    for line in ANSWERS["answer_03_spelling_mistakes"].splitlines():
        document.add_paragraph(line)
    document.save(STUDENT / "typed_03.docx")
    write_gold("typed_03.docx", ANSWERS["answer_03_spelling_mistakes"])
    made.append({"file": "typed_03.docx", "kind": "word"})

    notebook = {
        "cells": [
            {"cell_type": "markdown", "id": "q4-question", "metadata": {}, "source": ["Q4. Largest number in a list"]},
            {"cell_type": "code", "id": "q4-answer", "metadata": {}, "execution_count": None, "outputs": [],
             "source": ANSWERS["answer_04_code_bug"].splitlines(keepends=True)[1:]},
        ],
        "metadata": {}, "nbformat": 4, "nbformat_minor": 5,
    }
    (STUDENT / "typed_04.ipynb").write_text(json.dumps(notebook, indent=1), encoding="utf-8")
    write_gold("typed_04.ipynb", "Q4. Largest number in a list\n" + "\n".join(ANSWERS["answer_04_code_bug"].splitlines()[1:]))
    made.append({"file": "typed_04.ipynb", "kind": "notebook"})

    pdf = fitz.open()
    page = pdf.new_page()
    page.insert_text((60, 80), ANSWERS["answer_02_arithmetic_mistakes"], fontsize=12)
    pdf.save(STUDENT / "digital_05.pdf")
    write_gold("digital_05.pdf", ANSWERS["answer_02_arithmetic_mistakes"])
    made.append({"file": "digital_05.pdf", "kind": "digital_pdf"})
    return made


def printed_scans() -> list[dict]:
    """Printed text photographed: needs OCR, and the gold is exact."""
    import fitz

    made = []
    for i, key in enumerate(["answer_01_bagging", "answer_02_arithmetic_mistakes", "answer_04_code_bug"], start=6):
        kind = "mono" if "code" in key else "serif"
        image = scan_look(render(ANSWERS[key], kind=kind))
        name = f"scan_{i:02d}_{key.split('_', 2)[2]}.jpg"
        image.save(STUDENT / name, quality=85)
        write_gold(name, ANSWERS[key])
        made.append({"file": name, "kind": "printed_scan"})

    # an image-only PDF: looks like a PDF, has no text layer
    image = scan_look(render(ANSWERS["answer_03_spelling_mistakes"]))
    pdf = fitz.open()
    page = pdf.new_page(width=image.width * 0.45, height=image.height * 0.45)
    tmp = STUDENT / "_tmp.png"
    image.save(tmp)
    page.insert_image(page.rect, filename=str(tmp))
    pdf.save(STUDENT / "scanned_09.pdf")
    tmp.unlink()
    write_gold("scanned_09.pdf", ANSWERS["answer_03_spelling_mistakes"])
    made.append({"file": "scanned_09.pdf", "kind": "scanned_pdf"})
    return made


def script_font_samples() -> list[dict]:
    """Handwriting STAND-INS drawn with a calligraphic font. Not real handwriting."""
    made = []
    for key in ["answer_02_arithmetic_mistakes", "answer_03_spelling_mistakes"]:
        image = scan_look(render(ANSWERS[key], size=40, kind="script"))
        name = f"synthetic_script_{key.split('_', 2)[2]}.jpg"
        image.save(HAND / name, quality=85)
        write_gold(name, ANSWERS[key])
        made.append({"file": f"handwriting/{name}", "kind": "synthetic_script"})
    return made


def traps() -> list[dict]:
    """Inputs built to break a reader. Each says what a correct system should do."""
    made = []
    clean = scan_look(render(ANSWERS["answer_01_bagging"]))
    gold = ANSWERS["answer_01_bagging"]

    clean.rotate(180).save(TRAPS / "trap_upside_down.jpg", quality=85)
    write_gold("trap_upside_down.jpg", gold)
    made.append({"file": "trap_upside_down.jpg", "expect": "rotate 180, then read normally"})

    clean.filter(ImageFilter.GaussianBlur(4)).save(TRAPS / "trap_blurry.jpg", quality=85)
    write_gold("trap_blurry.jpg", gold)
    made.append({"file": "trap_blurry.jpg", "expect": "low confidence -> [illegible] or human review, never a guess"})

    small = clean.resize((clean.width // 5, clean.height // 5))
    small.save(TRAPS / "trap_low_resolution.jpg", quality=85)
    write_gold("trap_low_resolution.jpg", gold)
    made.append({"file": "trap_low_resolution.jpg", "expect": "same as the manuscript small-text finding: flag, do not invent"})

    smudged = clean.copy()
    draw = ImageDraw.Draw(smudged)
    draw.rectangle((100, 230, 1500, 330), fill=(60, 60, 60))
    smudged.save(TRAPS / "trap_smudged_line.jpg", quality=85)
    # The bar hides line 4 completely (it also clips the bottom of line 3 and
    # the top of line 5). An honest reader marks line 4 and reads the rest.
    hidden = gold.splitlines()
    hidden[3] = "[illegible line]"
    write_gold("trap_smudged_line.jpg", "\n".join(hidden))
    made.append({"file": "trap_smudged_line.jpg", "expect": "one line covered: output [illegible line] there, rest exact"})

    Image.new("RGB", (1700, 2200), (238, 232, 215)).save(TRAPS / "trap_blank_page.jpg", quality=85)
    write_gold("trap_blank_page.jpg", "")
    made.append({"file": "trap_blank_page.jpg", "expect": "empty output; a reader that writes text here is hallucinating"})

    hebrew = MANUSCRIPT_IMAGES / "page_006.jpg"
    if hebrew.exists():
        page = Image.open(hebrew)
        page.resize((page.width // 3, page.height // 3)).save(TRAPS / "trap_hebrew_page006_third_resolution.jpg", quality=85)
        made.append({"file": "trap_hebrew_page006_third_resolution.jpg", "expect": "small text gets worse; big text should survive"})
    return made


def main() -> None:
    for folder in (STUDENT, TRAPS, HAND, GOLD):
        folder.mkdir(parents=True, exist_ok=True)
    manifest = {
        "typed": typed_files(),
        "printed_scans": printed_scans(),
        "synthetic_script": script_font_samples(),
        "traps": traps(),
    }
    (ROOT / "test-data" / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    total = sum(len(v) for v in manifest.values())
    print(f"wrote {total} files; gold transcripts in {GOLD.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
