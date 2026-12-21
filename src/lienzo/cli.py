"""Command line `lienzo`: lienzo list | lienzo build [ids] [--work W] [--out DIR] [--no-stamp] | lienzo check | lienzo sheet --work W |
lienzo contact --work W [--match TEXT] [--name NAME] | lienzo review [--round yy_mm_ddX] [--static DIR | --artifact DIR] |
lienzo record --work W --why TEXT | lienzo map-comments FOLDER | lienzo file-rounds DUMP COMMENTS | lienzo reference freeze|check FILE |
lienzo pack new NAME [--use] | lienzo demo"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from lienzo import export, inputs, latest, pack, projects, registry, spacing, style
from lienzo.kinds.marks import stamp_mark
from lienzo.style import checks


def build(spec: registry.Spec, out_root: Path | None = None, cache: dict | None = None,
          stamp: bool = True, inspect=None) -> list[Path]:
    """Build one figure. `cache` (name -> (data, fingerprint)) lets several figures share loaded inputs.
    stamp=False leaves out the spec's stamp (for final versions). `inspect(fig)` is called on the finished figure
    before it is saved (tests). A profile with a print box (`PRINT`) fails the build when any text is under its
    floor once the image is fitted to the profile's width and maximum height. A real build of a figure with a stable
    path (config/latest.yaml) also refreshes that image (lienzo.latest); it is then among the paths
    returned."""
    style.apply(spec.style)
    cache = {} if cache is None else cache
    data, prints = {}, {}
    prepare = projects.hook(spec.work, "prepare_input", lambda name, raw: raw)   # the project's data switches
    for name in spec.inputs:
        if name not in cache:
            cache[name] = inputs.load(name)
        raw, prints[name] = cache[name]
        data[name] = prepare(name, raw)
    fig = spec.build_function()(data, spec)
    tag = style.variant_tag(spec.style)
    from lienzo.kinds import signature
    if spec.stamp and stamp and not signature.bold():  # no «Internal draft» line on a bold figure
        stamp_mark(fig, spec.stamp + (f", {tag}" if tag else ""))
    left = projects.hook(spec.work, "unfiltered", lambda names: [])(spec.inputs)
    if left:  # a precomputed layer a data switch cannot reach: say so on the figure (the project's words)
        fig.text(0.01, 0.998, projects.hook(spec.work, "UNFILTERED_NOTE", UNFILTERED_NOTE), ha="left",
                 va="top", fontsize=6, color=style.MUTED, fontstyle="italic", gid="tg-switch-note")
        fig._lienzo_unfilterable = left
    finish_text(fig)
    from lienzo.kinds import signature
    if signature.bold():  # type by role, set before the layout is frozen
        signature.retype(fig)
    freeze_layout(fig)
    spacing.fit_legend(fig)  # the one plot-to-legend gap
    if signature.bold():  # the top rule, the top gap above the highest ink
        signature.masthead(fig)
    prof = style._profile(spec.style)
    switches = getattr(prof, "SWITCHES", {}) if prof is not None else style.HOUSE_SWITCHES
    fig._lienzo_switches = {k: style.switch(k, spec.style) for k in switches} or None
    # The required checks (type size at print size, colour vision, contrast of the keys): a failure stops the
    # figure unless the pack lists it for this figure (`check_exceptions`); warnings never do.
    box = getattr(prof, "PRINT", None) or checks.PRINT_DEFAULT
    width = (prof.WIDTH_MM if prof is not None else style.WIDTH_MM)[spec.width]
    results = checks.figure(fig, width_mm=width, max_height_mm=box["max_height_mm"], floor_pt=box["floor_pt"],
                            pad_in=export.PAD_IN, floors=pack.check_floors())
    variant = style.variant_name(spec.style)
    failed = checks.failures(results, lambda c: pack.excused(spec.id, variant, c.name, c.detail))
    fig._lienzo_checks = [{"check": c.name, "state": c.state, "level": c.level, "detail": c.detail} for c in results]
    fig._lienzo_variant = variant
    if failed:                                # a figure that stops is closed, so failed builds hold no memory
        import matplotlib.pyplot as plt
        plt.close(fig)
    if any(c.name == "minimum type size" for c in failed):
        raise PrintSizeError(f"{spec.id} ({variant}): text under {box['floor_pt']} pt at print size: "
                             f"{next(c.detail for c in failed if c.name == 'minimum type size')}")
    if failed:
        raise CheckError(f"{spec.id} ({variant}): required check failed (not excused for this variant and value): "
                         + "; ".join(f"{c.name}: {c.detail}" for c in failed))
    if inspect is not None:
        inspect(fig)
    written = export.save(fig, spec, prints, out_root)
    if out_root is None:  # the sidecar names the revision the image is (unchanged image: the same revision)
        _mark_revision(spec, written)
    stable = latest.refresh(spec, written, prints, out_root)
    return written + ([stable] if stable else [])


UNFILTERED_NOTE = "a precomputed layer is not filtered by this run's switches (caption)"


def _mark_revision(spec: registry.Spec, written: list[Path]) -> None:
    import json

    from lienzo import revisions
    png = next((p for p in written if p.suffix == ".png"), None)
    side = next((p for p in written if p.suffix == ".json"), None)
    revs = revisions.load().get(spec.id, [])
    if png is None or side is None or not revs or revs[-1]["image"] != revisions.signature(png):
        return
    d = json.loads(side.read_text(encoding="utf-8"))
    d["revision"] = {"rev": revs[-1]["rev"], "label": revisions.label(revs[-1]), "engine": revs[-1]["engine"]}
    side.write_text(json.dumps(d, indent=1), encoding="utf-8")


def freeze_layout(fig, digits: int = 6) -> None:
    """Lay the figure out as its PNG is saved and fix every axes there, rounded to 1e-6 of the figure.
    The constrained layout is run again by every save, in that save's context (dpi, tight box), so PNG, SVG and
    PDF each got a slightly different layout; and the solver's last digits change from run to run (its internal
    order follows memory addresses), so a rebuild gave another image. Frozen, the three formats share the PNG's
    layout, the same on every build."""
    import io
    eng = fig.get_layout_engine()
    if eng is None or not eng.get():
        return
    fig.savefig(io.BytesIO(), format="png", bbox_inches="tight", pad_inches=export.PAD_IN)
    for ax in fig.axes:
        ax.set_position([round(v, digits) for v in ax.get_position(original=True).bounds], which="original")
    fig.set_layout_engine("none")


OTHER = re.compile(r"^Other \(\d+\)$")


def finish_text(fig) -> None:
    """Every text of the finished figure through the profile's vocabulary (glossary; journal style)."""
    import matplotlib.text as mtext
    from matplotlib.ticker import FixedFormatter
    fig.canvas.draw()  # tick labels exist only once drawn; fixed ones are rewritten from their formatter
    for ax in fig.axes:
        for axis in (ax.xaxis, ax.yaxis):
            f = axis.get_major_formatter()
            if isinstance(f, FixedFormatter):
                f.seq = [style.figure_text(str(x)) for x in f.seq]
                continue
            labs = [t.get_text() for t in axis.get_ticklabels()]
            new = [style.figure_text(x) for x in labs]
            if new != labs and type(f).__name__ == "FuncFormatter":
                axis.set_ticks(axis.get_ticklocs(), new)
    for t in fig.findobj(mtext.Text):
        txt = t.get_text()
        if txt:
            new = style.figure_text(txt)
            if new != txt:
                t.set_text(new)
            if OTHER.match(new):  # a grouped row or key «Other (n)» is always in italics
                t.set_fontstyle("italic")


