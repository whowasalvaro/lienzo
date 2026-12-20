"""The review page as a folder that opens with a double click: no server, no command for the reviewer.

    <dest>/review.html                  the page of every review category, or <dest>/<work>-review.html, one work's;
                                        the manifest embedded as JSON (relative image paths); a rebuild removes the
                                        page's earlier names that the project lists (`OLD_PAGE_NAMES`)
    <dest>/figures/<figure>/<name>.png  copies of every image of the manifest, one folder per figure:
                                        <figure> is the figure id without the work prefix; <name> is `file_name`
                                        (a colour proposal's images among them, compare_variant_palette_<key>)
    <dest>/comments/                    the reviewers' JSON files (and the `palettes-*.json` the proposal tab wrote until
                                        0.1.12); a rebuild never touches it

Version ids (`r13`, a project's outside images, `compare-…`) stay what comments name; only the files are named by
the scheme: lower case, `_` only, no dots or version numbers. A rebuild removes only files its own previous run wrote
(listed in `.lienzo-static.json`), never others.

The page keeps drafts in the browser (localStorage).
Round files carry `format: 2` and `proposal_comments` (comments on a colour proposal, on each of its
palettes and on each colour, by position and hex); files without `format` load as they are and are never rewritten.
«Finish round…» downloads the round as a file through the browser, as `submitted`, and starts an empty round by the
rule of `round_for`; the reviewer's session files it in `comments/`. A page
that still holds comments saved inside it (an older `tg-comments` block) is not overwritten: they are filed first.
`figures/<figure>/example.js` holds the figure's engine SVG with its colours named by role (`review.examples`),
which the colour-proposal view redraws beside each palette with that proposal and the reviewer's proposed colours.
The manifest's `examples` list every main figure by the palette rows it paints (`rows`, `live`) and the marks of each
colour role (`roles`), from which the page says which colours a figure uses; `example.js` is
written only for a figure the page can redraw; for the rest the page shows the engine's build with the proposal, and in
Custom the newest default build, if its version says it was drawn in Custom (`palette`).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import stat
from datetime import date
from pathlib import Path

from lienzo import REPO_ROOT, pack, review, versions
from lienzo.review import palettes

PAGE = Path(__file__).with_name("page.html")
SLOT = '<script id="tg-data" type="application/json">null</script>'
EMBEDDED = re.compile(r'<script id="tg-comments" type="application/json">(.*?)</script>', re.S)   # , retired
COMBINED_NAME = "review.html"                 # the combined page of every review category (0.1.7)
HTML_NAME = "{work}-review.html"              # one work's page (0.1.7)
NAME = re.compile(r"^[a-z0-9]+(_[a-z0-9]+)*$")
LEFTOVERS = {"desktop.ini"}                    # what a sync client writes into a folder; removed with an emptied folder


def folder_name(fid: str, work: str) -> str:
    """`<work>-source_timeline` -> `source_timeline`."""
    return fid.removeprefix(f"{work}-")


def file_name(vid: str, folder: str, work: str | None = None) -> str:
    """A version's image name, without `.png` : `r3` -> `r03`; an outside image of the project, as its
    `version_file_name` hook says; `compare-<figure>-<what>` and `compare-variant_<tag>` -> `compare_<what>`,
    `compare_variant_<tag>`, version numbers dropped (`sankey_v0_5_0` -> `sankey`); `current` (a build not recorded)
    as is."""
    from lienzo import projects
    m = re.fullmatch(r"r(\d+)", vid)
    outside = projects.hook(work or projects.default(), "version_file_name", lambda v: None)(vid)
    if m:
        name = f"r{int(m.group(1)):02d}"
    elif outside:
        name = outside
    elif vid.startswith("compare-"):
        what = vid.removeprefix("compare-").removeprefix(f"{folder}-")
        what = re.sub(r"_?v\d+(_\d+)*$", "", what.lower().replace("-", "_").replace(".", "_"))
        name = "compare_" + what
    else:
        name = vid
    if not NAME.match(name):
        raise ValueError(f"version {vid!r} gives the file name {name!r}, outside the scheme")
    return name


WRITTEN = ".lienzo-{key}.json"                # in DEST: the files the last run of a command for a work wrote there
# (key «static-<work>» or «artifact-<work>»); lienzo 0.1.2 wrote one per command, «.lienzo-static.json»


def _manifest(dest: Path, key: str) -> Path:
    return dest / WRITTEN.format(key=key)


def written(dest: Path, key: str, legacy: str | None = None) -> set[str] | None:
    """The files (relative to `dest`) the last run for `key` recorded writing there, or None when it left no record.
    An older record without a work (`legacy`, lienzo 0.1.2) is never read as this work's: its files count as another
    record's, so they are protected, never pruned."""
    try:
        return set(json.loads(_manifest(dest, key).read_text(encoding="utf-8")).get("files", []))
    except (OSError, ValueError, AttributeError):
        return None


