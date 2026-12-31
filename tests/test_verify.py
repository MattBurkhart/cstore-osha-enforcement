"""`make verify`: a committed list of hashes, charts compared as pictures, and no git."""
import importlib.util
import shutil

from PIL import Image

from pipeline.dol_api import ROOT


def load_verify():
    spec = importlib.util.spec_from_file_location("verify_outputs", ROOT / "scripts" / "verify_outputs.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_same_picture_compressed_differently_has_the_same_hash(tmp_path):
    """What the blind review found: two machines wrote the same pixels as different PNG bytes."""
    verify = load_verify()
    chart = ROOT / "charts" / "stage3_reconciliation.png"
    with Image.open(chart) as image:
        image.save(tmp_path / "loose.png", compress_level=1)
        image.save(tmp_path / "tight.png", compress_level=9)
    assert (tmp_path / "loose.png").read_bytes() != (tmp_path / "tight.png").read_bytes()
    assert verify.content_hash(tmp_path / "loose.png") == verify.content_hash(tmp_path / "tight.png")
    assert verify.content_hash(chart) == verify.content_hash(tmp_path / "tight.png")
    assert verify.content_hash(chart)[0] == verify.PIXELS


def test_control_one_changed_pixel_changes_a_charts_hash(tmp_path):
    """Control that must fail: the picture differs by one pixel."""
    verify = load_verify()
    chart = ROOT / "charts" / "stage3_reconciliation.png"
    with Image.open(chart) as image:
        altered = image.convert("RGBA")
        altered.putpixel((5, 5), (255, 0, 0, 255))
        altered.save(tmp_path / "altered.png")
    assert verify.content_hash(tmp_path / "altered.png") != verify.content_hash(chart)


def test_control_a_changed_missing_or_new_file_is_reported(tmp_path):
    """Control that must fail: a table edited, a table deleted, a file added."""
    verify = load_verify()
    for name in ("data", "charts", "docs"):
        (tmp_path / name).mkdir()
    (tmp_path / "docs" / "sources.md").write_text("sources\n")
    (tmp_path / "docs" / "figures.md").write_text("figures\n")
    (tmp_path / "data" / "kept.csv").write_text("a,b\n1,2\n")
    (tmp_path / "data" / "edited.csv").write_text("a,b\n1,2\n")
    (tmp_path / "data" / "deleted.csv").write_text("a,b\n1,2\n")
    (tmp_path / "data" / ".DS_Store").write_text("litter")
    shutil.copy(ROOT / "charts" / "stage3_reconciliation.png", tmp_path / "charts" / "chart.png")
    listed = verify.current(tmp_path)
    assert "data/.DS_Store" not in listed and len(listed) == 6
    assert verify.compare(listed, verify.current(tmp_path)) == []

    (tmp_path / "data" / "edited.csv").write_text("a,b\n1,3\n")
    (tmp_path / "data" / "deleted.csv").unlink()
    (tmp_path / "data" / "added.csv").write_text("a\n1\n")
    assert verify.compare(listed, verify.current(tmp_path)) == [
        "changed  data/edited.csv", "missing  data/deleted.csv", "new      data/added.csv"]


def test_the_list_round_trips_through_its_file(tmp_path):
    verify = load_verify()
    hashes = {"data/a.csv": (verify.BYTES, "0" * 64), "charts/b.png": (verify.PIXELS, "f" * 64)}
    verify.write_list(hashes, tmp_path / "list.csv")
    assert verify.read_list(tmp_path / "list.csv") == hashes


def test_verify_does_not_use_git():
    source = (ROOT / "scripts" / "verify_outputs.py").read_text()
    assert "subprocess" not in source and "import git" not in source


def test_the_committed_list_covers_the_cache_the_tables_the_charts_and_the_documents():
    verify = load_verify()
    listed = verify.read_list()
    assert {"docs/sources.md", "docs/figures.md", "data/raw/manifest.json"} <= set(listed)
    charts = [name for name in listed if name.startswith("charts/")]
    assert charts and all(listed[name][0] == verify.PIXELS for name in charts)
    assert all(kind == verify.BYTES for name, (kind, _) in listed.items() if not name.endswith(".png"))
    assert sum(name.startswith("data/derived/") for name in listed) >= 50
    assert sum(name.startswith("data/raw/") and name.endswith(".json.gz") for name in listed) >= 40


# --- How different a chart is, when it differs -------------------------------------------

def _two_charts(tmp_path, changes):
    """The committed chart, and a copy with the given pixels changed: {(x, y): rgba}."""
    chart = ROOT / "charts" / "stage3_reconciliation.png"
    with Image.open(chart) as image:
        committed = image.convert("RGBA")
    rebuilt = committed.copy()
    for xy, colour in changes.items():
        rebuilt.putpixel(xy, colour)
    committed.save(tmp_path / "committed.png")
    rebuilt.save(tmp_path / "rebuilt.png")
    return committed, tmp_path / "committed.png", tmp_path / "rebuilt.png"


def test_a_differing_chart_is_measured_in_pixels_size_and_place(tmp_path):
    verify = load_verify()
    committed, a, b = _two_charts(tmp_path, {})
    r, g, bl, al = committed.getpixel((40, 30))
    # Three pixels: one a single level off in one channel, one three levels off, one far off.
    step = lambda v, d: v - d if v >= d else v + d
    changes = {(40, 30): (step(r, 1), g, bl, al), (41, 30): (r, step(g, 3), bl, al), (200, 90): (0, 255, 0, 255)}
    committed, a, b = _two_charts(tmp_path, changes)
    far = max(abs(x - y) for x, y in zip(committed.getpixel((200, 90)), (0, 255, 0, 255)))
    difference = verify.chart_difference(a, b)
    assert difference == {"pixels": committed.width * committed.height, "differing_pixels": 3,
                          "largest_difference": far, "box": (40, 30, 201, 91)}
    text = verify.describe(difference)
    assert text.startswith(f"3 of {committed.width * committed.height:,} pixels differ")
    assert f"largest difference {far} of 255" in text and "within x 40 to 200, y 30 to 90" in text


def test_one_level_in_one_pixel_is_counted_and_never_passed_over(tmp_path):
    """The smallest difference there can be is reported as a difference. Nothing is tolerated."""
    verify = load_verify()
    committed, a, b = _two_charts(tmp_path, {})
    r, g, bl, al = committed.getpixel((7, 7))
    committed, a, b = _two_charts(tmp_path, {(7, 7): (r - 1 if r else 1, g, bl, al)})
    difference = verify.chart_difference(a, b)
    assert (difference["differing_pixels"], difference["largest_difference"], difference["box"]) == (1, 1, (7, 7, 8, 8))
    assert verify.content_hash(a) != verify.content_hash(b)
    assert verify.chart_difference(a, a)["differing_pixels"] == 0 and verify.describe(verify.chart_difference(a, a)) == "no pixel differs"


def test_a_chart_of_another_size_is_reported_as_such(tmp_path):
    verify = load_verify()
    committed, a, b = _two_charts(tmp_path, {})
    committed.crop((0, 0, committed.width - 10, committed.height)).save(b)
    text = verify.describe(verify.chart_difference(a, b))
    assert text == (f"the size changed: {committed.width} x {committed.height} pixels as committed, "
                    f"{committed.width - 10} x {committed.height} rebuilt")


def _small_tree(tmp_path):
    for name in ("data", "charts", "docs"):
        (tmp_path / name).mkdir()
    (tmp_path / "docs" / "sources.md").write_text("sources\n")
    (tmp_path / "docs" / "figures.md").write_text("figures\n")
    (tmp_path / "data" / "table.csv").write_text("a,b\n1,2\n")
    for name in ("one.png", "two.png"):
        shutil.copy(ROOT / "charts" / "stage3_reconciliation.png", tmp_path / "charts" / name)


def test_verify_keeps_the_committed_charts_and_measures_against_them(tmp_path):
    """The whole path: keep the charts before a rebuild, change one pixel in one chart and one
    table, and read the report."""
    verify = load_verify()
    _small_tree(tmp_path)
    listed, kept = verify.current(tmp_path), tmp_path / ".verify" / "charts_as_committed"
    assert verify.keep_charts(tmp_path, kept, listed) == ["charts/one.png", "charts/two.png"]

    with Image.open(tmp_path / "charts" / "two.png") as image:
        rebuilt = image.convert("RGBA")
    r, g, b, a = rebuilt.getpixel((12, 34))
    rebuilt.putpixel((12, 34), (r, g, b - 2 if b >= 2 else b + 2, a))
    rebuilt.save(tmp_path / "charts" / "two.png")
    (tmp_path / "data" / "table.csv").write_text("a,b\n1,3\n")

    problems = verify.compare(listed, verify.current(tmp_path))
    assert problems == ["changed  charts/two.png", "changed  data/table.csv"]
    lines = verify.measure(problems, tmp_path, kept, listed)
    assert lines[0] == "changed  charts/two.png" and lines[2] == "changed  data/table.csv" and len(lines) == 3
    assert lines[1].strip() == (f"1 of {rebuilt.width * rebuilt.height:,} pixels differ (0.0001%); largest "
                                "difference 2 of 255 in a color channel; all of them within x 12 to 12, y 34 to 34")


def test_a_kept_copy_that_is_not_the_committed_chart_is_not_used(tmp_path):
    """A chart already changed before the rebuild is not kept, and a kept copy that no longer
    matches the list is not measured against: the report says so and does not guess."""
    verify = load_verify()
    _small_tree(tmp_path)
    listed, kept = verify.current(tmp_path), tmp_path / ".verify" / "charts_as_committed"
    with Image.open(tmp_path / "charts" / "two.png") as image:
        changed = image.convert("RGBA")
    changed.putpixel((1, 1), (9, 9, 9, 255))
    changed.save(tmp_path / "charts" / "two.png")
    assert verify.keep_charts(tmp_path, kept, listed) == ["charts/one.png"]
    lines = verify.measure(["changed  charts/two.png"], tmp_path, kept, listed)
    assert "not measured" in lines[1]
    changed.save(kept / "charts" / "one.png")                     # tamper with a kept copy
    assert "not measured" in verify.measure(["changed  charts/one.png"], tmp_path, kept, listed)[1]


def test_make_verify_keeps_the_charts_before_it_rebuilds():
    recipe = (ROOT / "Makefile").read_text().split("\nverify:")[1].split("\n\n")[0]
    steps = [line.strip() for line in recipe.splitlines()[1:]]
    assert steps == ["$(PY) scripts/verify_outputs.py --keep-charts", "$(MAKE) all", "$(PY) scripts/verify_outputs.py"]
    assert ".verify/" in (ROOT / ".gitignore").read_text()
    assert not any(str(load_verify().KEPT.relative_to(ROOT)).startswith(name) for name in load_verify().WATCHED)
