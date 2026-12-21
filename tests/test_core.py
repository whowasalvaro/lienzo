"""Lienzo's core on its own: a workspace with a blank pack and the demo project (conftest.py), and nothing else."""

from __future__ import annotations

import json
import re
import subprocess
import sys

import numpy as np
import polars as pl
import pytest

import lienzo
from lienzo import cli, inputs, pack, projects, proposals, registry, scaffold, versions
from lienzo.inputs import synthetic
from lienzo.measures import group_sum
from lienzo.review import palettes, static
from lienzo.style import checks, custom

from conftest import WORKSPACE

def _data(html: str) -> dict:
    m = re.search(r'<script id="tg-data" type="application/json">(.*?)</script>', html, re.S)
    return json.loads(m.group(1).replace("<\\/", "</"))


# --- workspace, pack, project ------------------------------------------------------------------------------------------

def test_the_workspace_is_the_one_named_and_holds_a_blank_pack_and_the_demo():
    assert lienzo.REPO_ROOT == WORKSPACE.resolve() and lienzo.setting("pack") == "blank"
    assert pack.NAME == "blank" and not pack.has_base() and pack.PROFILES == ()
    assert sorted(p.name for p in (WORKSPACE / "packs" / "blank").iterdir()) == ["custom.py", "pack.yaml", "rules.md"]
    assert projects.names() == ["demo"] and projects.default() == "demo"
    assert [s.id for s in registry.all_specs("demo")] == ["demo-coverage", "demo-series"]


def test_without_a_workspace_file_the_current_folder_is_the_workspace(tmp_path):
    code = "import lienzo, pathlib; print(lienzo.REPO_ROOT == pathlib.Path.cwd().resolve(), lienzo.setting('pack'))"
    env = {k: v for k, v in __import__("os").environ.items() if k != "LIENZO_WORKSPACE"}
    r = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True, cwd=tmp_path, env=env)
    assert r.stdout.split() == ["True", "None"], r.stderr
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "workspace.yaml").write_text("pack: x\n", encoding="utf-8")
    (tmp_path / "deeper").mkdir()
    code = "import lienzo; print(lienzo.REPO_ROOT.name, lienzo.setting('pack'))"
    r = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True, cwd=tmp_path / "deeper",
                       env=env)
    assert r.stdout.split() == [tmp_path.name, "x"], r.stderr


def test_a_blank_custom_is_greyscale_and_offers_published_palettes_only():
    own = pack.custom_palette()
    assert not any(own.chosen(r) for r in custom.BLANK_ROLES)
    assert all(h[1:3] == h[3:5] == h[5:7] for cols in own.roles().values() for h in cols)
    opts = palettes.custom_options()
    assert opts and {o["key"] for o in opts} <= set(proposals.PUBLISHED) and not any(o["default"] for o in opts)
    assert all(len(o["names"]) == len(o["colors"]) == len(o["subjects"]) for o in opts)
    c = custom.blank(custom.BLANK_ROLES, {"Categories": "Okabe-Ito", "Amount ramp": "cividis"})
    assert c.roles()["Categories"] == proposals.PUBLISHED["Okabe-Ito"][1][:7]
    assert c.roles()["Amount ramp"] == proposals.PUBLISHED["cividis"][1]
    with pytest.raises(ValueError):
        custom.blank(custom.BLANK_ROLES, {"Amount ramp": "Okabe-Ito"})    # a qualitative palette never fills a ramp


def test_the_public_library_holds_published_palettes_only():
    assert "Okabe-Ito" in proposals.PUBLISHED
    assert all(src in proposals.SOURCES for src, _ in proposals.PUBLISHED.values())
    assert set(proposals.SEQUENTIAL) <= set(proposals.PUBLISHED)
    assert not any(hasattr(proposals, n) for n in ("PROPOSALS", "ADAPTED", "OPTIONS", "ENGINE", "TUNED"))


def test_scaffold_refuses_bad_names_and_never_overwrites(tmp_path):
    (tmp_path / "config").mkdir()
    (tmp_path / "config" / "workspace.yaml").write_text("# head\npack: old   # why\ndefault_project: x\n",
                                                        encoding="utf-8")
    scaffold.set_workspace("pack", "new", tmp_path)
    assert (tmp_path / "config" / "workspace.yaml").read_text(encoding="utf-8") == \
        "# head\npack: new   # why\ndefault_project: x\n"
    with pytest.raises(ValueError):
        scaffold.new_pack("Bad Name", tmp_path)
    scaffold.new_pack("ok", tmp_path)
    with pytest.raises(FileExistsError):
        scaffold.new_pack("ok", tmp_path)
    scaffold.new_demo(tmp_path)
    with pytest.raises(FileExistsError):
        scaffold.new_demo(tmp_path)


