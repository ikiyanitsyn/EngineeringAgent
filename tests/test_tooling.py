"""Composite tooling hand calculations, checked against numbers worked out independently."""
import math

import pytest

from engagent import handcalc


def run(name, **kw):
    return handcalc.run(name, kw, "metric")


def test_bimetal_strip_timoshenko():
    # equal thicknesses: kappa = 6 da dT (1+m)^2 / (h [3(1+m)^2 + (1+mn)(m^2 + 1/(mn))]) with m = 1
    r = run("tool.bimetal_strip", t1=2, t2=2, E1=141000, E2=68900, cte1="1.3 um/m/K", cte2="23.6 um/m/K",
            dT=100, L=100)
    n = 141000 / 68900
    k = 6 * 22.3e-6 * 100 * 4 / (4 * (12 + (1 + n) * (1 + 1 / n)))
    assert r.value("curvature") == pytest.approx(k, rel=1e-9)
    assert r.value("deflection") == pytest.approx(k * 100 ** 2 / 2, rel=1e-9)


def test_restrained_bimaterial():
    r = run("tool.bimaterial_restrained", E1=68900, A1=400, cte1="23.6 um/m/K", E2=141000, A2=400,
            cte2="1.3 um/m/K", dT=160)
    N = 22.3e-6 * 160 / (1 / (68900 * 400) + 1 / (141000 * 400))
    assert r.value("force") == pytest.approx(N) and r.value("stress1") == pytest.approx(-N / 400)


def test_compensation_and_growth():
    r = run("tool.compensation", L_part=1000, cte_tool="23.6 um/m/K", cte_part="0.5 um/m/K", T_set=180)
    et, ep = 23.6e-6 * 160, 0.5e-6 * 160
    assert r.value("L_tool") == pytest.approx(1000 * (1 + ep) / (1 + et))
    assert run("tool.thermal_growth", L=2000, cte="12 um/m/K", T_process=120).value("growth") == pytest.approx(2.4)


def test_heatup_power_tonnage_window():
    r = run("tool.lumped_ramp", mass="200 kg", cp="515 J/kg/K", A="4 m^2", h="50 W/m^2/K", ramp="2 C/min")
    assert r.value("tau") == pytest.approx(200 * 515 / (50 * 4)) and r.value("lag") == pytest.approx(515 * 2 / 60)
    p = run("tool.heater_power", mass="200 kg", cp="515 J/kg/K", dT=160, time="2 h", A_loss="4 m^2", T_tool=180)
    assert p.value("P_total") == pytest.approx((200 * 515 * 160 / 7200 + 10 * 4 * 80) * 1000)   # mW
    assert run("press.tonnage", p="2 MPa", L=600, b=400).value("tonnes_force") == pytest.approx(480000 / 9806.65)
    w = run("stamp.transfer_window", thickness=2, density="1600 kg/m^3", cp="1100 J/kg/K", T_oven=400, T_min=343,
            h="10 W/m^2/K", emissivity=0.9)
    Tm, Ta = (400 + 343) / 2 + 273.15, 293.15
    h = 10 + 0.9 * 5.670374e-8 * (Tm ** 2 + Ta ** 2) * (Tm + Ta)
    tau = 1600 * 1100 * 0.002 / (2 * h)
    assert w.value("window") == pytest.approx(tau * math.log(380 / 323), rel=1e-6)


def test_tooling_questions_in_plain_english():
    from engagent.rules import form_from_words as f
    assert f("What size should an aluminium 6061 tool be at room temperature (20 C) for a 1000 mm long CF/PEEK "
             "part consolidated at 310 C?")["request"] == \
        "ea calc tool.compensation L_part=1000 tool=al_6061_t6 part=cf_peek_ud T_room=20 T_set=310"
    assert f("How much does a 2000 mm long Invar 36 tool grow from 20 C to 180 C?")["request"] == \
        "ea calc tool.thermal_growth L=2000 tool=invar_36 T_room=20 T_process=180"
    assert f("What press tonnage do I need to stamp form a 600 x 400 mm part at 20 bar?")["request"] == \
        'ea calc press.tonnage p="2 MPa" L=600 b=400'
    assert "stamp.transfer_window thickness=2 material=cf_peek_ud T_oven=400 T_min=343" in f(
        "Stamp forming a 2 mm thick CF/PEEK blank: it leaves the oven at 400 C and must reach the press above "
        "343 C. How long is my transfer window?")["request"]


