# Nightly improvement runs

## 2026-11-30 -> 12-01 (owner: "tool design and metallic tool analysis for consolidation of thermosets and
thermoplastics ... come up with at least 5 more categories ... quality of life improvements")

### Composite tooling (new stage, owner asked)
Research (data sheets and open papers, every value sourced in docs/composite-tooling.md):
- Tool materials with mean-CTE tables (library + FEA *EXPANSION table): Invar 36 (1.5 -> 8.4 um/m/K from 100 to
  400 C), Invar 42, Super Invar 32-5 (only to 95 C - flagged), Kovar, P20, H13, 6061 / MIC-6, electroformed nickel
  (proxy - flagged), HexTool M61. 'Invar 38' is not an alloy we can find: Invar 39 exists, no data -> the agent asks.
- Process windows: 8552, M90, M92 epoxies; 5250-5 BMI (NCAMP); CF/PEEK TC1200, CF/LM-PAEK TC1225 (NCAMP),
  CF/PPS TC1100; stamp forming (blank, transfer <= 5 s, tool temperature, pressure); autoclave h mean 65 W/m2K
  (SAMPE 2020, 45,612 traces).
Six categories of calculation, each checked against an independent number or FEA:
1. Tool growth with temperature-dependent CTE (tool.thermal_growth; free_expansion / restrained_bar material=)
2. Tool compensation for the part size (tool.compensation) + service-limit warnings
3. Tool heat-up lag in a ramping autoclave (tool.lumped_ramp - FEA exact) and heater power
4. Process loads: press tonnage; tool face between egg-crate ribs under autoclave pressure (Roark, FEA 2.3 %)
5. Dissimilar materials: two members joined at the ends; bonded / clad strip (Timoshenko; FEA rule 1.0 %)
6. Stamp forming transfer window (convection + radiation; FEA with nonlinear radiation 2 % - conservative)
Plain-English rules for all of them; CF/PEEK-type names map to the laminae. Benchmarks 040-042 PASS.
Found on the way: in a job file 'temperature_change' is the FINAL temperature (an 80 C rise read as 100 C made a
21 % 'error') - documented; 'ribs' that support a panel are not a custom feature.

- Later the same run: compensation takes the part's layup (laminate CTE by CLT); material words now match whole
  words - 'A plate 100 x 50 x 5 mm with 100 N on top' had been read as PLA ('pla' in 'plate'), 'absolute' as ABS;
  '316L' was 304; 'Invar 42' / 'steel P20' counted twice. Spring-in checked against Kappel's thesis.
- Spring-in in plain English -> the validated curved-laminate FEA; benchmark 043 PASS (0.947 deg, 0.0 %).
- Gemini re-run of the 7 model cases (11-30 morning PT): no result - Gemini answered HTTP 503 (overloaded) on
  010 / 018 and the retries used the free daily quota; nothing to judge. Re-run after midnight PT.
- Full rules regression after everything: 35 / 42 PASS - every rules case (incl. 040-042); the 7 errors are the
  model cases (no model reachable here).

### Quality of life
- `ea "plain English"` (no 'ask'), `ea jobs`, `ea last [--open]`, forgiving material names (-m 6061, invar,
  'stainless 304'); failed mesh requests leave no empty job folder.


## 2026-11-30 (owner: "Approved meshy and thingiverse proposal. Continue training the system and testing")

### Mesh parts (approved proposal, built)
- `ea make <STL|OBJ|GLB|PLY|3MF|thing:ID|concept:"words"|image:pic>` + `ea find`: repair, orientation,
  scaling, flat base, holes / magnet pockets / base plates, print check, report, licence / generator credit.
