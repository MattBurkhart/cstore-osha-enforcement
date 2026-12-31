"""The continuous-integration workflow: what it runs, and what it must not have."""
import re

from pipeline.dol_api import ROOT

WORKFLOW = (ROOT / ".github" / "workflows" / "verify.yml").read_text()
# Comments say what the workflow leaves out; the rules below are about what it does.
CODE = "\n".join(line.split("  #")[0] for line in WORKFLOW.splitlines() if not line.lstrip().startswith("#"))


def test_it_runs_make_verify_on_linux_with_python_3_12_on_every_push_and_pull_request():
    assert re.search(r"^on:\n  push:\n  pull_request:\n", CODE, flags=re.M)
    assert "runs-on: ubuntu-24.04" in CODE
    assert 'python-version: "3.12"' in CODE
    runs = re.findall(r"^\s+run: (.+)$", CODE, flags=re.M)
    assert runs == ["make verify PYTHON=python"]


def test_it_has_no_secrets_and_no_key():
    assert "secrets" not in CODE and "DOL_API_KEY" not in CODE and "env:" not in CODE
    assert "permissions:\n  contents: read" in CODE
    assert "persist-credentials: false" in CODE


def test_every_action_is_pinned_to_a_full_commit_hash():
    """A tag can be moved to other code; a commit hash cannot. The release is named beside it."""
    uses = re.findall(r"uses: (\S+)(.*)", WORKFLOW)
    assert [name.split("@")[0] for name, _ in uses] == ["actions/checkout", "actions/setup-python"]
    for name, comment in uses:
        assert re.fullmatch(r"[\w./-]+@[0-9a-f]{40}", name), name
        assert re.fullmatch(r"\s+# v\d+\.\d+\.\d+", comment), comment
