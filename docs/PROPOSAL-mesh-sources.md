# Proposal (approved 2026-11-30, built): start a printed part from an existing mesh

Status: APPROVED by the owner 2026-11-30 and built (engagent/mesh.py, thingiverse.py, concept.py; `ea make
<mesh|thing:|concept:|image:>`, `ea find`). User guide section 4F; local generator: LOCAL-AI-OPENCODE.md section 11.

## The idea
For 3D-print requests, offer a second start besides "design from scratch in build123d":
1. **Search first:** find an existing design on Thingiverse, and adapt it.
2. **Concept first:** generate a creative shape (Meshy, or a free local text-to-3D model) and make it printable.

## Verdict
Both fit the goal for **printed, non-critical parts**:
- **Clips, adapters and holders:** the job is "something exists, adjust it".
- **Decorative and organic shapes:** build123d is poor at these.

Neither belongs in FEA or dimension-critical work. A downloaded or generated mesh has unknown tolerances, no
design intent and often a messy surface. build123d stays the default; the agent offers the other routes
only when they fit.

## The key: one shared foundation
Thingiverse, Meshy and a local text-to-3D model all deliver a **mesh** (STL / OBJ / GLB), so build the mesh
pipeline once:

1. **Import:** read the mesh, repair it (close holes, fix normals, make it one watertight solid).
2. **Fit:**
   - scale to the size asked;
   - orient for printing;
   - cut a flat base.
3. **Combine:** functional features from build123d, by boolean:
   - add: mounting holes, a magnet pocket, a base plate, a screw boss;
   - remove: material for clearance.
4. **Check:** the existing print check (wall thickness, overhangs, build volume), then STL / 3MF and the report.

This also serves the owner's own STL files, and the parts the issue bot already receives.

## The sources

| | Thingiverse search | Meshy (cloud) | Local text-to-3D (e.g. Hunyuan3D-2 mini, TRELLIS) |
|---|---|---|---|
| What you get | Real, often print-tested designs | Creative concept meshes from text or an image | Same kind of concept meshes |
| Cost | Free (app token from thingiverse.com/developers) | Credits / subscription (check current plan) | Free, private |
| Fits the PC? | - | - | RTX 3080 10 GB: yes, but **not at the same time as Qwen** (Qwen uses ~8.7 GB). The launcher would need a "3D mode" that unloads Qwen. |
| Caveats | Licences vary (many CC BY-NC): store attribution, no commercial use unless the licence allows; mostly STL only | Sizes not exact; surfaces need repair; texture is lost when printing | Slower; quality below Meshy; setup work on the PC |

How the local Qwen fits in: it picks the route from the request ("decorative / organic" -> concept;
"common functional part" -> search first; "dimensions / loads" -> build123d), writes the search query or the
3D prompt, then drives steps 1-4 with the same `ea` commands.

## Suggested order (if approved)
1. Mesh foundation plus your own STL files (one session). Useful at once.
2. Thingiverse search: `ea find "<query>"` (results with licence, link, picture), then `ea make thing:<id> ...`.
3. Concept route: Meshy if you have credits, or the local model on the PC with a "3D mode" in the launcher.