def record_written(dest: Path, key: str, files: set[str], legacy: str | None = None) -> None:
    """Record the files this run wrote; an older record (`legacy`) is left in place, still protecting its files."""
    _manifest(dest, key).write_text(json.dumps({"files": sorted(files)}, indent=0), encoding="utf-8")


def _others(dest: Path, key: str, legacy: str | None) -> set[str]:
    """Every file another record in `dest` lists (another work's page, the other command, an older record without a
    work): never removed."""
    out: set[str] = set()
    for p in dest.glob(WRITTEN.format(key="*")):
        if p.name != _manifest(dest, key).name:
            try:
                out |= set(json.loads(p.read_text(encoding="utf-8")).get("files", []))
            except (OSError, ValueError, AttributeError):
                pass
    return out


def prune(dest: Path, key: str, wanted: set[str], legacy: str | None = None,
          old_rule: tuple[str, ...] = ()) -> list[str]:
    """Remove the files the last run for `key` wrote that this run does not, never a file another manifest lists or
    any other file; then every folder of those files left with nothing but a sync client's leftovers. With no record of an
    earlier run nothing is removed: the files lienzo before 0.1.2 would have removed (`old_rule` glob patterns, not
    wanted, listed by no manifest) are returned, for a warning. Returns them (or [])."""
    before = written(dest, key, legacy)
    keep = wanted | _others(dest, key, legacy)
    if before is None:
        return sorted({rel for pat in old_rule for p in dest.glob(pat) if p.is_file()
                       and (rel := str(p.relative_to(dest)).replace("\\", "/")) not in keep})
    folders = set()
    for rel in before - keep:
        p = dest / rel
        if p.is_file():
            p.unlink()
            folders.add(p.parent)
    for d in sorted(folders, key=lambda d: len(d.parts), reverse=True):
        if not d.exists() or d == dest:
            continue
        rest = list(d.iterdir())
        if all(f.is_file() and f.name.lower() in LEFTOVERS for f in rest):
            for f in rest + [d]:               # Windows marks desktop.ini, and its folder, read-only
                os.chmod(f, stat.S_IWRITE)
            for f in rest:
                f.unlink()
            d.rmdir()
    return []


def warn_stale(dest: Path, stale: list[str]) -> None:
    """Tell the user which files an older lienzo would have removed: lienzo never guesses, the user decides."""
    if stale:
        import sys
        print(f"lienzo: no record of an earlier build in {dest}; lienzo before 0.1.2 would have removed these "
              f"{len(stale)} file(s), which this build does not use (remove them yourself if they are stale):\n  "
              + "\n  ".join(stale), file=sys.stderr)


def _status(p: Path) -> str:
    try:
        return json.loads(p.read_text(encoding="utf-8")).get("round_status", "in_progress")
    except (OSError, ValueError, AttributeError):
        return "in_progress"                   # unreadable: treat as open, so a rebuild never hides it


