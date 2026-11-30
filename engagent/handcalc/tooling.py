"""Composite manufacturing TOOLING: tool growth and compensation (with temperature-dependent CTE), tool heat-up
and heater power, process loads (press tonnage), dissimilar materials in one tool, and the stamp-forming
transfer window.

A material may be given by its library key (tool="invar_36", part="cf_peek_ud") - then the library's mean CTE
table is used, which matters for Invar above ~200 C - or by a number (cte_tool=1.3e-6 /K, any CTE unit).
"""
from __future__ import annotations

import math

from . import calc

SIGMA_SB = 5.670374e-11          # Stefan-Boltzmann in mW/(mm^2 K^4)


def _mat(key):
    from .. import materials
    return materials.get(str(key))


TOOL_LIMIT_C = {"al_6061_t6": 200, "al_7075_t6": 150, "al_mic6": 200, "al_5052_h32": 150}   # usual practice


def tool_notes(key, T) -> list[str]:
    """Warnings when a tool material is used beyond its usual temperature (and Invar past its inflection)."""
    if not key:
        return []
    m = _mat(key)
    lim = m.get("T_max_service") or TOOL_LIMIT_C.get(m.key)
    out = []
    if lim is not None and T > lim + 1e-9:
        out.append(f"{m.name} is normally used to about {lim:g} C; {T:g} C is beyond that (strength / stability) - "
                   "choose a tool material for this temperature (steel, Invar 42, nickel) or confirm with the supplier.")
    if m.key == "invar_36" and T > 220:
        out.append("Invar 36 is past its inflection (~220 C): its expansion is no longer low (the table is used).")
    return out


def _strain(key, cte, T0, T1, fibre=False):
    """Free thermal strain T0 -> T1 of a library material (table-aware) or a constant CTE."""
    if key:
        from .. import materials
        m = _mat(key)
        if m.orthotropic and fibre:
            return m.get("cte1") * (T1 - T0), m.get("cte1")
        if m.orthotropic:
            return m.get("cte2") * (T1 - T0), m.get("cte2")
        return materials.thermal_strain(m, T0, T1), materials.thermal_strain(m, T0, T1) / (T1 - T0)
    if cte is None:
        raise ValueError("give the material key or its CTE")
    return cte * (T1 - T0), cte


@calc("tool.thermal_growth", "Free thermal growth of a tool from room to process temperature",
      {"L": "length", "tool": "text", "cte": "cte", "T_room": "temperature", "T_process": "temperature"},
      {"growth": "length", "strain": "ratio", "cte_mean": "cte"},
      ["dL = L * [a_mean(T_p) (T_p - T_ref) - a_mean(T_r) (T_r - T_ref)]  (secant / mean CTE data)",
       "constant CTE: dL = a L (T_p - T_r)"],
      "Mean (secant) CTE convention of tooling-alloy data sheets (e.g. Special Metals NILO 36, Carpenter Invar 36); "
      "Campbell, Manufacturing Processes for Advanced Composites, ch. 3 (tooling)")
def thermal_growth(L, tool=None, cte=None, T_room=20.0, T_process=180.0):
    e, a = _strain(tool, cte, T_room, T_process)
    return {"growth": e * L, "strain": e, "cte_mean": a}, tool_notes(tool, T_process)


@calc("tool.compensation", "Tool scale compensation: the room-temperature tool size that gives the part its size",
      {"L_part": "length", "tool": "text", "part": "text", "cte_tool": "cte", "cte_part": "cte",
       "T_room": "temperature", "T_set": "temperature", "direction": "text", "layup": "list"},
      {"L_tool": "length", "scale": "ratio", "tool_growth": "length", "part_shrink": "length",
       "mismatch_strain": "ratio", "error_if_uncompensated": "length"},
      ["the part takes the tool's size at T_set (gel / stress-free / consolidation temperature):",
       "L_part = L_tool (1 + e_tool) / (1 + e_part),  e = free strain T_room -> T_set",
       "L_tool = L_part (1 + e_part) / (1 + e_tool);  scale = L_tool / L_part",
       "direction: 'fibre' uses the lamina's fibre CTE (cte1), else in-plane transverse (cte2) for UD",
       "layup given: the laminate's in-plane CTE along x (0 deg = along L_part) by classical laminate theory"],
      "Campbell, Manufacturing Processes for Advanced Composites (2004), ch. 3; ASM Handbook vol. 21, "
      "'Tooling for composites'")
