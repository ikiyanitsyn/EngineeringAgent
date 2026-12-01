"""Read common requests straight from the user's words - no language model.

The free model on a GitHub runner is slow (minutes) and sometimes misreads a request. Most
everyday requests follow a few patterns ("steel bar 200 x 10 x 20 bolted to a wall at one end,
50 kg hanging from the free end"), so this module fills the same form the model would fill,
using plain rules. It returns None whenever it is not sure, and the model takes over.

The form then goes through exactly the same checks as a model's form (structured.build_request,
magnitudes_from_user, guard.check_request), so the rules cannot invent anything either.
"""
from __future__ import annotations

import re

from .guard import analysis_intent, material_from_words

NUM = r"(\d+(?:\.\d+)?)"
LEN_UNIT = r"\s*(mm|cm|millimet(?:er|re)s?|centimet(?:er|re)s?|met(?:er|re)s?|ft|feet|foot|m|in|inch|inches|\"|')?"

TEMPLATE_WORDS = [  # order matters: more specific first
    ("phone_stand", r"phone stand|tablet stand|phone holder"),
    ("wall_hook", r"\bhook\b"),
    ("pipe_clamp", r"pipe clamp|pipe clip|tube clamp|saddle clamp|pipe holder|tube holder|\bclamp\b"),
    ("lid", r"\blid\b"),
    ("enclosure", r"\b(enclosure|box|case|housing)\b"),
    ("l_bracket", r"l[- ]?bracket|angle bracket|\bbracket\b"),
    ("flange", r"\bflange\b"),
    ("standoff", r"\b(standoff|stand-off|spacer|washer|ring|bushing|bush|sleeve|tube|cylinder|disc|disk|puck|"
                 r"grommet|collar)\b"),
    ("plate", r"\b(plate|sheet|panel|block|cube|brick|tile|slab)\b"),
    ("beam", r"\b(beam|bar|rod|cantilever|joist|rail|column|strut|post)\b"),
]
PRINT_WORDS = r"3d[- ]?print|printable|\bprint\b|\bstl\b|\b3mf\b|filament|\bfdm\b"
# features the standard templates cannot make: such a request is a custom shape for the model, never a
# plain template that only matches its size (benchmark 018: a "cable comb ... plate" came out with no slots)
CUSTOM_RX = (r"\b(slots?|slotted|notch(?:es|ed)?|grooves?|cut-?outs?|pockets?|ribs?|tabs?|d-?shaped|d-?shaft|"
             r"knobs?|combs?|handles?|hinges?|latch(?:es)?|snap[- ]?fits?|gears?|pulleys?|engrav\w*|emboss\w*|"
             r"logos?|text|letters?|countersunk|counterbor\w*|chamfered|teeth|fingers?|dovetails?|keyways?|"
             r"hex|hexagon(?:al)?)\b")
PRINT_MATERIALS = ["petg", "pla", "abs", "asa", "pc", "nylon", "tpu", "pa12"]
FORCE_RX = NUM + r"\s*(kn|n|newtons?|kg|kgs|kilos?|kilograms?|lbf|lbs?|pounds?)(?![a-z])"
# an alloy number is not a pressure: "aluminium 6061 bar" is a bar of 6061, not 6061 bar
_ALLOY = "".join(f"(?<!{w} )" for w in ("aluminium", "aluminum", "al", "aa", "aisi", "sae", "steel", "alloy",
                                        "grade", "type", "en", "ss", "stainless"))
PRESSURE_RX = r"(?<![\d.])" + _ALLOY + NUM + r"\s*(mpa|kpa|bar|psi)(?![a-z])"
TEMP_RX = NUM + r"\s*(?:°\s*|deg(?:rees?)?\s*)?([cf])(?![a-z])"


def _mm(value: float, unit: str | None) -> float:
    unit = (unit or "mm").lower()
    unit = re.sub(r"^millimet(er|re)s?$", "mm", re.sub(r"^centimet(er|re)s?$", "cm", re.sub(r"^met(er|re)s?$", "m", unit)))
    return value * {"mm": 1, "cm": 10, "m": 1000, "in": 25.4, "inch": 25.4, "inches": 25.4, '"': 25.4,
                    "'": 304.8, "ft": 304.8, "feet": 304.8, "foot": 304.8}.get(unit, 1)


def template_of(t: str) -> str | None:
    """The part the message is about: the template named first in the body (an issue title such as
    "shelf bracket bar" only counts when the body names none)."""
    lines = t.strip().split("\n", 1)
    body = lines[1] if len(lines) > 1 and re.match(r"\s*request\b", lines[0]) else t
    for text in (body, t):
        hits = []
        for rank, (name, rx) in enumerate(TEMPLATE_WORDS):
            m = re.search(rx, text)
            if m:
                hits.append((m.start(), rank, name))
        if hits:
            return min(hits)[2]
    return None


def clearance(m: int) -> float:
    """ISO 273 medium clearance hole for a metric screw Mm."""
    return {2: 2.4, 2.5: 2.9, 3: 3.4, 4: 4.5, 5: 5.5, 6: 6.6, 8: 9.0, 10: 11.0, 12: 13.5}.get(m, m * 1.1)


