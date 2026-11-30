# Composite tooling: materials, process windows, calculations

Tools for curing thermosets (autoclave / oven) and consolidating or stamp forming thermoplastics. Every
number below names its source; all are typical values for preliminary design, not certified. For a
production tool, use the supplier's certified data and have a tooling engineer review it.

## 1. Tool materials (`ea materials`)

Mean (secant) CTE from 20 C to T, um/m/K. The library holds the full tables and uses them in the hand
calculations and in FEA (`*EXPANSION, ZERO=20` with the table).

| Key | 100 C | 200 C | 300 C | 400 C | Notes |
|---|---|---|---|---|---|
| `invar_36` | 1.5 | 2.6 | 5.5 | 8.4 | Low only below the ~220 C inflection. Yield 240 MPa at 20 C, ~110 MPa at 200 C (Special Metals NILO 36, SMC-031; VDM Alloy 36 agrees) |
| `invar_42` | 5.3 | 5.3 | 5.3 | 6.2 | Flat to 300 C, inflection ~370 C (Special Metals NILO 42) |
| `super_invar_32_5` | 0.63 (-55..95 C only) | - | - | - | No high-temperature table found: do not use it hot without supplier data |
| `kovar` | 6.0 | 5.5 | 5.1 | 4.9 | Special Metals NILO K / Carpenter Kovar |
| `tool_steel_p20` | 12.6 | 13.0 | 13.5 | 13.9 | DEW Formadur 2311 |
| `tool_steel_h13` | 10.9 | 11.9 | 12.3 | 12.7 | DEW Thermodur 2344; strength depends on hardness |
| `al_6061_t6`, `al_mic6` | 23.6 | ~24.5 | 25.2 | - | Strength falls when hot: aluminium cure tools are usually kept to ~180-200 C |
| `nickel_electroformed` | 13.3 | 13.9 | 14.3 | 14.8 | PROXY: wrought Ni 200 (VDM); electroformed deposits can differ |
| `hextool_m61` | 4.0 in-plane, 47 through-thickness | | | | BMI tooling, max use 218 C, for 180 C cures (Hexcel) |

"Invar 38": no common alloy has that name. Invar 39 (Carpenter LE39 / Imphy N39) exists, but the library has
no table for it, so the agent asks for data rather than using Invar 36.

## 2. Process windows (typical; cite the supplier's process specification for production)

| System | Temperature | Pressure | Dwell | Cool | Source |
|---|---|---|---|---|---|
| HexPly 8552 epoxy (autoclave) | 110 C hold 60 min, then 180 C | 7 bar (3.2 bar sandwich) | 120 min at 180 C | 2-5 C/min, vent <= 60 C | Hexcel 8552 data sheet |
| HexPly M90 epoxy | 120 C | 5 bar | 60 min | - | Hexcel M90 |
| Cycom 5250-5 BMI | 191 C (+ 232 C free-standing post-cure) | ~5.9 bar | 6 h | 2.8 C/min | NCAMP NPS 81226 Rev C |
| CF/PEEK (TC1200) | 370-400 C | press / autoclave 7-21 bar | press 15-30 min | 5-20 C/min | TenCate TC1200 data sheet |
| CF/LM-PAEK (TC1225) | 365-395 C | 10-20 bar | >= 30 min | 2.8-5.5 C/min | NCAMP NPS 81225 Rev E |
| CF/PPS (TC1100) | ~320-330 C | 7-21 bar | 15-30 min | 5-20 C/min | TenCate TC1100 data sheet |

**Stamp forming:** blank 370-400 C for PEEK (IR oven, <= 8 min), ~320 C for PPS, 180-220 C for PP. Transfer oven
-> press **5 s at most**. Tool temperature above about 200 C for PEEK / PEKK (250 C in the Twente work), at
least 140 C for PPS, 80 C or less for PP. Forming pressure 10-40 bar (up to 100 bar for void-free AFP blanks),
held about 60 s. Sources: TenCate data sheets; Slange et al., Compos. Part A 119 (2019); Leach,
CompositesWorld 2025; Tepex dynalite processing guide.

**Autoclave heat transfer:** measured on 45,612 production thermocouple traces, mean h = 65 W/m2K, interquartile
50-76, 99.75th percentile 197 W/m2K (Stewart et al., SAMPE 2020). Design with about 65 W/m2K; check 20-150.