def test_a_spec_must_live_in_its_project_folder(tmp_path):
    p = tmp_path / "other" / "figures" / "demo-x.yaml"
    p.parent.mkdir(parents=True)
    p.write_text("id: demo-x\nwork: demo\nstatus: idea\ntitle: t\nmessage: m\ncaption: c\ninputs: []\n", encoding="utf-8")
    p.with_suffix(".py").write_text("def build(data, spec): pass\n", encoding="utf-8")
    with pytest.raises(registry.SpecError, match="project"):
        registry.read(p)


# --- data ---------------------------------------------------------------------------------------------------------------

def test_the_generic_synthetic_input_and_unknown_ones():
    d, fp = inputs.load("synthetic_demo")
    assert fp == "synthetic:synthetic_demo" and d.columns == ["unit", "category", "year", "value"] and d.height > 1000
    assert inputs.check()[0].state == "synthetic"
    with pytest.raises(KeyError):
        synthetic.generate("synthetic_nothing")


def test_a_release_label_without_a_project_hook_is_the_release_id():
    assert inputs.data_label() is None and inputs.data_label("2026-01-02_x", "demo") == "2026-01-02_x"


def test_group_sum_does_not_depend_on_row_order():
    rng = np.random.default_rng(0)
    df = pl.DataFrame({"k": rng.integers(0, 5, 500), "v": rng.random(500) * 1e6})
    ref = group_sum(df, "k", "v")
    for seed in range(5):
        assert group_sum(df.sample(fraction=1.0, shuffle=True, seed=seed), "k", "v").equals(ref)


def test_colour_checks_are_computed():
    assert checks.delta_e("#336699", "#336699") == 0
    assert checks.delta_e("#000000", "#FFFFFF") > 90


# --- build and review ---------------------------------------------------------------------------------------------------

def test_the_demo_builds_with_its_synthetic_mark_and_a_review_page(tmp_path):
    out = tmp_path / "out"
    assert cli.main(["build", "--work", "demo", "--out", str(out)]) == 0
    for fid in ("demo-coverage", "demo-series"):
        for ext in ("png", "svg", "pdf", "md", "json"):
            assert (out / "demo" / f"{fid}.{ext}").exists()
        assert "SYNTHETIC DATA" in (out / "demo" / f"{fid}.svg").read_text(encoding="utf-8")
    assert cli.main(["build", "--work", "demo"]) == 0                  # into the workspace: the page shows them
    page = static.build(tmp_path / "page", "demo")
    html = page.read_text(encoding="utf-8")
    data = _data(html)
    assert [f["id"] for f in data["figures"]] == ["demo-coverage", "demo-series"]
    assert data["proposals"] == [] and data["paint"] == {} and data["examples"] == {}
    assert list(data["grey"]) == list(custom.BLANK_ROLES)


def test_versions():
    assert versions.to_pep440("2026.12.11a") == "2026.12.11.1" and versions.to_tag("2026.12.11.1") == "2026.12.11a"
    assert versions.current() == "v" + lienzo.__version__          # no version of the workspace's own


# --- agents ---------------------------------------------------------------------------------------------------------------

def test_agent_instructions_say_the_rules():
    text = (lienzo.CORE / "AGENTS.md").read_text(encoding="utf-8")
    for rule in ("rules.md", "Never fill data", "Never revise without the user's word", "No polling", "pack new"):
        assert rule in text


# --- 0.1.1: relative paths stay in the workspace; the artifact; time axes; month names ----------------------------------

def test_relative_paths_are_read_from_the_workspace_unless_a_root_is_set(tmp_path, monkeypatch):
    assert inputs.root() == WORKSPACE.resolve()
    assert inputs.root_path("figs") == WORKSPACE.resolve() / "figs"
    spec = registry.all_specs("demo")[0]
    from lienzo import export
    import dataclasses
    assert export.destination(dataclasses.replace(spec, output="figs")) == WORKSPACE.resolve() / "figs"
    monkeypatch.setattr(inputs, "local_paths", lambda: {"root": str(tmp_path)})
    assert inputs.root_path("figs") == tmp_path.resolve() / "figs"
    assert inputs.root_path(tmp_path / "abs") == tmp_path / "abs"


def test_the_phone_page_builds_for_a_project_without_a_project_yaml(tmp_path):
    from lienzo.review import artifact
    assert not (WORKSPACE / "projects" / "demo" / "project.yaml").exists()
    assert artifact.comments_folder("demo") == WORKSPACE.resolve() / "review" / "comments"
    assert cli.main(["build", "--work", "demo"]) == 0
    assert cli.main(["review", "--artifact", str(tmp_path / "art"), "--work", "demo"]) == 0
    html = (tmp_path / "art" / "index.html").read_text(encoding="utf-8")
    assert [f["id"] for f in _data(html)["figures"]] == ["demo-coverage", "demo-series"]