def dimensions(t: str, tmpl: str) -> dict:
    """Dimensions the user gave, in mm, keyed by the template's parameter names."""
    out: dict = {}
    triple = re.search(NUM + LEN_UNIT + r"\s*[x×*]\s*" + NUM + LEN_UNIT + r"\s*[x×*]\s*" + NUM + LEN_UNIT, t)
    if triple:
        g = triple.groups()
        unit = g[5] or g[3] or g[1]
        a, b, c = (_mm(float(g[i]), g[i + 1] or unit) for i in (0, 2, 4))
        keys = {"beam": ("length", "width", "height"), "plate": ("length", "width", "thickness"),
                "enclosure": ("length", "width", "height"), "lid": ("length", "width", "thickness")}.get(tmpl)
        if keys:
            out.update(zip(keys, (a, b, c)))
    if tmpl == "beam" and not triple and "width" not in out and re.search(r"\b(rod|round|pin|shaft|dowel|axle)\b", t) \
            and not re.search(HOLLOW_RX, t):                # a solid round rod: "8 mm diameter", "1/2 inch rod"
        dia = (re.search(NUM + LEN_UNIT + r"\s*(?:in\s*)?(?:diameter|dia\b|od\b|round)", t)
               or re.search(r"\b(?:diameter|dia)\s*(?:of|=|:|is)?\s*" + NUM + LEN_UNIT, t)
               or re.search(NUM + LEN_UNIT + r"\s*(?:steel |aluminium |aluminum |brass |copper |plastic |nylon )?"
                            r"(?:rod|pin|shaft|dowel|axle)\b", t))
        if dia:
            out["width"] = out["height"] = _mm(float(dia.group(1)), dia.group(2))
            out["section"] = "round"
            out["_used"] = out.get("_used", []) + [out["width"]]
    sq = re.search(NUM + LEN_UNIT + r"\s*square\b(?!\s*(?:tube|tubing|hollow|section tube))", t)
    if not triple and tmpl == "beam" and sq and not re.search(NUM + LEN_UNIT + r"\s*[x×*]", t):
        out["width"] = out["height"] = _mm(float(sq.group(1)), sq.group(2))      # "1 in square" bar
    if not triple and tmpl == "beam":                     # "40 x 80 mm (section)" = width x height
        two = re.search(NUM + LEN_UNIT + r"\s*[x×*]\s*" + NUM + LEN_UNIT + r"(?!\s*[x×*])", t)
        if two:
            g = two.groups()
            unit = g[3] or g[1]
            out["width"], out["height"] = _mm(float(g[0]), g[1] or unit), _mm(float(g[2]), g[3] or unit)
    words = {"long": "length", "length": "length", "wide": "width", "width": "width",
             "tall": "height", "high": "height", "height": "height", "deep": "height",
             "thick": "thickness", "thickness": "thickness"}
    for m in re.finditer(NUM + LEN_UNIT + r"\s*(long|wide|tall|high|deep|thick)\b", t):
        key = words[m.group(3)]
        if tmpl == "beam" and key == "thickness":
            key = "height"
        out.setdefault(key, _mm(float(m.group(1)), m.group(2)))
    for m in re.finditer(r"\b(length|width|height|thickness)\s*(?:of|=|:|is)?\s*" + NUM + LEN_UNIT, t):
        out.setdefault(m.group(1), _mm(float(m.group(2)), m.group(3)))
    if tmpl == "standoff":
        od = (re.search(NUM + LEN_UNIT + r"\s*(?:outer|outside|o\.?d\.?|od)\b", t)
              or re.search(r"\b(?:od|o\.d\.|outer diameter|outside diameter)\s*(?:of|=|:)?\s*" + NUM + LEN_UNIT, t)
              or re.search(NUM + LEN_UNIT + r"\s*(?:diameter|dia|wide|across)\b", t)
              or re.search(r"\b(?:diameter|dia)\s*(?:of|=|:)?\s*" + NUM + LEN_UNIT, t))
        if od:
            out["outer_diameter"] = _mm(float(od.group(1)), od.group(2))
        af = re.search(NUM + LEN_UNIT + r"\s*across\s*(?:the\s*)?flats", t)
        if af and re.search(r"\bhex", t):
            out["hex_af"] = _mm(float(af.group(1)), af.group(2))
        metric = re.search(r"\b(?:for )?(?:an? )?m(\d+)\b", t) if re.search(r"\bhex", t) else \
            (re.search(r"\bfor (?:an? )?m(\d+)\b", t)
             or re.search(r"\bm(\d+)\s*(?:standoffs?|stand-offs?|spacers?|washers?|bushings?)\b", t))
        bore = (re.search(NUM + LEN_UNIT + r"\s*(?:inner|inside|i\.?d\.?|id|hole|bore)\b", t)
                or re.search(r"\b(?:id|i\.d\.|inner diameter|inside diameter|hole|bore)\s*(?:of|=|:)?\s*" + NUM + LEN_UNIT, t))
        if bore:
            out["hole"] = _mm(float(bore.group(1)), bore.group(2))
        elif metric:
            out["hole"] = clearance(int(metric.group(1)))
        elif re.search(r"\b(disc|disk|puck|cylinder)\b", t):
            out["hole"] = 0.0
        if "length" in out or "thickness" in out:            # a tube's length / a washer's thickness
            out.setdefault("height", out.get("length") or out.get("thickness"))
        for k in ("length", "width", "thickness"):
            out.pop(k, None)
    if tmpl == "plate":
        cube = re.search(NUM + LEN_UNIT + r"\s*cube\b", t) or re.search(r"\bcube\s*(?:of)?\s*" + NUM + LEN_UNIT, t)
        if cube and not out:
            a = _mm(float(cube.group(1)), cube.group(2))
            out.update(length=a, width=a, thickness=a)
        out.pop("height", None)
        metric = re.search(r"\bm(\d+)\s*(?:screws?|bolts?|holes?)\b", t)
        plain = re.search(NUM + LEN_UNIT + r"\s*(?:mounting |screw |bolt |through[- ])?holes?\b", t)
        d = clearance(int(metric.group(1))) if metric else (_mm(float(plain.group(1)), plain.group(2)) if plain else None)
        if d:
            if re.search(r"\b(middle|centre|center)\b", t) and not re.search(r"\bcorners?\b", t):
                out["center_hole"] = d
            else:
                out["hole_diameter"] = d
    if tmpl == "l_bracket":                               # "two legs 40 mm long, 20 mm wide and 4 mm thick"
        leg = re.search(r"\blegs?\s*(?:of\s*|are\s*|each\s*)?" + NUM + LEN_UNIT, t) or \
            re.search(NUM + LEN_UNIT + r"\s*legs?\b", t)
        L = _mm(float(leg.group(1)), leg.group(2)) if leg else out.get("length")
        if L:
            out.setdefault("leg_x", L)
            out.setdefault("leg_z", L)
        out.pop("length", None)
        out.pop("height", None)
        hole = re.search(NUM + LEN_UNIT + r"\s*(?:mounting |screw |bolt |through[- ])?holes?\b", t)
        metric = re.search(r"\bm(\d+)\s*(?:screws?|bolts?|holes?)\b", t)
        if hole or metric:
            out["hole_diameter"] = clearance(int(metric.group(1))) if metric else _mm(float(hole.group(1)), hole.group(2))
            if re.search(r"\b(?:a|one)\s+(?:\d+(?:\.\d+)?\s*mm\s+)?holes?\b.*\beach leg\b", t):
                out["holes_per_leg"] = 1
    if tmpl == "pipe_clamp":                              # "for a 22 mm pipe", "1 inch tube", "pipe 32 mm OD"
        pipe = (re.search(NUM + LEN_UNIT + r"\s*(?:o\.?d\.?\s*|outside diameter\s*|diameter\s*|dia\.?\s*)?"
                          r"(?:pipes?|tubes?|tubing|conduits?|rods?|hoses?|bars?|dowels?|poles?)\b", t)
                or re.search(r"\b(?:pipes?|tubes?|tubing|conduits?|rods?|hoses?|poles?)\s*(?:of|with|is)?\s*(?:an?\s*)?"
                             r"(?:o\.?d\.?|diameter)?\s*(?:of|=|:)?\s*" + NUM + LEN_UNIT, t))
        if pipe:
            out["pipe_d"] = _mm(float(pipe.group(1)), pipe.group(2))
        metric = re.search(r"\bm(\d+)\s*(?:screws?|bolts?|holes?)\b", t)
        if metric:
            out["hole"] = clearance(int(metric.group(1)))
        for k in ("length", "height"):
            out.pop(k, None)
    if tmpl == "phone_stand":
        dev = re.search(r"\b(?:phone|tablet|ipad|device|kindle|e-?reader)s?\b[^.;\n]{0,40}?" + NUM + LEN_UNIT + r"\s*thick", t) \
            or re.search(NUM + LEN_UNIT + r"\s*(?:thick\s*)?(?:phone|tablet|ipad|device)", t)
        if dev:                                           # the device's thickness sets the slot, not the walls
            v = _mm(float(dev.group(1)), dev.group(2))
            out["slot_width"] = round(v + 3.0, 1)        # room for a case
            out["_used"] = [v]
            if out.get("thickness") == v:
                out.pop("thickness")
        ang = re.search(NUM + r"\s*(?:°|deg\b|degrees?\b)", t)
        if ang:
            out["angle_deg"] = float(ang.group(1))
        lip = re.search(NUM + LEN_UNIT + r"\s*(?:high\s*|tall\s*)?lip\b", t)
        if lip:
            out["lip_height"] = _mm(float(lip.group(1)), lip.group(2))
        for k in ("length", "height"):
            out.pop(k, None)
    if tmpl == "wall_hook":
        arm = re.search(NUM + LEN_UNIT + r"\s*(?:long\s*)?arm\b", t) or re.search(r"\barm\s*(?:of|length|is|=)?\s*" + NUM + LEN_UNIT, t)
        if arm:
            out["arm_length"] = _mm(float(arm.group(1)), arm.group(2))
        lip = re.search(NUM + LEN_UNIT + r"\s*(?:high\s*|tall\s*)?lip\b", t)
        if lip:
            out["lip_height"] = _mm(float(lip.group(1)), lip.group(2))
        metric = re.search(r"\bm(\d+)\s*(?:screws?|bolts?|holes?)\b", t)
        if metric:
            out["hole"] = clearance(int(metric.group(1)))
        if "height" in out:
            out["plate_height"] = out.pop("height")
        out.pop("length", None)
    if tmpl == "lid" and not triple:                      # "lid for a 120 x 80 box"
        two = re.search(NUM + LEN_UNIT + r"\s*[x×*]\s*" + NUM + LEN_UNIT + r"(?!\s*[x×*])", t)
        if two:
            g = two.groups()
            unit = g[3] or g[1]
            out["length"], out["width"] = _mm(float(g[0]), g[1] or unit), _mm(float(g[2]), g[3] or unit)
    if tmpl == "flange":
        od = (re.search(NUM + LEN_UNIT + r"\s*(?:o\.?d\.?|outer diameter|outside diameter|diameter|dia\.?)(?![a-z])", t)
              or re.search(r"\b(?:od|o\.d\.|outer diameter|outside diameter)\s*(?:of|=|:)?\s*" + NUM + LEN_UNIT, t))
        if od:
            out["outer_diameter"] = _mm(float(od.group(1)), od.group(2))
        bore = re.search(NUM + LEN_UNIT + r"\s*(?:centre |center |central )?(?:bore|i\.?d\.?|hole in the (?:middle|centre|center))\b", t) \
            or re.search(r"\b(?:bore|id|i\.d\.)\s*(?:of|=|:)?\s*" + NUM + LEN_UNIT, t)
        if bore:
            out["bore"] = _mm(float(bore.group(1)), bore.group(2))
        pcd = re.search(NUM + LEN_UNIT + r"\s*(?:bolt |hole |pitch )?(?:circle|pcd|bcd)\b", t) \
            or re.search(r"\b(?:pcd|bcd|bolt circle|pitch circle)\s*(?:of|=|:)?\s*" + NUM + LEN_UNIT, t)
        if pcd:
            out["bolt_circle"] = _mm(float(pcd.group(1)), pcd.group(2))
        words = {"two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "eight": 8, "ten": 10, "twelve": 12}
        cnt = re.search(r"\b(\d+|two|three|four|five|six|eight|ten|twelve)\s*(?:x\s*)?(?:m\d+\s*)?(?:bolt\s*|screw\s*)?"
                        r"(?:holes?|bolts?|screws?)\b", t) or re.search(r"\b(\d+)\s*x\s*m\d+\b", t)
        if cnt:
            out["bolt_count"] = int(words.get(cnt.group(1), cnt.group(1)))
        metric = re.search(r"\bm(\d+)\b", t)
        hole = re.search(NUM + LEN_UNIT + r"\s*(?:bolt |screw |mounting )?holes?\b", t)
        if metric:
            out["bolt_hole"] = clearance(int(metric.group(1)))
        elif hole:
            out["bolt_hole"] = _mm(float(hole.group(1)), hole.group(2))
        for k in ("length", "width", "height"):
            out.pop(k, None)
    m = re.search(NUM + LEN_UNIT + r"\s*(?:thick\s+)?walls?\b", t) or re.search(r"\bwalls?\s*(?:of|=)?\s*" + NUM + LEN_UNIT, t)
    if m and tmpl in ("enclosure", "lid"):
        out["wall"] = _mm(float(m.group(1)), m.group(2))
        if tmpl == "enclosure" and re.search(r"\bwalls?\s*(?:and|&)\s*(?:the\s*)?(?:floor|base|bottom)\b", t):
            out["floor"] = out["wall"]                    # "2 mm walls and floor"
    fl = re.search(NUM + LEN_UNIT + r"\s*(?:thick\s*)?(?:floor|base|bottom)\b", t)
    if fl and tmpl == "enclosure":
        out["floor"] = _mm(float(fl.group(1)), fl.group(2))
    cr = re.search(NUM + LEN_UNIT + r"\s*(?:corner\s*)?(?:radius|radii|rounded corners?|fillets?)\b", t) or \
        re.search(r"\b(?:corner radius|rounded corners?|corners? rounded)\s*(?:of|=|:)?\s*" + NUM + LEN_UNIT, t)
    if cr and tmpl in ("enclosure", "lid", "plate"):
        out["corner_radius"] = _mm(float(cr.group(1)), cr.group(2))
    if tmpl == "plate":
        ed = re.search(NUM + LEN_UNIT + r"\s*(?:in\s*)?from\s*(?:each|the|every)?\s*(?:corners?|edges?|sides?)\b", t)
        if ed and "hole_diameter" in out:                  # holes with no size: not a sure rules case
            out["edge_distance"] = _mm(float(ed.group(1)), ed.group(2))
    if tmpl == "plate" and not triple and "thickness" in out:   # "3 mm thick plate 100 mm x 50 mm"
        two = re.search(NUM + LEN_UNIT + r"\s*[x×*]\s*" + NUM + LEN_UNIT + r"(?!\s*[x×*])", t)
        if two:
            g = two.groups()
            unit = g[3] or g[1]
            out.setdefault("length", _mm(float(g[0]), g[1] or unit))
            out.setdefault("width", _mm(float(g[2]), g[3] or unit))
    return out


_SEQ_RX = NUM + LEN_UNIT + r"(?:\s*[x×*]\s*" + NUM + LEN_UNIT + r")+"


def unused_lengths(t: str, params: dict) -> list[float]:
    """Lengths the user wrote (in mm) that no parameter took: such a request is not a sure rules case - a
    part that silently ignores '22 mm pipe' or '40 mm arm' is worse than handing it to the model."""
    vals = [float(v) for k, v in params.items() if isinstance(v, (int, float)) and not isinstance(v, bool)]
    vals += [float(v) for v in params.get("_used", [])]
    found: list[float] = []
    rest = t
    for m in re.finditer(_SEQ_RX, t):                    # "100 x 70 x 40 mm": every number, unit from the end
        nums = re.findall(NUM + LEN_UNIT, m.group(0))
        unit = next((u for _, u in reversed(nums) if u), None)
        found += [_mm(float(n), u or unit) for n, u in nums]
        rest = rest.replace(m.group(0), " ")
    for m in re.finditer(r"(?<![\w.])" + NUM + r"\s*(mm|cm|millimet(?:er|re)s?|centimet(?:er|re)s?|in|inch|inches|\")"
                         r"(?![a-z])", rest):
        found.append(_mm(float(m.group(1)), m.group(2)))
    return [v for v in found if not any(abs(v - p) < 1e-6 * max(1.0, p) for p in vals)]


def _direction(t: str) -> str | None:
    up = re.search(r"\b(up|upward|upwards|lifts?|lifting|pull(?:s|ing)? up|push(?:es|ing)? up)\b", t)
    down = re.search(r"\b(hang|hangs|hanging|weight|down|downward|downwards|sits?|resting|drops?|droops?|sags?)\b", t)
    if up and down:
        return None                                      # both said: ask rather than guess
    if up:
        return "+z"                                      # "pushing up" is up, not a push down
    if down or re.search(r"\b(pushing|pushes|presses|standing|stands|load(?:ed)? on top|on top|on its top|"
                         r"along its top)\b", t):
        return "-z"
    return None


# a load placed somewhere other than the free end: "100 mm from the fixed end", "at the middle", "halfway"
OFF_TIP_RX = (r"\b\d+(?:\.\d+)?\s*(?:mm|cm|m|in|inch(?:es)?|\")\s*(?:in\s+)?(?:from|away from|before|short of)\b"
              r"|\b(?:at|in|to|on|near)\s+(?:the\s+)?(?:middle|centre|center|mid-?span|mid-?point|halfway|half way)\b"
              r"|\bmid-?(?:way|length|span|point)\b|\bhalf ?way\b|\bquarter\b|\bthird\b")


def off_tip(t: str) -> bool:
    return bool(re.search(OFF_TIP_RX, t))


def _mechanical(t: str, tmpl: str, form: dict) -> dict | None:
    forces = re.findall(FORCE_RX, t)
    pressures = re.findall(PRESSURE_RX, t)
    if len(forces) + len(pressures) != 1:                # none, or several loads: let the model handle it
        return None
    if tmpl == "beam":
        if re.search(r"\bboth ends\b|\beach end\b|simply supported|\btwo supports\b|\bat each end\b", t):
            if re.search(SPREAD_RX, t):
                return None                              # a spread load on two supports: the model handles it
            return _simply_supported(t, form, forces)
        if not re.search(r"\b(one end|an end|cantilever|to a wall|into a wall|wall at|clamped at|fixed at|"
                         r"bolted at|welded at|built[- ]in)\b", t):
            return None
        if not re.search(r"\b(free end|the end|other end|its end|the tip|at the tip|end of)\b", t) and \
                not re.search(r"\bcantilever\b", t):         # a cantilever "loaded at one end" = at the tip
            return None
        if off_tip(t) and not re.search(SPREAD_RX, t):  # a point load along the span: the model places it
            return None
        if re.search(SPREAD_RX, t):                     # spread along the bar, not at the tip
            return _cantilever_udl(t, form, forces)
        fixed, face = ["xmin"], "xmax"
    elif tmpl == "plate":
        if re.search(r"\b(all|four|4) (edges|sides)\b|\ball round\b|\baround the edge", t):
            fixed = ["xmin", "xmax", "ymin", "ymax"]
        elif re.search(r"\b(one|a|the) long (edge|side)\b", t):
            fixed = ["ymin"]
        elif re.search(r"\b(one|a|the) (short )?(edge|side|end)\b", t):
            fixed = ["xmin"]
        else:
            return None
        if not re.search(r"\b(top|on the plate|on it|face|surface|pushing|pressure|load(?:ed)? on)\b", t):
            return None
        if forces and (off_tip(t) or re.search(r"\b(corners?|edges? of the top|tip|free (?:edge|end)|far (?:edge|end)|"
                                                r"point|spot|bolt|hole)\b", t.split("fixed")[-1].split("clamped")[-1])):
            return None                                  # a force at one place, not spread on the top: the model
        face = "zmax"
    else:
        return None
    if forces:
        mag, unit = forces[0]
        unit = {"n": "N", "newton": "N", "newtons": "N", "kn": "kN", "lbf": "lbf", "lb": "lb", "lbs": "lb",
                "pound": "lb", "pounds": "lb"}.get(unit, "kg")
        d = _direction(t) or ("-z" if unit in ("kg", "lb") else None)
        missing = []
        if tmpl == "beam" and not {"width", "height"} <= set(form["params"]):
            missing.append("the cross-section of the beam (width x height in mm, e.g. 20 x 40 mm, or a "
                           "standard section)")
        if not d:
            missing.append(f"the direction of the {mag} {unit} load (e.g. straight down, or along the beam)")
        if missing:                                    # never guess an analysis input: ask once, for all of it
            got = ", ".join(f"{k} {v:g} mm" for k, v in form["params"].items())
            return {"action": "question", "question":
                    "To run this analysis I still need: " + "; ".join(missing) + "."
                    + (f" (I have: {got}, {mag} {unit} at the free end, {material_from_words(t) or 'material'}.)"
                       if got else "") + " Reply in a comment and I will run it."}
        load = {"face": face, "kind": "force", "direction": d, "magnitude": float(mag), "unit": unit}
    else:
        mag, unit = pressures[0]
        load = {"face": face, "kind": "pressure", "direction": "-z", "magnitude": float(mag),
                "unit": {"mpa": "MPa", "kpa": "kPa", "bar": "bar", "psi": "psi"}[unit]}
    form.update(fixed_faces=fixed, loads=[load], analysis="static")
    return form


HOLLOW_RX = (r"\b(?:(square|rectangular|rect|box)[- ]?(?:tube|tubing|section|hollow section)|(round|circular)?[- ]?"
             r"(?:tube|tubing|pipe))\b")
WALL_RX = r"(\d+(?:\.\d+)?)\s*mm\s*(?:thick\s*)?wall|wall(?:\s*thickness)?(?:\s*of)?\s*(\d+(?:\.\d+)?)\s*mm"


PROFILE_RX = r"\b(i[- ]?beam|i[- ]?section|h[- ]?beam|universal beam|wide[- ]flange|ipe|hea|heb|w\d+x\d+|channel|" \
             r"c[- ]?section|u[- ]?channel|angle section|angle iron|l[- ]?section|t[- ]?section|tee section)\b"


def _i_beam_cantilever(t: str, forces) -> dict | None:
    """A symmetric I-beam clamped at one end with a load at the free end: the I-section's own inertia and web
    shear (Roark Table 8.1 case 1a, Table A.1). Other profiles, or anything unclear, go to the model."""
    if off_tip(t):
        return None
    if not re.search(r"\b(i[- ]?beam|i[- ]?section|h[- ]?beam|universal beam|wide[- ]flange)\b", t) or len(forces) != 1:
        return None
    if not re.search(r"\b(one end|built into|clamped at|fixed at|to a wall|cantilever|welded at|bolted at)\b", t) or \
            not re.search(r"\b(free end|the end|other end|its end|the tip|end of)\b", t):
        return None
    L = re.search(NUM + r"\s*(m|mm)\s*long", t)
    h = re.search(NUM + r"\s*mm\s*(?:deep|tall|high)", t)
    b = re.search(NUM + r"\s*mm\s*wide", t)
    tf = re.search(NUM + r"\s*mm\s*thick\s*flanges?|flanges?[^.,;]*?" + NUM + r"\s*mm\s*thick", t)
    tw = re.search(NUM + r"\s*mm\s*(?:thick\s*)?web|web\s*(?:of\s*|is\s*)?" + NUM + r"\s*mm", t)
    mat = material_from_words(t)
    if not (L and h and b and tf and tw and mat):
        return None
    Lv = float(L.group(1)) * (1000 if L.group(2) == "m" else 1)
    hv, bv = float(h.group(1)), float(b.group(1))
    tfv = float(tf.group(1) or tf.group(2))
    twv = float(tw.group(1) or tw.group(2))
    mag, unit = forces[0]
    from .structured import TO_N
    unit = {"n": "N", "newton": "N", "newtons": "N", "kn": "kN", "lbf": "lbf", "lb": "lb", "lbs": "lb",
            "pound": "lb", "pounds": "lb"}.get(unit, "kg")
    if (_direction(t) or ("-z" if unit in ("kg", "lb") else None)) != "-z":
        return None
    P = float(mag) * TO_N[unit]
    from . import materials
    nu = materials.get(mat).props.get("nu", 0.3)
    req = (f'ea make beam length={Lv:g} section=i width={bv:g} height={hv:g} flange={tfv:g} web={twv:g} --name "I-beam"\n'
           f'ea analyze last -m {mat} --fix xmin --force xmax 0,0,{-P:g} '
           f'--check "beam.cantilever_end_load P={P:g} L={Lv:g} E={_E(mat)} nu={nu:g} b={bv:g} h={hv:g} tf={tfv:g} tw={twv:g}"')
    return {"action": "raw", "request": req,
            "plan": "_An I-beam built in at one end with the load at the free end, checked against the cantilever "
                    "formula with the I-section's own inertia (Roark Table 8.1 case 1a, Table A.1)._"}


def _hollow_cantilever(t: str, forces) -> dict | None:
    if off_tip(t) and not re.search(SPREAD_RX, t):
        return None
    return _hollow_cantilever_tip(t, forces)


def _hollow_cantilever_tip(t: str, forces) -> dict | None:
    """A square / rectangular / round tube clamped at one end with a load at the free end, as a hollow beam
    with the tube's own section in the hand check (the round standoff template is not a tube beam)."""
    h = re.search(HOLLOW_RX, t)
    w = re.search(WALL_RX, t)
    L = re.search(NUM + r"\s*mm\s*long", t)
    if not (h and w and L and len(forces) == 1):
        return None
    if not re.search(r"\b(one end|clamped at|fixed at|to a wall|cantilever|bolted at|welded at)\b", t) or \
            not re.search(r"\b(free end|the end|other end|its end|the tip|end of)\b", t) or \
            re.search(r"\bboth ends\b|\beach end\b", t) or re.search(SPREAD_RX, t):
        return None
    wall, L = float(w.group(1) or w.group(2)), float(L.group(1))
    mag, unit = forces[0]
    from .structured import TO_N
    unit = {"n": "N", "newton": "N", "newtons": "N", "kn": "kN", "lbf": "lbf", "lb": "lb", "lbs": "lb",
            "pound": "lb", "pounds": "lb"}.get(unit, "kg")
    if (_direction(t) or ("-z" if unit in ("kg", "lb") else None)) != "-z":
        return None
    P = float(mag) * TO_N[unit]
    mat = material_from_words(t)
    if not mat:
        return None
    from . import materials
    nu = materials.get(mat).props.get("nu", 0.3)
    if h.group(1):                                    # square / rectangular: "40 x 40 mm" (or "40 mm square")
        two = re.search(NUM + r"\s*(?:mm)?\s*[x×*]\s*" + NUM + r"\s*mm", t)
        if not two:
            return None
        b, hh = float(two.group(1)), float(two.group(2))
        make = f"section=rect_tube width={b:g} height={hh:g} wall={wall:g}"
        sec = f"b={b:g} h={hh:g} t={wall:g}"
    else:
        d = re.search(NUM + r"\s*mm\s*(?:outside|outer|o\.?d\.?|diameter|dia)", t) or \
            re.search(r"(?:diameter|o\.?d\.?)\s*(?:of\s*)?" + NUM + r"\s*mm", t)
        if not d:
            return None
        D = float(d.group(1))
        make = f"section=tube width={D:g} height={D:g} wall={wall:g}"
        sec = f"D={D:g} t={wall:g}"
    req = (f'ea make beam length={L:g} {make} --name "tube cantilever"\n'
           f'ea analyze last -m {mat} --fix xmin --force xmax 0,0,{-P:g} '
           f'--check "beam.cantilever_end_load P={P:g} L={L:g} E={_E(mat)} nu={nu:g} {sec}"')
    return {"action": "raw", "request": req,
            "plan": "_A tube clamped at one end with the load at the free end, checked against the cantilever "
                    "formula with the tube's own section (Roark Table 8.1 case 1a, Table A.1)._"}


def _wall_convection(t: str) -> dict | None:
    """A flat wall / panel / plate: one face held at a temperature, the other cooled (or heated) by air with a
    film coefficient h. Steady 1-D conduction in series with convection (Incropera 3.1): a small patch of the
    wall is enough, since nothing varies along it."""
    if not re.search(r"\b(wall|panel|plate|sheet|slab|skin|lid)\b", t) or not re.search(r"\bfaces?\b|\bsides?\b", t):
        return None
    th = re.search(NUM + r"\s*mm\s*thick", t)
    temps = re.findall(TEMP_RX, t)
    h = re.search(r"\bh\s*(?:=|of|is)?\s*" + NUM, t)
    mat = material_from_words(t)
    if not (th and h and mat) or len(temps) != 2 or not re.search(r"\b(air|fluid|water|ambient|convect\w*|cooled|cooling)\b", t):
        return None
    if not re.search(r"\b(surface|face|outside|outer|cool|hot|temperature)\b", t):
        return None
    c = lambda v, u: (float(v) - 32) * 5 / 9 if u == "f" else float(v)          # noqa: E731
    # the face temperature comes first ("inside face at 60 C"), the air second ("air at 20 C")
    order = [(m.start(), m) for m in re.finditer(TEMP_RX, t)]
    air_at = re.search(r"\b(air|fluid|water|ambient)\b", t).start()
    face = min((m for _, m in order if m.start() < air_at), key=lambda m: air_at - m.start(), default=None)
    amb = next((m for _, m in order if m.start() > air_at), None)
    if not face or not amb:
        return None
    Tf, Ta = c(face.group(1), face.group(2)), c(amb.group(1), amb.group(2))
    T = float(th.group(1))
    hv = float(h.group(1))
    from . import materials
    k = materials.get(mat).props.get("k")
    if not k:
        return None
    side = max(10 * T, 20.0)                             # a patch; the answer does not depend on it
    req = (f'ea make plate length={side:g} width={side:g} thickness={T:g} --name "wall (patch)"\n'
           f'ea analyze last -a thermal -m {mat} --temp zmin {Tf:g} --convect zmax {hv:g} {Ta:g} '
           f'--check "thermal.wall_conduction_convection k={k:g} L={T:g} h={hv:g} T_fixed={Tf:g} T_ambient={Ta:g}"')
    return {"action": "raw", "request": req,
            "plan": f"_A {T:g} mm wall: one face at {Tf:g} C, the other cooled by air at {Ta:g} C (h = {hv:g}). "
                    "Heat flows straight through, so a small patch of the wall gives the answer; checked against "
                    "a plane wall with convection (Incropera 3.1)._"}


def _heated_plate(t: str) -> dict | None:
    """A plate carrying a heat load (an electronics module, a heater) cooled by air on every surface:
    steady energy balance T = T_air + Q / (h A_total), good when the plate conducts well (Bi << 1)."""
    q = re.search(NUM + r"\s*(?:w|watts?)\b", t)
    h = re.search(r"\bh\s*(?:=|of|is)?\s*" + NUM, t)
    tri = re.search(NUM + r"\s*(?:mm)?\s*[x×*]\s*" + NUM + r"\s*(?:mm)?\s*[x×*]\s*" + NUM + r"\s*mm", t)
    amb = re.search(r"\b(?:air|ambient)\b[^.]*?" + TEMP_RX, t) or re.search(TEMP_RX + r"[^.]*?\b(?:air|ambient)\b", t)
    mat = material_from_words(t)
    if not (q and h and tri and amb and mat) or not re.search(r"\b(plate|panel|sheet|block|heat ?spreader)\b", t):
        return None
    if not re.search(r"\b(every|all|each)\s+(surface|face|side)s?\b|\ball (?:round|over)\b", t):
        return None                                      # only some faces cooled: the model sets it up
    from . import materials
    k = materials.get(mat).props.get("k") or 0
    a, b, c = (float(tri.group(i)) for i in (1, 2, 3))
    T = min(a, b, c)
    if k < 10:                                           # a poor conductor is not uniform: not this simple case
        return None
    Q, hv = float(q.group(1)), float(h.group(1))
    Ta = float(amb.group(1)) if amb.group(2) != "f" else (float(amb.group(1)) - 32) * 5 / 9
    area = 2 * (a * b + b * c + a * c)
    req = (f'ea make plate length={a:g} width={b:g} thickness={c:g} --name "heated plate"\n'
           f'ea analyze last -a thermal -m {mat} --heat zmin {Q:g} --convect xmin+xmax+ymin+ymax+zmin+zmax {hv:g} {Ta:g} '
           f'--check "thermal.convection h={hv:g} A={area:g} T_ambient={Ta:g} heat_flow={Q:g} -> T_surface"')
    return {"action": "raw", "request": req, "derived": [area],
            "plan": f"_{Q:g} W into the plate, lost to air at {Ta:g} C (h = {hv:g}) from all {area:g} mm2 of its "
                    "surface; checked against the steady energy balance T = T_air + Q / (h A) (Incropera Eq. 1.3a), "
                    "which holds when the plate conducts well._"}


def _tri(t: str):
    m = re.search(NUM + r"\s*(?:mm)?\s*[x×*]\s*" + NUM + r"\s*(?:mm)?\s*[x×*]\s*" + NUM + r"\s*mm", t)
    return tuple(float(m.group(i)) for i in (1, 2, 3)) if m else None


def _plate_hole_tension(t: str) -> dict | None:
    """A plate with one central hole pulled lengthwise: Peterson's Kt for a hole in a finite-width plate. The
    peak at the hole edge is smooth (not a singularity), so the FEA reproduces it."""
    if not re.search(r"\bplate|strip|bar\b", t) or not re.search(r"\b(pulled|tension|tensile|stretched)\b", t):
        return None
    tri = _tri(t)
    hole = re.search(NUM + r"\s*mm\s*(?:diameter\s*)?(?:hole|bore)", t)
    forces = re.findall(FORCE_RX, t)
    mat = material_from_words(t)
    if not (tri and hole and len(forces) == 1 and mat) or not re.search(r"\b(centre|center|middle)\b", t):
        return None
    L, W, T = tri
    d = float(hole.group(1))
    from .structured import TO_N
    mag, unit = forces[0]
    unit = {"n": "N", "newton": "N", "newtons": "N", "kn": "kN", "lbf": "lbf", "lb": "lb", "lbs": "lb",
            "pound": "lb", "pounds": "lb"}.get(unit, "kg")
    P = float(mag) * TO_N[unit]
    req = (f'ea make plate length={L:g} width={W:g} thickness={T:g} center_hole={d:g} --name "plate with hole"\n'
           f'ea analyze last -m {mat} --slide xmin x --fix point:0,0,0 --slide point:0,{W:g},0 z '
           f'--force xmax {P:g},0,0 --check "kt.plate_hole_tension P={P:g} w={W:g} d={d:g} t={T:g}"')
    return {"action": "raw", "request": req,
            "plan": f"_The plate is pulled along its length with {P:g} N; the far end slides (held only along "
                    "the pull, plus two points against rigid motion), and the peak at the hole is checked against "
                    "Peterson's stress concentration factor._"}


def _pin_fin(t: str) -> dict | None:
    """A pin / rod sticking out of a hot (or cold) wall into air: a round fin, its base at the wall temperature,
    its sides and tip cooled by air (Incropera 3.6; the check uses the insulated-tip formula as a close bound)."""
    if not re.search(r"\b(pin|rod|fin|stud)\b", t) or not re.search(r"\b(sticking out|sticks out|protrud\w*|out of a wall|from a wall)\b", t):
        return None
    d = re.search(NUM + r"\s*mm\s*(?:in\s*)?(?:diameter|dia\b)", t)
    L = re.search(NUM + r"\s*mm\s*long", t)
    h = re.search(r"\bh\s*(?:=|of|is)?\s*" + NUM, t)
    temps = list(re.finditer(TEMP_RX, t))
    mat = material_from_words(t)
    if not (d and L and h and mat) or len(temps) != 2:
        return None
    air_at = re.search(r"\b(air|fluid|water|ambient|surround\w*)\b", t)
    if not air_at:
        return None
    wall = [m for m in temps if m.start() < air_at.start()]
    air = [m for m in temps if m.start() > air_at.start()]
    if len(wall) != 1 or len(air) != 1:
        return None
    c = lambda m: (float(m.group(1)) - 32) * 5 / 9 if m.group(2) == "f" else float(m.group(1))   # noqa: E731
    Tb, Ta = c(wall[0]), c(air[0])
    D, Lv, hv = float(d.group(1)), float(L.group(1)), float(h.group(1))
    from . import materials
    k = materials.get(mat).props.get("k")
    import math
    req = (f'ea make beam length={Lv:g} section=round width={D:g} height={D:g} --name "pin fin"\n'
           f'ea analyze last -a thermal -m {mat} --temp xmin {Tb:g} --convect cyl:{D / 2:g}+xmax {hv:g} {Ta:g} '
           f'--check "thermal.fin_straight k={k:g} h={hv:g} P={math.pi * D:.6g} A={math.pi * D * D / 4:.6g} L={Lv:g} '
           f'T_base={Tb:g} T_ambient={Ta:g} -> T_tip@min_temperature tol=0.03"')
    return {"action": "raw", "request": req, "derived": [math.pi * D, math.pi * D * D / 4],
            "plan": "_A round fin: its base at the wall temperature, its sides and tip cooled by the air. Checked "
                    "against the straight-fin formula (Incropera 3.6, insulated tip - a close estimate, the small "
                    "tip area is also cooled in the model)._"}


def _pressurised_tube(t: str) -> dict | None:
    """A thick-walled tube (pipe, cylinder) with internal pressure: Lame. Open ends unless the user says the
    ends are closed / capped (then the end-cap force is added as an axial pressure on the ends)."""
    if not re.search(r"\b(tube|pipe|cylinder|barrel)\b", t) or not re.search(r"\b(internal|inside|bore)\b", t):
        return None
    pr = re.findall(PRESSURE_RX, t)
    od = re.search(NUM + r"\s*mm\s*(?:outside|outer|o\.?d\.?)(?:\s*diameter)?", t)
    bore = re.search(NUM + r"\s*mm\s*(?:bore|inside diameter|inner diameter|i\.?d\.?)", t)
    wall = re.search(NUM + r"\s*mm\s*(?:thick\s*)?wall", t) or re.search(r"\bwall\s*(?:thickness\s*)?(?:of|=|:|is)?\s*" + NUM + r"\s*mm", t)
    L = re.search(NUM + r"\s*mm\s*long", t)
    mat = material_from_words(t)
    if len(pr) != 1 or not (od and (bore or wall) and mat):
        return None
    from .structured import TO_MPA
    mag, unit = pr[0]
    p = float(mag) * TO_MPA[{"mpa": "MPa", "kpa": "kPa", "bar": "bar", "psi": "psi"}[unit]]
    ro = float(od.group(1)) / 2
    ri = float(bore.group(1)) / 2 if bore else ro - float(wall.group(1))
    # an open-ended tube's stresses do not depend on its length: without one, model a slice twice the OD long
    Lv = min(float(L.group(1)) if L else 1e9, 4 * ro, 10 * (ro - ri))   # a slice: same stresses, small mesh
    if not 0 < ri < ro:
        return None
    closed = bool(re.search(r"\b(closed|capped|sealed) ends?\b|\bends? (?:are )?(?:closed|capped|sealed)\b", t))
    ends = f" --pressure zmin+zmax {-p * ri * ri / (ro * ro - ri * ri):.6g}" if closed else ""
    req = ("```python\nfrom build123d import *\nfrom engagent.cad import save\na = (Align.CENTER, Align.CENTER, Align.MIN)\n"
           f"save(Cylinder({ro:g}, {Lv:g}, align=a) - Cylinder({ri:g}, {Lv:g}, align=a))\n```\n"
           f"```bash\nea make geometry.py --name \"pressurised tube\"\n"
           f"ea analyze last -m {mat} --slide zmin z --slide point:{ro:g},0,0 y --slide point:{-ro:g},0,0 y "
           f"--slide point:0,{ro:g},0 x "
           f"--pressure cyl:{ri:g} {p:.6g}{ends} "
           f"--check \"pressure.thick_cylinder p={p:.6g} ri={ri:g} ro={ro:g} closed_ends={'true' if closed else 'false'} "
           f"-> von_mises_inner@max_von_mises\"\n```")
    return {"action": "raw", "request": req,
            "derived": [p, ri, 2 * ri, Lv] + ([p * ri * ri / (ro * ro - ri * ri)] if closed else []),
            "plan": f"_A tube {2 * ro:g} mm outside, {2 * ri:g} mm bore, {p:g} MPa inside, "
                    + ("" if L and Lv == float(L.group(1)) else
                       f"modelled as a {Lv:g} mm long slice (the wall stresses do not depend on the length), ")
                    + f"{'closed' if closed else 'open'} ends; one end slides on its plane and three points are held only around "
                    "the tube (so it can still grow), stopping rigid motion. "
                    "Checked against Lame's thick-cylinder solution (von Mises at the bore)._"}


def _free_expansion(t: str) -> dict | None:
    """A bar against a wall, otherwise free, heated evenly: it grows alpha L dT and stays stress free."""
    if not re.search(r"\b(against a wall|free to (?:grow|expand)|free end|freely)\b", t) or \
            not re.search(r"\b(heated|cooled|warmed)\b", t):
        return None
    tri = _tri(t)
    temps = re.findall(TEMP_RX, t)
    mat = material_from_words(t)
    if not (tri and mat) or len(temps) != 2 or re.search(r"\bboth ends\b|\beach end\b", t):
        return None
    c = lambda v, u: (float(v) - 32) * 5 / 9 if u == "f" else float(v)          # noqa: E731
    T0, T1 = c(*temps[0]), c(*temps[1])
    L, W, H = tri
    from . import materials
    mm_ = materials.get(mat)
    cte = mm_.props.get("cte") * 1e6
    expansion = (f"material={mat} T0={T0:g}" if mm_.meta.get("cte_mean") else f"cte={cte:g}")   # table: Invar etc.
    req = (f'ea make beam length={L:g} width={W:g} height={H:g} --name "bar"\n'
           f'ea analyze last -a thermal_stress -m {mat} --slide xmin x --fix point:0,0,0 --slide point:0,{W / 2:g},0 z '
           f'--t0 {T0:g} --dT {T1:g} --check "thermal.free_expansion L={L:g} {expansion} dT={T1 - T0:g} '
           f'-> growth@max_displacement tol=0.03"')
    return {"action": "raw", "request": req,
            "plan": "_The bar rests against the wall at one end (held only along its length there, plus two points "
                    "against rigid motion) and is otherwise free, so it grows alpha L dT without stress._"}


def _round_plate(t: str) -> dict | None:
    """A flat round plate (disc, cover, diaphragm) under uniform pressure, its edge clamped or simply supported:
    Roark Table 11.2 cases 10a / 10b. None (-> the model) when anything is unclear."""
    pr = re.findall(PRESSURE_RX, t)
    d = re.search(NUM + r"\s*mm\s*(?:in\s*)?(?:diameter|dia\b|across)|(?:diameter|dia)\s*(?:of\s*)?" + NUM + r"\s*mm", t)
    th = re.search(NUM + r"\s*mm\s*thick|thickness\s*(?:of\s*)?" + NUM + r"\s*mm", t)
    mat = material_from_words(t)
    if len(pr) != 1 or not (d and th and mat):
        return None
    if re.search(r"\b(clamped|fixed|welded|bolted|built[- ]in)\b", t):
        edges = "clamped"
    elif re.search(r"simply supported|rests? on|resting on|sits? on|free to rotate|on a ledge", t):
        edges = "simply_supported"
    else:
        return None
    from .structured import TO_MPA
    mag, unit = pr[0]
    q = float(mag) * TO_MPA[{"mpa": "MPa", "kpa": "kPa", "bar": "bar", "psi": "psi"}[unit]]
    D, tk = float(d.group(1) or d.group(2)), float(th.group(1) or th.group(2))
    R = D / 2
    from . import materials
    nu = materials.get(mat).props.get("nu", 0.3)
    hold = (f"--fix cyl:{R:g}" if edges == "clamped" else
            f"--slide cyl:{R:g} z --slide point:0,0,0 x --slide point:0,0,0 y --slide point:{R:g},0,0 y")
    req = ("```python\nfrom build123d import *\nfrom engagent.cad import save\n"
           f"save(Cylinder({R:g}, {tk:g}, align=(Align.CENTER, Align.CENTER, Align.MIN)))\n```\n"
           f"```bash\nea make geometry.py --name \"round plate\"\n"
           f"ea analyze last -m {mat} {hold} --pressure zmax {q:.6g} "
           f"--check \"plate.circular_uniform q={q:.6g} r={R:g} t={tk:g} E={_E(mat)} nu={nu:g} edges={edges} -> deflection@max_displacement\"\n```")
    return {"action": "raw", "request": req, "derived": [q],
            "plan": f"_A {D:g} mm round plate, {tk:g} mm thick, {edges.replace('_', ' ')} at its edge, with "
                    f"{q:g} MPa on one face; checked against Roark Table 11.2 (case 10{'b' if edges == 'clamped' else 'a'})._"}


SPREAD_RX = r"\b(spread|evenly|uniform(?:ly)?|distributed|along (?:its|the) (?:whole |full )?(?:top|length))\b"


def _cantilever_udl(t: str, form: dict, forces) -> dict | None:
    """A cantilever with its load spread evenly along the top (a shelf of books): pressure on the top face,
    checked against Roark's uniformly loaded cantilever. A tip load here would overstate the drop 2.7x."""
    if _is_round(form):
        return None                                      # rectangle formulas only: a round rod goes to the model
    if len(forces) != 1:
        return None
    p = form["params"]
    if not {"length", "width", "height"} <= set(p):
        return {"action": "question", "question": "To run this analysis I still need: the bar's length and "
                "cross-section (width x thickness in mm). Reply in a comment and I will run it."}
    mag, unit = forces[0]
    from .structured import TO_N
    unit = {"n": "N", "newton": "N", "newtons": "N", "kn": "kN", "lbf": "lbf", "lb": "lb", "lbs": "lb",
            "pound": "lb", "pounds": "lb"}.get(unit, "kg")
    if (_direction(t) or ("-z" if unit in ("kg", "lb") else None)) != "-z":
        return None
    P = float(mag) * TO_N[unit]
    L, b, h = p["length"], p["width"], p["height"]
    mat = material_from_words(t)
    from . import materials
    nu = materials.get(mat).props.get("nu", 0.3)
    req = (f'ea make beam length={L:g} width={b:g} height={h:g} --name "cantilever, spread load"\n'
           f'ea analyze last -m {mat} --fix xmin --pressure zmax {P / (L * b):.6g} '
           f'--check "beam.cantilever_udl w={P / L:.6g} L={L:g} E={_E(mat)} nu={nu:g} b={b:g} h={h:g}"')
    return {"action": "raw", "request": req, "derived": [P / (L * b), P / L],
            "plan": f"_The {P:g} N is spread evenly along the top, so it is applied as a pressure "
                    f"({P / (L * b):.4g} MPa) on the top face, not at the tip; checked against the uniformly "
                    "loaded cantilever (Roark)._"}


def _simply_supported(t: str, form: dict, forces) -> dict | None:
    """A beam resting on supports at both ends with a load at the middle, modelled as HALF the beam:
    the mid-span face is a symmetry plane (cannot move along the beam) carrying half the load, and the
    far end is a simple support (held vertically only, free to rotate). Same mid-span deflection as the
    whole beam, with no point-load singularity, and a textbook hand check."""
    if _is_round(form):
        return None                                      # rectangle formulas only: a round rod goes to the model
    fixed = bool(re.search(r"\b(clamped|fixed|welded|built[- ]in|bolted|rigidly)\b", t))
    if not re.search(r"\b(middle|centre|center|mid-?span|halfway)\b", t) or len(forces) != 1:
        return None
    p = form["params"]
    mag, unit = forces[0]
    from .structured import TO_N
    unit = {"n": "N", "newton": "N", "newtons": "N", "kn": "kN", "lbf": "lbf", "lb": "lb", "lbs": "lb",
            "pound": "lb", "pounds": "lb"}.get(unit, "kg")
    d = _direction(t) or ("-z" if unit in ("kg", "lb") else None)
    missing = []
    if "length" not in p:
        missing.append("the beam's length (span between the supports)")
    if not {"width", "height"} <= set(p):
        missing.append("the beam's cross-section (width x height, e.g. 40 x 80 mm)")
    if d not in ("-z", "+z"):
        missing.append(f"the direction of the {mag} {unit} load (e.g. straight down)")
    if missing:
        return {"action": "question", "question": "To run this analysis I still need: " + "; ".join(missing)
                + ". Reply in a comment and I will run it."}
    P = float(mag) * TO_N[unit]
    sgn = -1 if d == "-z" else 1
    L, b, h = p["length"], p["width"], p["height"]
    from .guard import material_from_words
    mat = material_from_words(t)
    if fixed:                                            # both ends built in: the end face is held fully
        from . import materials
        nu = materials.get(mat).props.get("nu", 0.3)
        req = (f'ea make beam length={L / 2:g} width={b:g} height={h:g} --name "fixed-fixed beam (half, symmetry)"\n'
               f'ea analyze last -m {mat} --fix xmin --slide xmax x --force xmax 0,0,{sgn * P / 2:g} '
               f'--check "beam.fixed_fixed_center_load P={P:g} L={L:g} E={_E(mat)} nu={nu:g} b={b:g} h={h:g}"')
        return {"action": "raw", "request": req,
                "plan": "_Modelled as half the beam using symmetry: the mid-span face carries half the load and "
                        "cannot move along the beam (so it stays square, as at the middle of a fixed beam); the "
                        "end is held fully._"}
    req = (f'ea make beam length={L / 2:g} width={b:g} height={h:g} --name "simply supported beam (half, symmetry)"\n'
           f'ea analyze last -m {mat} --slide xmin z --slide xmax x --slide xmax y '
           f'--force xmax 0,0,{sgn * P / 2:g} '
           f'--check "beam.simply_supported_center_load P={P:g} L={L:g} E={_E(mat)} b={b:g} h={h:g}"')
    return {"action": "raw", "request": req,
            "plan": "_Modelled as half the beam using symmetry: the mid-span face carries half the load and "
                    "cannot move along the beam; the end support holds the beam up but lets it rotate._"}


def _E(mat: str) -> str:
    from . import materials
    try:
        return f'{materials.get(mat, "metric").get("E"):g}MPa'
    except Exception:
        return "210GPa"


def _thermal(t: str, tmpl: str, form: dict) -> dict | None:
    if tmpl != "beam":
        return None
    temps = [(float(v), u.upper()) for v, u in re.findall(TEMP_RX, t)]
    h = re.search(r"\bh\s*(?:=|of|is|:)?\s*" + NUM, t) or re.search(NUM + r"\s*w\s*/\s*\(?m", t)
    if len(temps) != 2 or not h:
        return None
    if not re.search(r"\b(end|ends)\b", t) or not re.search(r"\b(air|fluid|water|convect|cooled|ambient)\b", t):
        return None
    # only the far END is cooled here; "the rest", its sides, all round -> a fin: the model sets it up
    if not re.search(r"\b(other|far|free|opposite|second) end\b", t) or \
            re.search(r"\b(the rest|rest of|sides?|all round|all over|surface|surround\w*|along its length)\b", t):
        return None
    # the first temperature is the held end, the second the air (as people say it)
    held = re.search(r"(held|kept|fixed|maintained|is|at)\s+(?:at\s+)?" + TEMP_RX, t)
    air = re.search(r"(air|ambient|fluid|water)[^.;]*?" + TEMP_RX, t)
    if not held or not air:
        return None
    (tv, tu), (av, au) = (float(held.group(2)), held.group(3).upper()), (float(air.group(2)), air.group(3).upper())
    if (tv, tu) == (av, au):
        return None
    form.update(analysis="thermal", temperatures=[{"face": "xmin", "value": tv, "unit": tu}],
                convection=[{"face": "xmax", "h": float(h.group(1)), "ambient": av, "unit": au}])
    return form


def materials_in_order(user_text: str) -> list[str]:
    """Library materials named in the text, in the order they are mentioned."""
    from .guard import MATERIAL_MAP, word_rx
    t = " " + user_text.lower() + " "
    spans = []                                           # (start, end, key) of every match
    for words, key in MATERIAL_MAP:
        for w in words:
            for m in word_rx(w).finditer(t):
                spans.append((m.start(), m.end(), key))
    # a word inside a longer, more specific match is not a second material ('invar' in 'invar 42',
    # 'steel' in 'tool steel p20', 'peek' in 'cf/peek')
    keep = [sp for sp in spans if not any(o[0] <= sp[0] and sp[1] <= o[1] and (o[1] - o[0]) > (sp[1] - sp[0])
                                          for o in spans)]
    if any(sp[2] == "tool_steel_h13" for sp in keep):     # 'H13 tool steel': not P20 as well
        keep = [sp for sp in keep if sp[2] != "tool_steel_p20"]
    generic = {"steel_generic": "steel", "al_6061_t6": "al"}   # 'steel P20', 'aluminium 7075': the grade wins
    keep = [sp for sp in keep if not (sp[2] in generic and any(
        o[2] != sp[2] and o[2].startswith(("tool_steel", "steel_", "stainless")) == (sp[2] == "steel_generic")
        and o[2].startswith("al_") == (sp[2] == "al_6061_t6") and abs(o[0] - sp[1]) <= 2 or
        o[2] != sp[2] and abs(sp[0] - o[1]) <= 2 and o[2].startswith(("tool_steel", "steel_", "stainless", "al_"))
        and (o[2].startswith("al_") == (sp[2] == "al_6061_t6")) for o in keep))]
    out = []
    for _, _, key in sorted(keep):
        if key not in out:
            out.append(key)
    return out


def _joined_bars(user_text: str, t: str) -> dict | None:
    """Two bars of different materials joined end to end, held at one end, pulled or pushed at the
    other: a tied two-part assembly with the series-stiffness hand check."""
    if not re.search(r"\b(joined|bonded|glued|welded|brazed|soldered|fused|attached)\b", t) or \
            not re.search(r"\bend[- ]to[- ]end\b", t):
        return None
    mats = materials_in_order(user_text)
    if len(mats) != 2:
        return None
    sec = re.search(NUM + LEN_UNIT + r"\s*[x×*]\s*" + NUM + LEN_UNIT + r"(?!\s*[x×*])", t)
    each = re.search(NUM + LEN_UNIT + r"\s*long each\b|\beach\s*" + NUM + LEN_UNIT + r"\s*long\b", t)
    if not sec or not each:
        return None
    b = _mm(float(sec.group(1)), sec.group(2) or sec.group(4))
    h = _mm(float(sec.group(3)), sec.group(4) or sec.group(2))
    g = [x for x in each.groups() if x is not None]
    L = _mm(float(g[0]), g[1] if len(g) > 1 else None)
    if not re.search(r"\b(one end|an end|fixed at|held at|clamped at|bolted at)\b", t):
        return None
    forces = re.findall(FORCE_RX, t)
    if len(forces) != 1:
        return None
    if re.search(r"\b(pull|pulled|pulling|tension|stretch)", t):
        sign = 1
    elif re.search(r"\b(push|pushed|pushing|compress)", t):
        sign = -1
    else:
        return None
    mag, unit = forces[0]
    from .structured import TO_N
    unit = {"n": "N", "newton": "N", "newtons": "N", "kn": "kN", "lbf": "lbf", "lb": "lb", "lbs": "lb",
            "pound": "lb", "pounds": "lb"}.get(unit, "kg")
    P = float(mag) * TO_N[unit]
    from . import materials
    E1, E2 = (materials.get(m, "metric").get("E") for m in mats)
    A = b * h
    delta = P * L / (A * E1) + P * L / (A * E2)
    names = [m.split("_")[0] for m in mats]
    if names[0] == names[1]:
        names = ["part1", "part2"]
    job = {
        "name": "joined-bars", "units": "metric", "analysis": "static",
        "title": f"{mats[0]} and {mats[1]} bars joined end to end",
        "parts": [
            {"name": names[0], "material": mats[0], "geometry": {
                "template": "beam", "params": {"length": L, "width": b, "height": h}, "step": f"{names[0]}.step"}},
            {"name": names[1], "material": mats[1], "geometry": {
                "template": "beam", "params": {"length": L, "width": b, "height": h}, "position": [L, 0, 0],
                "step": f"{names[1]}.step"}}],
        "sets": {"fixed": {"part": names[0], "plane": "x", "at": 0},
                 "joint_a": {"part": names[0], "plane": "x", "at": L},
                 "joint_b": {"part": names[1], "plane": "x", "at": L},
                 "tip": {"part": names[1], "plane": "x", "at": 2 * L}},
        "interactions": [{"type": "tie", "master": "joint_a", "slave": "joint_b"}],
        "constraints": [{"type": "fixed", "on": "fixed"}],
        "loads": [{"type": "force", "on": "tip", "value": [sign * P, 0, 0]}],
        "probes": {"tip": {"set": "tip"}},
        "hand_calcs": [{"name": "Series elongation P L1/(A E1) + P L2/(A E2)", "expected": f"{sign * delta:.6g} mm",
                        "kind": "length", "formula": "delta = P L1 / (A E1) + P L2 / (A E2)",
                        "metric": "probe.tip.ux", "tol": 0.03}]}
    return {"action": "job", "job": job, "name": "joined bars"}


def _thingiverse_form(user_text: str) -> dict | None:
    """'find me a cable clip on Thingiverse' -> ea find "cable clip"."""
    t = (user_text or "").strip()
    if not re.search(r"\bthingiverse\b", t, re.I):
        return None
    m = re.search(r"\b(?:find|search(?:\s+for)?|look(?:\s+for)?|get|is there|any)\s+(?:me\s+)?(?:an?\s+|some\s+)?"
                  r"(?:design\s+(?:for|of)\s+(?:an?\s+)?)?(.+?)\s+(?:on|from|in)\s+thingiverse", t, re.I) \
        or re.search(r"thingiverse\s+(?:for|search(?:\s+for)?)\s+(?:an?\s+)?(.+?)(?:[.?!]|$)", t, re.I)
    if not m:
        return None
    q = re.sub(r"[\"'`]", "", m.group(1)).strip()[:80]
    if not q:
        return None
    return {"action": "raw", "request": f'ea find "{q}"', "derived": [],
            "plan": f"_Searching Thingiverse for **{q}**. Pick one and reply e.g. `ea make thing:<id> --size 60` "
                    "(the licence is saved with the part)._"}


def _mesh_form(user_text: str) -> dict | None:
    """A mesh file named in the words (STL / OBJ / 3MF / PLY / GLB that exists): make it printable."""
    import os
    from pathlib import Path
    from .cadinput import find_meshes, mesh_request
    here = Path(__file__).resolve().parent.parent
    for base in dict.fromkeys([Path(os.environ.get("ENGAGENT_ROOT") or "."), Path.cwd(), here]):
        found = find_meshes(user_text, base)
        if found:
            req = mesh_request(user_text, str((base / found[0]).resolve()))
            nums = [float(x) for x in re.findall(r"(?<![\w.])(\d+(?:\.\d+)?)", req)]
            return {"action": "raw", "request": req, "derived": nums,
                    "plan": f"_Your mesh `{found[0]}` made printable: repaired, scaled and checked (a mesh has no "
                            "exact dimensions - for printed, non-critical parts)._"}
    return None


def form_from_words(user_text: str, first: str | None = None) -> dict | None:
    """A complete form for a common request, or None when the rules are not sure.

    ``first`` is the original request of a conversation: the KIND of part comes from it only, so a
    follow-up comment ("the standoff you made was wrong") can add details but never change the part.
    """
    mesh = _mesh_form(user_text) or _thingiverse_form(user_text)   # a mesh file, or "find ... on thingiverse"
    if mesh:
        return mesh
    if first is not None and first.strip() != user_text.strip():
        f = " " + first.lower() + " "
        if not template_of(f) and not (analysis_intent(first) and _joined_bars(first, f)):
            return None                                  # the original request is not a rules case
    t = " " + user_text.lower().replace("×", "x") + " "
    t = re.sub(r"(\d(?:\.\d+)?)(\s*(?:mm|cm|in)?)\s+by\s+(?=\d)", r"\1\2 x ", t)     # "100 mm by 50 mm"
    t = re.sub(r"(?<![\d./])(\d+)\s*/\s*(\d+)(?=\s*(?:in\b|inch|\"))",            # "1/2 inch" -> "0.5 inch"
               lambda m: f"{int(m.group(1)) / int(m.group(2)):g}", t)
    tooling = _tooling_calc(user_text, t) or _spring_in(user_text, t)
    if tooling:
        return tooling
    if analysis_intent(user_text):
        joined = _bonded_layers(user_text, t) or _joined_bars(user_text, t)
        if joined:
            return joined
    _mo = material_from_words(user_text)
    if _mo:
        from . import materials as _mats
        if _mats.get(_mo).orthotropic and analysis_intent(user_text):
            return None                                  # orthotropic (e.g. a large-format print): not a rules case
    if analysis_intent(user_text):
        wall = _wall_convection(t) or _heated_plate(t) or _plate_hole_tension(t) or _pin_fin(t) or _free_expansion(t) or _pressurised_tube(t) or _torsion(t)
        if wall:
            return wall
    if analysis_intent(user_text) and re.findall(PRESSURE_RX, t) and re.search(
            r"\b(disc|disk|round plate|circular plate|round cover|circular cover|round lid|diaphragm)\b", t):
        return _round_plate(t)                           # a flat round plate under pressure (Roark 11.2)
    tmpl = template_of(" " + first.lower().replace("×", "x") + " ") if first else template_of(t)
    if not tmpl:
        return None
    whole = " " + (first or user_text).lower() + " "
    customs = {m.group(0) for m in re.finditer(CUSTOM_RX, whole)}
    if re.search(r"\b(?:between|on|by|across|over)\s+(?:the\s+|its\s+)?(?:egg[- ]?crate\s+|support\s+)?ribs\b"
                 r"|\bribs\s+(?:that\s+|which\s+)?(?:hold|support|carry|clamp)", whole):
        customs.discard("ribs")                          # ribs that SUPPORT the part, not a feature on it
        customs.discard("rib")
    hex_spacer = tmpl == "standoff" and customs and all(c.startswith("hex") for c in customs) and \
        re.search(r"across\s*(?:the\s*)?flats|\bA/?F\b", whole, re.I)
    if customs and not hex_spacer:
        return None                                      # a feature no template has: the model designs it
    word = re.search(dict(TEMPLATE_WORDS)[tmpl], t)
    name = word.group(0).strip() if word and tmpl in ("standoff", "plate", "enclosure", "beam") else tmpl.replace("_", " ")
    form: dict = {"template": tmpl, "params": dimensions(t, tmpl), "name": name}
    if isinstance(form["params"].get("section"), str):   # a text option travels next to the numbers
        form["section"] = form["params"].pop("section")
    loaded = re.search(FORCE_RX, t) or re.search(PRESSURE_RX, t)
    wants_fea = analysis_intent(user_text) or bool(loaded and material_from_words(user_text) and re.search(
        r"\b(run|loaded|load|simulat\w*|check|calculate|what happens)\b", t))
    if wants_fea:
        _m = material_from_words(user_text)
        if _m:
            from . import materials as _mats
            if _mats.get(_m).orthotropic:
                return None                              # direction-dependent stiffness: the model sets it up
    if re.search(PROFILE_RX, t):                         # an I / H / channel / angle section, never a solid bar
        return _i_beam_cantilever(t, re.findall(FORCE_RX, t)) if wants_fea else None
    if wants_fea and tmpl in ("standoff", "beam") and re.search(HOLLOW_RX, t) and re.search(WALL_RX, t):
        tube = _hollow_cantilever(t, re.findall(FORCE_RX, t))
        if tube:
            return tube
        return None                                      # a tube we cannot set up surely: the model does it
    lid_too = None
    if not wants_fea and tmpl == "enclosure":
        lid_too = re.search(r"\b(with|and|plus) (?:a |its |the )?(?:matching )?lid\b", t)
        if (re.search(r"\b(inside|internal|inner|interior)\s+(?:dimensions?|size|space|measurements?)\b", t)
                or re.search(r"\d\s*(?:mm|cm|in)?\s+(?:inside|internal)\b(?!\s+corners?)", t)) and \
                not re.search(r"\b(outside|external|outer|overall)\b", t) and \
                {"length", "width", "height"} <= set(form["params"]):
            p = form["params"]                           # the user gave the space inside: add the walls
            w, fl = p.get("wall", 2.4), p.get("floor", 2.4)
            p["_used"] = [p["length"], p["width"], p["height"]]
            p.update(length=p["length"] + 2 * w, width=p["width"] + 2 * w, height=p["height"] + fl)
    if not wants_fea:
        if unused_lengths(t, form["params"]):
            return None                                  # a size the rules could not place: the model reads it
        form["params"].pop("_used", None)
        form["action"] = "make"
        pm = next((m for m in PRINT_MATERIALS if re.search(rf"\b{m}\b", t)), None)
        if pm or re.search(PRINT_WORDS, t):
            form["print_material"] = {"nylon": "pa12_sls", "pa12": "pa12_sls"}.get(pm, pm or "petg")
        if tmpl == "enclosure" and lid_too:              # box AND lid: the lid template fits the box template
            p = form["params"]
            kv = " ".join(f"{k}={v:g}" for k, v in p.items())
            shared = " ".join(f"{k}={p[k]:g}" for k in ("length", "width", "wall", "corner_radius", "boss_diameter")
                              if k in p)
            pr = f" --print {form['print_material']}" if form.get("print_material") else ""
            return {"action": "raw", "request": f'ea make enclosure {kv}{pr} --name "{name}"\n'
                                                f'ea make lid {shared}{pr} --name "lid"',
                    "plan": "_A box and a lid that fits it (locating lip inside the walls, screw holes over the "
                            "bosses)._"}
        return form
    if not material_from_words(user_text):
        return None                                    # the model (or the code) will ask
    form["params"].pop("_used", None)
    form.update(action="analyze", material_words="")
    if tmpl == "beam":
        special = _restrained_heating(t, form) or _column(t, form) or _frequency(t, form)
        if special:
            return special
    thermal = re.search(r"\b(how hot|temperature|heat|cool|cooled|thermal|warm)\b", t)
    return _thermal(t, tmpl, form) if thermal else _mechanical(t, tmpl, form)


def _is_round(form) -> bool:
    return form.get("section") == "round"


def _section(form) -> tuple[float, float, float] | None:
    p = form["params"]
    if {"length", "width", "height"} <= set(p):
        return p["length"], p["width"], p["height"]
    return None


def _restrained_heating(t: str, form: dict) -> dict | None:
    """A bar held rigidly at both ends and heated (or cooled) evenly from T1 to T2: sigma = E alpha dT."""
    if not re.search(r"\b(rigidly|both ends|each end|restrained|fixed at both|clamped at both|cannot expand)\b", t):
        return None
    m = re.search(r"from\s+" + NUM + r"\s*(?:°\s*|deg(?:rees?)?\s*)?([cf])\b\s*to\s+" + NUM
                  + r"\s*(?:°\s*|deg(?:rees?)?\s*)?([cf])\b", t)
    sec = _section(form)
    from .guard import material_from_words
    mat = material_from_words(t)
    if not m or not sec or not mat:
        return None
    c = lambda v, u: (float(v) - 32) * 5 / 9 if u == "f" else float(v)          # noqa: E731
    t0, t1 = c(m.group(1), m.group(2)), c(m.group(3), m.group(4))
    L, b, h = sec
    from . import materials
    mm = materials.get(mat, "metric")
    shape = f"section=round width={b:g} height={b:g}" if _is_round(form) else f"width={b:g} height={h:g}"
    req = (f'ea make beam length={L:g} {shape} --name "restrained bar"\n'
           f'ea analyze last -m {mat} -a thermal_stress --slide xmin x --slide xmax x '
           f'--fix point:0,0,0 --fix point:{L:g},0,0 --slide point:0,{b:g},0 z --t0 {t0:g} --dT {t1:g} '
           f'--check "thermal.restrained_bar E={mm.get("E"):g}MPa '
           + (f"material={mat} T0={t0:g}" if mm.meta.get("cte_mean") else f"cte={mm.get('cte') * 1e6:g}")
           + f' dT={t1 - t0:g} -> stress@max_von_mises tol=0.03"')
    return {"action": "raw", "request": req,
            "plan": f"_Held at both ends and heated from {t0:g} to {t1:g} degC: the bar cannot grow, so it is "
                    f"squeezed; checked against sigma = E alpha dT._"}


def _frequency(t: str, form: dict) -> dict | None:
    """First bending frequency of a bar: clamped at one end (cantilever), on simple supports at both ends,
    or fixed at both ends. Two-support cases are HALF models with a symmetry plane at mid-span (the first mode
    is symmetric); faces are held, never single points in the bending direction (a point hold adds a false,
    mesh-dependent low mode - found in the 2026-11-26 toolkit check)."""
    if _is_round(form):
        return None                                      # rectangle formulas only: a round rod goes to the model
    if not re.search(r"\b(natural frequenc\w*|frequenc\w*|vibrat\w*|resonan\w*)\b", t):
        return None
    if re.findall(FORCE_RX, t) or re.findall(PRESSURE_RX, t):
        return None                                      # a load as well: not a plain frequency question
    sec = _section(form)
    from .guard import material_from_words
    mat = material_from_words(t)
    if not sec or not mat:
        return None
    L, b, h = sec
    both = re.search(r"\bboth ends\b|\beach end\b|\btwo supports\b|simply supported", t)
    fixed_words = re.search(r"\b(clamped|fixed|welded|built[- ]in|bolted|rigidly)\b", t)
    if both:
        kind = "fixed_fixed" if fixed_words and not re.search(r"simpl[ey]|rests?|resting|pinned", t) else \
            "simply_supported"
    elif re.search(r"\b(one end|cantilever|to a wall|clamped at|fixed at)\b", t):
        kind = "cantilever"
    else:
        return None
    from . import materials
    props = materials.get(mat).props
    rho = props["density"] * 1e12                         # t/mm^3 -> kg/m^3
    nu = props.get("nu", 0.3)
    weak_b, weak_h = max(b, h), min(b, h)                 # the first mode bends the thin way
    check = (f'--check "beam.natural_frequency L={L:g} E={_E(mat)} b={weak_b:g} h={weak_h:g} '
             f'density={rho:.6g} support={kind}"')
    if kind == "cantilever":
        req = (f'ea make beam length={L:g} width={b:g} height={h:g} --name "cantilever"\n'
               f'ea analyze last -a modal -m {mat} --fix xmin {check}')
        plan = "_Clamped at one end, first bending mode checked against Euler-Bernoulli beam theory._"
    else:
        end = "--fix xmin" if kind == "fixed_fixed" else "--slide xmin z --slide point:0,0,0 y"
        req = (f'ea make beam length={L / 2:g} width={b:g} height={h:g} --name "{kind.replace("_", " ")} bar (half)"\n'
               f'ea analyze last -a modal -m {mat} {end} --slide xmax x {check}')
        plan = ("_Half the bar by symmetry: the mid-span face cannot move along the bar; "
                + ("the end is held fully" if kind == "fixed_fixed" else "the end face is held vertically only, "
                   "free to rotate") + ". First bending mode checked against Euler-Bernoulli beam theory._")
    return {"action": "raw", "request": req, "plan": plan}


def _tooling_calc(user_text: str, t: str) -> dict | None:
    """Tooling questions answered by a hand calculation alone: tool compensation, tool growth, press tonnage,
    stamp-forming transfer window (docs/composite-tooling.md)."""
    from .guard import material_from_words
    temps = [(float(v), u) for v, u in re.findall(TEMP_RX, t)]
    temps_c = [v if u == "c" else (v - 32) * 5 / 9 for v, u in temps]
    mats = materials_in_order(user_text)
    tooling = {"invar_36", "invar_42", "super_invar_32_5", "kovar", "tool_steel_p20", "tool_steel_h13",
               "al_6061_t6", "al_mic6", "al_7075_t6", "nickel_electroformed", "hextool_m61", "steel_generic",
               "stainless_304"}
    # 1. press tonnage
    if re.search(r"\b(tonnage|press force|how many tons?|tonnes? of force|press capacity|what press)\b", t):
        pr = re.findall(PRESSURE_RX, t)
        two = re.search(NUM + LEN_UNIT + r"\s*[x×*]\s*" + NUM + LEN_UNIT, t)
        if len(pr) == 1 and two:
            from .structured import TO_MPA
            p = float(pr[0][0]) * TO_MPA[{"mpa": "MPa", "kpa": "kPa", "bar": "bar", "psi": "psi"}[pr[0][1]]]
            g = two.groups()
            a, b = _mm(float(g[0]), g[1] or g[3]), _mm(float(g[2]), g[3] or g[1])
            return {"action": "raw", "request": f'ea calc press.tonnage p="{p:g} MPa" L={a:g} b={b:g}',
                    "derived": [p, a, b], "plan": "_Press force = pressure x projected area._"}
    # 2. stamp-forming transfer window
    if re.search(r"\b(transfer|stamp[- ]?form\w*|thermoform\w*)\b", t) and re.search(r"\b(how long|time|window|seconds)\b", t):
        th = re.search(NUM + r"\s*mm\s*(?:thick|blank|laminate)", t)
        mat = next((m for m in mats if m not in tooling), None)
        if th and mat and len(temps_c) >= 2:
            T_oven = max(temps_c)
            T_min = sorted(temps_c)[-2]
            return {"action": "raw", "request": f"ea calc stamp.transfer_window thickness={float(th.group(1)):g} "
                                                f"material={mat} T_oven={T_oven:g} T_min={T_min:g}",
                    "derived": [T_oven, T_min],
                    "plan": "_The blank cools by convection and radiation from both faces between the oven and the "
                            "press: the time until it reaches the forming minimum (lumped, thin blank)._"}
    if not re.search(r"\btool(?:ing)?\b|\bmou?ld\b", t) or len(temps_c) < 1:
        return None
    tool = next((m for m in mats if m in tooling), None)
    unit = r"\s*(mm|cm|m|in|inch|inches|ft|feet|\")"              # a length must carry a unit here ("6061 tool")
    L = re.search(NUM + unit + r"(?:\s+[\w/-]+){0,4}?\s*(?:long|length|part|tool|mou?ld|laminate|panel|skin)\b", t) or \
        re.search(r"\b(?:length|long)\s*(?:of)?\s*" + NUM + unit, t)
    if not tool or not L:
        return None
    Lv = _mm(float(L.group(1)), L.group(2))
    T_room = min(temps_c) if len(temps_c) >= 2 else 20.0
    T_hot = max(temps_c)
    # 3. tool compensation: what size must the tool be for the part
    if re.search(r"\b(compensat\w*|what size|how (?:big|long|large) (?:should|must) the tool|tool (?:size|length|dimension)|"
                 r"scale (?:the )?tool|oversize|undersize)\b", t):
        part = next((m for m in mats if m != tool), None)
        pc = re.search(r"(?:part|laminate)[^.;]{0,40}?cte\s*(?:of|=|:)?\s*" + NUM, t) or \
            re.search(r"cte\s*(?:of|=|:)?\s*" + NUM + r"[^.;]{0,30}(?:part|laminate)", t)
        lay = re.search(r"\[[0-9/±+\-,\s]+\]\s*\d*\s*s?\b", user_text) if part else None
        qi = re.search(r"\bquasi[- ]?isotropic\b|\bqi layup\b", t) if part else None
        if part and (lay or qi):
            spec = re.sub(r"\s+", "", lay.group(0)) if lay else "[0/45/-45/90]s"
            pspec = f'part={part} layup="{spec}"'
        elif part:
            pspec = f"part={part}"
        elif pc:
            pspec = f'cte_part="{float(pc.group(1)):g} um/m/K"'
        else:
            return None
        return {"action": "raw", "request": f"ea calc tool.compensation L_part={Lv:g} tool={tool} {pspec} "
                                            f"T_room={T_room:g} T_set={T_hot:g}",
                "derived": [Lv, T_room, T_hot],
                "plan": f"_The part takes the tool's size at {T_hot:g} C (its set temperature), then shrinks with its "
                        f"own expansion: the room-temperature tool size that gives the part its size._"}
    # 4. tool growth
    if re.search(r"\b(grow\w*|expand\w*|expansion|get bigger)\b", t) and not analysis_intent_fea(t):
        return {"action": "raw", "request": f"ea calc tool.thermal_growth L={Lv:g} tool={tool} T_room={T_room:g} "
                                            f"T_process={T_hot:g}",
                "derived": [Lv, T_room, T_hot],
                "plan": "_Free growth with the tool alloy's mean expansion over that temperature range (data-sheet "
                        "table)._"}
    return None


def analysis_intent_fea(t: str) -> bool:
    """Words that ask for FEA rather than a number from a formula (stress field, a part with supports)."""
    return bool(re.search(r"\b(fea|finite element|stress|against a wall|held|clamped|fixed|bolted)\b", t))


def _spring_in(user_text: str, t: str) -> dict | None:
    """Spring-in of a curved composite laminate (an L-section corner) on cool-down: the validated curved-laminate
    FEA (examples/11) with Radford's formula as the check."""
    import json
    if not re.search(r"\bspring[- ]?(?:in|back)\b|\bspringback\b|\bcorner (?:closes|angle change)\b", t):
        return None
    from .guard import material_from_words
    from . import materials
    lam = material_from_words(user_text)
    if not lam or materials.get(lam).family != "tp_composite":
        return None
    ang = re.search(NUM + r"\s*(?:°|deg\b|degrees?\b)", t)
    angle = float(ang.group(1)) if ang else (90.0 if re.search(r"\bl[- ](?:section|shape|profile|bracket|angle)\b|right angle", t) else None)
    rad = re.search(NUM + r"\s*mm\s*(?:inner\s*|inside\s*)?(?:bend\s*)?radius", t) or \
        re.search(r"\b(?:inner|inside)?\s*radius\s*(?:of|=|:|is)?\s*" + NUM + r"\s*mm", t)
    lay = re.search(r"\[[0-9/±+\-,\s]+\]\s*\d*\s*s?\b", user_text)
    layup = re.sub(r"\s+", "", lay.group(0)) if lay else ("[0/45/-45/90]2s" if re.search(r"quasi[- ]?isotropic", t) else None)
    if not (angle and rad and layup) or not 10 <= angle <= 170:
        return None
    from .handcalc import run
    props = run("composite.laminate", {"material": lam, "layup": layup}, "metric")
    th = props.value("thickness")
    temps = [float(v) if u == "c" else (float(v) - 32) * 5 / 9 for v, u in re.findall(TEMP_RX, t)]
    m = materials.get(lam)
    if len(temps) >= 2:
        T_sf, T_room = max(temps), min(temps)
        sf_note = ""
    else:
        T_sf = m.get("T_stress_free")
        T_room = temps[0] if temps and temps[0] < 100 else 20.0
        if T_sf is None:
            return None
        sf_note = f" Stress-free temperature taken as {T_sf:g} C (the library's value, about where the matrix sets)."
    dT = T_room - T_sf
    a_in, a_z = props.value("alpha_x"), props.value("alpha_z")
    R = float(rad.group(1))
    job = {"title": f"Spring-in of a {angle:g} degree {lam} {layup} bend, R{R:g}, cooled {T_sf:g} -> {T_room:g} C",
           "analysis": "thermal_stress",
           "geometry": {"template": "curved_laminate", "params": {"inner_radius": R, "thickness": round(th, 4),
                                                                   "arc_deg": angle, "width": 6}},
           "material": {"laminate": {"lamina": lam, "layup": layup}},
           "orientation": {"system": "cylindrical", "origin": [0, 0, 0], "axis": [0, 1, 0]},
           "mesh": {"size": round(max(th / 3.2, 0.3), 3)}, "initial_temperature": T_sf,
           # the answer is the angle: converge on it and the stiffness, not on the (tiny, free-body) stress
           "convergence": {"metrics": ["max_displacement", "angle.spring_in"]},
           "sets": {"start": "zmin", "end": "xmin"}, "constraints": [{"type": "minimal"}],
           "loads": [{"type": "temperature_change", "value": T_room}],      # the FINAL temperature
           "angles": {"spring_in": {"between": ["start", "end"]}},
           "hand_calcs": [{"name": "Spring-in angle (Radford)", "calc": "composite.spring_in",
                           "inputs": {"angle": angle, "alpha_inplane": f"{a_in * 1e6:.6g} um/m/K",
                                      "alpha_thickness": f"{a_z * 1e6:.6g} um/m/K", "dT": dT},
                           "output": "delta_angle", "metric": "angle.spring_in", "tol": 0.05}]}
    req = "```json\n" + json.dumps(job, indent=1) + "\n```"
    return {"action": "raw", "request": req, "derived": [round(th, 4), T_sf, T_room, dT, a_in * 1e6, a_z * 1e6, 6, 0.7],
            "plan": f"_A {angle:g} degree bend of {layup} {lam} ({th:.3g} mm thick, CLT), cooled from {T_sf:g} to "
                    f"{T_room:g} C with fibre directions following the bend; the angle change is checked against "
                    f"Radford's formula (in-plane CTE {a_in * 1e6:.3g}, through-thickness {a_z * 1e6:.3g} um/m/K)."
                    + sf_note + " Thermal part only - cure / crystallisation shrinkage adds to it._"}


def _bonded_layers(user_text: str, t: str) -> dict | None:
    """Two bonded layers of different materials heated evenly (bimetal strip, an Invar face on an aluminium
    back, a clad plate): bending from the expansion mismatch, checked against Timoshenko (1925)."""
    import json
    if not re.search(r"\b(bonded|bimetal|bi-metal|clad|glued|brazed|laminated|two[- ]layer|layered|joined face to face)\b", t):
        return None
    mats = materials_in_order(user_text)
    if len(mats) != 2:
        return None
    from .guard import material_from_words
    layers = []
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*mm\s+(?:thick\s+)?(?:layer\s+of\s+|of\s+|sheet\s+of\s+)?"
                         r"([a-z0-9][\w.-]*(?:\s+[a-z0-9][\w.-]*){0,2})", t):
        key = material_from_words(m.group(2))
        if key in mats and key not in [k for k, _ in layers]:
            layers.append((key, float(m.group(1))))
    if len(layers) != 2:
        return None
    L = re.search(NUM + r"\s*mm\s*long", t)
    W = re.search(NUM + r"\s*mm\s*wide", t)
    if not (L and W):
        return None
    rise = re.search(r"(?:heated|warmed|cooled|chilled)\s+(?:evenly\s+|uniformly\s+)?by\s+" + NUM + r"\s*(?:°\s*|deg(?:rees?)?\s*)?[ck]\b", t)
    span = re.search(r"from\s+" + TEMP_RX + r"\s+to\s+" + TEMP_RX, t)
    if rise:
        T0 = 20.0
        dT = float(rise.group(1)) * (-1 if re.search(r"\b(cooled|chilled)\b", t) else 1)
    elif span and span.group(2) == span.group(4) == "c":
        T0, dT = float(span.group(1)), float(span.group(3)) - float(span.group(1))
    else:
        return None
    if not re.search(r"\b(clamped|fixed|held|bolted|built[- ]in)\b[^.;]{0,25}\b(one end|an end|the end)\b", t):
        return None
    (m1, t1), (m2, t2) = layers
    Lv, Wv = float(L.group(1)), float(W.group(1))
    size = round(min(t1, t2) / 2, 3)
    job = {"title": f"{t1:g} mm {m1} bonded to {t2:g} mm {m2}, heated by {dT:g} C", "analysis": "thermal_stress",
           "initial_temperature": T0,
           "parts": [{"name": "layer1", "material": m1, "geometry": {"template": "beam", "params": {
                          "length": Lv, "width": Wv, "height": t1}, "position": [0, 0, -t1 / 2], "step": "layer1.step"}},
                     {"name": "layer2", "material": m2, "geometry": {"template": "beam", "params": {
                          "length": Lv, "width": Wv, "height": t2}, "position": [0, 0, t2 / 2], "step": "layer2.step"}}],
           "mesh": {"size": size},
           "sets": {"l1_top": {"part": "layer1", "plane": "z", "at": 0}, "l2_bot": {"part": "layer2", "plane": "z", "at": 0},
                    "pA": {"point": [0, -Wv / 2, 0]}, "pB": {"point": [0, Wv / 2, 0]}, "pC": {"point": [0, 0, -t1]},
                    "tip": {"part": "layer2", "plane": "x", "at": Lv}},
           "interactions": [{"type": "tie", "master": "l1_top", "slave": "l2_bot"}],
           "constraints": [{"type": "displacement", "on": "pA", "x": 0, "y": 0, "z": 0},
                           {"type": "displacement", "on": "pB", "x": 0, "z": 0},
                           {"type": "displacement", "on": "pC", "x": 0}],
           "loads": [{"type": "temperature_change", "value": T0 + dT}],     # the FINAL temperature
           "probes": {"tip": {"set": "tip"}},
           "hand_calcs": [{"name": "Bimetal strip end deflection (Timoshenko)", "calc": "tool.bimetal_strip",
                           "inputs": {"t1": t1, "t2": t2, "mat1": m1, "mat2": m2, "dT": dT, "L": Lv,
                                      "T_from": T0, "support": "cantilever"},
                           "output": "deflection", "metric": "probe.tip.uz", "tol": 0.05}]}
    req = "```json\n" + json.dumps(job, indent=1) + "\n```"
    return {"action": "raw", "request": req, "derived": [T0 + dT, -t1 / 2, t2 / 2, -t1, Wv / 2, -Wv / 2, size],
            "plan": f"_Two layers tied face to face ({t1:g} mm {m1} under {t2:g} mm {m2}), held at three points at "
                    f"x = 0 so they can expand freely, heated by {dT:g} C; the end deflection is checked against "
                    f"Timoshenko's bimetal formula._"}