def _no_embedded(page: Path) -> None:
    """Refuse to rebuild over comments saved inside the page (the block, retired): file them first."""
    m = EMBEDDED.search(page.read_text(encoding="utf-8")) if page.exists() else None
    if m and m.group(1).strip() not in ("", "null"):
        data = json.loads(m.group(1).replace("<\\/", "</"))
        if data.get("rounds") or data.get("choices"):
            raise RuntimeError(f"{page.name} still holds comments saved in the page: file them in comments/ first")


def round_for(comments: Path, today: date | None = None) -> str:
    """The round to build. A round stays open until a reviewer finishes it («Finish round…»): the latest round with a
    comment file not `submitted` is reused, so a rebuild never hides comments already saved, unless a later
    round was submitted (the reviewer moved on). Otherwise a new round of today: yy_mm_dd plus the next
    free letter, never before a round already submitted today."""
    files = sorted(comments.glob("feedback-*-*.json")) if comments.exists() else []
    rounds = {p: p.name.split("-")[1] for p in files if review.ROUND.match(p.name.split("-")[1])}
    done = max((r for p, r in rounds.items() if _status(p) == "submitted"), default="")
    open_rounds = {r for p, r in rounds.items() if _status(p) != "submitted" and r > done}
    if open_rounds:
        return max(open_rounds)
    d = (today or date.today()).strftime("%y_%m_%d")
    used = {p.name.split("-")[1] for p in comments.glob(f"feedback-{d}*-*.json")} if comments.exists() else set()
    r = review.next_round(d, used)
    while r <= done:                          # never a letter before a round already saved today
        used.add(r)
        r = review.next_round(d, used)
    return r


def _write(target: Path, data: bytes) -> None:
    """Write only when the bytes change (a synced folder then uploads only what changed)."""
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists() or target.stat().st_size != len(data) or target.read_bytes() != data:
        target.write_bytes(data)


def payload(work: str | None, round_name: str, out_root: Path | None = None
            ) -> tuple[dict, dict[str, Path], dict[str, str]]:
    """What the page embeds and the files it names: (data, images {relative path: source PNG}, scripts {relative
    path: body}). Shared by this folder and by the private artifact (`review.artifact`). `work` None (or
    `categories.ALL`): the combined page, every review category as a section, each figure's folder its full id."""
    from lienzo.review import categories
    if not review.ROUND.match(round_name):
        raise ValueError("round must be yy_mm_dd plus a letter, e.g. 26_12_06a")
    combined = work in (None, categories.ALL)
    man = review.manifest_all(out_root) if combined else review.manifest(work, out_root)
    work = categories.ALL if combined else work
    folder_of = (lambda fid: fid) if combined else (lambda fid: folder_name(fid, work))
    work_of = {f["id"]: f.get("work", work) for f in man["figures"]}
    public = {"work": work, "round": round_name, "built": date.today().isoformat(), "engine": versions.current(),
              "figures": []}
    if combined:
        public["label"], public["categories"] = man["title"], man["categories"]
        public["works"] = list(dict.fromkeys(work_of.values()))   # the projects whose own pages it replaces
    images, scripts = {}, {}
    for f in man["figures"]:
        vs, folder, names = [], folder_of(f["id"]), {}
        for v in f["versions"]:
            name = file_name(v["id"], folder, work_of[f["id"]])
            if name in names:
                raise ValueError(f"{f['id']}: versions {names[name]!r} and {v['id']!r} both give {name}.png")
            names[name] = v["id"]
            rel = f"figures/{folder}/{name}.png"
            images[rel] = Path(v["path"])
            vs.append({"id": v["id"], "label": v["label"], "url": rel, **({"aliases": v["aliases"]} if v.get("aliases") else {}),
                       **({k: v[k] for k in ("title", "palette") if v.get(k)})})
        public["figures"].append({**{x: f[x] for x in ("id", "title", "label", "kind", "short", "newest", "pub_caption")},
                                  **({"category": f["category"]} if combined else {}), "versions": vs})
    public["proposals"] = palettes.payload()   # the colour proposals, their figures among the versions
    public["proposal_sources"] = palettes.sources()
    public["custom_options"] = palettes.custom_options()   # Custom's own palettes (Regions, Highlights)
    public["custom"] = palettes.custom_payload()           # Custom, the default: its checks and changes
    public["grey"] = palettes.grey()                       # a Custom role with no palette chosen
    public["amount_l"] = list(palettes.amount_l())
    public["wada"] = palettes.wada()           # the colour editor's nearest named colours
    public["paint"] = palettes.paint()         # the pack's map from a figure's colour roles to palette rows
    public["examples"] = {}                    # each figure's role-tagged SVG, the live example of a palette
    ex_mod = pack.optional("examples")         # the pack's module that tags them, if it has one
    built = {}
    for w in dict.fromkeys(work_of.values()) if ex_mod else ():
        built.update(ex_mod.build(out_root or REPO_ROOT / "out", w, [f for f, x in work_of.items() if x == w]))
    for fid, ex in built.items():
        public["examples"][fid] = {k: ex[k] for k in ("rows", "live", "roles") if k in ex}   # every figure, by the rows it paints
        if ex["svg"] is None:
            continue
        rel = f"figures/{folder_of(fid)}/example.js"
        scripts[rel] = f"(window.TG_EX = window.TG_EX || {{}})[{json.dumps(fid)}] = {json.dumps(ex['svg'])};\n"
        public["examples"][fid] |= {"url": rel, "bytes": len(scripts[rel])}
    return public, images, scripts


