"""Projects: `projects/<work>/` of the workspace, one per work, apart from the core and from any style.

A project holds its figures (`figures/<work>-<topic>.yaml` and `.py`), its data pins (`inputs.yaml`), its own code
(e.g. coverage rules) and the hooks the core calls for it, in the project's `__init__.py`:

    uses_release(spec) -> bool       the figure reads the project's data release (revision labels)
    prepare_input(name, data)        a run's switches applied to a loaded input (default: unchanged)
    unfiltered(names) -> list        inputs a switch could not reach (a note on the figure)
    number(spec) -> int | None       the figure's number on the review page (None: not on the page)
    column_version(label)            an outside image of a figure (e.g. a coauthor's build) as a review version
    stable(spec) -> (prefix, n)      the stable image of a numbered figure (config/latest.yaml)
    caption_numbers(numbers, spec, fig) -> dict   numbers its captions may cite (e.g. a switch in words)
    UNFILTERED_NOTE                  the note on a figure whose precomputed layer a switch cannot reach
    version_file_name(vid) -> str | None   the static page's image name of an outside version
    OUTSIDE_VERSIONS                 prefixes of outside version ids, which `map_round` leaves as they are

and `project.yaml` (e.g. `comments`: the folder, relative to the root, where review rounds are filed).
Projects import as `lienzo.projects.<work>`; a project may use another's code.
"""

from __future__ import annotations

from importlib import import_module
from pathlib import Path

import yaml

from lienzo import REPO_ROOT, setting

ROOT = REPO_ROOT / "projects"
__path__ = [str(ROOT)]


def folder(work: str) -> Path:
    """The folder of a work's figure specs and modules."""
    return ROOT / work / "figures"


def names() -> list[str]:
    return sorted(p.parent.name for p in ROOT.glob("*/figures"))


def module(work: str):
    """The project's package (its hooks), or None for a folder without one."""
    if not (ROOT / work / "__init__.py").exists():
        return None
    return import_module(f"{__name__}.{work}")


def hook(work: str, name: str, default=None):
    """The project's hook `name`, or `default` when the project has none."""
    mod = module(work)
    return getattr(mod, name, default) if mod is not None else default


def config(work: str) -> dict:
    p = ROOT / work / "project.yaml"
    return (yaml.safe_load(p.read_text(encoding="utf-8")) or {}) if p.exists() else {}


def default() -> str | None:
    """The workspace's default project (`default_project` in config/workspace.yaml)."""
    return setting("default_project")


def review_work(work: str | None = None) -> str:
    """The work a review page is for: `work`, else the workspace's default project, else (a workspace with no project
    yet, such as a new pack's) the pack's name."""
    from lienzo import pack
    return work or default() or pack.NAME or "lienzo"