TORQUE_RX = NUM + r"\s*(k?n\s*[*·.]?\s*m|k?nm|newton[- ]?met(?:er|re)s?|kilonewton[- ]?met(?:er|re)s?)(?![a-z])"


def _torsion(t: str) -> dict | None:
    """A round shaft held at one end and twisted at the other (Shigley Eq. 3-37, 4-5)."""
    if not re.search(r"\b(torque|twist\w*|torsion\w*|turn(?:ed|ing)? by)\b", t):
        return None
    if not re.search(r"\b(shaft|rod|bar|axle|tube|pipe|spindle)\b", t):
        return None
    if not re.search(r"\b(clamped|fixed|held|welded|bolted|built[- ]in|locked|secured)\b[^.;]{0,25}\b(one end|an end|the end|the base)\b"
                     r"|\b(one end|an end)\b[^.;]{0,25}\b(clamped|fixed|held|welded|built[- ]in|locked)\b", t):
        return None
    torques = re.findall(TORQUE_RX, t)
    rest = re.sub(TORQUE_RX, " ", t)
    if len(torques) != 1 or re.findall(FORCE_RX, rest) or re.findall(PRESSURE_RX, rest):
        return None
    mat = material_from_words(t)
    L = re.search(NUM + LEN_UNIT + r"\s*long\b", t) or re.search(r"\blength\s*(?:of|=|:|is)?\s*" + NUM + LEN_UNIT, t)
    D = (re.search(NUM + LEN_UNIT + r"\s*(?:outside |outer |o\.?d\.?\s*)?(?:diameter|dia\b|od\b|o\.d\.)", t)
         or re.search(r"\b(?:diameter|dia|od|o\.d\.)\s*(?:of|=|:|is)?\s*" + NUM + LEN_UNIT, t))
    if not (mat and L and D):
        return None
    Lv, Dv = _mm(float(L.group(1)), L.group(2)), _mm(float(D.group(1)), D.group(2))
    hollow = re.search(HOLLOW_RX, t) or re.search(r"\b(tube|pipe|bore)\b", t)
    d_in = 0.0
    if hollow:
        w = re.search(NUM + LEN_UNIT + r"\s*(?:thick\s*)?wall", t) or re.search(r"\bwall\s*(?:thickness\s*)?(?:of|=|:|is)?\s*" + NUM + LEN_UNIT, t)
        b = re.search(NUM + LEN_UNIT + r"\s*(?:bore|inside diameter|inner diameter|i\.?d\.?)\b", t) or \
            re.search(r"\b(?:bore|inside diameter|inner diameter|id)\s*(?:of|=|:|is)?\s*" + NUM + LEN_UNIT, t)
        if w:
            d_in = Dv - 2 * _mm(float(w.group(1)), w.group(2))
        elif b:
            d_in = _mm(float(b.group(1)), b.group(2))
        else:
            return None
        if not 0 < d_in < Dv:
            return None
    mag, unit = torques[0]
    T = float(mag) * (1000.0 if unit.startswith("k") else 1.0)          # N*m
    from . import materials
    m = materials.get(mat, "metric")
    E, nu = m.get("E"), m.get("nu") or 0.3
    shape = (f"section=tube width={Dv:g} height={Dv:g} wall={(Dv - d_in) / 2:g}" if d_in else
             f"section=round width={Dv:g} height={Dv:g}")
    din = f" d_inner={d_in:g}" if d_in else ""
    req = (f'ea make beam length={Lv:g} {shape} --name "{"tube" if d_in else "shaft"}"\n'
           f'ea analyze last -m {mat} --fix xmin --moment xmax {T:g},0,0 '
           f'--check "torsion.round_shaft T={T:g} L={Lv:g} D={Dv:g}{din} E={E:g}MPa nu={nu:g} -> twist"')
    return {"action": "raw", "request": req, "derived": [T, Lv, Dv] + ([d_in, (Dv - d_in) / 2] if d_in else []),
            "plan": f"_{'Tube' if d_in else 'Shaft'} along X, clamped at x = 0, {T:g} N m about its axis at the far "
                    f"end; the twist is checked against T L / (G J) (Shigley)._"}