def test_invar_table_and_limits():
    from engagent import materials as M
    m = M.get("invar_36")
    assert M.thermal_strain(m, 20, 350) == pytest.approx(7.2e-6 * 330)            # NILO 36 table
    assert M.thermal_strain(m, 20, 180) == pytest.approx(2.36e-6 * 160)           # interpolated 150..200
    assert M.thermal_strain(M.get("steel_generic"), 20, 120) == pytest.approx(12e-6 * 100)   # no table
    r = handcalc.run("tool.compensation", {"L_part": 1000, "tool": "al_6061_t6", "part": "cf_peek_ud",
                                           "T_set": 310}, "metric")
    assert any("200 C" in n for n in r.notes)                                     # aluminium past its limit
    from engagent.guard import material_from_words as w
    assert w("invar 38 tool") is None and w("Kovar") == "kovar" and w("CF/PEEK") == "cf_peek_ud"


def test_spring_in_matches_kappel_thesis():
    """Kappel, Dr.-Ing. thesis (DLR / Magdeburg 2013), Table 4.9, [0]8 L-profile: thermal strain -0.653 % ->
    0.592 deg, chemical shrinkage -1.388 % -> 1.267 deg (d_phi = -e / (1 + e) * 90 deg)."""
    th = handcalc.run("composite.spring_in", {"angle": 90, "alpha_inplane": 0, "alpha_thickness": "46.65 um/m/K",
                                              "dT": -140}, "metric")
    assert th.value("delta_angle") == pytest.approx(0.592, abs=0.001)
    ch = handcalc.run("composite.spring_in", {"angle": 90, "alpha_inplane": 0, "alpha_thickness": 0, "dT": -140,
                                              "shrinkage_thickness": -0.01388}, "metric")
    assert ch.value("delta_angle") == pytest.approx(1.267, abs=0.001)


def test_compensation_with_the_laminate_cte():
    r = handcalc.run("tool.compensation", {"L_part": 1000, "tool": "invar_36", "part": "cf_peek_ud",
                                           "layup": "[0/45/-45/90]2s", "T_set": 310}, "metric")
    lam = handcalc.run("composite.laminate", {"material": "cf_peek_ud", "layup": "[0/45/-45/90]2s"}, "metric")
    from engagent import materials as M
    et = M.thermal_strain(M.get("invar_36"), 20, 310)
    assert r.value("L_tool") == pytest.approx(1000 * (1 + lam.value("alpha_x") * 290) / (1 + et))
    from engagent.rules import form_from_words as f
    assert 'layup="[0/45/-45/90]s"' in f("What size should an Invar 42 tool be at 20 C for a 1000 mm long "
                                          "quasi-isotropic CF/PEEK part consolidated at 310 C?")["request"]


def test_user_guide_tooling_example_parses():
    from engagent.rules import form_from_words as f
    assert f("what size should an Invar 42 tool be for a 1000 mm quasi-isotropic CF/PEEK part consolidated at "
             "310 C?")["request"].startswith("ea calc tool.compensation L_part=1000 tool=invar_42 part=cf_peek_ud")


def test_spring_in_question_builds_the_validated_job():
    from engagent.rules import form_from_words as f
    r = f("What is the spring-in of a 90 degree CF/PEEK L-section, quasi-isotropic layup, 10 mm inner radius, "
          "cooled from 310 C to 20 C?")
    assert r and '"curved_laminate"' in r["request"] and '"cylindrical"' in r["request"]
    assert '"composite.spring_in"' in r["request"] and '"value": 20.0' in r["request"]   # FINAL temperature
    assert "curved_laminate" not in str(f("spring-in of a steel bracket"))           # not a laminate


def test_temperatures_inside_the_analysis_block_are_used():
    """An AI wrote {"analysis": {"type": "thermal_stress", "t0": 20, "t_final": 120}} with no load (12-01)."""
    from engagent.fea.job import load_job
    job = load_job({"analysis": {"type": "thermal_stress", "t0": 20, "t_final": 120},
                    "geometry": {"template": "beam", "params": {"length": 50}}, "material": "steel_generic",
                    "constraints": [{"type": "minimal"}]},
                   folder=__import__("tempfile").mkdtemp())
    assert job.initial_temperature == 20
    assert any(l["type"] == "temperature_change" and float(l["value"]) == 120 for l in job.loads)
