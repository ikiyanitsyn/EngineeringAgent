# Handoff - EngineeringAgent (keep current; read this first in a new chat or with another AI)

Updated: 2026-12-25. Branch with all work: `claude/wonderful-cerf-u9mbnt` (public repository).

## What this is
Plain English -> CAD (build123d), 3D-print check, FEA (Gmsh + CalculiX), hand checks and a PDF report. Any
AI can drive it through `./ea` (Windows: `.\ea.cmd`). Rules: `CLAUDE.md` / `AGENTS.md`; beginner guide
`docs/USER-GUIDE.md`; local AI guide `docs/LOCAL-AI-OPENCODE.md`.

## Ways in (all working)
- Claude Code in this folder (best).
- A GitHub issue (no install): the bot runs rules first, then a free model. It handles drawings (PDF/PNG),
  STEP files stored in the repository, and public share links.
- Any chatbot plus `docs/CHATBOT-PROMPT.md`, then paste the reply into an issue or `ea request`.
- OpenCode or `ea ask` with the owner's own Qwen 3.6 (below).

## Owner's hardware and local AI (no secrets here; keys stay in files on the machines)
| | PC "hpomen" | Laptop |
|---|---|---|
| Hardware | HP OMEN 30L, Ryzen 5 5600X, RTX 3080 10 GB, 64 GB RAM, Windows 11 | MSI GF75, i5-10300H, GTX 1650 Ti 4 GB, 32 GB RAM, Windows 11 |
| Model | Qwen3.6-35B-A3B UD-Q4_K_XL in llama.cpp `llama-server`, port 8080, API key (file), ctx 65536, ~53 tok/s | same model (Q4_K_M) in LM Studio 0.4.29, port 1234, ctx 8192 (raise to 32768 for agent use), ~18 tok/s |
| Switch | Desktop shortcuts Qwen ON / OFF; auto-unloads when a game starts; needs ~8.7 GB free VRAM | LM Studio Developer tab > server on |
| OpenCode | 1.19.6 (v1 config format), global config in `~/.config/opencode/`, Tavily web search MCP | 1.19.6; providers `pc` (hpomen.local:8080, key file) default + `lmstudio` spare |

How EngineeringAgent uses it: `.\ea.cmd opencode` in the EngineeringAgent folder reuses those OpenCode
settings unchanged and adds only the agent instructions (`opencode.json`, git-ignored). It falls back to LM
Studio when the PC's Qwen is off. `ea ask` / START-HERE need no settings: they find the same default.
The VRAM budget matters: Qwen uses ~8.7 GB of the 3080's 10 GB, so any other local GPU model (for example
a local text-to-3D model) has to run while Qwen is off.

## State (2026-11-30)
- 38 benchmark cases (structures, thermal, 3D print, large-format printed tooling). Rules alone answer 31,
  all PASS; the other 7 need a model (Gemini 11-29: 6 of 7 after a sheet fix - only the knob's
  29.9 vs 30 mm missed). 39 cases after 11-30 (039 scan ornament); rules 32 / 32 PASS. Tests: 205.
- 12-01 regression: 42 cases, rules 35 / 35 PASS (tooling 040-042 included); 043 spring-in added (PASS). Tests: 222.
- 12-01: Sonnet chat round (sheet only): 43 / 43 after sheet fixes (benchmarks/NIGHTLY.md). Tests: 225.
- 12-01: chat reply -> issue -> results verified live (issue #26, PASS). CI green again (solver suite 30 / 30).
- 12-01: AI model calls cap at 12 per question and skip to the next model on 503 (an overload had burnt the
  free Gemini quota). Next Gemini run of the 7 model cases: after midnight Pacific.
- 11-29 fixes: printed parts keep every size; torsion rule and check; open-ended pipe check; off-tip loads go
  to the model; 'pushing up', fins, plate corner loads, feet (see benchmarks/NIGHTLY.md).
- 11-30: mesh parts built (owner approved): `ea make <file.stl|thing:ID|concept:"words"|image:pic>` with
  repair / orientation / scaling / holes / magnet pockets / base plates, `ea find` (Thingiverse); the issue
  bot makes a mesh in `inbox/` or a zipped attachment printable with no model. Keys needed for the online
  sources: THINGIVERSE_TOKEN (free), MESHY_API_KEY (paid credits); local Hunyuan3D-2 = pictures only.
- Scheduled check-ins (8 pm / 6 am) are paused at the owner's request; the subscription ends Dec 1.

- 12-01: composite TOOLING stage started (owner asked): tooling alloys with CTE-vs-temperature tables, six
  calculation categories (growth, compensation, heat-up / heater power, press / autoclave loads, dissimilar
  materials, stamp-forming window), benchmarks 040-042; guide `docs/composite-tooling.md`. Quality of life:
  `ea "..."`, `ea jobs`, `ea last`.

- 12-25: skill `3d-builds-dfm` (manufacture, datums, fits, measuring, for the 3D Builds artifact); findings in
  `docs/3d-builds-dfm.md`. Checked against four owner designs and the owner's print failures (no good print side, gears / click / iris
  keys too loose); loads by itself in new headless sessions (6 of 6 behaved as intended);
  not yet tried in claude.ai with a real 3D Builds design.
- 12-25: one-sentence tests, new session on a clean clone with nothing installed. Hook request -> STL, report, about 3.5 min.
  "Will a 6061 bar hold 500 N" -> installed, solved, hand-checked, report, 52 s (before the wording fix it was answered
  from memory). A steel bracket question in inches chose FEA and started solving, but a restart cut it off: no result.
  Test clones must sit outside the temp folder, or CLAUDE.md is not loaded.

## Open items
0. `3d-builds-dfm`: owner to try it in a new claude.ai chat and say whether it loaded and helped; then tune.
1. Owner tests: OpenCode + Qwen on the PC and laptop (`.\ea.cmd opencode`), a file dragged into an issue,
   and a free claude.ai chat with the prompt sheet.
2. Mesh route: verify Thingiverse against the live API with the owner's token (field names unverified: the
   developer pages refuse automated reads) and Meshy with a real key; optional "3D mode" in the owner's
   Qwen launcher to run Hunyuan3D-2 locally (`docs/LOCAL-AI-OPENCODE.md` section 11).
3. Composites / tooling: next - Invar weld / thermal-cycling guidance (no open data found). Laminate CTE in
   tool.compensation is done (a layup in the request, e.g. "quasi-isotropic", goes through CLT).
4. Done 12-15: full GitHub bench 42 / 43 (Gemini 6 / 7); knob size fixed in the sheet; 030 tool panel is the one
   case Gemini (3.5 flash) still misses at times. See benchmarks/NIGHTLY.md.
5. PC Qwen4-35B-A3B upgrade (planned 12-12, not confirmed done): the model pick already prefers Qwen4; after the
   upgrade, re-run `.\ea.cmd opencode` so OpenCode picks up the new model id.

## Next steps for an AI picking this up
Run `./ea doctor` (setup: `bash scripts/setup.sh`). Then run `./ea bench --only <case>` for anything you
change, and `.venv/bin/python -m pytest -q` before every commit. Log nightly work in `benchmarks/NIGHTLY.md`.
