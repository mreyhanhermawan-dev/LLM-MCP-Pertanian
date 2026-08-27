"""Baseline berlapis untuk evaluasi komparatif (dokumen 16 §8.1).

Rule-Simple : floor 2-faktor (moisture + rain prob).
Rule-Multi  : aturan berjenjang >=6 faktor — pembanding utama yang fair.

Konteks input disederhanakan menjadi angka yang sama yang dilihat agent,
sehingga perbandingan adil (bukan strawman).
"""
from dataclasses import dataclass


@dataclass
class IrrigationContext:
    moisture_pct: float            # % air tersedia
    rain_probability: float        # 0..1
    phase: str                     # vegetatif_awal|vegetatif|generatif|pemasakan
    depletion_p: float             # fraksi depletion maksimum FAO (mis. 0.55)
    hours_since_irrigation: float  # jam sejak irigasi terakhir
    temp_c: float
    humidity_pct: float
    soil_type: str = "lempung"
    gen_kritis: bool = True        # fase generatif menentukan hasil? (padi/jagung ya, sawi tidak)


# Rule-Simple ---------------------------------------------------------------
def rule_simple(ctx: IrrigationContext) -> dict:
    """IF moisture<30 AND rain_prob<40 THEN siram ELSE tidak (dokumen 15)."""
    if ctx.moisture_pct < 30 and ctx.rain_probability < 0.40:
        return {"keputusan": "SIRAM", "duration_min": 20,
                "reason": "moisture<30 dan peluang hujan<40"}
    return {"keputusan": "JANGAN_SIRAM",
            "reason": "tidak memenuhi ambang sederhana"}


# Rule-Multi ----------------------------------------------------------------
def _ambang_tersedia(p: float) -> float:
    """Ketersediaan minimum sebelum stres: depletion p x TAW -> sisa (1-p)."""
    return round((1.0 - p) * 100, 1)


def rule_multi(ctx: IrrigationContext) -> dict:
    """Aturan berjenjang >=6 faktor — urutan jenjang mengikuti prioritas agronomis:

    1. Tanah di atas ambang -> tidak perlu air (apapun cuaca)
    2. Hujan sangat dekat (>70%) dan urgensi bukan tinggi -> tunda
    3. Hujan ekstrem (>90%) tanpa kondisi kritis -> tunda
    4. Baru disiram (<6 jam) tanpa keterkritisan -> tunda (periksa debit)
    5. Selainnya -> siram (durasi sesuai urgensi & jenis tanah)
    """
    threshold = _ambang_tersedia(ctx.depletion_p)      # mis. 45%
    deficit = threshold - ctx.moisture_pct

    # urgensi
    urgency = "rendah"
    if deficit > 0:
        urgency = "sedang"
    if (ctx.phase == "generatif" and ctx.gen_kritis and deficit > -5):
        urgency = "tinggi"
    if ctx.moisture_pct < 20 or (ctx.temp_c >= 31 and ctx.humidity_pct <= 50):
        urgency = "tinggi"
    kritis = (ctx.moisture_pct < 20
              or (ctx.phase == "generatif" and ctx.gen_kritis
                  and ctx.moisture_pct < 30))

    # jenjang 1: cukup air di profil tanah
    if ctx.moisture_pct >= threshold:
        if ctx.hours_since_irrigation < 6 and ctx.moisture_pct >= 25 \
                and urgency == "sedang":
            return {"keputusan": "JANGAN_SIRAM",
                    "reason": "di atas ambang dan baru disiram"}
        return {"keputusan": "JANGAN_SIRAM",
                "reason": f"ketersediaan {ctx.moisture_pct}% >= ambang fase "
                          f"{threshold}%"}
    # jenjang 2-4: penundaan
    if ctx.rain_probability >= 0.70 and urgency != "tinggi":
        return {"keputusan": "TUNDA",
                "reason": f"hujan {ctx.rain_probability:.0%} dekat, urgensi "
                          f"{urgency}"}
    if ctx.rain_probability >= 0.90 and not kritis:
        return {"keputusan": "TUNDA",
                "reason": "hujan hampir pasti dan defisit marginal"}
    if ctx.hours_since_irrigation < 6 and ctx.moisture_pct >= 20:
        return {"keputusan": "TUNDA",
                "reason": "baru disiram <6 jam namun tanah masih kembang — "
                          "periksa distribusi/debit air sebelum menambah"}

    # jenjang 5: eksekusi
    duration = 30 if urgency == "tinggi" else 20
    if ctx.soil_type == "pasiran":
        duration = max(10, duration - 5)   # pasiran: siraman pendek lebih sering
    return {
        "keputusan": "SIRAM",
        "duration_min": duration,
        "reason": (f"ketersediaan {ctx.moisture_pct}% di bawah ambang fase "
                   f"{threshold}% (urgensi {urgency}, hujan "
                   f"{ctx.rain_probability:.0%})"),
    }


AGENTS = {"rule_simple": rule_simple, "rule_multi": rule_multi}