def compensation(L_part, tool=None, part=None, cte_tool=None, cte_part=None, T_room=20.0, T_set=180.0,
                 direction="fibre", layup=None):
    et, _ = _strain(tool, cte_tool, T_room, T_set)
    notes = tool_notes(tool, T_set)
    if layup is not None and part and cte_part is None:          # the laminate's own in-plane expansion
        from . import run
        lam = run("composite.laminate", {"material": part, "layup": layup}, "metric")
        key = "alpha_y" if str(direction).lower().startswith(("y", "trans", "90")) else "alpha_x"
        cte_part = lam.value(key)
        notes.append(f"Part CTE = laminate {key} {cte_part * 1e6:.3g} um/m/K for layup {layup} (CLT).")
        part = None
    ep, _ = _strain(part, cte_part, T_room, T_set, fibre=str(direction).lower().startswith("fib"))
    L_tool = L_part * (1 + ep) / (1 + et)
    if part and _mat(part).orthotropic:
        notes.append("Orthotropic part: a real laminate's in-plane CTE depends on the layup - use "
                     "composite.laminate for the laminate CTE and pass it as cte_part.")
    return {"L_tool": L_tool, "scale": L_tool / L_part, "tool_growth": et * L_tool,
            "part_shrink": ep * L_part, "mismatch_strain": et - ep,
            "error_if_uncompensated": L_part * ((1 + et) / (1 + ep) - 1)}, notes


@calc("tool.lumped_ramp", "Tool heat-up in an autoclave / oven with a ramping air temperature (lumped)",
      {"mass": "mass", "cp": "specific_heat", "A": "area", "h": "film", "ramp": "temp_rate",
       "thickness": "length", "k": "conductivity", "tool": "text"},
      {"tau": "time", "lag": "temp_delta", "biot": "ratio"},
      ["tau = m cp / (h A)", "air ramps at r: after a few tau the tool lags the air by r * tau",
       "T_tool(t) = T_air(t) - r tau (1 - exp(-t / tau))", "Bi = h t / k (lumped valid for Bi < 0.1)"],
      "Incropera, Fundamentals of Heat and Mass Transfer, 7th ed., sec. 5.3 (lumped capacitance, linear ramp "
      "forcing); autoclave h typically 20-150 W/m2K (Campbell, ch. 6)")
def lumped_ramp(mass, A, h, ramp, cp=None, thickness=None, k=None, tool=None):
    if tool and (cp is None or k is None):
        m = _mat(tool)
        cp = cp if cp is not None else m.get("cp")
        k = k if k is not None else m.get("k")
    if cp is None:
        raise ValueError("give cp or the tool material")
    tau = mass * cp / (h * A)
    out = {"tau": tau, "lag": ramp * tau}
    notes = []
    if thickness and k:
        out["biot"] = h * thickness / k
        if out["biot"] > 0.1:
            notes.append(f"Bi = {out['biot']:.2g} > 0.1: the tool face and back differ too - use FEA.")
    return out, notes


@calc("tool.heater_power", "Heater power to bring a tool to temperature in a given time",
      {"mass": "mass", "cp": "specific_heat", "dT": "temp_delta", "time": "time", "A_loss": "area",
       "h_loss": "film", "T_tool": "temperature", "T_ambient": "temperature", "tool": "text",
       "efficiency": "ratio"},
      {"P_heat": "power", "P_loss": "power", "P_total": "power", "energy": "energy"},
      ["P_heat = m cp dT / t", "P_loss ~ h A (T_mean - T_amb), T_mean = T_tool - dT/2 (default h 10 W/m2K)",
       "P_total = (P_heat + P_loss) / efficiency"],
      "Energy balance (Incropera ch. 1); loss term at the mean tool temperature")
def heater_power(mass, dT, time, cp=None, A_loss=0.0, h_loss=0.01, T_tool=None, T_ambient=20.0, tool=None,
                 efficiency=1.0):
    if cp is None:
        cp = _mat(tool).get("cp") if tool else None
    if cp is None:
        raise ValueError("give cp or the tool material")
    energy = mass * cp * dT
    P_heat = energy / time
    T_mean = (T_tool - dT / 2) if T_tool is not None else T_ambient + dT / 2
    P_loss = h_loss * A_loss * max(T_mean - T_ambient, 0.0)
    return {"P_heat": P_heat, "P_loss": P_loss, "P_total": (P_heat + P_loss) / efficiency, "energy": energy}


@calc("press.tonnage", "Press force for consolidation or stamp forming",
      {"p": "pressure", "A": "area", "L": "length", "b": "length", "margin": "ratio"},
      {"force": "force", "tonnes_force": "ratio", "force_with_margin": "force"},
      ["F = p A (projected area normal to the press stroke)", "tonnes-force = F / 9806.65 N"],
      "Basic statics; consolidation pressures of 1-3 MPa (thermoplastic press) / 0.6-0.7 MPa (autoclave)")
def tonnage(p, A=None, L=None, b=None, margin=1.0):
    if A is None:
        if L is None or b is None:
            raise ValueError("give the projected area A, or L and b")
        A = L * b
    F = p * A
    return {"force": F, "tonnes_force": F / 9806.65, "force_with_margin": F * margin}


@calc("tool.bimaterial_restrained", "Two materials joined at both ends (e.g. an aluminium frame and an Invar face) "
      "heated together: mismatch force and stresses",
      {"E1": "pressure", "A1": "area", "cte1": "cte", "E2": "pressure", "A2": "area", "cte2": "cte",
       "dT": "temp_delta", "mat1": "text", "mat2": "text", "T_from": "temperature"},
      {"force": "force", "stress1": "pressure", "stress2": "pressure", "free_mismatch": "ratio"},
      ["N = (a1 - a2) dT / (1/(E1 A1) + 1/(E2 A2))  (compatibility: equal lengths)",
       "stress1 = -N / A1 (the member that grows more is compressed), stress2 = +N / A2"],
      "Timoshenko & Goodier / Shigley, statically indeterminate thermal members (two bars, rigid end plates)")
