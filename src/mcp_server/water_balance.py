"""Water Balance Model + Evapotranspirasi Hargreaves (standar FAO 56).

Model bucket satu-lapis dalam satuan mm air pada kedalaman zona akar:

    SM(t)      = clamp(SM(t-1) + Rain(t) - ETc(t), 0, FC_mm)
    Drainase   = max(0, SM(t-1) + Rain(t) - ETc(t) - FC_mm)
    ETc        = ET0_Hargreaves x Kc(fase) x Ks(stres)
    Persen     = (SM - PWP) / (FC - PWP) x 100

Parameter tanah/tanaman dibaca dari SQLite (seed_database.py, sumber FAO 56).
Kondisi awal simulasi: SM = PWP + 0.6 x TAW (asumsi terdokumentasi).
"""
import json
import math
from datetime import date

from src.mcp_server import database as db
from src.mcp_server import nasa_power

FLOW_RATE_LPM = 20.0  # asumsi debit pompa/sprinkler kecil: liter per menit


# ------------------------------------------------------------------ Hargreaves
def extraterrestrial_radiation_mm(lat_deg: float, day_of_year: int) -> float:
    """Radiasi ekstraterestrial Ra (mm/hari) — FAO 56 persamaan 21-25."""
    phi = math.radians(lat_deg)
    dr = 1 + 0.033 * math.cos(2 * math.pi * day_of_year / 365)
    decl = 0.409 * math.sin(2 * math.pi * day_of_year / 365 - 1.39)
    x = max(-1.0, min(1.0, -math.tan(phi) * math.tan(decl)))
    ws = math.acos(x)
    ra_mj = (24 * 60 / math.pi) * 0.0820 * dr * (
        ws * math.sin(phi) * math.sin(decl)
        + math.cos(phi) * math.cos(decl) * math.sin(ws)
    )
    return ra_mj * 0.408  # MJ/m^2/hari -> mm/hari


def hargreaves_et0(tmin: float, tmax: float, tmean: float, ra_mm: float) -> float:
    """ET0 metode Hargreaves (FAO 56): 0.0023 x Ra x (Tmean+17.8) x (Tmax-Tmin)^0.5."""
    return max(0.0, 0.0023 * ra_mm * (tmean + 17.8) *
               math.sqrt(max(0.0, tmax - tmin)))


# ------------------------------------------------------------------ fase tanam
def crop_phase(crop: dict, days_planted: int) -> tuple[str, float, str]:
    """Return (nama_fase, Kc_fase, deskripsi).

    Pemetaan fase: vegetatif-awal (kuartal pertama masa vegetatif) -> Kc initial;
    vegetatif lanjut & generatif -> Kc mid; pemasakan -> Kc late.
    """
    if days_planted <= max(1, int(crop["fase_veg_end"] * 0.25)):
        return "vegetatif_awal", crop["kc_initial"], "awal musim (Kc initial)"
    if days_planted <= crop["fase_gen_end"]:
        fase = "vegetatif" if days_planted <= crop["fase_veg_end"] else "generatif"
        return fase, crop["kc_mid"], "pertumbuhan aktif (Kc mid)"
    return "pemasakan", crop["kc_late"], "pematangan (Kc late)"


