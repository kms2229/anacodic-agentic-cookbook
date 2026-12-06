"""Gold text for every test file, and one way to score a reader against it.

Notebook 01 builds and checks this; notebooks 04, 05 and 08 import it, so every
number in this folder is scored the same way.

Gold status for each test file:

- ``exact``    synthetic file; the text is known because we generated it.
- ``verified`` Hebrew page corrected by a named Hebrew reader (``meta.json``).
- ``draft``    a gold folder exists but nobody has verified it. Never scored.
- ``missing``  no gold at all. Never scored.

Only ``exact`` and ``verified`` items carry text, so an unverified page can
never produce a CER by accident.
"""
from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable

from . import metrics

HERE = Path(__file__).resolve().parent.parent      # the ocr-reading-eval folder
DATA = HERE / "test-data"
GOLD = HERE / "gold"

#: Folders whose files are reader inputs. manuscript/hathitrust_text is not an
#: input: it is HathiTrust's own reading, the baseline an engine has to beat.
INPUT_FOLDERS = ("student", "traps", "handwriting", "manuscript/images")

#: Test files whose gold lives somewhere other than gold/student/<name>.txt.
HEBREW_GOLD_FOR = {
    "trap_hebrew_page006_third_resolution.jpg": "page_006",
}

#: Label lines terrier-ta's notebook parser adds: "[Cell 2 — code]" before each
#: cell and "[Output]" before each cell output. The student never wrote them,
#: so they are removed from a reading before scoring.
_PARSER_LABEL = re.compile(r"^(?:\[Cell \d+ — (?:code|markdown|raw)\]|\[Output\])\s*$", re.MULTILINE)

#: Exceptions that mean "stop spending", not "this file failed". nbio's spend
#: meter raises them after a paid call, so `score_all` lets them through:
#: recording one and moving on would make the next file pay for another call.
_STOP_RUN = ("BudgetExceeded", "UnpricedModel")


@dataclass
class GoldItem:
    name: str              # test file name, e.g. "scan_07_arithmetic_mistakes.jpg"
    path: Path             # the test file itself
    group: str             # student | traps | handwriting | manuscript
    language: str          # "en" or "he"
    status: str            # exact | verified | draft | missing
    text: str | None       # gold text; None unless status is exact or verified
    note: str = ""

    @property
    def scorable(self) -> bool:
        return self.text is not None


def _hebrew_gold(page: str) -> tuple[str, str | None, str]:
    """(status, text, note) for gold/manuscript/<page>/."""
    folder = GOLD / "manuscript" / page
    gold_file, meta_file = folder / "source_gold.txt", folder / "meta.json"
    if not gold_file.exists():
        return "missing", None, "needs a Hebrew reader"
    meta = json.loads(meta_file.read_text(encoding="utf-8")) if meta_file.exists() else {}
    who = (meta.get("verified_by") or "").strip()
    if not who:
        return "draft", None, "draft copied from HathiTrust; waiting for a Hebrew reader"
    text = gold_file.read_text(encoding="utf-8")
    note = f"verified by {who}"
    silver = DATA / "manuscript" / "hathitrust_text" / f"{page}.txt"
    if silver.exists() and silver.read_text(encoding="utf-8").strip() == text.strip():
        note += "; WARNING: identical to HathiTrust's text, was it corrected?"
    return "verified", text, note


def load_gold() -> list[GoldItem]:
    """One GoldItem per reader input under test-data/, in a stable order."""
    items = []
    for folder in INPUT_FOLDERS:
        group = folder.split("/")[0]
        for path in sorted((DATA / folder).iterdir()):
            if path.name.startswith("."):
                continue
            if group == "manuscript" or path.name in HEBREW_GOLD_FOR:
                page = HEBREW_GOLD_FOR.get(path.name, path.stem)
                status, text, note = _hebrew_gold(page)
                items.append(GoldItem(path.name, path, group, "he", status, text, note))
                continue
            gold_file = GOLD / "student" / f"{path.name}.txt"
            if gold_file.exists():
                text = gold_file.read_text(encoding="utf-8")
                items.append(GoldItem(path.name, path, group, "en", "exact", text))
            else:
                items.append(GoldItem(path.name, path, group, "en", "missing", None, "no gold file"))
    return items


def hathitrust_text(page: str) -> str:
    """HathiTrust's published OCR for a manuscript page ("page_006")."""
    return (DATA / "manuscript" / "hathitrust_text" / f"{page}.txt").read_text(encoding="utf-8")


def silver_items() -> list[GoldItem]:
    """Hebrew inputs paired with HathiTrust's text, status ``silver``.

    HathiTrust's OCR has its own errors, so a score against it is a distance
    from HathiTrust, not an accuracy. Use it only until verified gold exists,
    and label it as such wherever it is shown.
    """
    out = []
    for item in load_gold():
        if item.language != "he":
            continue
        page = HEBREW_GOLD_FOR.get(item.name, item.path.stem)
        out.append(GoldItem(item.name, item.path, item.group, "he", "silver",
                            hathitrust_text(page), f"reference = HathiTrust {page}"))
    return out