def bimaterial_restrained(A1, A2, dT, E1=None, cte1=None, E2=None, cte2=None, mat1=None, mat2=None, T_from=20.0):
    from .. import materials
    def resolve(E, a, key):
        if key:
            m = _mat(key)
            E = E if E is not None else m.get("E")
            a = a if a is not None else materials.thermal_strain(m, T_from, T_from + dT) / dT
        if E is None or a is None:
            raise ValueError("give E and cte, or the material key")
        return E, a
    E1, cte1 = resolve(E1, cte1, mat1)
    E2, cte2 = resolve(E2, cte2, mat2)
    d = (cte1 - cte2) * dT
    N = d / (1 / (E1 * A1) + 1 / (E2 * A2))
    return {"force": N, "stress1": -N / A1, "stress2": N / A2, "free_mismatch": d}


@calc("tool.bimetal_strip", "Bimetal / bonded two-layer strip heated evenly: curvature and end deflection "
      "(Timoshenko)",
      {"t1": "length", "t2": "length", "E1": "pressure", "E2": "pressure", "cte1": "cte", "cte2": "cte",
       "dT": "temp_delta", "L": "length", "mat1": "text", "mat2": "text", "T_from": "temperature",
       "support": "text"},
      {"curvature": "ratio", "radius": "length", "deflection": "length"},
      ["m = t1/t2, n = E1/E2, h = t1 + t2",
       "kappa = 6 (a2 - a1) dT (1 + m)^2 / (h [3 (1 + m)^2 + (1 + m n)(m^2 + 1/(m n))])",
       "cantilever (one end clamped): deflection = kappa L^2 / 2; free / simply supported: kappa L^2 / 8"],
      "Timoshenko, 'Analysis of bi-metal thermostats', J. Opt. Soc. Am. 11 (1925) 233-255")
def bimetal_strip(t1, t2, dT, E1=None, E2=None, cte1=None, cte2=None, L=None, mat1=None, mat2=None,
                  T_from=20.0, support="cantilever"):
    from .. import materials
    def resolve(E, a, key):
        if key:
            m = _mat(key)
            E = E if E is not None else m.get("E")
            a = a if a is not None else materials.thermal_strain(m, T_from, T_from + dT) / dT
        return E, a
    E1, cte1 = resolve(E1, cte1, mat1)
    E2, cte2 = resolve(E2, cte2, mat2)
    m, n, h = t1 / t2, E1 / E2, t1 + t2
    kappa = 6 * (cte2 - cte1) * dT * (1 + m) ** 2 / (h * (3 * (1 + m) ** 2 + (1 + m * n) * (m * m + 1 / (m * n))))
    out = {"curvature": kappa, "radius": (1 / abs(kappa)) if kappa else float("inf")}
    if L:
        k = 0.5 if str(support).lower().startswith("cant") else 0.125
        out["deflection"] = abs(kappa) * L * L * k
    return out


@calc("stamp.transfer_window", "Stamp forming: how long a hot blank stays formable on its way from the oven to "
      "the press (convection + radiation, lumped)",
      {"thickness": "length", "density": "density", "cp": "specific_heat", "T_oven": "temperature",
       "T_min": "temperature", "T_air": "temperature", "h": "film", "emissivity": "ratio", "material": "text"},
      {"window": "time", "h_rad": "film", "h_total": "film", "tau": "time"},
      ["lumped (thin blank, both faces): tau = rho cp t / (2 h_total)",
       "h_rad = eps sigma (T^2 + T_air^2)(T + T_air) at the mean blank temperature (K)",
       "window = tau ln((T_oven - T_air) / (T_min - T_air))"],
      "Incropera ch. 1 and 5 (lumped capacitance, linearised radiation); stamp-forming practice: transfer in "
      "seconds, the blank must reach the tool above its forming minimum")
def transfer_window(thickness, T_oven, T_min, T_air=20.0, h=0.01, emissivity=0.9, density=None, cp=None,
                    material=None):
    if material and (density is None or cp is None):
        m = _mat(material)
        density = density if density is not None else m.get("density")
        cp = cp if cp is not None else m.get("cp")
    if density is None or cp is None:
        raise ValueError("give density and cp, or the material key")
    Tm = (T_oven + T_min) / 2 + 273.15
    Ta = T_air + 273.15
    h_rad = emissivity * SIGMA_SB * (Tm * Tm + Ta * Ta) * (Tm + Ta)
    h_tot = h + h_rad
    tau = density * cp * thickness / (2 * h_tot)
    if not T_oven > T_min > T_air:
        raise ValueError("need T_oven > T_min > T_air")
    return {"window": tau * math.log((T_oven - T_air) / (T_min - T_air)), "h_rad": h_rad, "h_total": h_tot,
            "tau": tau}