def test_a_time_axis_has_no_split_unless_the_pack_asks(monkeypatch):
    import matplotlib.pyplot as plt
    from lienzo.kinds import axes
    assert axes.SPLIT is None and axes.SPAN is None
    fig, ax = plt.subplots()
    ax.plot([1900, 1950, 2000], [1, 2, 3])
    axes.time_axis(ax)                                     # no span given: the data's
    assert ax.get_xlim() == (1899.5, 2000.5) and ax.get_xscale() == "linear" and not hasattr(ax, "_lienzo_seam")
    assert float(axes.compress(1990, 1900, 2000, ax=ax)) == 1990            # nothing moves without a split
    with pytest.raises(ValueError):
        axes.post_start(1900, 2000, ax=ax)
    plt.close(fig)
    monkeypatch.setattr(axes, "SPLIT", 1961)                # a pack's time_axis.split
    monkeypatch.setattr(axes, "BREAK", 1960.5)
    fig, ax = plt.subplots()
    axes.time_axis(ax, 1900, 2000)
    assert ax.get_xscale() == "function" and ax._lienzo_seam[0] > 1960.5
    assert float(axes.split(1990, 1900, 2000, ax=ax)) > 1990
    plt.close(fig)


def test_revision_labels_name_months_in_english_unless_the_pack_says(monkeypatch):
    from lienzo import revisions
    rev = {"rev": "r3", "date": "2026-12-11", "data": None}
    assert revisions.label(rev).startswith("r3 · 11 Dec")
    monkeypatch.setitem(pack.META, "months", ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct",
                                              "nov", "dic"])
    assert revisions.label(rev).startswith("r3 · 11 dic")


# --- 0.1.2: reference freeze defaults; review page reads `output:`; pruning only what a command wrote -------------------

def test_reference_freeze_takes_every_project_and_refuses_nothing(tmp_path):
    from lienzo import reference
    ref = reference.freeze(tmp_path / "ref.yaml", None, [{}])
    assert ref["works"] == ["demo"] and len(ref["variants"]["default"]["images"]) == 2
    assert reference.compare(tmp_path / "ref.yaml") == {"default": []}
    (tmp_path / "empty.yaml").write_text("works: []\nvariants: {default: {switches: {}, images: {}}}\n",
                                         encoding="utf-8")
    with pytest.raises(ValueError):
        reference.compare(tmp_path / "empty.yaml")
    with pytest.raises(ValueError):
        reference.freeze(tmp_path / "none.yaml", ["no_such_project"], [{}])


def test_the_review_page_finds_a_build_in_the_specs_own_output_folder(monkeypatch):
    import dataclasses
    import shutil
    from lienzo import review
    assert cli.main(["build", "--work", "demo"]) == 0
    spec = registry.all_specs("demo")[0]
    moved = dataclasses.replace(spec, output="figs_out")
    (WORKSPACE / "figs_out").mkdir(exist_ok=True)
    shutil.copyfile(WORKSPACE / "out" / "demo" / f"{spec.id}.png", WORKSPACE / "figs_out" / f"{spec.id}.png")
    monkeypatch.setattr(review.registry, "all_specs", lambda work=None: [moved])
    f = review.manifest("demo")["figures"][0]
    cur = next(v for v in f["versions"] if v["id"] == "current")
    assert cur["path"] == str(WORKSPACE.resolve() / "figs_out" / f"{spec.id}.png")


def test_review_folders_remove_only_what_they_wrote(tmp_path):
    from lienzo.review import artifact
    assert cli.main(["build", "--work", "demo"]) == 0
    dest = tmp_path / "page"
    (dest / "figures" / "coverage").mkdir(parents=True)
    foreign = [dest / "figures" / "coverage" / "mine.png", dest / "figures" / "other" / "mine.png",
               dest / "keep.webp", dest / "sub" / "example.js"]
    for p in foreign:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b"not lienzo's")
    static.build(dest, "demo")
    static.build(dest, "demo")
    (dest / "figures" / "gone").mkdir()
    (dest / "figures" / "gone" / "r01.png").write_bytes(b"x")              # as if an earlier run had written it
    static.record_written(dest, "static-demo", static.written(dest, "static-demo") | {"figures/gone/r01.png"})
    static.build(dest, "demo")
    assert not (dest / "figures" / "gone").exists()
    artifact.build(dest, "demo")
    artifact.build(dest, "demo")
    assert all(p.read_bytes() == b"not lienzo's" for p in foreign)
    assert (dest / "figures" / "coverage" / "current.png").exists() and (dest / "index.html").exists()


# --- 0.1.2: every build runs the required checks ------------------------------------------------------------------------

BAD_SPEC = """id: bad-{topic}
work: bad
status: draft
title: t
message: m
caption: c
inputs: []
output: null
width: two_column
height_mm: 40
"""
BAD_FIGURES = {
    "reds": "ax.bar([0, 1], [1, 2], color=['#D62728', '#D7302A'], label=None)\n"
            "    from matplotlib.patches import Patch\n"
            "    fig.legend(handles=[Patch(color='#D62728', label='A'), Patch(color='#D7302A', label='B')], loc='outside lower center')",
    "pale": "ax.bar([0], [1], color='#F7F7F7')\n"
            "    from matplotlib.patches import Patch\n"
            "    fig.legend(handles=[Patch(color='#F7F7F7', label='A'), Patch(color='#0072B2', label='B')], loc='outside lower center')",
    "tiny": "ax.plot([0, 1], [0, 1], color='#0072B2')\n    ax.text(0.5, 0.5, 'small', fontsize=2)",
    "fine": "ax.plot([0, 1], [0, 1], color='#0072B2')",
}


