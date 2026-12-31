"""Charts must be the same picture on any machine: nothing drawn may depend on the last
bits of a coordinate."""
import hashlib
import re

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from pipeline.common import leader  # noqa: E402
from pipeline.dol_api import ROOT  # noqa: E402

# The ends of the line under the Puerto Rico note on the stage 5 chart, in pixels, as it was
# first drawn with annotate(). Drawn that way, as a curve with its control point on the line,
# the picture changed when that point moved by about 1e-13 of a pixel: 20 different pictures
# in 400 tries on the author's machine. That experiment is
# not a test here, because how often it changes is itself a property of the machine.
START, END = (330.32823572665535, 317.2742886107415), (380.5827166996545, 295.39136109878456)


def _pictures(make, tries=60):
    """How many different pictures come out when a coordinate moves by a few units in the last place."""
    rng, seen = np.random.default_rng(1), set()
    for i in range(tries):
        steps = (0, 0) if i == 0 else rng.integers(-3, 4, 2)
        fig = plt.figure(figsize=(6, 4), dpi=100)
        make(fig, steps)
        fig.canvas.draw()
        seen.add(hashlib.sha256(np.asarray(fig.canvas.buffer_rgba()).tobytes()).hexdigest())
        plt.close(fig)
    return len(seen)


def _moved(point, steps):
    out = list(point)
    for i, step in enumerate(steps):
        for _ in range(abs(int(step))):
            out[i] = float(np.nextafter(out[i], out[i] + np.sign(step)))
    return tuple(out)


def test_a_leader_line_is_the_same_picture_whatever_the_last_bits():
    def straight(fig, steps):
        ax = fig.add_axes((0, 0, 1, 1))
        ax.set_xlim(0, 600)
        ax.set_ylim(0, 400)
        ax.axis("off")
        leader(ax, START, _moved(END, steps))
    assert _pictures(straight) == 1


def test_a_leader_line_has_two_points_and_leaves_the_axes_limits_alone():
    fig, ax = plt.subplots()
    ax.plot([2004, 2026], [0, 100])
    limits = (ax.get_xlim(), ax.get_ylim())
    leader(ax, (2030, 150), (2019, 50))               # starts outside the axes: the limits must not follow it
    line = ax.lines[-1]
    assert (ax.get_xlim(), ax.get_ylim()) == limits
    assert line.get_path().codes is None and len(line.get_path().vertices) == 2
    assert line.get_solid_capstyle() == "butt"
    plt.close(fig)


def test_no_chart_draws_a_line_with_annotate_or_any_arrow():
    """Every chart script: no arrowprops, no arrow patches, no curved connectors."""
    banned = re.compile(r"arrowprops|FancyArrow|ConnectionPatch|\.arrow\(|connectionstyle")
    for script in sorted((ROOT / "scripts").glob("*.py")):
        code = "\n".join(line.split("#")[0] for line in script.read_text().splitlines())
        assert not banned.search(code), script.name
    for name in ("stage5_trend.py", "stage6_findings.py"):
        assert "leader(" in (ROOT / "scripts" / name).read_text()
