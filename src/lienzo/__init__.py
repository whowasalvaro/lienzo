"""Lienzo: Layered, Iterative ENgine, from Zero to Output. Charts, maps, scientific figures, diagrams and illustrations,
with review rounds; a style pack (`lienzo.pack`) and projects (`lienzo.projects`) beside the core.

The workspace: the folder that holds `config/`, `packs/`, `projects/`, `out/` and `review/`. It is the
folder the environment variable `LIENZO_WORKSPACE` names; else the nearest folder, from the current one upwards, with
a `config/workspace.yaml` (as git finds a repository); else the current folder. `REPO_ROOT` is that folder (the name
is kept for the code that reads it)."""

import os
from pathlib import Path

import yaml

__version__ = "0.1.18"
CORE = Path(__file__).resolve().parent


def _workspace() -> Path:
    if os.environ.get("LIENZO_WORKSPACE"):
        return Path(os.environ["LIENZO_WORKSPACE"]).resolve()
    here = Path.cwd().resolve()
    return next((d for d in (here, *here.parents) if (d / "config" / "workspace.yaml").is_file()), here)


REPO_ROOT = _workspace()
WORKSPACE_ROOT = REPO_ROOT
WORKSPACE_FILE = REPO_ROOT / "config" / "workspace.yaml"


def setting(key: str, default=None):
    """One setting of the workspace file `config/workspace.yaml` (pack, default_project, repository, svg_hashsalt…)."""
    if not WORKSPACE_FILE.exists():
        return default
    value = (yaml.safe_load(WORKSPACE_FILE.read_text(encoding="utf-8")) or {}).get(key)
    return default if value is None else value


def data_table(fig, name: str, frame) -> None:
    """Hand the core a table (a polars data frame) too large to draw, behind what the figure shows: the build writes it
    beside the images as `<figure id>-<name>.csv`, with its hash in the sidecar."""
    fig._lienzo_tables = {**(getattr(fig, "_lienzo_tables", None) or {}), name: frame}


def caption_numbers(fig, numbers: dict) -> None:
    """Hand the core the numbers a figure's caption states: {key: formatted text}. They fill the caption's `{{key}}`
    placeholders and are kept in the sidecar's `numbers`. Several calls add up; a later value of a key wins."""
    fig._lienzo_numbers = {**(getattr(fig, "_lienzo_numbers", None) or {}), **dict(numbers)}
