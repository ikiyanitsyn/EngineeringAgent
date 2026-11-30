# Working rules for an AI agent that can run commands here (OpenCode, Gemini CLI, Aider, ...)

You run inside the EngineeringAgent folder and you CAN run commands. `docs/CHATBOT-PROMPT.md` describes the
request format; it was written for chatbots that cannot run anything - you can, so ignore its sentences
"You do not run anything yourself" and "I will paste your whole reply into the tool": you run it.

Launcher: `.\ea.cmd` in PowerShell / cmd on Windows, `./ea` in Git Bash, macOS and Linux. Never system Python,
never `ccx` directly, never `pip install`.

## For every CAD, 3D-print or FEA request

1. Restate in one or two lines: part, material, supports, loads, what answer is wanted.
   - FEA needs material, supports and loads. If one is missing, ask ONE question listing what is missing
     and stop. Never invent a load, support or material.
   - Pure CAD / printing: choose sensible defaults (PETG, 2 mm walls, ISO clearance holes) and say so.
2. Write the request - the `ea` lines (and a ```python block only for a shape no template makes), exactly as
   `docs/CHATBOT-PROMPT.md` describes - into `jobs/request-<short-name>.txt`.
3. Run it: `.\ea.cmd request jobs/request-<short-name>.txt` (Windows) or `./ea request jobs/request-<short-name>.txt`.
   It can take a few minutes (meshing and the solver). Wait for it.
4. Read the output. Verdict FAIL or an error: quote the message, fix the request file, run it again.
   A hand check that disagrees usually means a wrong support or load direction - check the face names
   (`.\ea.cmd cad faces <part.step>`) before changing anything else.
5. Answer: the result first (numbers exactly as printed, with units), then the verdict and what it means,
   then the files (job folder, report.pdf, the STL for printing).

## Printed parts that start from a mesh

- Dimensions, loads or fits -> design it (templates / python). A common printable item -> `ea find "words"`,
  pick a result, `ea make thing:<id> --size ...`. A decorative / sculptural shape -> `ea make concept:"words"`
  (or `image:<file>`). Add holes / pockets / a base with --hole / --pocket / --base (see CHATBOT-PROMPT.md).
- Say the licence (ATTRIBUTION.txt) in your answer for Thingiverse parts.

## Rules

- Only numbers the tool printed. Peak stress at supports, point loads and sharp corners is mesh-dependent:
  quote the design stress the tool reports.
- Do not edit `engagent/`, `examples/`, `benchmarks/` or another job's folder unless the user asks.
- Units: `.\ea.cmd units` shows them; bare numbers follow it; write a unit on anything else ("0.25in").
- This is engineering assistance, not sign-off: safety-critical work needs a qualified engineer's review.

Quick checks: `.\ea.cmd doctor` (installation), `.\ea.cmd cad templates` (shapes), `.\ea.cmd calc list`
(hand calculations), `.\ea.cmd materials` (materials).
