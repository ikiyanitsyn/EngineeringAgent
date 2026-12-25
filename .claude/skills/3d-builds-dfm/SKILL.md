---
name: 3d-builds-dfm
description: Design-for-manufacture, GD&T and measurement discipline for 3D Builds. ALWAYS load this together with the 3D Builds artifact type, before drawing or changing any physical object - part, bracket, mount, enclosure, fixture, tool, jig, adapter, mechanism, assembly - and for any request to 3D print, machine, laser-cut or CAD something that must fit, hold, align, move or be made, even if the user never mentions tolerances. Also use it for "will it fit", "why didn't it fit", "is it ready to print or machine", tolerance, datum, clearance, stack-up, what-to-measure, print orientation, or why a print failed, jammed or came out loose. It finds unmeasured sizes, picks the print side, sets datums, fits and play limits, and plans a small test piece before a long print. Toys and ornaments count too if anything on them moves, clicks, meshes or fits. Skip only for a solid one-piece decoration.
---

# Right first time with 3D Builds

This adds engineering judgement to 3D Builds. It replaces none of its instructions: its scope, safety,
saving and reply rules come first, and its `--help print`, `fits`, `tests` and `options` guides hold the
numbers for printing and testing. Where this and a guide disagree, follow the guide.

Parts get made twice for four reasons, and each has a step here:

1. A size was guessed and nobody was told (step 1).
2. The part had no good side to print on (step 2).
3. A moving fit was only checked for being too tight, and came out too **loose** to work (step 5b).
4. Nothing was tried small before the long print (step 7).

So put the effort at the **interfaces**: where the design touches something real, or another part.

## 0. Size the effort

| The design | Do |
|---|---|
| One solid piece that touches nothing real (figure, plain ornament) | Step 2 print side and step 6. No tolerances. |
| Toy or ornament with parts that move, click or mesh | Steps 2, 3, 5b, 6, 7 and 8 |
| Fits, holds or bolts to something | Steps 1 to 8 |
| Also aligns, seals, carries load, is machined, or someone else will make or inspect it | Steps 1 to 8, with datums and tolerances written in the part (step 4) |

Do the thinking silently. The user sees a design, a short list of what to measure, and the status line in
step 8 - not a lecture and not this table.

**Default to fast one-off prototyping**, unless the user says it is final, for a shop, or carries a risky load:

- Do not hold the design back for missing sizes. Put each guess in as one named param, build it, and say which
  guess matters most. Ask at most one question.
- First print is the smallest piece that answers the riskiest question (one hinge, one click, one hole pattern),
  ideally under 30 minutes, with 3 marked gaps when a gap is the question.
- When they report back ("loose", "2 mm too narrow"), change only the params that caused it, recheck both ends of
  step 5b, say what changed in one line, and give the next print. Keep what already worked fixed.
- Go to the full part as soon as the test piece fits.

## 1. List the interfaces before drawing

For each one, know: what it must do, its size, **where that size came from**, how far off it could be, and
how much error the design can absorb there (clearance, slot, shim, adjustment).

| Source | Treat as good to | In the file |
|---|---|---|
| Caliper or gauge on the real thing | about 0.05 mm (0.1 on soft or awkward shapes) | `// measured:` how |
| Maker's drawing or datasheet, or a standard (thread, bearing, screw head) | its stated tolerance | `// why:` which one |
| Stated by the user, source unknown | ask how they got it if it matters | `// why: user gave it` |
| Scaled from a photo | 5 to 10 %, and much worse off the plane of the scale | `// rough:` |
| Assumed | unknown | `// rough:` |

**The gate: if the possible error is larger than what the interface can absorb, the size is not ready.**
Hole pattern example: an M3 screw in a 5 mm wide slot can move 1 mm each way. A hole spacing "good to 3 mm"
can put each hole 1.5 mm off, so it can miss - though the same slot's long direction would cope.

