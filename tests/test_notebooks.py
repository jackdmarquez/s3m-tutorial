"""The notebooks are valid, ship without outputs, and hold no token."""
import re
from pathlib import Path

import nbformat
import pytest

NOTEBOOKS = sorted((Path(__file__).resolve().parent.parent / "notebooks").glob("*.ipynb"))


def test_there_are_notebooks():
    assert len(NOTEBOOKS) >= 8


@pytest.mark.parametrize("path", NOTEBOOKS, ids=lambda p: p.name)
def test_notebook_is_clean(path):
    nb = nbformat.read(path, 4)
    nbformat.validate(nb)
    for cell in nb.cells:
        if cell.cell_type == "code":
            assert not cell.outputs, "outputs must be cleared before committing"
            assert cell.execution_count is None
        # nothing that looks like a pasted token: a long unbroken run of letters and digits
        assert not re.search(r"[A-Za-z0-9_\-]{40,}", cell.source), "a long secret-looking string"


@pytest.mark.parametrize("path", NOTEBOOKS, ids=lambda p: p.name)
def test_dangerous_switches_start_off(path):
    text = "\n".join(c.source for c in nbformat.read(path, 4).cells if c.cell_type == "code")
    for switch in ("YES", "CONFIRM", "DELETE_CLUSTER", "REMOVE_FILES", "CANCEL", "STORE"):
        assert not re.search(rf"^{switch}\s*=\s*True", text, re.M), f"{switch} must start as False"
