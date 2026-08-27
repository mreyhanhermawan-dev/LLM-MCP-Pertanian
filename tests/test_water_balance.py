"""Unit test Water Balance Model — nilai acuan FAO 56."""
import math

from src.mcp_server.water_balance import (
    crop_phase,
    extraterrestrial_radiation_mm,
    hargreaves_et0,
    simulate_moisture,
)


def test_ra_equator_mid_year():
    """Jatinangor (lat -6.94), day 172 (21 Juni): Ra ~12.4 mm/hari (FAO 56 Annex)."""
    ra = extraterrestrial_radiation_mm(-6.938, 172)
    assert 11.0 < ra < 14.0, f"Ra={ra}"


def test_ra_equator_equinox():
    """Day 80 (Maret, ekuinoks): Ra mendekati maksimum tahunan ~15.3 mm/hari."""
    ra = extraterrestrial_radiation_mm(-6.938, 80)
    assert 14.0 < ra < 16.5, f"Ra={ra}"


def test_ra_seasonal_variation():
    """Juni lebih rendah daripada ekuinoks (sudut deklinasi terhadap lat -7°)."""
    assert extraterrestrial_radiation_mm(-6.938, 172) \
        < extraterrestrial_radiation_mm(-6.938, 80)


def test_hargreaves_tropical():
    """ET0 iklim tropis dataran tinggi: tmin 20/tmax 30/tmean 25, Ra 12.4 -> ~3.9 mm."""
    et0 = hargreaves_et0(20.0, 30.0, 25.0, 12.4)
    assert 3.0 < et0 < 5.0, f"ET0={et0}"


def test_hargreaves_zero_when_no_sun():
    assert hargreaves_et0(20.0, 30.0, 25.0, 0.0) == 0.0


def test_crop_phase_mapping():
    crop = {"fase_veg_end": 50, "fase_gen_end": 80,
            "kc_initial": 0.3, "kc_mid": 1.2, "kc_late": 0.6}
    fase, kc, _ = crop_phase(crop, 10)
    assert fase == "vegetatif_awal" and kc == 0.3
    fase, kc, _ = crop_phase(crop, 60)
    assert fase == "generatif" and kc == 1.2
    fase, kc, _ = crop_phase(crop, 90)
    assert fase == "pemasakan" and kc == 0.6


def test_simulate_moisture_zone1():
    state = simulate_moisture(1, lat=-6.938)
    assert set(state) >= {"moisture_pct", "status", "history_7d"}
    assert 0 <= state["moisture_pct"] <= 100
    assert len(state["history_7d"]) == 7
    # konsistensi bucket: sm tidak melebihi FC
    assert state["sm_mm"] <= state["fc_mm"] + 1e-6