When a size is not ready, in this order: ask the user to measure it; make it a param with a range and draw
on the guess; design to absorb it (slot, oversize hole with washer, shim) only if it cannot be measured.
Do not build an adjustment mechanism to avoid a measurement: it adds parts, play and flex. Keep adjustment
for things that truly vary in use, such as aim or wear.

Ask once, in one message, for all unmeasured interface sizes, as a list the user can take to the bench:
what, how, the current guess. Do not hold the first version for it: build on the guesses. Tips worth giving:
hole spacing = outside to outside of the screw heads minus one head; depth from a flat face; angle with a
gauge zeroed on the mounting face; a photo only square-on, with the scale in the same plane as the feature.

Change a guessed size in one place: one param, passed to every part that uses it. If the same number is
typed in two files, the parts will drift apart.

## 2. Choose the process and material before the shape

Ask how it will be made, once, as 3D Builds says. If a print is a stand-in for a metal part, design for the
final process and say which features differ in the print. Check the material against the hottest place it
will see, and lasting load: PLA creeps and softens in a warm car or beside warm equipment.

| Process | Holds about (each way) | Shape rules that cause most rework |
|---|---|---|
| FDM print | 0.2 mm or 0.2 % | Layers along the load, never across a thin arm. Flat, wide bed face. Holes come out small |
| Resin | 0.1 mm or 0.2 % | Drain holes, supports off mating faces, brittle clips |
| SLS / MJF nylon | 0.3 mm or 0.3 % | Large flat areas warp, powder needs a way out |
| CNC milling | 0.05 mm | Inside corner radius over the cutter's (pocket depth under about 4 x its diameter), few setups, no hidden undercuts, standard drill sizes |
| Turning | 0.025 mm on diameters | Relief at shoulders, length under about 4 x diameter unless supported |
| Laser cutting | 0.1 mm | Holes no smaller than the sheet thickness |
| Bent sheet | 0.25 mm, 1 degree | One bend radius, holes over 2.5 x thickness plus radius from a bend |
| Moulded or cast | 0.1 mm + shrinkage | Even walls, draft on every pull face |

**Choose the print side before the shape is final.** It is a design input, not a slicer setting. For each
filament part run `--overhangs all` (with `--body` in an assembly). It gives the area that needs support and
the area that touches the bed, for six sides. Then:

- Want one side with a broad flat contact, little support, and layers running along the main load. Set it as
  `print_bed`, and say in one line why that side.
- Tall on a small foot is a failed print. As a rule of thumb, be wary when the height is over about 4 times the
  narrowest width on the bed, or an arm tip is the only contact.
- If no side is good, change the part, not the supports: split it at a flat joint with screws or dowels, move
  the angle into a separate piece, or give it a flat. A tilted barrel on an arm is the classic case.
- Keep supports off faces that slide, seat or locate. Run it again after every shape change.

The table's are ordinary-shop values. A tighter need means a second operation (ream, tap, bore, insert) at that
feature, not a tighter whole part.

## 3. Take parts out

For each separate part ask: must it move, be another material, or come apart for assembly? If none, merge it
into its neighbour, unless that makes it unprintable or unmachinable. Prefer bought hardware to a printed
copy: a steel screw, nut, dowel or heat-set insert beats a printed thread. Use one screw size and one tool.
Check that the tool and hand can reach each screw, in the order it is assembled.

## 4. Datums: put the origin where the part is really held

Choose A, the face it seats on (three points); B, what stops it sliding or centres it; C, what stops it
turning. They must be real surfaces that can be touched with a caliper or a table, not edges of a fillet.
Put the part's origin and frames there, and dimension every functional feature **straight from the datums**,
never in a chain through other features.

For the third row of step 0, write them in the part. They export in the STEP file for the shop:

```
// why: A seats on the frame, B centers it on the shaft, C stops it turning
datum A = face(plate.bottom)
datum B = face(bore.wall)
datum C = face(plate.front)
tolerance seat_flat = flatness(plate.bottom, within: 0.05 mm)
tolerance bore_fit = size(bore.wall, fit: "H7")
tolerance bore_square = perpendicularity(bore.wall, within: 0.02 mm, from: [A])
tolerance bolt_place = position(bolts.wall, within: 0.2 mm, from: [A, B, C])
```