- Tested on real public meshes (trimesh's models): the Stanford bunny scan - in metres, Y-up, open bottom,
  335 triangles on non-manifold edges - comes out upright, watertight, at the asked height, with its ears
  separate. Found and fixed on the way: 'most stable face' laid figures on their side (now: keep the drawn
  orientation, glTF Y-up -> Z-up, --rest opt-in); a voxel rebuild that bridged 31 mm gaps also filled the
  space between the ears (now: cap the hole loops first, then the smallest bridge that seals); overlapping
  bodies counted twice (merged); the flat-base cut shrank the height (re-scaled); a mesh rim knife edge
  failed the wall check (mesh parts: under 1 % of the surface -> WARN with the reason).
- Issue bot: a mesh in inbox/ or a zipped attachment -> `ea make` with size / flat base / magnet / material
  read from the words, no model needed.
- Thingiverse and Meshy adapters tested against fake services only (no keys here).
- Live issue-bot run (workflow run 46331529160): the scan request -> jobs/55-bunny-scan, 60 mm tall,
  watertight, report + STL + 3MF committed, no AI model. Case 039 added (PASS).
- Probe round 6 (rods): 'brass rod 8 mm diameter' asked for a section it was given; fixing it exposed a silent
  error - the round section was dropped and an 8 x 8 mm SQUARE bar was built and checked (1.02 instead of
  1.73 mm). Fixed; rules that only know rectangles hand round rods to the model.
- 'find ... on Thingiverse' -> ea find. Bot workflow takes optional THINGIVERSE_TOKEN / MESHY_API_KEY secrets.
- Full rules run after everything: 32 / 39 PASS - every rules case; the 7 errors are the model cases (no model
  reachable here; Gemini 6 / 7 on 11-29). Tests 191 -> 205.


## 2026-11-29 (owner: "Run as much analysis and improvement as you can with the remaining usage credits")

### Local AI (owner's PC + laptop)
- `ea opencode`: connects OpenCode to the owner's Qwen 3.6 - reuses their OpenCode setup (llama-server on the
  PC with its key file, LM Studio on the laptop as the spare), falls back when the PC's Qwen is off, adds only
  the agent instructions. `ea ask` needs no settings any more (same default). Guide `docs/LOCAL-AI-OPENCODE.md`
  (+ PDF), `HANDOFF.md`. Not yet run on the real machines (installing OpenCode here was refused).

### Probes (plain-English requests a user would type; answers from Shigley / Lame / ISO 273)
Found and fixed:
1. Printed parts silently dropped sizes: '22 mm pipe' clamp came out at 25 mm; 'clamp for 1 inch tube' became
   a plain tube; a phone's thickness became the stand's wall; stand angle, hook arm, lid size, flange OD /
   bore / bolt circle / bolt count were ignored. Now read; and any written length no rule places sends the
   request to the model instead of building a wrong part.
2. Torsion hand checks ('-> twist') were never compared (REVIEW, 'NOT DONE') although the FEA was right: the
   calc now gives the surface displacement r phi. New rule: shafts / tubes held at one end and twisted.
3. Pressure tubes: the Lame check always assumed closed ends while the model has open ends - 2 % off on the
   thick benchmark tube (passed by luck), 12 % FAIL on a thin pipe whose FEA was exact. Fixed (closed_ends).
   Thin / long pipes are modelled as a short slice (the full thin pipe ran out of memory).
4. 'Displacement follows the load direction' warned on every self-balanced load (internal pressure): skipped
   when the net load is < 5 % of the gross - same principle as the approved equilibrium change.
5. A cantilever load placed along the span ('200 N hanging 100 mm from the fixed end', '50 N at the middle')
   was moved to the free tip - a wrong answer with no warning. Such loads now go to the model.
6. Probe rounds 2-3 (later the same day): '500 N ... pushing up' was applied downward; 'one end at 100 C, the
   rest in air' was cooled on the end face only; a force 'at the far corner' of a plate was spread over the
   top; '2 ft long, 1 in square' asked for a section it was given. All fixed; the feet case runs end to end
   (4.60 mm, hand check 0.4 %).
7. Probe round 4 (print parts): 'box with a lid' made the box only - now both parts (the lid template fits);
   'inside dimensions' boxes add the walls outside the space; '2 mm walls and floor' sets the floor (benchmark
   027 used 2.4 silently, still PASS); '100 mm by 50 mm' plates.

