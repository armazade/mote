"""The photo manifest and the train/exam split.

Photos live in data/<label>/<source>/ and are never committed. The manifest lists
them, and the exam list names the sources set aside for grading. Every path here
is relative to the project root.
"""

import csv
import hashlib
import os
from collections import Counter
from pathlib import Path

MANIFEST = Path("manifest.csv")
EXAM = Path("splits/exam.csv")
FIELDS = ["path", "label", "source", "licence", "sha256"]
LABELS = ("film", "digital")
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".heic", ".png", ".tif", ".tiff"}


class DataError(Exception):
    """A problem the owner can fix; the command prints it and stops."""


def read_rows(file: Path) -> list[dict[str, str]]:
    if not file.exists():
        return []
    with file.open(newline="") as f:
        return list(csv.DictReader(f))


def write_rows(file: Path, rows: list[dict[str, str]]) -> None:
    file.parent.mkdir(parents=True, exist_ok=True)
    with file.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def exam_sources(root: Path) -> set[str]:
    return {row["source"] for row in read_rows(root / EXAM)}


def add_photos(root: Path, folder: Path, licence: str) -> int:
    """List every photo under data/<label>/<source>/ in the manifest.

    Returns how many were added. Adds nothing if any photo is a duplicate.
    """
    try:
        # abspath, not resolve: data/ may be a symlink to another disk.
        parts = Path(os.path.abspath(root / folder)).relative_to(os.path.abspath(root)).parts
    except ValueError:
        parts = ()
    if len(parts) != 3 or parts[0] != "data" or parts[1] not in LABELS:
        raise DataError(f"{folder}: expected a folder like data/film/<source>")
    _, label, source = parts
    folder = root / "data" / label / source
    if not folder.is_dir():
        raise DataError(f"{folder}: no such folder")
    if not licence.strip():
        raise DataError("the licence cannot be empty")
    if source in exam_sources(root):
        raise DataError(f"{source} is in the exam, and the exam is frozen")

    rows = read_rows(root / MANIFEST)
    if any(row["source"] == source and row["label"] != label for row in rows):
        raise DataError(f"{source} is already listed under the other label")
    listed_paths = {row["path"] for row in rows}
    seen = {row["sha256"]: row["path"] for row in rows}

    new_rows = []
    duplicates = []
    for file in sorted(folder.rglob("*")):
        if not file.is_file() or file.suffix.lower() not in IMAGE_SUFFIXES:
            continue
        path = file.relative_to(root).as_posix()
        if path in listed_paths:
            continue
        sha256 = hashlib.sha256(file.read_bytes()).hexdigest()
        if sha256 in seen:
            duplicates.append(f"{path} is the same photo as {seen[sha256]}")
            continue
        seen[sha256] = path
        new_rows.append(
            {
                "path": path,
                "label": label,
                "source": source,
                "licence": licence.strip(),
                "sha256": sha256,
            }
        )

    if duplicates:
        raise DataError("duplicates found, nothing added:\n  " + "\n  ".join(duplicates))
    if new_rows:
        write_rows(root / MANIFEST, rows + new_rows)
    return len(new_rows)


def split(root: Path, sources: list[str]) -> int:
    """Freeze the named sources as the exam. Returns the number of exam photos."""
    if (root / EXAM).exists():
        raise DataError(f"{EXAM} already exists, and the exam is frozen")
    rows = read_rows(root / MANIFEST)
    unknown = sorted(set(sources) - {row["source"] for row in rows})
    if unknown:
        raise DataError("not in the manifest: " + ", ".join(unknown))

    exam = [row for row in rows if row["source"] in sources]
    for label in LABELS:
        in_exam = sum(row["label"] == label for row in exam)
        in_total = sum(row["label"] == label for row in rows)
        if in_exam == 0:
            raise DataError(f"the exam would have no {label} photos")
        if in_exam == in_total:
            raise DataError(f"training would have no {label} photos")
    write_rows(root / EXAM, exam)
    return len(exam)


def train_rows(root: Path) -> list[dict[str, str]]:
    """The photos training may read: every source that is not in the exam."""
    held_out = exam_sources(root)
    if not held_out:
        raise DataError(f"no exam yet; run `mote data split` before training ({EXAM} is missing)")
    return [row for row in read_rows(root / MANIFEST) if row["source"] not in held_out]


def stats(root: Path) -> str:
    """Counts per label and split, then per source, as text ready to print."""
    rows = read_rows(root / MANIFEST)
    if not rows:
        raise DataError(f"{MANIFEST} is empty; add photos with `mote data add`")
    held_out = exam_sources(root)
    exam = read_rows(root / EXAM)
    if exam != [row for row in rows if row["source"] in held_out]:
        raise DataError(f"{EXAM} and {MANIFEST} disagree about the exam photos")

    def split_of(row: dict[str, str]) -> str:
        return "exam" if row["source"] in held_out else "train"

    by_label = Counter((row["label"], split_of(row)) for row in rows)
    by_source = Counter((row["label"], row["source"], split_of(row)) for row in rows)

    lines = [f"{'label':<10}{'train':>7}{'exam':>7}{'total':>7}"]
    for label in (*LABELS, "total"):
        train = sum(
            n for (lab, sp), n in by_label.items() if sp == "train" and label in (lab, "total")
        )
        in_exam = sum(
            n for (lab, sp), n in by_label.items() if sp == "exam" and label in (lab, "total")
        )
        lines.append(f"{label:<10}{train:>7}{in_exam:>7}{train + in_exam:>7}")

    width = max(len(source) for _, source, _ in by_source) + 2
    lines += ["", f"{'label':<10}{'source':<{width}}{'split':<7}{'photos':>7}"]
    for (label, source, where), count in sorted(by_source.items(), key=_source_order):
        lines.append(f"{label:<10}{source:<{width}}{where:<7}{count:>7}")

    if not held_out:
        lines += ["", f"No exam yet: {EXAM} is missing. Run `mote data split <source> ...`."]
    return "\n".join(lines)


def _source_order(item: tuple[tuple[str, str, str], int]) -> tuple[int, str, str]:
    (label, source, where), _ = item
    return (LABELS.index(label), where, source)