def _bad_workspace(tmp_path, exceptions: str = "") -> object:
    ws = tmp_path / "ws"
    for topic, body in BAD_FIGURES.items():
        f = ws / "projects" / "bad" / "figures"
        f.mkdir(parents=True, exist_ok=True)
        (f / f"bad-{topic}.yaml").write_text(BAD_SPEC.format(topic=topic), encoding="utf-8")
        (f / f"bad-{topic}.py").write_text("import matplotlib.pyplot as plt\n\n\ndef build(data, spec):\n"
                                           "    fig, ax = plt.subplots(figsize=(6.89, 1.6), layout='constrained')\n"
                                           f"    {body}\n    return fig\n", encoding="utf-8")
    env = {**__import__("os").environ, "LIENZO_WORKSPACE": str(ws)}
    run = lambda *a: subprocess.run([sys.executable, "-B", "-m", "lienzo", *a], capture_output=True, text=True,  # noqa: E731
                                    env=env, cwd=ws, encoding="utf-8")
    run("pack", "new", "p", "--use")
    if exceptions:
        with (ws / "packs" / "p" / "pack.yaml").open("a", encoding="utf-8") as fh:
            fh.write(exceptions)
    return run


def _failures(run, tmp_path, fid):
    """The required checks figure `fid` of the bad workspace fails, with their details: a build with every failure
    excused, read back from its sidecar."""
    code = ("import json, sys, tempfile\nfrom pathlib import Path\nfrom lienzo import cli, pack, registry\n"
            "pack.excused = lambda *a: True\n"
            f"spec = next(s for s in registry.all_specs('bad') if s.id == {fid!r})\n"
            "d = Path(tempfile.mkdtemp()); cli.build(spec, d)\n"
            f"side = json.loads((d / 'bad' / '{fid}.json').read_text(encoding='utf-8'))\n"
            "print(json.dumps([c for c in side['checks'] if c['state'] == 'excused']))\n")
    env = {**__import__("os").environ, "LIENZO_WORKSPACE": str(tmp_path / "ws")}
    r = subprocess.run([sys.executable, "-B", "-c", code], capture_output=True, text=True, env=env, encoding="utf-8")
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_a_build_stops_on_a_required_check_and_a_pack_may_list_an_exception(tmp_path):
    run = _bad_workspace(tmp_path)
    r = run("build", "--work", "bad", "--out", str(tmp_path / "o"))
    assert r.returncode == 1
    for topic, check in (("reds", "normal vision"), ("pale", "contrast vs surface"), ("tiny", "under 6.0 pt")):
        line = next(x for x in r.stderr.splitlines() if x.startswith(f"NOT BUILT bad-{topic}"))
        assert check in line, line
    assert (tmp_path / "o" / "bad" / "bad-fine.png").exists() and not (tmp_path / "o" / "bad" / "bad-reds.png").exists()
    side = json.loads((tmp_path / "o" / "bad" / "bad-fine.json").read_text(encoding="utf-8"))
    assert {c["check"] for c in side["checks"]} >= {"minimum type size", "contrast vs surface"}
    # an exception excuses the recorded failure or a better one, for the variant it names (0.1.3; 0.1.11)
    fails = {c["check"]: c["detail"] for c in _failures(run, tmp_path, "bad-reds")}
    entries = "".join(f"    - {{check: {json.dumps(k)}, value: {{default: {json.dumps(v)}}}, why: test}}\n"
                      for k, v in fails.items())
    run2 = _bad_workspace(tmp_path / "x", "check_exceptions:\n  bad-reds:\n" + entries)
    r = run2("build", "bad-reds", "--work", "bad", "--out", str(tmp_path / "o2"))
    assert r.returncode == 0, r.stderr
    side = json.loads((tmp_path / "o2" / "bad" / "bad-reds.json").read_text(encoding="utf-8"))
    assert {c["check"] for c in side["checks"] if c["state"] == "excused"} == set(fails)
    other = entries.replace("value: {default:", "value: {palette=x:")
    run3 = _bad_workspace(tmp_path / "y", "check_exceptions:\n  bad-reds:\n" + other)
    assert run3("build", "bad-reds", "--work", "bad", "--out", str(tmp_path / "o3")).returncode == 1
    changed = entries.replace('dE ', 'dE 9')                        # a recorded dE 9x: the one found now is worse
    run4 = _bad_workspace(tmp_path / "z", "check_exceptions:\n  bad-reds:\n" + changed)
    r = run4("build", "bad-reds", "--work", "bad", "--out", str(tmp_path / "o4"))
    assert r.returncode == 1 and "not excused" in r.stderr


