"""`make verify`: after a rebuild, every output must match the committed list of hashes.

`docs/output_hashes.csv` lists every table, chart, cached file and generated
document with a hash of its content. This script hashes the files on disk
again and fails if one differs, is missing, or is new. It is the check a
reviewer runs after `make all` on a fresh copy: no key, no pull, no git.

What "the same" means:
- Tables, documents and cached files: the same bytes (sha256 of the file).
- Charts: the same picture, pixel for pixel (sha256 of the decoded image's
  size and RGBA values). Two machines can compress the same picture into
  different PNG bytes, so the bytes of a PNG are not compared.

When a chart differs, the size of the difference is printed: how many pixels
differ, the largest difference in any color channel (of 255), and the box
that holds every differing pixel. A hash cannot say that, so `make verify`
first keeps a copy of each chart as committed (this script with --keep-charts,
before the rebuild) under .verify/, which is not an output and is not in git.
A kept copy is used only if its own hash is the committed one. No difference
is tolerated: the measurement is there to show how large a failure is.

`make hashes` (this script with --write) rewrites the list. Do that only after
a change that is meant to alter an output, and commit the list with the change.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import shutil
import sys
from pathlib import Path

from PIL import Image, ImageChops

ROOT = Path(__file__).resolve().parents[1]
WATCHED = ["data", "charts", "docs/sources.md", "docs/figures.md", "docs/data_model.md"]
HASH_LIST = ROOT / "docs" / "output_hashes.csv"
# Never an output: the client's request-time log (git-ignored) and operating-system litter.
NOT_OUTPUTS = {".api_request_log.json", ".DS_Store"}
BYTES, PIXELS = "bytes", "pixels"
# Charts as committed, copied here before a rebuild so that a difference can be measured.
KEPT = ROOT / ".verify" / "charts_as_committed"


def watched_files(root: Path = ROOT) -> list[Path]:
    files = []
    for name in WATCHED:
        path = root / name
        found = [path] if path.is_file() else sorted(p for p in path.rglob("*") if p.is_file())
        files += [p for p in found if p.name not in NOT_OUTPUTS]
    return sorted(files)


def content_hash(path: Path) -> tuple[str, str]:
    """(what was hashed, sha256). A PNG is hashed as a picture, anything else as bytes."""
    if path.suffix.lower() == ".png":
        with Image.open(path) as image:
            picture = image.convert("RGBA")
            digest = hashlib.sha256(f"{picture.width}x{picture.height}:".encode())
            digest.update(picture.tobytes())
        return PIXELS, digest.hexdigest()
    return BYTES, hashlib.sha256(path.read_bytes()).hexdigest()


def current(root: Path = ROOT) -> dict[str, tuple[str, str]]:
    return {path.relative_to(root).as_posix(): content_hash(path) for path in watched_files(root)}


def read_list(path: Path = HASH_LIST) -> dict[str, tuple[str, str]]:
    with path.open(newline="") as handle:
        return {row["file"]: (row["compared_as"], row["sha256"]) for row in csv.DictReader(handle)}


def write_list(hashes: dict[str, tuple[str, str]], path: Path = HASH_LIST) -> None:
    with path.open("w", newline="") as handle:
        writer = csv.writer(handle, lineterminator="\n")
        writer.writerow(["file", "compared_as", "sha256"])
        for name in sorted(hashes):
            writer.writerow([name, *hashes[name]])


def compare(listed: dict, found: dict) -> list[str]:
    """One line for every file that differs, is missing or is new. Empty means identical."""
    problems = [f"changed  {name}" for name in sorted(set(listed) & set(found)) if listed[name] != found[name]]
    problems += [f"missing  {name}" for name in sorted(set(listed) - set(found))]
    problems += [f"new      {name}" for name in sorted(set(found) - set(listed))]
    return problems


def keep_charts(root: Path = ROOT, kept: Path = KEPT, listed: dict | None = None) -> list[str]:
    """Before a rebuild: copy every chart that is still the committed picture. Returns
    the names kept. A chart that already differs from the list is not kept, so a kept
    copy is always the committed one."""
    listed = read_list(root / HASH_LIST.relative_to(ROOT)) if listed is None else listed
    if kept.exists():
        shutil.rmtree(kept)
    names = []
    for path in watched_files(root):
        name = path.relative_to(root).as_posix()
        if path.suffix.lower() == ".png" and listed.get(name) == content_hash(path):
            target = kept / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
            names.append(name)
    return names


def chart_difference(committed: Path, rebuilt: Path) -> dict:
    """How far two pictures are apart: pixels that differ, the largest difference in any
    channel (0 to 255), and the box holding every differing pixel (left, top, right,
    bottom; right and bottom are one past the last pixel)."""
    with Image.open(committed) as a, Image.open(rebuilt) as b:
        a, b = a.convert("RGBA"), b.convert("RGBA")
    if a.size != b.size:
        return {"size_committed": a.size, "size_rebuilt": b.size}
    per_pixel = None                                   # per pixel, the largest difference over the four channels
    for channel in ImageChops.difference(a, b).split():
        per_pixel = channel if per_pixel is None else ImageChops.lighter(per_pixel, channel)
    counts = per_pixel.histogram()
    differing = sum(counts[1:])
    return {"pixels": a.width * a.height, "differing_pixels": differing,
            "largest_difference": max((level for level, n in enumerate(counts) if n), default=0),
            "box": per_pixel.getbbox()}


def describe(difference: dict) -> str:
    if "size_committed" in difference:
        w0, h0 = difference["size_committed"]
        w1, h1 = difference["size_rebuilt"]
        return f"the size changed: {w0} x {h0} pixels as committed, {w1} x {h1} rebuilt"
    if not difference["differing_pixels"]:
        return "no pixel differs"
    left, top, right, bottom = difference["box"]
    share = 100 * difference["differing_pixels"] / difference["pixels"]
    return (f"{difference['differing_pixels']:,} of {difference['pixels']:,} pixels differ ({share:.4f}%); "
            f"largest difference {difference['largest_difference']} of 255 in a color channel; "
            f"all of them within x {left} to {right - 1}, y {top} to {bottom - 1}")


def measure(problems: list[str], root: Path = ROOT, kept: Path = KEPT, listed: dict | None = None) -> list[str]:
    """The lines of `compare`, with a second line under each changed chart saying how different it is."""
    listed = read_list(root / HASH_LIST.relative_to(ROOT)) if listed is None else listed
    lines = []
    for line in problems:
        lines.append(line)
        status, name = line.split(maxsplit=1)
        if status != "changed" or not name.lower().endswith(".png"):
            continue
        copy = kept / name
        if copy.exists() and content_hash(copy) == listed.get(name):
            lines.append(" " * 9 + describe(chart_difference(copy, root / name)))
        else:
            lines.append(" " * 9 + "not measured: no copy of the committed chart was kept before the rebuild "
                                   "(`make verify` keeps one)")
    return lines


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--write", action="store_true", help="rewrite the list from the files on disk")
    parser.add_argument("--keep-charts", action="store_true",
                        help="before a rebuild: keep a copy of each chart as committed, to measure a difference against")
    args = parser.parse_args()

    if args.keep_charts:
        if not HASH_LIST.exists():
            sys.exit(f"verify: {HASH_LIST.relative_to(ROOT)} is missing, so there is nothing to compare with")
        names = keep_charts()
        print(f"verify: kept a copy of {len(names)} charts as committed, under {KEPT.relative_to(ROOT)}/")
        return
    found = current()
    if args.write:
        write_list(found)
        print(f"hashes: wrote {HASH_LIST.relative_to(ROOT)} with {len(found)} files")
        return
    if not HASH_LIST.exists():
        sys.exit(f"verify: {HASH_LIST.relative_to(ROOT)} is missing, so there is nothing to compare with")
    problems = compare(read_list(), found)
    if problems:
        print("verify: rebuilt files that are new, missing or differ from the committed list of hashes:")
        for line in measure(problems):
            print("  " + line)
        sys.exit(1)
    pictures = sum(1 for kind, _ in found.values() if kind == PIXELS)
    print(f"verify: all {len(found)} outputs match the committed list: {len(found) - pictures} tables, "
          f"cached files and generated documents byte for byte, {pictures} charts pixel for pixel")


if __name__ == "__main__":
    main()