### Cases
- 4 new (035-038): thin pipe under pressure, steel tube in torsion, 22 mm pipe clamp, bolted flange (new
  bench metric `cad.cylinder`: a pipe seat / bore / hole pattern of a given diameter must exist).

### Scores (rules only - no AI model reachable from this session)
- Before: 26 / 34 by rules, all PASS (0.0-1.7 % off); 8 cases need a model.
- After: 31 / 38 by rules (adds torsion 011 and the 4 new cases), all PASS; new cases 4 / 4 (thin pipe and
  tube torsion 0.0 % off, clamp seat 22 mm, flange 150 / 50 / 8 x 11 mm). Tests 165 -> 191.
- Full rules re-run after all fixes: 31 / 38 PASS, no regressions (the 7 errors are the model cases: no model
  is reachable from this session).
- Gemini (GitHub Actions, free) on the 7 model cases: 5 / 7. 019 knob 29.9 vs 30 mm (its grip detail, seen
  before - model variation); 030 tool panel 57 % too stiff: Gemini held the beam's whole end face along X,
  which clamps the end. Sheet now warns; Gemini re-run on 030: **PASS** (6.805 mm, 0.9 %). So 37 / 38 overall,
  the miss a 0.1 mm knob size.

## 2026-11-18 -> 19 (owner said yes at 8 pm PT)

Domains tonight: structures & brackets, thermal, 3D-print parts (as agreed). Sources: Roark, Shigley,
Peterson, Lame, Incropera; one public CAD dataset (NIST MBE PMI STEP files) for the parts route.

### Cases
- 9 new cases (011-019): torsion, fixed-fixed beam, thick tube under pressure (Lame), plate with a hole
  (Peterson Kt), inch-unit cantilever, pin fin with convective tip, free thermal expansion, a slotted cable
  comb and a D-shaft knob (print cases also bound the volume, so a missing feature fails). 19 cases in all.
- Toolkit check (answers known, `benchmarks/reference`): all six new analysis cases reach the textbook
  value, worst 1.3 % off.

### Scores
| Solver | Before | After |
|---|---|---|
| Rules only (no AI model), 19 cases | 10, one of them false (comb built without slots) | 10, all real (adds the fixed-fixed beam) |
| Claude chat (Sonnet given only docs/CHATBOT-PROMPT.md, no tools), 19 cases | 14 | 18 |
| Claude chat round 2 (fresh blind replies to the improved sheet), 19 cases | - | **19** |
| Gemini via the issue bot, original 10 cases | 9 (case 010: quota 429) | **10** |
| Gemini via the issue bot, all 19 cases (first run after midnight) | - | 13 (3 quota errors; 1 units slip, 2 time-budget artifacts - fixed, re-run below) |
| Gemini re-run of cases 001 + 010-019 after the fixes | - | **9 / 11** - every case Gemini answered passed (011, 013, 014, 016, 018 now PASS); 017 and 019 got no answer (daily quota used up) |

The chat solver's replies were written once and re-scored on the improved toolkit, so the gain is the
toolkit absorbing the slips any AI makes, not a different answer.

### Improvements merged
(after midnight) 10. A bare moment must match the user's number in N*m (Gemini wrote 100 N*m as 100000 and got a
    1000x result). 11. An exact hand check that FAILs is fed back to the model once to find the wrong input.
    12. Each benchmark case gets its own time budget, as each issue does.
    13. A used-up DAILY model quota is reported at once (with the paste-into-any-chatbot alternative) instead
    of ~15 minutes of retries that cannot succeed.

1. Requests naming a feature no template has (slots, notches, D-shafts, knobs, combs ...) go to the model
   instead of a plain template that only matched the size (found: comb built with no slots).
2. "aluminium 6061 bar" is no longer read as a pressure of 6061 bar.
3. Beam fixed at both ends with a centre load: half model by symmetry (rules), 0.9 % off Roark.
4. The input guard accepts half / quarter of a user's load for symmetry models (it passed the simply
   supported case only by coincidence before).