def test_a_rebuild_never_prunes_its_page_and_still_refuses_comments_saved_in_it(tmp_path):
    assert cli.main(["build", "--work", "demo"]) == 0
    dest = tmp_path / "page"
    page = static.build(dest, "demo")
    static.build(dest, "demo")
    assert page.exists() and page.name in static.written(dest, "static-demo")
    saved = '<script id="tg-comments" type="application/json">{"rounds": [{"round": "26_01_01a"}]}</script>'
    page.write_text(page.read_text(encoding="utf-8").replace("</body>", saved + "</body>"), encoding="utf-8")
    with pytest.raises(RuntimeError, match="comments saved in the page"):
        static.build(dest, "demo")
    assert saved in page.read_text(encoding="utf-8")


# --- 0.1.3: manifests per command and work; scatter keys; a folder without a manifest -----------------------------------

def test_two_works_in_one_folder_never_remove_each_others_files(tmp_path):
    dest = tmp_path / "shared"
    (dest / "figures" / "a").mkdir(parents=True)
    (dest / "figures" / "a" / "r01.png").write_bytes(b"a")
    (dest / "other-review.html").write_text("page of another work", encoding="utf-8")
    static.record_written(dest, "static-other", {"figures/a/r01.png", "other-review.html"})
    static.record_written(dest, "static-demo", {"figures/a/r01.png"})      # the same file, listed by both
    assert static.prune(dest, "static-demo", set()) == []
    assert (dest / "figures" / "a" / "r01.png").exists()                   # another manifest lists it
    assert cli.main(["build", "--work", "demo"]) == 0
    static.build(dest, "demo")
    static.build(dest, "demo")
    assert (dest / "other-review.html").read_text(encoding="utf-8") == "page of another work"
    assert (dest / ".lienzo-static-demo.json").exists() and (dest / ".lienzo-static-other.json").exists()


def test_scatter_keys_are_checked():
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots()
    ax.scatter([0], [0], color="#D62728", label="A")
    ax.scatter([1], [1], color="#D7302A", label="B")
    ax.legend()
    assert [k for k, _ in checks.legend_keys(fig)] == ["#d62728", "#d7302a"]
    results = checks.figure(fig, width_mm=175, max_height_mm=230, floor_pt=6)
    assert any(c.name.startswith("normal vision") and c.state == "fail" for c in results)
    plt.close(fig)


def test_a_folder_without_a_manifest_is_never_pruned_but_named(tmp_path, capsys):
    assert cli.main(["build", "--work", "demo"]) == 0
    dest = tmp_path / "old"
    (dest / "figures" / "gone").mkdir(parents=True)
    (dest / "figures" / "gone" / "r01.png").write_bytes(b"old")
    static.build(dest, "demo")
    err = capsys.readouterr().err
    assert (dest / "figures" / "gone" / "r01.png").exists() and "figures/gone/r01.png" in err and "0.1.2" in err
    static.build(dest, "demo")                                              # now it has a manifest: no warning
    assert "figures/gone/r01.png" not in capsys.readouterr().err


# --- 0.1.4: older records protect; plain numbers in details; old-format exceptions excuse nothing ------------------------

def test_an_older_record_without_a_work_only_protects_its_files(tmp_path):
    dest = tmp_path / "f"
    (dest / "figures" / "x").mkdir(parents=True)
    (dest / "figures" / "x" / "r01.png").write_bytes(b"another work's")
    (dest / ".lienzo-static.json").write_text(json.dumps({"files": ["figures/x/r01.png"]}), encoding="utf-8")
    assert static.written(dest, "static-demo", legacy="static") is None
    assert static.prune(dest, "static-demo", set(), legacy="static", old_rule=("figures/**/*.png",)) == []
    assert cli.main(["build", "--work", "demo"]) == 0
    static.build(dest, "demo")
    static.build(dest, "demo")
    assert (dest / "figures" / "x" / "r01.png").exists() and (dest / ".lienzo-static.json").exists()


def test_check_details_hold_plain_numbers():
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(6.89, 2))
    ax.text(0.5, 0.5, "tiny", fontsize=2)
    results = checks.figure(fig, width_mm=175, max_height_mm=230, floor_pt=6)
    detail = next(c.detail for c in results if c.name == "minimum type size")
    assert "np." not in detail and "('tiny', 2.0)" in detail
    plt.close(fig)


def test_an_exception_in_the_old_format_excuses_nothing_and_says_so(monkeypatch, capsys):
    monkeypatch.setitem(pack.META, "check_exceptions",
                        {"demo-x": [{"check": "contrast vs surface", "value": "keys below 3.0:1", "why": "old"}]})
    assert pack.excused("demo-x", "default", "contrast vs surface", "keys below 3.0:1") is False
    assert "demo-x" in capsys.readouterr().err


# --- 0.1.6: caption numbers through a public call; no `tg` alias; review categories and the combined page -------------