`profile(face, within:, from:)` covers free shapes. `parallelism`, `cylindricity` and `runout` also work.
Form (flatness, cylindricity) takes no datum. Do not use concentricity or symmetry: ASME dropped them in 2018,
so use position, runout or profile. Nothing in 3D Builds checks these lines, and many viewers do not show
them, so also list them in the reply when a shop will make the part. ISO GPS with metric designs, ASME Y14.5
with inch, unless the user says otherwise.

## 5. Tolerance only the interfaces, then do the sums

Never tighter than the function needs, and never tighter than the process in step 2 holds.

| Interface | Start from |
|---|---|
| Screw through a hole | M3 3.4, M4 4.5, M5 5.5, M6 6.6, M8 9.0 mm. Add 0.2 if FDM printed |
| Hole pattern, screws into threads | each part's position tolerance = (hole - screw) / 2 |
| Hole pattern, screws and nuts | position tolerance = hole - screw |
| Machined slide or locating pin | H7/g6. Machined press: H7/p6 |
| Printed slide, turn, snap or grip | `--help fits`, and count both printed surfaces |

**Stack-up** for every gap that must stay open, close or line up. Add the sizes from one side of the gap to
the other with their signs, then add all their tolerances:
worst gap = nominal gap - sum of tolerances. It must still work at worst case. With one-off parts, do not use
the statistical (root-sum-square) figure to excuse a worst-case failure. If it fails: shorten the chain, make
the mating features from one part in one setup, or put one adjustable or fitted feature in the chain.

### 5b. Anything that moves, meshes or clicks: check both ends

Every moving fit has a smallest gap, so that it does not fuse or bind, and a **largest play, past which it stops
working**. Work out both, for each fit, before drawing. `--help fits` covers the small end. This is the large end:

| Mechanism | Work out | Aim for |
|---|---|---|
| Gears on loose bearings | How far the centers can part = play of both bearings added. Extra backlash = 2 x that x tan(pressure angle). Slop angle = total backlash / pitch radius | Centers part by under a quarter of the module |
| Click, detent, latch | Overlap left = drawn overlap - play of every part in the loop - 0.1 to 0.2 for the printer | At least 0.3 mm left, with the arm lightly sprung against it at rest. Printed in place it cannot touch while printing, so count that gap as play too, or add the arm afterwards |
| Key or slider in a slot | Tilt = total side play / guided length. Swing at the far end = tilt x reach | Reach no more than 2 times the guided length; swing under the gap to its neighbour |
| Several parts moving together (iris, linkage) | The same for one part, then remember that each pushes the next | Swing of one part under the seam between them |
| Must stay where it is put | What holds it: friction, detent, spring? Play holds nothing | Name the feature that holds it |

The aims are rules of thumb, so say so and let a test piece settle them.

**If the two ends cross, no gap will work.** This is common in print-in-place, where parts need about 0.4 mm to come
free but the gears or click need less. Do not pick a gap in the middle, and never open a gap to stop fusing without
redoing the large end. Change the construction instead:

- print the parts separately and assemble them, at the sliding gap from `--help fits`;
- run gears on a bought pin or screw, and put only the loose fit where looseness does no harm;
- spring the click arm into the teeth, so that it follows the play instead of losing contact;
- lengthen the guide, or guide at two places far apart.

Worked examples from real prints that failed loose: a click drawn 0.65 mm deep on a bearing with 0.55 mm play had
0.1 mm left, so it did not click. A 5 mm key in a 5.4 mm slot, guided over only 4.4 mm, let a blade swing 3.7 mm at its
tip, 41 mm away, against a 0.3 mm seam, so the iris jammed.

**Angle grows with distance**: a tilt over a short seat moves the far end by distance x play / seat length.
A 0.2 mm play over a 20 mm seat is 1 mm at 100 mm. Check this for anything that aims or reaches.

## 6. Prove it on the model