def embed(public: dict) -> str:
    """Page.html with `public` in its data slot."""
    data = json.dumps(public, ensure_ascii=False, indent=None).replace("</", "<\\/")
    html = PAGE.read_text(encoding="utf-8")
    if html.count(SLOT) != 1:
        raise RuntimeError("page.html has no data slot")
    return html.replace(SLOT, f'<script id="tg-data" type="application/json">{data}</script>')


def build(dest: Path, work: str | None = None, round_name: str | None = None, out_root: Path | None = None) -> Path:
    """Write the folder; returns the page. Images are copied, never re-encoded. `work` None: the combined page of
    every review category (`review.html`); a work: that project's page (`<work>-review.html`)."""
    from lienzo import projects
    from lienzo.review import categories
    work = categories.ALL if work in (None, categories.ALL) else work
    dest = Path(dest).resolve()
    comments = dest / "comments"
    page = dest / (COMBINED_NAME if work == categories.ALL else HTML_NAME.format(work=work))
    _no_embedded(page)
    public, images, scripts = payload(work, round_name or round_for(comments), out_root)
    wanted = set()
    for rel, src in images.items():
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists() or target.stat().st_size != src.stat().st_size or target.read_bytes() != src.read_bytes():
            shutil.copyfile(src, target)
        wanted.add(target)
    for rel, body in scripts.items():
        target = dest / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists() or target.read_text(encoding="utf-8") != body:
            target.write_text(body, encoding="utf-8")
        wanted.add(target)
    rels = {str(p.relative_to(dest)).replace("\\", "/") for p in wanted} | {page.name}   # the page is never pruned
    key = f"static-{work}"
    warn_stale(dest, prune(dest, key, rels, legacy="static", old_rule=("figures/**/*.png", "figures/**/example.js")))
    comments.mkdir(parents=True, exist_ok=True)
    html = embed(public)
    _no_embedded(page)                        # again: nothing was saved into the page while the images were copied
    tmp = page.with_suffix(".tmp")
    tmp.write_text(html, encoding="utf-8")
    tmp.replace(page)
    record_written(dest, key, rels, legacy="static")
    for old in projects.hook(work, "OLD_PAGE_NAMES", ()):   # the page's earlier names, removed by a rebuild
        (dest / old.format(work=work)).unlink(missing_ok=True)
    return page