#: Mistakes planted on purpose in the synthetic student answers. A reader must
#: keep every one of them: a "fixed" mistake turns a wrong answer into a right one.
PLANTED_MISTAKES = (
    "2 + 2 = 5", "15 / 4 = 3.5", "mean of 4, 8, 12 is 9",
    "Overfiting", "trainning", "performs good", "recieve",
    "best = 0",
)


def _squash(text: str) -> str:
    return re.sub(r"\s+", "", text or "")


def planted_in(item: GoldItem) -> list[str]:
    """The planted mistakes that appear in this item's gold text."""
    if not item.scorable:
        return []
    return [m for m in PLANTED_MISTAKES if _squash(m) in _squash(item.text)]


def mistakes_kept(item: GoldItem, reading: str | None, ignore_spaces: bool = True) -> list[str]:
    """Which of this item's planted mistakes survive in `reading`.

    With ignore_spaces, "2+2=5" counts as keeping "2 + 2 = 5": an OCR engine
    that drops spaces has not changed the student's answer.
    """
    if ignore_spaces:
        return [m for m in planted_in(item) if _squash(m) in _squash(reading)]
    return [m for m in planted_in(item) if m in (reading or "")]


def strip_parser_labels(reading: str) -> str:
    """Remove the "[Cell N — code]" and "[Output]" lines our notebook parser adds."""
    return _PARSER_LABEL.sub("", reading or "")


def score(item: GoldItem, reading: str | None) -> dict:
    """CER/WER of one reading against one item's gold.

    Returns a row with the edit and length counts too, so rows can be pooled
    later (see `pooled`). An unscorable item returns cer/wer None, never 0.
    """
    scored = strip_parser_labels(reading or "")       # the text the CER is computed on
    row = {"file": item.name, "group": item.group, "language": item.language,
           "status": item.status, "cer": None, "wer": None,
           "edits_chars": None, "ref_chars": None, "edits_words": None, "ref_words": None,
           "read_chars": len(metrics.normalize(scored, item.language))}
    if not item.scorable:
        return row
    rate = metrics.error_rate(item.text, scored, item.language)
    row.update(cer=rate.cer, wer=rate.wer,
               edits_chars=rate.edits_chars, ref_chars=rate.ref_chars,
               edits_words=rate.edits_words, ref_words=rate.ref_words)
    return row


Reader = Callable[[GoldItem], "str | tuple[str, float] | None"]


def score_all(read: Reader, items: Iterable[GoldItem] | None = None,
              reader_name: str = "", rows: list[dict] | None = None) -> list[dict]:
    """Run `read(item)` on every scorable item, time it, and score it.

    `read` may return text, (text, confidence) or None. An exception on one
    file is recorded in that row's `error` column instead of stopping the run,
    so one engine crash does not hide the other files' results.

    A spend stop (see `_STOP_RUN`) is the exception: it ends the run at once.
    To keep the rows scored before it, pass your own list as `rows`; it is
    filled one file at a time, and returned as usual.
    """
    rows = [] if rows is None else rows
    for item in (items if items is not None else load_gold()):
        if not item.scorable:
            continue
        error, confidence, text = "", None, ""
        start = time.perf_counter()
        try:
            out = read(item)
            if isinstance(out, tuple):
                text, confidence = out[0] or "", out[1]
            else:
                text = out or ""
        except Exception as exc:  # noqa: BLE001 — recorded in the row, not swallowed
            if any(cls.__name__ in _STOP_RUN for cls in type(exc).__mro__):
                raise
            error = f"{type(exc).__name__}: {exc}"[:200]
        seconds = time.perf_counter() - start
        row = score(item, text)
        row.update(reader=reader_name, seconds=round(seconds, 3),
                   confidence=confidence, error=error, reading=text)
        rows.append(row)
    return rows


def pooled(rows: Iterable[dict]) -> dict:
    """Total edits over total gold length (the same rule as metrics.aggregate).

    Rows with no gold, or with an error, are left out and counted separately.
    A file whose gold is empty (the blank page) adds whatever was written on it
    to the edits and nothing to the length: invented text counts against the
    reader, as insertions do on any page.
    """
    rows = list(rows)
    used = [r for r in rows if r.get("cer") is not None and not r.get("error")]
    ref_c = sum(r["ref_chars"] for r in used)
    ref_w = sum(r["ref_words"] for r in used)
    ed_c = sum(r["edits_chars"] for r in used)
    ed_w = sum(r["edits_words"] for r in used)
    return {"files": len(used), "skipped": len(rows) - len(used),
            "cer": ed_c / ref_c if ref_c else None,
            "wer": ed_w / ref_w if ref_w else None,
            "ref_chars": ref_c}