def test_caption_numbers_add_up_and_the_old_attribute_is_still_read_with_one_warning(capsys):
    import matplotlib.pyplot as plt
    from lienzo import export
    fig = plt.figure()
    lienzo.caption_numbers(fig, {"a": "1", "b": "2"})
    lienzo.caption_numbers(fig, {"b": "3"})
    assert export.figure_numbers(fig) == {"a": "1", "b": "3"} and not hasattr(fig, "_tg_numbers")
    export._WARNED_OLD_NUMBERS.clear()
    old = plt.figure()
    old._tg_numbers = {"a": "9"}
    assert export.figure_numbers(old) == {"a": "9"} and export.figure_numbers(old) == {"a": "9"}
    assert capsys.readouterr().err.count("deprecated") == 1
    plt.close("all")


def test_the_command_is_lienzo_alone():
    assert "tg " not in cli.__doc__ and "`tg`" not in (lienzo.CORE / "AGENTS.md").read_text(encoding="utf-8")


def _categories(monkeypatch, conf):
    from lienzo.review import categories
    monkeypatch.setattr(categories, "configured", lambda: conf)
    return categories


def test_without_configuration_each_project_is_a_category(monkeypatch):
    cats = _categories(monkeypatch, None)
    assert [c["id"] for c in cats.categories()] == ["demo"]
    assert [s.id for s in cats.assign()["demo"]] == ["demo-coverage", "demo-series"]


def test_categories_take_a_spec_s_own_category_then_listed_figures_then_projects(monkeypatch):
    import dataclasses
    cats = _categories(monkeypatch, [{"id": "a", "title": "A", "projects": ["demo"]},
                                     {"id": "b", "title": "B", "figures": ["demo-series"]}, {"id": "c"}])
    got = cats.assign()
    assert [s.id for s in got["a"]] == ["demo-coverage"] and [s.id for s in got["b"]] == ["demo-series"]
    assert got["c"] == [] and cats.categories()[2]["title"] == "c"
    specs = [dataclasses.replace(s, category="c") if s.id == "demo-coverage" else s for s in registry.all_specs()]
    assert [s.id for s in cats.assign(specs)["c"]] == ["demo-coverage"]


@pytest.mark.parametrize("conf, message", [
    ([{"id": "a", "projects": ["nope"]}], "unknown project"),
    ([{"id": "a", "figures": ["demo-nope"]}], "unknown figure"),
    ([{"id": "a", "projects": ["demo"]}, {"id": "a"}], "distinct"),
    ([{"title": "no id"}], "non-empty"),
    ([{"id": "a", "figures": ["demo-series"]}, {"id": "b", "figures": ["demo-series"]}], "two categories"),
    ([{"id": "a", "projects": ["demo"]}, {"id": "b", "projects": ["demo"]}], "falls in two categories"),
])
def test_a_wrong_category_configuration_is_an_error(monkeypatch, conf, message):
    cats = _categories(monkeypatch, conf)
    with pytest.raises(cats.CategoryError, match=message):
        cats.assign()


def test_a_spec_naming_an_unknown_category_is_an_error(monkeypatch):
    import dataclasses
    cats = _categories(monkeypatch, None)
    specs = [dataclasses.replace(s, category="nope") for s in registry.all_specs()]
    with pytest.raises(cats.CategoryError, match="unknown category"):
        cats.assign(specs)


def test_the_combined_page_shows_each_category_as_its_projects_pages_do(monkeypatch, tmp_path):
    assert cli.main(["build", "--work", "demo"]) == 0
    single = _data(static.build(tmp_path / "one", "demo").read_text(encoding="utf-8"))
    _categories(monkeypatch, [{"id": "first", "title": "First", "figures": ["demo-series"]},
                              {"id": "second", "title": "Second", "projects": ["demo"]}])
    dest = tmp_path / "all"
    page = static.build(dest)
    both = _data(page.read_text(encoding="utf-8"))
    assert page.name == "review.html" and (dest / ".lienzo-static-all.json").exists()
    assert both["work"] == "all" and both["works"] == ["demo"]
    assert both["categories"] == [{"id": "first", "title": "First"}, {"id": "second", "title": "Second"}]
    assert [(f["category"], f["id"]) for f in both["figures"]] == [("first", "demo-series"), ("second", "demo-coverage")]
    by_id = {f["id"]: f for f in single["figures"]}
    for f in both["figures"]:
        s = by_id[f["id"]]
        assert [v["id"] for v in f["versions"]] == [v["id"] for v in s["versions"]]
        assert f["short"] == s["short"] and f["newest"] == s["newest"] and f["label"].endswith(" · " + s["label"])
        for v, w in zip(f["versions"], s["versions"]):
            assert (dest / v["url"]).read_bytes() == (tmp_path / "one" / w["url"]).read_bytes()
            assert v["url"].startswith(f"figures/{f['id']}/")          # the combined page's folders: full ids
    assert both["proposals"] == single["proposals"]
    static.build(dest, "demo")                                          # a project's page beside it keeps both
    static.build(dest)
    assert (dest / "demo-review.html").exists() and page.exists()


