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