class PrintSizeError(ValueError):
    pass


class CheckError(ValueError):
    """A required check failed on a built figure."""


def check(specs: list[registry.Spec]) -> int:
    """Validate specs and every pinned input. A missing file is reported; a hash mismatch, an unknown input or
    a spec naming an unpinned input is an error (exit 1)."""
    errors = 0
    print(f"{len(specs)} spec(s) valid")
    pinned = inputs.manifest()
    for s in specs:
        for name in s.inputs:
            if name not in pinned:
                print(f"ERROR  {s.id}: input '{name}' is not pinned")
                errors += 1
    states = inputs.check()
    for st in states:
        tag = {"ok": "ok", "synthetic": "ok", "missing": "MISSING", "mismatch": "ERROR"}.get(st.state, "ERROR")
        print(f"{tag:8} {st.name:32} {st.detail}")
        errors += tag == "ERROR"
    users = {n: [s.id for s in specs if n in s.inputs] for n in pinned}
    for st in states:
        if st.state == "missing" and users[st.name]:
            print(f"         {st.name} is needed by: {', '.join(users[st.name])}")
    return 1 if errors else 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="lienzo", description=__doc__)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("list")
    b = sub.add_parser("build")
    b.add_argument("ids", nargs="*")
    b.add_argument("--work")
    b.add_argument("--out", type=Path, help="write here instead of the spec's destination")
    b.add_argument("--no-stamp", action="store_true", help="leave out the specs' stamps (e.g. internal draft)")
    b.add_argument("--set", action="append", default=[], metavar="KEY=VALUE",
                   help="a switch of the figure's style profile for this run; output goes to a variant folder")
    sub.add_parser("check")
    rc = sub.add_parser("record", help="record a revision (r1, r2, …) of every figure whose built image changed")
    rc.add_argument("--work", required=True)
    rc.add_argument("--why", required=True, help="one line: the review round or rule behind the change")
    mc = sub.add_parser("map-comments", help="copy comment rounds with engine tags mapped to revisions")
    mc.add_argument("folder", type=Path, help="the comments folder; copies go to <folder>/mapped/")
    sh = sub.add_parser("sheet", help="before/after sheet of a work (images to compare in paths.local.yaml)")
    sh.add_argument("--work", required=True)
    sh.add_argument("--out", type=Path)
    rv = sub.add_parser("review", help="local review page (127.0.0.1): every version of each figure, saved feedback")
    rv.add_argument("--work", help="one project's page; default: the combined page of every review category "
                                   "(--static, --artifact) or the workspace's default project (the local server)")
    rv.add_argument("--round", help="yy_mm_dd plus a letter; default: the open round, else a new round of today")
    rv.add_argument("--port", type=int, default=0)
    rv.add_argument("--no-browser", action="store_true")
    rv.add_argument("--static", type=Path, metavar="DIR",
                    help="write the page as a folder that opens with a double click (no server); comments/ is never touched")
    rv.add_argument("--artifact", type=Path, metavar="DIR",
                    help="write the phone page as DIR/index.html and its images, for a private Claude artifact")
    fr = sub.add_parser("file-rounds", help="file the rounds read from the phone page's db in COMMENTS")
    fr.add_argument("dump", type=Path, help="a text file with db_list's lines for the collection `sent`")
    fr.add_argument("comments", type=Path, help="the review page's comments/ folder")
    ct = sub.add_parser("contact", help="contact sheet (PDF) of built figures whose manuscript starts with --match")
    ct.add_argument("--work", required=True)
    ct.add_argument("--match", default="proposal")
    ct.add_argument("--name", default="new_figures")
    ct.add_argument("--out", type=Path)
    rf = sub.add_parser("reference", help="freeze or check the reference images of a reorganisation")
    rf.add_argument("action", choices=("freeze", "check"))
    rf.add_argument("file", type=Path)
    rf.add_argument("--work", action="append", default=[], help="works to freeze (repeatable; default: every project)")
    rf.add_argument("--variant", action="append", default=[], metavar="KEY=VALUE[,KEY=VALUE]",
                    help="a variant besides the defaults (repeatable)")
    pk = sub.add_parser("pack", help="style packs")
    pks = pk.add_subparsers(dest="action", required=True)
    pn = pks.add_parser("new", help="a blank pack: pack.yaml, an empty rules.md, a Custom with every role greyscale")
    pn.add_argument("name")
    pn.add_argument("--use", action="store_true", help="make it the pack in force (config/workspace.yaml)")
    sub.add_parser("demo", help="copy the demo project (two figures on synthetic data) into projects/demo/")
    a = ap.parse_args(argv)
    if a.cmd == "demo":
        from lienzo import scaffold
        print(scaffold.new_demo())
        return 0
    if a.cmd == "pack":
        from lienzo import scaffold
        print(scaffold.new_pack(a.name, use=a.use))
        return 0
    if a.cmd == "reference":
        from lienzo import reference
        if a.action == "freeze":
            variants = [{}] + [dict(kv.split("=", 1) for kv in v.split(",")) for v in a.variant]
            ref = reference.freeze(a.file, a.work, variants)
            for n, v in ref["variants"].items():
                print(f"{n}: {len(v['images'])} image(s)")
            return 0
        diff = reference.compare(a.file)
        for n, ids in diff.items():
            print(f"{n}: {'identical' if not ids else 'DIFFERS ' + ', '.join(ids)}")
        return 1 if any(diff.values()) else 0
    if a.cmd == "review" and a.artifact:
        from lienzo.review import artifact
        r = artifact.build(a.artifact, a.work, a.round)
        print(f"{r['page']}: {r['files']} files, {r['bytes'] / 1e6:.1f} MB")
        return 0
    if a.cmd == "file-rounds":
        from lienzo.review import artifact
        written = artifact.file_rounds(a.dump.read_text(encoding="utf-8"), a.comments)
        for f in written:
            print(f)
        print(f"{len(written)} file(s) written; mark each filed in the db")
        return 0
    if a.cmd == "review" and a.static:
        from lienzo.review import static
        print(static.build(a.static, a.work, a.round))
        return 0
    if a.cmd == "review":
        from lienzo.review import server
        server.serve(a.work or projects.default(), a.round, a.port, open_browser=not a.no_browser)
        return 0
    if a.cmd == "record":
        from lienzo import revisions
        new = revisions.record(a.work, a.why)
        for fid, rev in new:
            print(f"{rev:>4}  {fid}")
        print(f"{len(new)} new revision(s); index: {revisions.write_latest_index(a.work)}")
        return 0
    if a.cmd == "map-comments":
        import json

        from lienzo import revisions
        reg, dest = revisions.load(), a.folder / "mapped"
        dest.mkdir(exist_ok=True)
        for f in sorted(a.folder.glob("feedback-*-*.json")):
            mapped, left = revisions.map_round(json.loads(f.read_text(encoding="utf-8")), reg)
            (dest / f.name).write_text(json.dumps(mapped, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            print(f"{f.name}: mapped" + (f"; left as they were: {', '.join(left)}" if left else ""))
        return 0
    if a.cmd == "contact":
        from lienzo import sheet
        print(sheet.contact(a.work, a.match, a.name, a.out))
        return 0
    if a.cmd == "sheet":
        from lienzo import sheet
        print(sheet.build(a.work, a.out))
        return 0

    specs = registry.all_specs(getattr(a, "work", None))
    if a.cmd == "list":
        for s in specs:
            print(f"{s.id:45} {s.status:14} {s.output or 'out/' + s.work}")
        return 0
    if a.cmd == "check":
        return check(specs)
    style.set_switches(**dict(kv.split("=", 1) for kv in getattr(a, "set", [])))
    chosen = [s for s in specs if not a.ids or s.id in a.ids]
    unknown = set(a.ids) - {s.id for s in chosen}
    if unknown:
        print(f"unknown figure(s): {sorted(unknown)}", file=sys.stderr)
        return 1
    failed, cache = [], {}
    for s in chosen:
        try:
            for p in build(s, a.out, cache, stamp=not a.no_stamp):
                print(p)
        except (inputs.InputError, PrintSizeError, CheckError, export.MarginError, spacing.SpacingError) as e:
            print(f"NOT BUILT {s.id}: {e}", file=sys.stderr)
            failed.append(s.id)
    if failed:
        print(f"{len(failed)} figure(s) not built: {', '.join(failed)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
