# Benchmark scoreboard

2026-12-01 01:13 - **36 / 43 PASS** (solved blind from the plain-English prompt; answers from the cited source).

| Case | Outcome | Answered by | Time | Detail | Source |
|---|---|---|---|---|---|
| 001-cantilever-mass | PASS | rules | 12 s | max_displacement: 0.9388 (0.3 % off, tol 5 %) | Roark's Formulas, Table 8.1 case 1a (cantilever, end load), with shear |
| 002-simply-supported | PASS | rules | 5 s | max_displacement: 0.1182 (1.7 % off, tol 7 %) | Roark, Table 8.1 case 1e (simply supported, centre load) |
| 003-column-buckling | PASS | rules | 13 s | buckling_factor_1: 6.915 (0.1 % off, tol 5 %) | Euler buckling, fixed-free (K = 2) |
| 004-cantilever-frequency | PASS | rules | 87 s | frequency_1: 45.54 (0.4 % off, tol 5 %) | Euler-Bernoulli beam, clamped-free, first mode |
| 005-hot-bar-convection | PASS | rules | 2 s | min_temperature: 96.19 (0.0 % off, tol 1 %) | Incropera 3.1.3, thermal circuit |
| 006-restrained-bar-heating | PASS | rules | 4 s | max_von_mises: 126 (0.0 % off, tol 3 %) | sigma = E alpha dT (bar held axially at both ends) |
| 007-bonded-bars | PASS | rules | 45 s | max_displacement: 0.04806 (0.3 % off, tol 3 %) | series springs: P L1/(A E1) + P L2/(A E2) |
| 008-printable-box | PASS | rules | 1 s | cad.size: 110x75x45 | dimensions as asked |
| 009-m5-spacer | PASS | rules | 0 s | cad.size: 12x12x15 | dimensions as asked; ISO 273 medium clearance 5.5 mm |
| 010-cable-clip | ERROR | - | 192 s | LLMError: the free daily quota of the AI model (Gemini) is used up; it resets at midnight Pacific time. Meanwhile requests the built-in rules understand still work, and for anything else you can paste docs/CHAT | custom shape: a valid printable solid; fit judged by eye |
| 011-shaft-torsion | PASS | rules | 4 s | max_displacement: 0.1577 (0.0 % off, tol 5 %) | Shigley 10th ed. Eq. 4-5: phi = T L / (G J); surface displacement r phi |
| 012-fixed-fixed-beam | PASS | rules | 4 s | max_displacement: 0.3709 (0.9 % off, tol 5 %) | Roark, Table 8.1 case 1c (both ends fixed, centre load) plus shear (Timoshenko) |
| 013-thick-tube-pressure | PASS | rules | 49 s | max_von_mises: 280.1 (1.3 % off, tol 5 %) | Lame thick-walled cylinder, open ends (axial stress 0): von Mises at the bore |
| 014-plate-hole-tension | PASS | rules | 140 s | max_von_mises: 125.7 (0.3 % off, tol 6 %) | Peterson's Stress Concentration Factors, chart 4.1 (Kt = 2.506 at d/w = 0.2, net section) |
| 015-imperial-cantilever | PASS | rules | 28 s | max_displacement: 6.584 (1.2 % off, tol 5 %) | Roark, Table 8.1 case 1a (cantilever, end load), inch units |
| 016-pin-fin | PASS | rules | 2 s | min_temperature: 65.07 (0.0 % off, tol 1.5 %) | Incropera 3.6.2, fin with convective tip: theta_L/theta_b = 1 / (cosh mL + (h/mk) sinh mL) |
| 017-free-expansion | PASS | rules | 5 s | max_displacement: 0.4802 (0.0 % off, tol 3 %) | Free thermal expansion dL = alpha L dT (alpha 12e-6 /K) |
| 018-cable-comb | ERROR | - | 0 s | LLMError: the free daily quota of the AI model (Gemini) is used up; it resets at midnight Pacific time. Meanwhile requests the built-in rules understand still work, and for anything else you can paste docs/CHAT | dimensions as asked |
| 019-d-shaft-knob | ERROR | - | 24 s | LLMError: the free daily quota of the AI model (Gemini) is used up; it resets at midnight Pacific time. Meanwhile requests the built-in rules understand still work, and for anything else you can paste docs/CHAT | dimensions as asked; D-shaft 6 mm with 4.5 mm flat |
| 020-shelf-cantilever-udl | PASS | rules | 18 s | max_displacement: 3.822 (1.0 % off, tol 5 %) | Roark, Table 8.1 case 2a (cantilever, uniform load), plus shear |
| 021-square-tube-cantilever | PASS | rules | 94 s | max_displacement: 5.187 (0.1 % off, tol 5 %) | Roark, Table 8.1 case 1a with the hollow-section inertia (Table A.1), plus thin-wall shear |
| 022-clamped-disc-pressure | PASS | rules | 417 s | max_displacement: 0.06544 (0.7 % off, tol 7 %) | Roark, Table 11.2 case 10b (circular plate, fixed edge, uniform pressure) |
| 023-pinned-rod-buckling | PASS | rules | 12 s | buckling_factor_1: 2.083 (0.2 % off, tol 6 %) | Euler buckling, pinned-pinned (K = 1): P_cr = pi^2 E I / L^2 |
| 024-simply-supported-frequency | PASS | rules | 14 s | frequency_1: 93.76 (0.1 % off, tol 5 %) | Euler-Bernoulli beam, simply supported, first mode: f = (pi / 2 L^2) sqrt(EI / rho A) |
| 025-petg-wall-convection | PASS | rules | 10 s | min_temperature: 52.31 (0.0 % off, tol 1.5 %) | Incropera 3.1, plane wall with fixed temperature and convection (series resistances) |
| 026-heated-plate-in-air | PASS | rules | 127 s | max_temperature: 43.61 (0.1 % off, tol 2 %) | Energy balance, Q = h A_total (T - T_inf); nearly uniform plate (Bi << 1) |
| 027-box-with-bosses | PASS | rules | 1 s | cad.size: 80x60x30; cad.valid: True; cad.volume: 2.819e+04 (allowed 25200 .. 40000) | dimensions as asked; bosses add material inside a 24832 mm3 shell |
| 028-m3-hex-standoff | PASS | rules | 0 s | cad.size: 5.5x6.351x20; cad.valid: True; cad.volume: 342.4 (allowed 300 .. 420) | dimensions as asked; hexagon (not a cylinder) with an M3 clearance hole |
| 029-printed-l-bracket | PASS | rules | 0 s | cad.size: 20x40x40; cad.valid: True; cad.volume: 6030 (allowed 5000 .. 6050) | dimensions as asked; two 4 mm legs with a hole each |
| 030-lfam-tool-panel-pressure | ERROR | - | 0 s | LLMError: the free daily quota of the AI model (Gemini) is used up; it resets at midnight Pacific time. Meanwhile requests the built-in rules understand still work, and for anything else you can paste docs/CHAT | Euler-Bernoulli beam, simply supported, uniform load: 5 w L^4 / (384 E1 I) + shear w L^2 / (8 k G A); E1 (bead direction) 7414 MPa, PolyCore PETG-1013 TDS |
| 031-lfam-block-z-compression | ERROR | - | 0 s | LLMError: the free daily quota of the AI model (Gemini) is used up; it resets at midnight Pacific time. Meanwhile requests the built-in rules understand still work, and for anything else you can paste docs/CHAT | Axial bar through the layers: P L / (A E3), E3 (Z) 2492 MPa, PolyCore PETG-1013 TDS |
| 032-lfam-arm-printed-flat | ERROR | - | 0 s | LLMError: the free daily quota of the AI model (Gemini) is used up; it resets at midnight Pacific time. Meanwhile requests the built-in rules understand still work, and for anything else you can paste docs/CHAT | Cantilever, end load, E1 (bead direction) 7414 MPa: P L^3 / (3 E I) + P L / (k G A) |
| 033-lfam-arm-printed-upright | ERROR | - | 0 s | LLMError: the free daily quota of the AI model (Gemini) is used up; it resets at midnight Pacific time. Meanwhile requests the built-in rules understand still work, and for anything else you can paste docs/CHAT | Cantilever, end load, E3 (through the layers) 2492 MPa: P L^3 / (3 E I) + P L / (k G A) |
| 034-steel-i-beam-cantilever | PASS | rules | 124 s | max_displacement: 2.117 (0.6 % off, tol 6 %) | Roark Table 8.1 case 1a with the I-section inertia (Table A.1); web shear P L / (G h tw) |
| 035-thin-pipe-pressure | PASS | rules | 234 s | max_von_mises: 33.41 (0.0 % off, tol 5 %) | Lame thick-walled cylinder, open ends (Shigley 10th ed. Eq. 3-49 to 3-51): von Mises at the bore; thin-wall hoop p r / t = 31.3 MPa |
| 036-steel-tube-torsion | PASS | rules | 308 s | max_displacement: 0.5153 (0.0 % off, tol 5 %) | Shigley 10th ed. Eq. 4-5: phi = T L / (G J), hollow J; surface displacement r phi |
| 037-pipe-clamp-22mm | PASS | rules | 0 s | cad.valid: True; cad.cylinder: 1 face(s) of 22 +/- 0.6 mm (want 1); diameters: 4.5, 22, 30 | dimensions as asked: a seat for a 22 mm pipe (a 25 mm default seat fails) |
| 038-bolted-flange | PASS | rules | 0 s | cad.size: 15x150x150; cad.cylinder: 1 face(s) of 50 +/- 0.2 mm (want 1); diameters: 11, 50, 150; cad.cylinder: 8 face(s) of 11 +/- 0.6 mm (want 8); diameters: 11, 50, 150 | dimensions as asked; ISO 273 medium clearance for M10 = 11 mm |
| 039-scan-ornament | PASS | rules | 17 s | cad.valid: True; cad.height: 60 (0.0 % off, tol 1 %); cad.volume: 4.821e+04 (allowed 35000 .. 65000) | Stanford bunny scan (Stanford 3D Scanning Repository, via trimesh's test models): open bottom, non-manifold edges, metres, Y-up. Must come out upright, watertight, 60 mm tall and solid |
| 040-invar-aluminium-bimetal | PASS | rules | 319 s | max_displacement: 3.964 (1.0 % off, tol 6 %) | Timoshenko, Analysis of bi-metal thermostats, J. Opt. Soc. Am. 11 (1925) 233; Invar 36 mean CTE from the Special Metals NILO 36 table |
| 041-invar-tool-bar-350C | PASS | rules | 5 s | max_displacement: 1.188 (0.0 % off, tol 3 %) | Free expansion with the mean (secant) CTE 20-350 C = 7.2 um/m/K (Special Metals NILO 36 bulletin SMC-031); the room-temperature CTE would give 0.25 mm |
| 042-invar-tool-face-autoclave | PASS | rules | 512 s | max_displacement: 0.572 (2.3 % off, tol 8 %) | Roark's Formulas, Table 11.4 case 8a (all edges clamped, uniform pressure, a/b = 1: alpha = 0.0138); E 140 GPa (Special Metals NILO 36); thin-plate theory - the 10 mm face adds a little shear |
| 043-cf-peek-spring-in | PASS | rules | 26 s | angle.spring_in: -0.947 (0.0 % off, tol 5 %) | Radford & Diefendorf (1993) spring-in, thermal part: d_theta = theta (a_I - a_T) dT / (1 + a_T dT), laminate CTEs by CLT (Jones); validated in examples/11 (0.00 %); thesis check: Kappel 2013 |

PASS = every expected value within tolerance. ASKED = the agent asked a question instead (fine when the prompt really lacks an input, otherwise a gap). FAIL / ERROR = a gap to fix.
