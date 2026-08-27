"""Unit test baseline Rule-Simple & Rule-Multi."""
from src.baseline.rule_agent import IrrigationContext, rule_multi, rule_simple


def base_ctx(**over):
    d = dict(moisture_pct=50, rain_probability=0.1, phase="vegetatif",
             depletion_p=0.55, hours_since_irrigation=48, temp_c=27,
             humidity_pct=70, soil_type="lempung")
    d.update(over)
    return IrrigationContext(**d)


def test_simple_dry_no_rain_siram():
    out = rule_simple(base_ctx(moisture_pct=20, rain_probability=0.1))
    assert out["keputusan"] == "SIRAM"


def test_simple_wet_jangan():
    out = rule_simple(base_ctx(moisture_pct=60))
    assert out["keputusan"] == "JANGAN_SIRAM"


def test_simple_ambiguous_case():
    # kering + hujan besar -> logika AND menahan siram
    out = rule_simple(base_ctx(moisture_pct=25, rain_probability=0.85))
    assert out["keputusan"] == "JANGAN_SIRAM"


def test_simple_butaf_konteks():
    # kelemahan floor: menyiram padahal fase generatif baru disiram 2 jam lalu
    out = rule_simple(base_ctx(moisture_pct=28, rain_probability=0.35,
                               phase="generatif", hours_since_irrigation=2))
    assert out["keputusan"] == "SIRAM"          # tanpa pertimbangan konteks
    out_multi = rule_multi(base_ctx(moisture_pct=28, rain_probability=0.35,
                                    phase="generatif",
                                    hours_since_irrigation=2))
    assert out_multi["keputusan"] == "TUNDA"    # multi mempertimbangkan riwayat


def test_multi_tunda_saaat_hujan_dekat():
    out = rule_multi(base_ctx(moisture_pct=40, rain_probability=0.8,
                              phase="vegetatif"))
    assert out["keputusan"] == "TUNDA"


def test_multi_generatif_menang_lawan_hujan():
    out = rule_multi(base_ctx(moisture_pct=35, rain_probability=0.8,
                              phase="generatif"))
    assert out["keputusan"] == "SIRAM"


def test_multi_di_ambang_jangan():
    out = rule_multi(base_ctx(moisture_pct=50))
    assert out["keputusan"] == "JANGAN_SIRAM"


def test_multi_baru_disiram_tunda():
    out = rule_multi(base_ctx(moisture_pct=40, hours_since_irrigation=3,
                              rain_probability=0.3))
    assert out["keputusan"] == "TUNDA"


def test_multi_stress_panas_naikkan_durasi():
    out = rule_multi(base_ctx(moisture_pct=30, temp_c=33, humidity_pct=45,
                              rain_probability=0.05))
    assert out["keputusan"] == "SIRAM"
    assert out["duration_min"] == 30


def test_ambang_fase_konsisten_fao():
    # p=0.55 -> ambang ketersediaan 45%
    assert abs((1 - 0.55) * 100 - _ambang()) < 1e-9


def _ambang():
    from src.baseline.rule_agent import _ambang_tersedia
    return _ambang_tersedia(0.55)


# --- kasus regresi dari hasil evaluasi penuh (perbaikan jenjang) ------------
def test_basah_plus_hujan_adalah_jangan_bukan_tunda():
    # S-13/C-07: tanah basah + hujan deras -> JANGAN (tak ada yang ditunda)
    out = rule_multi(base_ctx(moisture_pct=48, rain_probability=0.90))
    assert out["keputusan"] == "JANGAN_SIRAM"


def test_hujan_ekstrem_defisit_marginal_tunda():
    # C-11: generatif, defisit tipis, hujan hampir pasti -> TUNDA
    out = rule_multi(base_ctx(moisture_pct=44, rain_probability=0.95,
                              phase="generatif"))
    assert out["keputusan"] == "TUNDA"


def test_gen_kritis_saja_yang_menang_lawan_hujan_kuat():
    # C-14: sawi generatif TIDAK kritis -> hujan kuat tetap TUNDA
    out = rule_multi(base_ctx(moisture_pct=50, rain_probability=0.70,
                              phase="generatif", depletion_p=0.40,
                              gen_kritis=False))
    assert out["keputusan"] == "TUNDA"
    # bandingkan jagung generatif (kritis) -> SIRAM meski hujan kuat
    out2 = rule_multi(base_ctx(moisture_pct=28, rain_probability=0.85,
                               phase="generatif", gen_kritis=True))
    assert out2["keputusan"] == "SIRAM"
