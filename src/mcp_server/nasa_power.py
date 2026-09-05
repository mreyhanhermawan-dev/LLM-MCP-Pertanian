"""Client NASA POWER API + cache JSON lokal + fallback data sintetis.

Endpoint : https://power.larc.nasa.gov/api/temporal/daily/point
Parameter: T2M, T2M_MAX, T2M_MIN, RH2M, PRECTOTCORR, WS2M

Catatan metodologis (untuk skripsi): NASA POWER adalah analisis historis dengan
delay publikasi +-7 hari. Jika jaringan tidak tersedia, modul ini menghasilkan
data sintetis deterministik (pola musiman Jawa Barat) yang ditandai
source='synthetic' agar dapat dideklarasikan eksplisit di bab metodologi.
"""
import hashlib
import json
import math
from datetime import date, timedelta

import httpx

from src.config import NASA_CACHE_DIR, NASA_HTTP_TIMEOUT_S, NASA_LAT, NASA_LON

BASE_URL = "https://power.larc.nasa.gov/api/temporal/daily/point"
PARAMS = ["T2M", "T2M_MAX", "T2M_MIN", "RH2M", "PRECTOTCORR", "WS2M"]

NASA_CACHE_DIR.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------- util tanggal
def _d(d: date) -> str:
    return d.strftime("%Y%m%d")


def _parse(s: str) -> date:
    return date(int(s[:4]), int(s[4:6]), int(s[6:]))


# --------------------------------------------------------------- data sintetis
def _hash_uniform(*parts: str) -> float:
    """Uniform [0,1) deterministik dari hash string."""
    h = hashlib.sha256("|".join(parts).encode()).hexdigest()
    return int(h[:12], 16) / float(16 ** 12)


WET_MONTHS = {11, 12, 1, 2, 3, 4}  # musim hujan Jawa Barat


def synthetic_day(d: date) -> dict:
    """Generator sintetis deterministik — pola musiman Jawa Barat."""
    day_of_year = d.timetuple().tm_yday
    seasonal = math.cos((day_of_year - 15) / 365 * 2 * math.pi)  # Jan panas
    tmean = 24.5 - seasonal * 1.2
    r = _hash_uniform("rain", str(d))
    p_wet = 0.60 if d.month in WET_MONTHS else 0.28
    is_wet = r < p_wet
    rain = 0.0
    if is_wet:
        rain = round(2 + _hash_uniform("amt", str(d)) ** 2 * 38, 1)
    jitter_t = (_hash_uniform("temp", str(d)) - 0.5) * 2.0
    tmean += jitter_t - (1.0 if is_wet else 0.0)
    tmax = round(tmean + 4.0 + (_hash_uniform("tx", str(d)) - 0.5) * 2, 1)
    tmin = round(tmean - 4.0 - (_hash_uniform("tn", str(d)) - 0.5) * 1.5, 1)
    rh = round(min(97, max(58, 74 + (10 if is_wet else 0) +
                          (_hash_uniform("rh", str(d)) - 0.5) * 14)), 0)
    wind = round(max(0.4, 1.6 + (_hash_uniform("ws", str(d)) - 0.5) * 1.6), 1)
    return {
        "date": d.isoformat(), "t2m": round(tmean, 1), "tmax": tmax, "tmin": tmin,
        "rh_pct": rh, "rain_mm": rain, "wind_ms": wind,
        "source": "synthetic",
    }


# ------------------------------------------------------------------- NASA API
def fetch_nasa_year(year: int) -> dict | None:
    """Ambil 1 tahun data harian NASA POWER untuk koordinat .env. None jika gagal."""
    start = _d(date(year, 1, 1))
    end = _d(min(date(year, 12, 31), date.today() - timedelta(days=7)))
    if end < start:
        return None
    try:
        resp = httpx.get(
            BASE_URL,
            params={
                "parameters": ",".join(PARAMS),
                "community": "AG",
                "longitude": NASA_LON,
                "latitude": NASA_LAT,
                "start": start,
                "end": end,
                "format": "JSON",
            },
            timeout=NASA_HTTP_TIMEOUT_S,
        )
        resp.raise_for_status()
        raw = resp.json()["properties"]["parameter"]
    except Exception:  # noqa: BLE001 — fallback apapun ke sintetis
        return None

    out = {}
    dates = sorted(raw.get("T2M", {}).keys())
    for ds in dates:
        vals = {k: raw[k].get(ds) for k in PARAMS}
        if any(v is None or v < -900 for v in vals.values()):  # -999 = no data
            continue
        dt = _parse(ds)
        out[dt.isoformat()] = {
            "date": dt.isoformat(),
            "t2m": round(vals["T2M"], 1),
            "tmax": round(vals["T2M_MAX"], 1),
            "tmin": round(vals["T2M_MIN"], 1),
            "rh_pct": round(vals["RH2M"], 0),
            "rain_mm": round(vals["PRECTOTCORR"], 1),
            "wind_ms": round(vals["WS2M"], 1),
            "source": "nasa_power",
        }
    return out or None


def _load_cached(year: int) -> dict | None:
    path = NASA_CACHE_DIR / f"cache_{NASA_LAT}_{NASA_LON}_{year}.json"
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    data = fetch_nasa_year(year)
    if data is not None:
        path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")
    return data


def get_daily_series(days_back: int = 35) -> list[dict]:
    """Deret harian (ascending) mencakup `days_back` hari terakhir.
    Prioritas: cache/API NASA POWER -> sintetis untuk tanggal yang kosong."""
    today = date.today()
    start = today - timedelta(days=days_back - 1)
    result: dict[str, dict] = {}
    for year in sorted({start.year, today.year}):
        data = _load_cached(year)
        if data:
            for k, v in data.items():
                if start.isoformat() <= k <= today.isoformat():
                    result[k] = v
    series = []
    for i in range(days_back):
        d = start + timedelta(days=i)
        key = d.isoformat()
        if key in result:
            series.append(result[key])
        else:
            series.append(synthetic_day(d))
    return series


def climatology_rain_probability(month: int) -> tuple[float, str]:
    """Frekuensi hari hujan (>2mm) pada bulan kalender tertentu dari data historis.
    Return (probabilitas, sumber)."""
    probs, source = [], "nasa_power"
    for year in range(date.today().year, date.today().year - 4, -1):
        data = _load_cached(year)
        if not data:
            source = "synthetic"
            continue
        month_days = [v["rain_mm"] for v in data.values()
                      if _parse(v["date"].replace("-", "")).month == month]
        if len(month_days) >= 15:
            probs.append(sum(1 for r in month_days if r > 2.0) / len(month_days))
    if probs:
        return round(sum(probs) / len(probs), 3), source
    base = 0.60 if month in WET_MONTHS else 0.28
    return base, "synthetic"
