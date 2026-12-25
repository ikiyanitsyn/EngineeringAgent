# 3D Builds and EngineeringAgent: what each does, and the skill that joins them

Skill: `.claude/skills/3d-builds-dfm/SKILL.md`. Written 2026-12-25 after reading the 3D Builds instructions and
guides, and rebuilding four of the owner's designs from copies (a camera mount, a controller tray, a print-in-place
ornament and an iris box).

## Comparison

| | 3D Builds | EngineeringAgent | Gap the skill fills |
|---|---|---|---|
| Making and showing a design | Strong: live model, params, print files, build steps | Scripts, files, reports | - |
| Marking guessed sizes | A `// rough:` comment | Asks for missing FEA inputs | Neither stops a guess from being printed |
| Printing fits | Strong guide, simulated on three printers | Table of clearances | - |
| Datums, GD&T, fits | Can write them into STEP; nothing checks them, nothing prompts for them | Full checker and ISO 286 tables | When to use them, and which |
| Stack-ups | None | One-dimensional, worst case and statistical | Done by hand from the skill, or `ea gdt stack` |
| Process limits | Print only | Capability table | Short table for all common processes |
| Strength | Quick test, one part, "estimated pass" | FEA with convergence and a hand check | Hand estimate beside the test |
| Measurement plan | None | None | Test piece, critical sizes, gauge rule |

## What the owner's own designs showed

- Five versions of the camera mount were built on sizes scaled from photos. Between versions the screw spacing
  went from 50 to 37.5 mm, the screw hole from 6.6 to 5.5 mm, and the lean from 20 to 30 degrees. That is
  remodelling caused by missing measurements, not by CAD errors.
- Across those five and the tray: no `check` line, no datum, no tolerance. Only one design and the tray declared
  their threaded fits, so real clashes cannot be told from intended ones.
- Latest mount: the printed hinge pin is 6.2 mm in a 6.4 mm hole, 0.1 mm a side. 3D Builds' own fits guide says
  printed parts slid at 0.2 a side and jammed at 0.1. Whether it does on the owner's printer is not known.
- Tray: old hole spacing "good to about 3 mm", but across the short way the slot gives an M3 screw only 1 mm
  each way (1.5 needed). A 2 mm test piece cut from the tray takes 22 g instead of 86 g.

### Printed results reported by the owner (2026-12-25), and what the files show

| Reported | Measured in the design | Cause |
|---|---|---|
| Camera mount failed to print a few times | The arm part, about 96 mm tall, has at best 228 mm2 on the bed on any of its six main sides, 47 mm2 on its bottom, and needs 900 mm2 or more of support on all of them | No good print side in the shape. The latest version adds a flat to lie it on |
| Ornament gears too loose to hold | 0.55 mm bearing gap, so gear centers can part by 1.1 mm at module 1.2. Backlash grows from 0.35 to about 1.4 mm, about 11 degrees of slop | The gap was opened to stop fusing, and nothing checked the loose end |
| Ornament click does not touch | Drawn 0.65 mm into the teeth, less 0.55 mm bearing play leaves 0.1 mm | Same |
| Iris grooves too loose to open and close | Key guided over 4.4 mm with 0.4 mm play: 5 degrees of tilt, 3.7 mm swing at the blade tip against a 0.3 mm seam | Guide too short. A tighter gap alone would not cure it: 0.2 mm of play still swings 1.9 mm |

The first draft of the skill checked only tight fits and would have missed the last three. Steps 2, 5b and 7 were
rewritten from this. Backlash and tilt are worst-case hand sums, not simulations, and the files are the current
versions, which may differ from the ones printed.

## Principles kept, and why

1. **Know where each interface size came from.** The largest error in every design above.
2. **Process before shape.** Limits and shape rules follow from it.
   For filament that includes the print side: chosen while shaping, not in the slicer.
3. **Fewer parts** (Boothroyd-Dewhurst: moves, different material, or must come apart).
4. **Functional datums**: the surfaces that locate the part in use.
5. **Tolerance interfaces only**, no tighter than function and process allow, with a worst-case stack.
   Moving fits get two limits: loose enough to move, tight enough to work. If they cross, change the construction.
6. **Executable requirements**: `check` lines, so a later edit cannot break a fit quietly.
7. **Measure with a tool at least 4 times better than the tolerance**, and try a small piece first.

## Left out on purpose

- Full GD&T on every part: nobody inspects a home print, and 3D Builds does not check it.
- Gauge R&R, capability indices and first-article forms: they are for production runs. Critical-size lists do the
  useful part for one-offs.
- Statistical stack-ups as a pass: they assume volume and a controlled process.
- A scoring script: a one-line search of the files shows the same facts and cannot be gamed as a score.
- A second FEA route: use `ea analyze` on the exported STEP when a real verification is needed.

## Limits

The skill has been checked by hand against copies of four designs. It has been tried in fresh sessions (below), not in claude.ai. A skill loads
when its description matches, which is likely but not guaranteed. Shop limits in it are typical values.

## Sources

- Tolerance to instrument ratio, 10:1 and 4:1: [Mitutoyo, Decision rules, TAR and TUR](https://www.mitutoyo.com/webfoo/wp-content/uploads/15005A.pdf)
- Datums from function: [PTC, Introduction to GD&T](https://support.ptc.com/help/creo/creo_pma/r10.0/usascii/model-based_definition/intro_to_gdt.html), [Quality Magazine, Datum feature selection](https://www.qualitymag.com/articles/90752-gdt-workshop-datum-feature-selection-and-use)
- Part-count tests: [Boothroyd Dewhurst, Part consolidation](https://www.dfma.com/resources/part-consolidation.asp)
- Desktop FDM accuracy about 0.1 to 0.3 mm, IT11 to IT14: [euspen 2026](https://www.euspen.eu/knowledge-base/ICE26126.pdf)
- Fastener formulas, clearance holes and process limits: `engagent/gdt/general.py` (ASME Y14.5-2018 Appendix B,
  ISO 273). The standard itself was not read for this work.

## Fresh-session check (2026-12-25)

New headless Claude sessions on a smaller model, with no memory of this work, plan only, no 3D Builds tool present.
In this repo: a geared click toy and a camera bracket loaded the skill unprompted and applied it (play limits, print
side, sizes to measure, test piece, status). A solid star ornament correctly did not. One gap was found and fixed:
a click printed in place cannot rest against its teeth, so that gap counts as play.
Outside this repo, with only the plugin installed, the toy and a vague "3d printed box with a sliding lid" loaded it,
and the star did not. That is 6 of 6 as intended, one run each. Not covered: claude.ai itself, or a finished model.