def _column(t: str, form: dict) -> dict | None:
    """A column pushed along its axis: Euler buckling with the end conditions the user named."""
    if not re.search(r"\b(column|strut|post|buckl\w*)\b", t):
        return None
    ends = None
    if re.search(r"fixed at the bottom and free at the top|fixed at one end and free|free at the top|cantilever(ed)? column", t):
        ends, sup = "fixed_free", "--fix xmin"
    elif re.search(r"pinned at both ends|pin-?ended|hinged at both ends", t):
        ends, sup = "pinned_pinned", None      # set below: true pins at the end centres (see there)
    forces = re.findall(FORCE_RX, t)
    sec = _section(form) or (None if "length" not in form["params"] else None)
    p = form["params"]
    if ends is None or len(forces) != 1:
        return None
    sq = re.search(NUM + LEN_UNIT + r"\s*[x×*]\s*" + NUM + LEN_UNIT + r"\s*(?:square|section|cross)", t)
    if "width" not in p and sq:
        p["width"], p["height"] = _mm(float(sq.group(1)), sq.group(2) or sq.group(4)), _mm(float(sq.group(3)), sq.group(4) or sq.group(2))
    sec = _section(form)
    if sec and _is_round(form):
        form["params"]["section_round"] = sec[1]
    from .guard import material_from_words
    mat = material_from_words(t)
    dia = re.search(NUM + r"\s*mm\s*(?:in\s*)?(?:diameter|dia\b)|(?:diameter|dia)\s*(?:of\s*)?" + NUM + r"\s*mm", t)
    Lm = re.search(NUM + r"\s*mm\s*long", t)
    if not sec and dia and Lm and re.search(r"\b(rod|bar|pin|shaft|round)\b", t) and not re.search(HOLLOW_RX, t):
        D = float(dia.group(1) or dia.group(2))       # a solid round rod
        sec = (float(Lm.group(1)), D, D)
        form["params"]["section_round"] = D
    if not sec or not mat:
        return None
    mag, unit = forces[0]
    from .structured import TO_N
    unit = {"n": "N", "newton": "N", "newtons": "N", "kn": "kN", "lbf": "lbf", "lb": "lb", "lbs": "lb",
            "pound": "lb", "pounds": "lb"}.get(unit, "kg")
    P = float(mag) * TO_N[unit]
    L, b, h = sec
    if sup is None:
        # holding a whole end face clamps it (a solid model has no rotation dofs): fixed-pinned, not pinned-pinned.
        # True pins: the end-face centres, plus one off-axis point so the column cannot spin about its axis.
        sup = (f"--pin point:0,0,0 --slide point:{L:g},0,0 y --slide point:{L:g},0,0 z "
               f"--slide point:0,{b / 2:g},0 z")
    from . import materials
    E = materials.get(mat, "metric").get("E")
    round_d = form["params"].get("section_round")
    shape = f"section=round width={b:g} height={b:g}" if round_d else f"width={b:g} height={h:g}"
    secin = f"D={b:g}" if round_d else f"b={b:g} h={h:g}"
    req = (f'ea make beam length={L:g} {shape} --name "column"\n'
           f'ea analyze last -m {mat} -a buckling {sup} --force xmax {-P:g},0,0 '
           f'--check "column.euler_buckling L={L:g} E={E:g}MPa {secin} ends={ends}"')
    return {"action": "raw", "request": req,
            "plan": f"_Column modelled along X ({ends.replace('_', '-')} ends), {P:g} N along its axis; the buckling "
                    f"factor is checked against Euler's formula._"}