## 3. Calculations (`ea calc <name> --help-calc`)

| Question | Calculation | Example |
|---|---|---|
| How much does the tool grow? | `tool.thermal_growth` | `ea calc tool.thermal_growth L=2000 tool=invar_36 T_process=180` |
| What size must the tool be at room temperature? | `tool.compensation` | `ea calc tool.compensation L_part=1000 tool=al_6061_t6 part=cf_peek_ud T_set=310` |
| How far does the tool lag the autoclave air? | `tool.lumped_ramp` | `ea calc tool.lumped_ramp mass=200kg tool=invar_36 A=4m^2 h=65 ramp=2C/min thickness=10` |
| What heater power? | `tool.heater_power` | `ea calc tool.heater_power mass=200kg tool=invar_36 dT=160 time=2h A_loss=4m^2 T_tool=180` |
| What press force? | `press.tonnage` | `ea calc press.tonnage p=2MPa L=600 b=400` |
| Aluminium frame + Invar face heated together? | `tool.bimaterial_restrained` | `ea calc tool.bimaterial_restrained mat1=al_6061_t6 A1=400 mat2=invar_36 A2=400 dT=160` |
| How much does a bonded / clad strip bow? | `tool.bimetal_strip` (Timoshenko 1925) | `ea calc tool.bimetal_strip t1=2 t2=2 mat1=invar_36 mat2=al_6061_t6 dT=100 L=100` |
| How long is the stamp-forming transfer window? | `stamp.transfer_window` | `ea calc stamp.transfer_window thickness=2 material=cf_peek_ud T_oven=400 T_min=343` |
| Tool face between egg-crate ribs under pressure | `plate.rectangular_uniform` (Roark) or FEA | see benchmark 042 |
| Spring-in, laminate CTE, heat-up through the thickness, crystallisation cooling | `composite.*` | see the composites-manufacturing skill |

`free_expansion` and `restrained_bar` accept `material=<key> T0=<start>` and then use the table.

## 4. FEA recipes that are validated (benchmarks)

- **Tool growth with temperature-dependent CTE:** benchmark 041 (Invar 36 bar 20 -> 350 C: 1.188 mm, exact;
  the room-temperature CTE would give 0.25 mm).
- **Two bonded materials heated** (bimetal strip, an Invar face on an aluminium back): benchmark 040, 1.0 %
  from Timoshenko. The rule builds two tied parts held at three points so they can expand freely.
- **Tool face under autoclave pressure:** benchmark 042 (Roark clamped plate), 2.3 %.
- **Spring-in of a curved laminate** (an L-section corner): ask e.g. *"spring-in of a 90 degree CF/PEEK
  L-section, quasi-isotropic, 10 mm inner radius, cooled from 310 C to 20 C"* - the rule builds the curved-laminate
  FEA (fibre directions follow the bend) with Radford's check: benchmark 043, 0.947 deg, 0.0 %. Thermal part only;
  cure / crystallisation shrinkage adds to it (`composite.spring_in shrinkage_thickness=`).
- **Heat-up lag** (`tool.lumped_ramp`): transient FEA of a 10 mm aluminium plate, h 65 W/m2K, air ramp 2 C/min:
  core 53.8 C at 20 min = the formula's 53.8 C (lag 6.2 K).
- **Stamp-forming window** (`stamp.transfer_window`): transient FEA of a 2 mm CF/PEEK blank with convection and
  true (nonlinear) radiation: 8.59 s to fall from 400 to 343 C vs 8.41 s by the formula (2 %, linearised
  radiation) - so the formula is slightly conservative.

## 5. Design rules of thumb (sourced)

- Keep Invar 36 tools below about 200 C if low expansion is relied on; above that use the real table (or Invar 42
  / steel matched to the part). Invar 36 has a 250 C maximum use temperature and 20,000+ part life (Composites
  UK good-practice guide).
- Egg-crate faces: Invar faces are machined to about 0.25 mm profile tolerance; a typical minimum face thickness
  is 6.35 mm (Lamsey, MS thesis, Univ. Tennessee 2021). Rib spacing trades stiffness against weight and gas flow
  (no published hard rule).
- A part sets at the tool's size at the stress-free temperature (gel point / cure for thermosets, solidification
  for thermoplastics): compensate the tool by `tool.compensation`, and remember laminates' in-plane CTE depends on
  the layup (`composite.laminate`).