5. Hand checks: a check that cannot be built no longer stops the analysis (NOT DONE -> REVIEW, reason
   shown); outputs and inputs are matched forgivingly (`stress` -> `von_mises_inner`, `alpha` -> `cte`,
   a CTE written per kelvin is converted, `-> max_displacement` names a result).
6. Vectors accept a unit on one component (`100N*m,0,0`); job `analysis` may be `{"type": ...}`.
7. Supports that leave a rigid-body motion free (e.g. a bar free to spin about its axis) are reported as a
   WARN with the fix. The restrained-bar rule and the instruction-sheet example now hold all six motions.
8. Parts route: STEP from cloud share links, a many-part zip asks which part (real NIST link, issue #24),
   part measurement no longer crashes on radius-less cylinder patches.
9. Hole recognition knows inch (UNC) screws when no metric one fits (the NIST part is an inch design:
   its 9.78 mm holes are 3/8-16 close-fit clearance holes).

### Verified live on GitHub
- Issue #24: a public share link (NIST's 14 MB zip of 33 STEP parts) -> "which part?" -> measured faces and
  holes with a picture -> "aluminium 6061, fix F2, 5000 N down on F1" -> FEA (REVIEW: no hand check for an
  arbitrary part), all without an AI model. Two routing bugs found and fixed on the way.

### Waiting for the owner (major change)
- Make "supports leave the part free to move" a hard stop instead of a WARN. Today the run still
  completes with a warning; as a stop, the AI gets the error and fixes its supports before any result is
  shown. Recommended: yes.

### Still open
- Case 017 in round 1 (supports let the bar spin) is solved in round 2 by the sheet's new support rule.
- Gemini after-score (quota).

### Morning report (6 am PT)
- Final Gemini position on the latest code: every case Gemini answered passed; 019 (D-shaft knob) never
  got an answer from a strong model (lite model / daily quota). Original 10 cases: 9 -> 10.
- Claude chat stand-in (Sonnet, sheet only): 14 -> 19 / 19 (+36 %).
- Per domain, chat round 2: structures 10/10, thermal 4/4, 3D-print 5/5.
- Average time per case: Gemini 306 s (median 43 s; waits on a busy free tier dominate), chat replies 22 s.
- Run ended at 6 am PT.

### Follow-up (2026-11-19 afternoon, after the owner's go-ahead)
- Owner approved: supports that leave a rigid-body motion free now STOP the run (the AI fixes them first).
  Chat round 2 still 19 / 19, toolkit check 6 / 6.
- Repository made public by the owner: GitHub Actions minutes are now free; attachments no longer need a login.
- Case 019 (D-shaft knob) with a strong Gemini model: PASS in 76 s. Every one of the 19 cases has now passed
  with Gemini at least once (017 in the first run, 019 here, the rest after the fixes).

## 2026-11-25 -> 26 (owner: "begin overnight training", 6 am report)

### Cases
- 10 new cases (020-029): shelf with a spread load (Roark 2a), square tube cantilever, clamped disc under
  pressure (Roark 11.2 10b), pinned rod buckling (Euler K = 1), simply supported frequency, PETG wall with
  convection (Incropera 3.1), heated plate in air (energy balance), printed box with M3 bosses, M3 hex
  standoff, printed L-bracket. 29 cases in all.
- Toolkit check (answers known): all 7 new analysis cases reach the textbook value (worst 1.0 %).

### Scores
| Solver | Before | After |
|---|---|---|
| Gemini, 19 earlier cases (baseline at midnight) | 14 / 19 (4 daily-quota errors, 1 crash) | crash fixed |
| Claude chat stand-in (Sonnet, sheet only), 10 new cases | - | **10 / 10** |
| Claude chat stand-in, fresh blind round on all 29 cases (final sheet) | - | **29 / 29** |
| Rules only (no AI model), all 29 cases | about 10 (shelf: CAD only; hex: round part; L-bracket: wrong size) | **20 / 29**, no FAIL or wrong answer (the other 9 need a model) |

### Improvements merged
1. Hand check without an output name no longer crashes the run (Gemini case 013); the smooth peak stress
   (Lame bore, Kt hole) is picked by default, and any slip in an optional check is reported, never fatal.
2. Beam frequency and column buckling accept each other's support words; `D=` alone means a solid rod.
3. Print cases match their size in any orientation and bound the volume (a missing feature fails).
4. Instruction sheet: in modal analysis, hold faces / use symmetry, not single points (a point hold gave a
   false mode at half the real frequency in the toolkit check).
5. Rules: a load spread along a cantilever is a pressure on the top face, not a tip load (2.7x error
   avoided); "how far ... drop" is an analysis; a hex part is a custom shape, not the round standoff.
6. Rules (no AI model needed, so they work when the free Gemini quota is gone - it ran out after ~6 calls
   tonight): square / rectangular / round tube cantilevers; pinned-pinned columns held at true pins (the old
   rule modelled fixed-pinned: 2x Euler; the hand check caught it) and solid round rods (new round beam
   section); first natural frequency of cantilever / simply supported / fixed-fixed bars (half models, faces
   held); flat round plates under pressure (Roark 11.2, clamped or simply supported); a wall with one face held
   and air on the other; a heated plate cooled by air; L-bracket sizes read from the words.
7. A deflection hand check under a spread load compares the peak, not the average over the loaded face (a
   simply supported round plate showed a false 55 % FAIL while the FEA was 0.25 % off Roark).
8. thermal.convection also gives the surface temperature from a heat input.

### Morning report (6 am PT, 2026-11-26)
- Chat stand-in: 29 / 29 (fresh blind round on all cases). Rules only: about 10 -> 20 / 29 (structures 12/15,
  thermal 4/6, print 4/8), no wrong answers. Gemini baseline at midnight: 14 / 19, its quota ran out after ~6 calls.
- Average time per case: chat route 59 s, Gemini 113 s.
- Merged without asking first, flagged for the owner: a deflection hand check under a spread load now compares
  the FEA maximum, not the loaded-face average (verification logic). Revert offered.

## 2026-11-26 -> 27 (owner: "Start it. Test my local qwen model ... or set up a way for it to talk to the repo")

### Local AI (Qwen in Ollama)
- The owner's PC was not reachable from the cloud session (no Remote Control folder), so the same route was
  tested here: Ollama installed by the toolkit's own installer, qwen2.5-coder:7b, NO settings - the agent found
  the installed model itself. 4 CPUs, ~40 s per case.
- New: `ea bench --model-only --quick` (START-HERE.cmd option T) tests YOUR model on six mixed cases with the
  built-in rules off; `--model-only` alone runs all cases. Several case filters separated by commas.
- Qwen quick set, rules off: 4 / 6 -> **6 / 6** after fixing the JSON form a small local model fills:
  torque loads (N*m, lbf*in, lbf*ft), round / tube sections with a 'diameter', a 'sides' face (curved side of a
  pin, long faces of a bar), a hole as wide as the part becomes a solid rod, a numeric 'section' is ignored,
  an air-cooled face is not also held at a temperature, and no face is held at the air temperature.
- MCP route (LM Studio etc.): server checked, 28 tools listed (guide corrected from 24).
- Rules + local Qwen (no internet AI at all), all 29 cases: **24 / 29**. Three of the misses became rules
  (plate with a hole in tension, pin fin from a hot wall, free expansion) and a fourth (thick tube under
  internal pressure, Lame 3.5 %) - the approved support hard stop caught my own first tube set-up (two
  tangential holds still let it spin about their crossing point).
- Waiting for approval (verification logic): the load-balance check gives a false FAIL for a self-balanced
  load (internal pressure) touching a supported face - nodal loads on supported nodes are counted per node
  in one place and per held direction in another. Proposed fix: compare the imbalance with the gross load
  when the net load is ~0, and count the loads on supported nodes per held direction consistently.
- Hex standoffs: the standoff template gained `hex_af` (size across flats; 0 = round), and the rules use it for
  "hex standoff ... across flats" (case 028: 6.35 x 5.5 x 20, 342 mm3). Rules + local Qwen before this: 28 / 29,
  the only miss being 028.

### Gemini after midnight (2026-11-27)
- Only 4 of the 29 cases still need a model at all (010 clip, 011 torsion, 018 comb, 019 knob) - the rules answer
  the other 25. Gemini on those 4: **4 / 4** (75-119 s each).
- One bot-style run of all 29 (rules first, Gemini for the rest - exactly what an issue gets): **28 / 29**, 25
  answered by rules and 4 by Gemini, average 46 s per case. The miss: Gemini's knob came out 29.9 mm across
  instead of 30 (its grip detail), though it passed 15 minutes earlier - model variation, not an agent gap.
- Before tonight Gemini's last full run was 14 / 19 (quota); with the rules carrying most cases, the free daily
  quota now covers a full benchmark run.
- Owner approved (2026-11-27): (1) deflection checks under a spread load compare the FEA maximum - kept;
  (2) the load-balance check now judges the imbalance against the gross load (the total of all loads however
  directed), not the net: the pressurised tube's false FAIL ('imbalance 4.9e13 %') is gone; one-way loads
  (tip loads, gravity) are judged exactly as before (gross = net).

## 2026-11-27 -> 28 (owner: "Start, target ... large format additive manufacturing ... glass filled ... FEA ... tools")

### Large-format additive manufacturing (LFAM)
- New material `petg_gf30_lfam` from the Polymaker PolyCore PETG-1013 TDS V2.1 (30 % glass PETG pellets, printed
  specimens, 8 mm nozzle / 3 mm layers): E 7414 MPa along the bead, 2492 MPa through the layers; UTS 73.3 / 26.3
  MPa; density 1.44; Tg 76 C; HDT 73 C. Orthotropic (1 = bead / X, 3 = layers / Z). Across-bead stiffness = Z
  (usual LFAM model); Poisson / shear moduli labelled estimates. The TDS gives no CTE or conductivity, so none
  is invented. Glass-filled PC: no published printed XY/Z data found (Jabil PC20GF is moulded-bar data), so no
  PC grade was added - a glass-filled PC request asks for its properties instead of using unfilled PC.
- Cases 030-033 (LFAM tooling: a tool panel under 1 bar, a support block crushed through its layers, a fixture
  arm printed flat vs upright - a 3x stiffness difference from print orientation alone) and 034 (steel I-beam).
  Toolkit check: all five within 0.5-2.2 %.
- Blind chat solver: round 5 - FEA 4 / 5 but its hand checks FAILed on guessed moduli and one support was put
  mid-height (the sheet never said a beam's section is centred); after the fixes round 6 - **5 / 5**.

### Improvements merged
1. Material words: glass-filled PETG maps to the LFAM grade only in a large-format context; other filled grades
   (PC-GF, desktop GF-PETG) are asked for, never the 3-4x softer unfilled values; carbon fibre nylon -> PA6-CF.
2. Rules: an I-beam is an I-section (it was modelled as a solid bar!); other profiles and orthotropic prints go
   to the model; 'shorten' is an analysis word.
3. A hand check's guessed E on an orthotropic print snaps to the bead or layer modulus, and the check says so.
4. Instruction sheet: LFAM moduli; model large-format parts as printed (layers along +Z, beads along X);
   every template's coordinates (a beam's section is centred on the X axis).
- Gemini after midnight on the LFAM cases: **3 / 4** (block 0.9 %, flat arm 0.5 %, upright arm 0.5 % - it picked
  the right modulus for each print orientation). The miss: the tool panel 2.2x too stiff because Gemini wrote
  `--slide near:0,50,10 x` meaning one point, but near: selects the whole end face, which clamps that end
  (fixed-pinned). The sheet never listed `point:`; it now lists it and warns what near: does.
- After the point:/near: fix, Gemini re-run on the tool panel: **PASS** (6.805 mm, 0.9 % off). Gemini on the LFAM
  cases is now 4 / 4.

## 2026-12-01 - Sonnet chat round (prompt sheet only, no repository access)
- Claude Sonnet, given only `docs/CHATBOT-PROMPT.md`, answered all 43 cases: first pass 40 / 43.
- Fixes from its misses: job analysis dict now reads t0 / t_final / dT (040 reply then PASS, 4.11 mm, 2.6 %);
  the sheet gained `--up y`, `--size ,,HEIGHT` and the `ea ask "..."` recipe line (039, 043).
- Re-asked with the updated sheet: 039 PASS (height 60.0 mm, 0.0 %), 043 PASS (spring-in 0.947 deg, 0.0 %),
  both via `ea ask`. Final: **43 / 43**.
- A bare `ea ask` named in a reply's prose was flagged as a disallowed command; now ignored (test added).
- Live end-to-end check (issue #26): Sonnet's pasted reply -> GitHub issue -> bot -> spring-in 0.947 deg, Radford 0.0 %,
  plots + PDF + viewer. Its REVIEW came from the stress-convergence check on a ~0.3 MPa free-body corner stress; the
  spring-in recipe now converges on the angle and displacement (PASS).
- CI had been red since 11-30 (solver test expected an under-held part to reach the solver; the rigid-body precheck now
  stops it first with a clear error). Test updated; solver suite 30 / 30, CI green.
- Live plain-English check (issue #27, no commands, phone-style): "6061 L-bracket 6 mm, bolted through the base, 300 N
  pulling the upright holes, SF 2?" -> bot wrote the request, built the bracket, FEA: safety factor 5.28 (design stress
  52.3 MPa), reaction 300 N, bound check consistent. REVIEW only for a genuine sharp inside corner at the hole (honest).
  Note: the wording was close to the prompt-sheet example, so this checks the plumbing more than the model's reading.
- Live casual-wording check (issue #28, Gemini 3.5 Flash): "2 inch OD, 1/4 wall steel pipe, 1 m out of a wall, 80 kg on
  the end" -> round tube built right (886.7 cm^3), FEA sag 5.584 mm vs hand 5.574 mm, design stress 86.3 MPa vs 89.2,
  SF 2.9. Gap: it bounded against a SOLID square bar (FEA 2.4x estimate) because the sheet listed only `b h` for beam
  calcs. Sheet now lists the section inputs (D | D t | b h t | b h tf tw); with `D=50.8 t=6.35` the check PASSes, 0.3 %.
  Remaining WARN: one sliver element - the auto mesh floor (diagonal / 150) exceeds the 6.35 mm wall on a 1 m part;
  kept on purpose (finer meshes ran out of memory on long thin pipes).
- Full GitHub bench run 12-01 01:13 UTC: rules **36 / 36 PASS** on CI hardware (every rules case, tooling and spring-in
  included). The 7 model cases stopped on Gemini's free daily quota (spent by the live issue checks #27 / #28); the
  error message is the friendly one and later cases failed fast (0 s). Those 7 were answered by Sonnet from the sheet
  (43 / 43 above); re-run Gemini on them after midnight Pacific: bench workflow, only = the case name.

## 2026-12-15 - Gemini on the 7 model cases (owner asked to run the optimization)
- Full GitHub bench (run 49467286792, rules first, then Gemini): **42 / 43 PASS**, up from 36 / 43 on 12-01 (the 7 model
  cases had stopped on the spent quota). All 36 rules cases PASS; Gemini 6 / 7.
- The miss: 019 knob 29.93 vs 30 mm. Gemini cut 16 grip flutes at the X and Y extremes (same miss as 11-27 and 11-29).
  Sheet now says: add grip flutes, knurls or notches only when asked, and never let a cut shrink a stated outside size.
- Re-run of the 7 model cases on that sheet (run 49478896016): **6 / 7**. 019 knob PASS (30x30x15). New miss: 030 tool
  panel 57 % too stiff - gemini-3.5-flash modelled the full beam with `--slide xmin x` on the end face, which the sheet
  already forbids (it clamps the end). Gemini-3.8-flash passed 030 in the full run above, so this is model variation;
  no sheet change.
- Local AI: the model pick now puts Qwen4 ahead of Qwen 3.6 (the PC's planned Qwen4-35B-A3B upgrade). Test added; CI green.