def test_the_phone_page_without_a_work_is_the_combined_page(monkeypatch, tmp_path):
    from lienzo import setting
    from lienzo.review import artifact
    _categories(monkeypatch, None)
    assert setting("review") is None
    assert artifact.comments_folder("all") == WORKSPACE.resolve() / "review" / "comments"
    assert cli.main(["build", "--work", "demo"]) == 0
    assert cli.main(["review", "--artifact", str(tmp_path / "art")]) == 0
    data = _data((tmp_path / "art" / "index.html").read_text(encoding="utf-8"))
    assert data["work"] == "all" and data["categories"] == [{"id": "demo", "title": "demo"}]
    assert (tmp_path / "art" / ".lienzo-artifact-all.json").exists()


# --- 0.1.7: the review page is review.html (one work's: <work>-review.html) -----------------------------------------

def test_the_review_pages_are_named_review_and_an_older_name_is_neither_read_nor_written(tmp_path):
    assert cli.main(["build", "--work", "demo"]) == 0
    dest = tmp_path / "page"
    dest.mkdir()
    for old in ("figure_review.html", "demo-figure_review.html"):
        (dest / old).write_text("an older page", encoding="utf-8")
    assert static.build(dest).name == "review.html"
    assert static.build(dest, "demo").name == "demo-review.html"
    for old in ("figure_review.html", "demo-figure_review.html"):
        assert (dest / old).read_text(encoding="utf-8") == "an older page"   # left as it was: not the page, not pruned
    assert static.COMBINED_NAME == "review.html" and static.HTML_NAME == "{work}-review.html"


@pytest.mark.parametrize("shape,box", [(None, "Square"), ("square", "Square"), ("circle", "Circle")])
def test_the_panel_letter_chip_is_square_unless_the_profile_asks_for_a_circle(monkeypatch, shape, box):
    """0.1.11: a pack's base profile may set LETTER_CHIP = "circle"; without it the chip stays square."""
    import types
    import matplotlib.pyplot as plt
    from lienzo.kinds import signature
    prof = types.SimpleNamespace(DATA_INK="#222222", **({"LETTER_CHIP": shape} if shape else {}))
    monkeypatch.setattr(signature.pack, "base_profile", lambda: prof)
    fig, ax = plt.subplots()
    t = signature.chip(ax, "A", 9, 4)
    assert type(t.get_bbox_patch().get_boxstyle()).__name__ == box
    plt.close(fig)


def test_an_unknown_chip_shape_is_an_error(monkeypatch):
    import types
    import matplotlib.pyplot as plt
    from lienzo.kinds import signature
    monkeypatch.setattr(signature.pack, "base_profile", lambda: types.SimpleNamespace(DATA_INK="#222222", LETTER_CHIP="star"))
    fig, ax = plt.subplots()
    with pytest.raises(ValueError, match="LETTER_CHIP 'star'"):
        signature.chip(ax, "A", 9, 4)
    plt.close(fig)


# --- 0.1.11: an exception covers a value no worse than the recorded one -------------------------------------------

_REC = {"demo-x": [
    {"check": "normal vision (all)", "value": {"default": "worst #111111-#222222 dE 9.0"}, "why": "t"},
    {"check": "contrast vs surface", "value": {"default": "keys below 3.0:1 with no outline: [('#eeeeee', 1.2), ('#cccccc', 1.6)]"}, "why": "t"},
    {"check": "greyscale neighbours", "value": {"default": "closest #111111-#222222 dL* 0.01"}, "why": "t"},
    {"check": "CVD separation (all)", "value": {"default": "worst #111111-#222222 dE 2.9 (protan)"}, "why": "t"}]}


@pytest.mark.parametrize("check,detail,ok,info", [
    ("normal vision (all)", "worst #111111-#222222 dE 9.0", True, False),                  # equal: covered, silent
    ("normal vision (all)", "worst #111111-#222222 dE 9.6", True, True),                   # better: covered, info
    ("normal vision (all)", "worst #111111-#222222 dE 8.9", False, False),                 # worse: fails
    ("normal vision (all)", "worst #333333-#444444 dE 12.0", True, True),                  # another pair, better
    ("normal vision (all)", "worst #333333-#444444 dE 9.0", True, False),                  # a tie, another pair: silent
    ("CVD separation (all)", "worst #555555-#666666 dE 4.0 (deutan)", True, True),
    ("greyscale neighbours", "closest #777777-#888888 dL* 0.03", True, True),
    ("contrast vs surface", "keys below 3.0:1 with no outline: [('#cccccc', 1.6), ('#dddddd', 1.3)]", True, True),
    ("contrast vs surface", "keys below 3.0:1 with no outline: [('#f0f0f0', 1.1)]", False, False),
    ("contrast vs surface", "unreadable", False, False),
])
def test_an_exception_covers_a_value_no_worse_than_the_recorded_one(monkeypatch, capsys, check, detail, ok, info):
    monkeypatch.setitem(pack.META, "check_exceptions", _REC)
    pack._TIGHTEN.clear()
    assert pack.excused("demo-x", "default", check, detail) is ok
    assert pack.excused("demo-x", "palette=x", check, detail) is False     # never another variant
    err = capsys.readouterr().err
    assert ("can be tightened" in err) is info
    if info:
        assert f"now {detail}" in err