# ------------------------------------------------------------------- simulasi
def simulate_moisture(zone_id: int, lat: float, days_back: int = 30) -> dict:
    """Jalankan water balance `days_back` hari terakhir untuk satu zona.

    Return dict berisi moisture saat ini (% ketersediaan), deret harian ringkas,
    dan estimasi ETc hari ini. Murni fungsi model — override skenario ditangani
    di lapisan tools.
    """
    zone = db.get_zone(zone_id)
    soil = db.get_soil_params(zone["soil_type"])
    zr_mm = zone["root_depth_m"] * 1000.0
    fc_mm = soil["fc_volumetric"] * zr_mm
    pwp_mm = soil["pwp_volumetric"] * zr_mm
    taw = fc_mm - pwp_mm
    raw = zone["depletion_p"] * taw

    sm = pwp_mm + 0.6 * taw  # kondisi awal terdokumentasi
    planted = date.fromisoformat(zone["planted_date"])
    series = nasa_power.get_daily_series(days_back)

    history = []
    for row in series:
        d = date.fromisoformat(row["date"])
        doy = d.timetuple().tm_yday
        ra = extraterrestrial_radiation_mm(lat, doy)
        et0 = hargreaves_et0(row["tmin"], row["tmax"], row["t2m"], ra)
        _, kc, _ = crop_phase(zone, max(0, (d - planted).days))
        depletion = fc_mm - sm
        ks = 1.0 if depletion <= raw else max(0.0, (taw - depletion) / (taw - raw))
        etc = et0 * kc * ks

        # air irigasi hari itu (dari log, dikonversi liter -> mm)
        irr_mm = 0.0
        for ev in db.get_irrigation_history(zone_id, days=days_back):
            if ev["date_time"][:10] == d.isoformat() and ev["action"] == "irigasi":
                irr_mm += (ev["duration_min"] or 0) * FLOW_RATE_LPM / zone["area_m2"]

        sm_new = sm + row["rain_mm"] + irr_mm - etc
        drainage = max(0.0, sm_new - fc_mm)
        sm = min(fc_mm, max(0.0, sm_new))

        history.append({
            "date": row["date"],
            "rain_mm": row["rain_mm"],
            "et0_mm": round(et0, 2),
            "etc_mm": round(etc, 2),
            "irigasi_mm": round(irr_mm, 1),
            "moisture_pct": round((sm - pwp_mm) / taw * 100, 1),
            "source_weather": row["source"],
        })

    avail_pct = (sm - pwp_mm) / taw * 100
    if avail_pct < 25:
        status = "kering"
    elif avail_pct < 45:
        status = "agak_kering"
    elif avail_pct < 70:
        status = "lembab"
    else:
        status = "sangat_lembab"

    return {
        "zone_id": zone_id,
        "moisture_pct": round(avail_pct, 1),
        "status": status,
        "sm_mm": round(sm, 1),
        "fc_mm": round(fc_mm, 1),
        "pwp_mm": round(pwp_mm, 1),
        "taw_mm": round(taw, 1),
        "raw_mm": round(raw, 1),
        "history_7d": history[-7:],
        "model": "water_balance_hargreaves_fao56",
    }


def crop_water_need(zone_id: int, lat: float) -> dict:
    """Info tanaman zona + fase + Kc + kebutuhan air hari ini (mm)."""
    zone = db.get_zone(zone_id)
    soil = db.get_soil_params(zone["soil_type"])
    planted = date.fromisoformat(zone["planted_date"])
    days_planted = (date.today() - planted).days
    fase, kc, ket = crop_phase(zone, days_planted)
    series = nasa_power.get_daily_series(2)
    today = series[-1]
    doy = date.today().timetuple().tm_yday
    et0 = hargreaves_et0(today["tmin"], today["tmax"], today["t2m"],
                         extraterrestrial_radiation_mm(lat, doy))
    return {
        "zone_id": zone_id,
        "crop": zone["crop"],
        "variety": zone["variety"],
        "phase": fase,
        "phase_desc": ket,
        "kc_current": kc,
        "days_planted": days_planted,
        "cycle_days": zone["cycle_days"],
        "root_depth_m": zone["root_depth_m"],
        "depletion_p": zone["depletion_p"],
        "soil_type": zone["soil_type"],
        "area_m2": zone["area_m2"],
        "water_need_mm_day": round(et0 * kc, 2),
        "et0_today_mm": round(et0, 2),
        "sumber_param": zone["crop_sumber"],
    }


def export_state_json(zone_id: int, lat: float) -> str:
    return json.dumps(simulate_moisture(zone_id, lat), ensure_ascii=False)
