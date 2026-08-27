"""6 Data Tools MCP (real-time/simulasi).

Semua tool return JSON string bahasa Indonesia. Override skenario
(scope/key di tabel scenario_overrides) diprioritaskan agar evaluasi
deterministik — mekanisme ini tidak mengubah perilaku normal agent.
"""
import json

from src.config import NASA_LAT
from src.mcp_server import database as db
from src.mcp_server import nasa_power, water_balance


def _ok(payload: dict) -> str:
    payload["status"] = "ok"
    return json.dumps(payload, ensure_ascii=False)


# 1 ---------------------------------------------------------------- moisture
def get_soil_moisture(zone: int) -> str:
    """Kelembaban tanah zona (% ketersediaan air) dari Water Balance Model."""
    ov = db.get_override("soil_moisture", f"zone_{zone}")
    if ov is not None:
        val = float(ov)
        status = ("kering" if val < 25 else "agak_kering" if val < 45
                  else "lembab" if val < 70 else "sangat_lembab")
        return _ok({"zone": zone, "moisture_pct": round(val, 1),
                    "unit": "%", "moisture_status": status,
                    "metode": "override_skenario_evaluasi"})
    result = water_balance.simulate_moisture(zone, NASA_LAT)
    return _ok({"zone": zone, "moisture_pct": result["moisture_pct"],
                "unit": "%", "moisture_status": result["status"],
                "sm_mm": result["sm_mm"], "taw_mm": result["taw_mm"],
                "raw_mm": result["raw_mm"], "history_7d": result["history_7d"],
                "metode": result["model"]})


# 2 ------------------------------------------------------------------ weather
def get_weather_current(location: str) -> str:
    """Estimasi cuaca terkini lokasi lahan dari data historis NASA POWER terbaru."""
    series = nasa_power.get_daily_series(3)
    today = dict(series[-1])
    ov_scope = {}
    for key in ("temp_c", "humidity_pct", "wind_ms", "rain_mm_24h"):
        v = db.get_override("weather", key)
        if v is not None:
            ov_scope[key] = float(v)
    if ov_scope:
        today.update(ov_scope)
        today["source"] = "override_skenario_evaluasi"
    age_days = 0
    from datetime import date as _d
    try:
        age_days = (_d.today() - _d.fromisoformat(today["date"])).days
    except ValueError:
        pass
    return _ok({
        "lokasi": location,
        "tanggal_data": today["date"],
        "umur_data_hari": age_days,
        "temp_c": today["t2m"], "temp_max_c": today["tmax"], "temp_min_c": today["tmin"],
        "humidity_pct": today["rh_pct"], "rain_mm_24h": today["rain_mm"],
        "wind_ms": today["wind_ms"],
        "sumber": today["source"],
        "catatan": ("data historis NASA POWER (bukan forecast real-time)"
                    if today["source"] == "nasa_power"
                    else "data sintetis simulasi"),
    })


# 3 -------------------------------------------------------------- predict_rain
def predict_rain(hours_ahead: int) -> str:
    """Probabilitas hujan dalam N jam ke depan (klimatologi + persistence)."""
    ov = db.get_override("rain_probability", "global")
    if ov is not None:
        return _ok({"probability": float(ov), "hours_ahead": hours_ahead,
                    "method": "override_skenario_evaluasi"})
    from datetime import date as _d
    clim, sumber = nasa_power.climatology_rain_probability(_d.today().month)
    yesterday = nasa_power.get_daily_series(2)[0]
    persistence = 0.75 if yesterday["rain_mm"] > 2.0 else 0.15
    prob = max(0.05, min(0.95, 0.7 * clim + 0.3 * persistence))
    return _ok({"probability": round(prob, 2), "hours_ahead": hours_ahead,
                "climatology_bulan_ini": round(clim, 2),
                "persistence_kemarin_mm": yesterday["rain_mm"],
                "method": f"klimatologi+persistence ({sumber})"})


# 4 ------------------------------------------------------------------- history
def get_irrigation_history(zone: int, days: int) -> str:
    """Riwayat irigasi/hujan efektif zona dalam N hari terakhir."""
    rows = db.get_irrigation_history(zone, days=days)
    return _ok({"zone": zone, "periode_hari": days,
                "jumlah_event": len(rows),
                "events": [{"tanggal": r["date_time"][:10],
                            "aksi": r["action"],
                            "durasi_menit": r["duration_min"],
                            "volume_liter": r["volume_liters"]} for r in rows]})


# 5 ---------------------------------------------------------------- crop info
KC_BY_PHASE = {"vegetatif_awal": "kc_initial", "vegetatif": "kc_mid",
               "generatif": "kc_mid", "pemasakan": "kc_late"}


def get_crop_info(zone: int) -> str:
    """Info tanaman zona: jenis, varietas, fase pertumbuhan, Kc, kebutuhan air."""
    info = water_balance.crop_water_need(zone, NASA_LAT)
    phase_ov = db.get_override("crop_phase", f"zone_{zone}")
    if phase_ov is not None:
        zone_row = db.get_zone(zone)
        kc_key = KC_BY_PHASE.get(phase_ov, "kc_mid")
        info["phase"] = phase_ov
        info["kc_current"] = zone_row[kc_key]
        info["water_need_mm_day"] = round(info["et0_today_mm"]
                                          * info["kc_current"], 2)
    return _ok(info)


# 6 ----------------------------------------------------------------- execute
def execute_irrigation(zone: int, duration_min: int) -> str:
    """EKSEKUSI SIMULASI irigasi zona selama N menit (log ke SQLite)."""
    if not (1 <= duration_min <= 240):
        return json.dumps({"status": "ditolak",
                           "alasan": "durasi harus 1-240 menit"},
                          ensure_ascii=False)
    zone_info = db.get_zone(zone)
    if zone_info is None:
        return json.dumps({"status": "gagal",
                           "alasan": f"zona {zone} tidak ditemukan"},
                          ensure_ascii=False)
    volume = round(duration_min * water_balance.FLOW_RATE_LPM, 1)
    db.log_irrigation(zone, "irigasi", duration_min, volume, source="agent")
    return _ok({"aksi": "irigasi_simulasi", "zone": zone,
                "nama_zona": zone_info["name"],
                "duration_min": duration_min,
                "volume_liter": volume,
                "debit_lpm": water_balance.FLOW_RATE_LPM})