def test_a_hand_edited_record_never_stops_the_build(monkeypatch, capsys):
    monkeypatch.setitem(pack.META, "check_exceptions", {"demo-x": [
        {"check": "minimum type size", "value": {"default": 5.8}, "why": "t"},                      # not text
        {"check": "normal vision (all)", "value": {"default": "worst #111111-#222222 dE 5.7."}, "why": "t"}]})
    assert pack.worst_value("minimum type size", 5.8) is None
    assert pack.worst_value("normal vision (all)", "worst #111111-#222222 dE 5.7.") is None
    assert pack.excused("demo-x", "default", "minimum type size", "min 5.90 pt at print size (floor 6.0)") is False
    assert pack.excused("demo-x", "default", "normal vision (all)", "worst #111111-#222222 dE 9.0") is False
    assert pack.excused("demo-x", "default", "normal vision (all)", "worst #111111-#222222 dE 5.7.") is True   # exact


def test_the_worst_value_of_each_required_check():
    assert pack.worst_value("minimum type size", "min 5.80 pt at print size (floor 6.0); under it: [('a', 5.8)]") == 5.8
    assert pack.worst_value("contrast vs surface", "keys below 3.0:1 with no outline: [('#aaaaaa', 2.3), ('#ffffff', 1.0)]") == 1.0
    assert pack.worst_value("some other check", "dE 3") is None


# --- 0.1.18: a pack's floors (check_floors) ----------------------------------------------------------------------------

def test_a_pack_floor_fails_only_pairs_hard_to_tell_apart():
    near = ["#d62728", "#d7302a"]                                            # dE about 1: hardly told apart
    apart = ["#d62728", "#e04a3c"]                                           # under the core's 15, above 3
    floors = {"normal": 3.0, "cvd": 2.0, "greyscale": 0.02}
    state = lambda cols, fl, name: next(c.state for c in checks.check_categorical(cols, pairs="all", floors=fl)
                                        if c.name.startswith(name))
    assert state(apart, None, "normal vision") == "fail"                     # no pack floor: the core's own
    assert state(apart, floors, "normal vision") == "floor"                  # passes, under the core's target
    assert state(near, floors, "normal vision") == "fail"
    assert state(near, floors, "greyscale") == "fail" and state(near, None, "greyscale") == "fail"
    assert state(["#000000", "#ffffff"], floors, "normal vision") == "pass"


def test_with_a_surface_floor_only_a_key_hard_to_tell_from_the_surface_fails():
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch
    fig, ax = plt.subplots()
    ax.legend(handles=[Patch(color="#eea181", label="pale"), Patch(color="#ffffff", label="white"),
                       Patch(color="#1f4e79", label="dark")])
    run = lambda fl: next(c for c in checks.figure(fig, width_mm=175, max_height_mm=230, floor_pt=6, floors=fl)
                          if c.name == "contrast vs surface")
    core = run(None)
    assert core.state == "fail" and "#eea181" in core.detail and "#ffffff" in core.detail
    floored = run({"surface": 2.0})
    assert floored.state == "fail" and "#eea181" not in floored.detail and "('#ffffff', 1.0)" in floored.detail
    assert pack.worst_value("contrast vs surface", floored.detail) == 1.0     # an exception reads it as before
    fig.legends.clear(); ax.get_legend().remove()
    ax.legend(handles=[Patch(color="#eea181", label="pale"), Patch(color="#1f4e79", label="dark")])
    told = run({"surface": 2.0})
    assert told.state == "floor" and "told from the surface by colour" in told.detail
    plt.close(fig)


def test_an_open_mark_is_outlined_by_its_ring():
    import matplotlib.pyplot as plt
    from lienzo.kinds import legend
    fig, ax = plt.subplots()
    ax.legend(handles=[legend.mark("open", "#333333", face="white"), legend.mark("dot", "#1f4e79")])
    assert checks.legend_keys(fig) == [("#ffffff", "#333333"), ("#1f4e79", None)]
    res = checks.figure(fig, width_mm=175, max_height_mm=230, floor_pt=6)
    assert next(c.state for c in res if c.name == "contrast vs surface") == "pass"
    plt.close(fig)


@pytest.mark.parametrize("floors,ok", [({}, True), ({"normal": 3, "cvd": 2.0, "greyscale": 0.02, "surface": 2}, True),
                                       ({"normals": 3}, False), ({"cvd": -1}, False), ({"cvd": "2"}, False),
                                       ({"cvd": True}, False), ([1], False)])
def test_the_pack_floors_are_read_and_checked(monkeypatch, floors, ok):
    monkeypatch.setitem(pack.META, "check_floors", floors)
    if ok:
        assert pack.check_floors() == {k: float(v) for k, v in floors.items()}
    else:
        with pytest.raises(ValueError, match="check_floors"):
            pack.check_floors()
