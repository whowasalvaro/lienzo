# lienzo: instructions for agents

You are working with lienzo, a figure engine with three layers. This file is the same for every user; it names no
person and no taste. A user's style lives in their pack, their figures in their projects.

| Layer | Where | What it holds |
|---|---|---|
| Core | the `lienzo` package (this file's folder; installed, or `src/lienzo/` in its repository) | Kinds of figure, export, checks, revisions, review pages, the public palette library `lienzo.proposals` (published palettes only, as published) |
| Pack | `packs/<pack>/` | One user's style: `pack.yaml`, style profiles, palettes they made, their Custom, `rules.md` |
| Project | `projects/<work>/` | One work's figures (`figures/<work>-<topic>.yaml` + `.py`), data pins (`inputs.yaml`), project code and hooks |

A workspace is a folder with `config/workspace.yaml`, which names the active pack (`pack:`) and the default project
(`default_project:`). lienzo uses the folder the environment variable `LIENZO_WORKSPACE` names, else the nearest
folder with that file from the current one upwards.

## Before you work
1. Read `config/workspace.yaml`, then the active pack's `pack.yaml` and `rules.md`. Read no other pack: a pack is
   private to its owner, and its rules come only from that owner's review rounds.
2. Read the project's files for the figure at hand (its spec, its module, its `inputs.yaml`).
3. Read the workspace's own instruction file if it has one (`CLAUDE.md`, `README.md`): it may add rules of its owner.

## How to work
- **Apply.** Draw with the active pack's profiles and palettes and follow its `rules.md`. Where the pack says
  nothing, use the core's house style; do not bring in a taste of your own or of another user.
- **Pack settings.** A pack's base profile may set `LETTER_CHIP`: `"square"` (the default, when it is not set) or
  `"circle"`, the shape of the panel-letter chips (0.1.11); any other value stops the build.
- **Check.** Every build runs the core's checks. Required for every pack: colour vision of the legend keys
  (colour-vision-deficiency and normal-vision separations, greyscale neighbours), contrast of the keys against the
  surface, minimum type size at print size, data integrity (pins, sums). Warnings only: lightness band and chroma
  floor. A failed required check stops the figure; fix the cause, never the check. Only the owner may excuse one, per
  figure, in the pack's `check_exceptions`: one variant and its recorded detail (the worst pair, the keys below
  3:1, the smallest size and the first small texts). The exception covers the figure's worst value for that check
  while it is no worse than the recorded one (0.1.11), whichever pair or key gives it; a worse value stops the
  figure. A better one builds and prints «exception can be tightened»; tightening the record is a separate step,
  never automatic.
- **Floors.** A pack may set `check_floors` in its `pack.yaml` (0.1.18): `normal` and `cvd` (dE of a pair of legend
  keys), `greyscale` (dL* of two neighbouring keys), `surface` (dE from the surface of a key under 3:1 with no
  outline). Under such a floor the check fails; between it and the core's target it passes as `floor`, its detail in
  the sidecar. It is the owner's choice, for keys a reader can hardly tell apart; an unknown key stops the build.
  An open mark's ring (`legend.mark(..., face=...)`) counts as its key's outline (0.1.18).
- **Labels on coloured cells.** `lienzo.kinds.label_on(text, fill)` picks the label's ink (white or the text colour)
  and records the fill, so the review page's live examples pick it again when a colour is changed (0.1.16). A colour a
  figure derives from a palette's needs its rule in the pack's `PAINT` (`derived`), or the page cannot redraw it.
- **Split time axis.** Cut a series before drawing it on an axis the pack splits (`kinds.cut_at_split`; `break_gaps` does
  it too), so no line or fill runs across the break; give fills a zorder under `signature.WASH_Z` (0.1.17).
- **Legends.** `bottom_legend(..., flow=True)` lays rows out one by one, each key as wide as its own label: for ordered
  classes that belong on one row, opened by a `legend.heading` that names the variable. `legend.ramp` is the key of an
  ordered ramp (0.1.17).
- **Maps.** `globe.no_data` draws the countries without a value, `globe.inner_points` gives one point inside each
  country's largest part for a mark, `globe.frame(ax, lat=...)` cuts the globe for small maps (0.1.17).
- **Data table.** What is too large to draw goes to a table beside the images: `lienzo.data_table(fig, name, frame)`
  writes `<id>-<name>.csv` (0.1.17).
- **Caption numbers.** A number a caption states comes from the figure: `lienzo.caption_numbers(fig, {key: text})`
  fills the caption's `{{key}}` and the sidecar's `numbers`. Never type such a number into the caption.
- **Review categories.** The review page groups figures by the workspace's `review.categories` (each project its
  own category when none are set); a spec's `category:` overrides. Without `--work`, `review --static|--artifact`
  builds the combined page of every category.
- **Record the revision.** After a reviewed change, `lienzo record --work <work> --why "<round or rule>"` records a
  revision for each figure whose image changed; run twice, it records nothing.
- **Never fill data.** Draw values exactly as the pinned inputs hold them: no gap-filling, interpolation, modelling or
  correction. Report anomalies instead. A new real input is pinned by SHA-256 in the project's `inputs.yaml` before
  any figure reads it; synthetic inputs are for development only and their figures are marked.
- **Never revise without the user's word.** A figure, palette or rule changes only when its owner asks (a review round
  or a direct request). A palette edit changes that palette in place; never add a palette or proposal for it unless
  asked.
- **No polling.** Nothing watches review pages, stores or folders on a timer. A round is read when the user says so.

## Commands
`lienzo`: `list`, `check`, `build [ids] [--work W] [--set key=value]`, `review [--work W] [--static DIR |
--artifact DIR]`, `record --work W --why TEXT`, `reference freeze|check FILE`, `pack new NAME [--use]`, `demo`.
`lienzo pack new NAME` writes a blank pack: `pack.yaml`, an empty `rules.md` and a Custom whose roles have no palette
chosen, so they show in greyscale (the neutral start); its palettes come only from `lienzo.proposals`. `lienzo demo`
copies a demo project (two figures on synthetic data) into `projects/demo/`.

## Reorganisations
A change that should not alter any image (a refactor, a move between layers) is checked against frozen reference
images: `lienzo reference check config/reference_images.yaml` must report every image identical.