Write each interface as a `check` so that a later change cannot quietly break it, and run `--check all`:

```
check min_wall >= 1.2 mm                      // in the part's file
check distance(bore.wall, bolts.wall) >= 5 mm
check clearance(bracket, shaft) >= 0.2 mm     // in the assembly
check no_collisions(sweep: [])
```

- Declare every intended overlap (`fit t = threaded(...)`, `pressed(...)`, `pinched(...)`). Then a clash report
  with anything in it is a real fault. Never wave one through as "just the threads".
- Look at the place a failed `min_wall` names. An inlaid letter is usually harmless; a sliver between two
  holes is not. Move marks and text off thin places.
- FDM: `--overhangs all` again on the final shape. Moving fits: put the parts at the loose end of their play, not
  centered, and check that the teeth still mesh and the click still touches. A centered model hides looseness.
- Machined or moulded: `--draft` along the tool or pull direction.
- A load path gets a stress test with its target set first, and a one-line hand estimate beside it.
- Then the audit, on the copy you built:
  `grep -nE '// *(rough|measured):|^ *(check|datum|tolerance|fit) ' project/*.txt`
  Every interface from step 1 should show up here. An empty result on a part that fits something means this
  skill was not applied.

## 7. Plan the measuring before the making

- **Print the interface first.** Any print over about an hour, or that depends on a `rough` size, gets a
  small test piece: just the bolt pattern as a 2 mm plate, or a ring cut from the bore. Cut it from the real
  part, so that it tests the design and not a copy. It is also a quick way to measure a size you had to guess:

```
part "Hole pattern test piece" {
  material "PETG"
  made by print(walls: 2, infill: 15)
  // why: the first 2 mm of the real tray, so it follows the tray's own params
  whole = import("tray.part")
  sketch above on xy(202 mm) { all = rect(300 mm, 300 mm) }
  rest = cut(above, depth: 200 mm)
}
```

  Build it with `--only test_piece.part`, export it with `--stl FILE --only test_piece.part --on-bed`, and do
  not add it to the main assembly.
- **For a mechanism, print one working unit first**: one gear pair with its click arm, one blade with its slot and
  pin. Where the gap is the question, print that unit at three gaps, such as 0.2, 0.3 and 0.4 mm, marked on the part.
- When a print fails, ask which way: fused, stiff, loose, no contact, or came off the bed. Fix that cause, then redo
  both ends of step 5b. Remember the user's printer results for later designs, and use them in place of the guide's.
- Pick the 3 to 8 sizes that decide whether it works, and give for each: nominal, limits, how to measure.
  Measure from the datums. Ignore the rest.
- The tool should be at least 4 times better than the tolerance, ideally 10. A good digital caliper
  (about 0.03 mm) can judge 0.1 mm and coarser. It cannot judge an H7 bore, or hole position to 0.05: use a
  pin gauge, the mating part, or ask the shop for a CMM report.
- Ask for the measured sizes back. Put them into the params, or into a printer offset if all holes are off by
  the same amount, and note them as `// measured:`. Change the size that was wrong, not its neighbours.

## 8. Say where it stands

End the reply on a new or changed design with one status, in plain words:

- **Concept** - shape only; interface sizes are guesses. Say which ones, as the list to measure.
- **Ready for a test piece** - sizes measured or absorbed, checks pass; the fit is not proven.
- **Fit confirmed** - a printed or made piece was measured or tried by the user.

Give the print side of each printed part, and the play left in each moving fit, in the same reply.
Never skip a status, and never call a design with an unmeasured interface more than a concept. Name anything
not verified (heat, repeated load, screws, a check that said UNKNOWN). When parts are safety-critical, or go
on a machine other people work near, say that a qualified engineer must review them before use.

## Do not

- Put GD&T on a part nobody will inspect, or H7 on a printed hole.
- Give every dimension a tolerance. If everything is critical, nothing is.
- Ask about sizes that a standard, a datasheet or the user's earlier messages already give.
- Silently change a size that the user gave. If it cannot work, say why and offer the alternative.
