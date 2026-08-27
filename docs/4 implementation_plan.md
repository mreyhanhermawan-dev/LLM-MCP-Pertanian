# Opsi B: Demo LLM Agent + MCP Tool-Calling untuk Smart Irrigation

## Tujuan

Membuat **working prototype** yang mendemonstrasikan bagaimana LLM agent menggunakan MCP tool-calling pattern untuk membuat keputusan irigasi. Semua data menggunakan simulasi — **tanpa hardware fisik**. Fokus riset: **Apakah LLM agent dengan tool-calling menghasilkan keputusan irigasi yang lebih baik dan lebih explainable dari rule-based system?**

## Arsitektur Demo

```mermaid
flowchart TD
    subgraph "Mock Data Layer"
        SIM[Sensor Simulator]
        FORECAST[Forecast Simulator]
        HISTORY[History Database - SQLite]
    end

    subgraph "MCP Tool Server"
        T1["🔧 get_soil_moisture()"]
        T2["🔧 get_weather()"]
        T3["🔧 predict_rain()"]
        T4["🔧 predict_soil_moisture()"]
        T5["🔧 get_irrigation_history()"]
        T6["🔧 get_crop_info()"]
        T7["🔧 execute_irrigation()"]
    end

    subgraph "Decision Agents"
        RULE["Rule-Based Agent (Baseline)"]
        LLM["LLM Agent (Mistral/Qwen via Ollama)"]
    end

    subgraph "Web Dashboard"
        UI["Interactive Dashboard"]
        COMPARE["Comparison View"]
        LOG["Decision Log + Explanations"]
    end

    SIM --> T1 & T2
    FORECAST --> T3 & T4
    HISTORY --> T5
    T1 & T2 & T3 & T4 & T5 & T6 --> RULE & LLM
    LLM --> T7
    RULE --> T7
    RULE & LLM --> UI
    UI --> COMPARE & LOG
```

## Apa yang Akan Dibangun

### 1. Mock MCP Tool Server (Python FastAPI)
7 tool endpoints yang mensimulasikan data sensor dan forecast:

| Tool | Fungsi | Output |
|------|--------|--------|
| `get_soil_moisture(zone)` | Data moisture sintetis (realistis, dengan noise) | `{moisture: 35.2, unit: "%", timestamp: "..."}` |
| `get_weather()` | Cuaca saat ini (random tapi konsisten) | `{temp: 32, humidity: 78, wind: 5.2}` |
| `predict_rain(hours_ahead)` | Probabilitas hujan | `{probability: 0.75, confidence: 0.82}` |
| `predict_soil_moisture(hours_ahead)` | Prediksi moisture ke depan | `{predicted: 28.5, confidence: 0.79}` |
| `get_irrigation_history(zone, days)` | Riwayat penyiraman | `[{time, zone, action, volume}]` |
| `get_crop_info(zone)` | Info tanaman di zona tsb | `{crop: "padi", growth_stage: "vegetatif", ...}` |
| `execute_irrigation(zone, duration)` | Simulasi aksi penyiraman | `{status: "success", volume_liters: 50}` |

### 2. LLM Agent (via Ollama - Local)
- Menggunakan **Ollama** untuk menjalankan LLM secara lokal (gratis, tanpa API key)
- Model: **Mistral 7B** atau **Qwen2.5 3B** (tergantung spek PC Anda)
- Agent menerima skenario → memanggil tools secara berurutan → reasoning → keputusan + penjelasan
- Jika Ollama tidak tersedia, fallback ke **simulasi LLM response** agar demo tetap jalan

### 3. Rule-Based Agent (Baseline Pembanding)
- Sistem IF-THEN klasik sebagai baseline
- Logika sederhana: `IF moisture < 30% AND rain_prob < 40% THEN siram`
- Tidak bisa menjelaskan "mengapa" secara natural language

### 4. Web Dashboard (HTML + JS + CSS)
Satu halaman web interaktif yang menampilkan:
- **Scenario Picker**: Pilih skenario (kering, mau hujan, sudah disiram tadi, dll)
- **Split View**: Keputusan Rule-Based vs LLM side-by-side
- **Tool Call Trace**: Visualisasi step-by-step tools apa saja yang dipanggil LLM
- **Decision Explanation**: Penjelasan natural language dari LLM
- **Metrics**: Perbandingan akurasi, water saved, explainability score

## Struktur File

```
PROJECT MCP PERTANIAN/
├── demo/
│   ├── backend/
│   │   ├── main.py              # FastAPI server (MCP tools + agent endpoints)
│   │   ├── tools.py             # Mock MCP tool implementations
│   │   ├── simulator.py         # Sensor & weather data simulator
│   │   ├── rule_agent.py        # Rule-based decision agent
│   │   ├── llm_agent.py         # LLM agent with tool-calling
│   │   ├── scenarios.py         # Pre-defined test scenarios
│   │   └── requirements.txt     # Python dependencies
│   └── frontend/
│       ├── index.html           # Main dashboard
│       ├── style.css            # Styling
│       └── app.js               # Frontend logic
├── ide baru.md
├── deep-research-report.md
└── kritik_ide_smart_irrigation.md
```

## User Review Required

> [!IMPORTANT]
> **Spek PC Anda**: Apakah Anda punya GPU? Berapa RAM? Ini menentukan apakah kita pakai Ollama (LLM lokal) atau mode simulasi.
> Jika RAM ≥ 8GB, kita bisa jalankan Qwen2.5-3B via Ollama.
> Jika RAM ≥ 16GB, kita bisa jalankan Mistral-7B.
> Jika tidak ada GPU/RAM terbatas, kita pakai **simulated LLM responses** — demo tetap jalan, hanya response-nya pre-computed.

> [!IMPORTANT]
> **Python**: Apakah Python sudah terinstall? (cek dengan `python --version`). Kita butuh Python 3.9+ untuk backend.

## 5 Skenario Demo yang Akan Dibuat

| # | Skenario | Kondisi | Expected Decision |
|---|----------|---------|-------------------|
| 1 | **Tanah Kering, Cerah** | Moisture 20%, rain prob 10% | ✅ Siram |
| 2 | **Tanah Kering, Mau Hujan** | Moisture 25%, rain prob 85% | ❌ Tunggu hujan |
| 3 | **Baru Disiram 2 Jam Lalu** | Moisture 55%, history: siram 2 jam lalu | ❌ Tidak perlu |
| 4 | **Multi-Faktor Kompleks** | Moisture 35%, rain 50%, angin kencang, fase generatif | 🤔 LLM reasoning |
| 5 | **Malam Hari, Suhu Dingin** | Moisture 30%, temp 18°C, nighttime | 🤔 LLM reasoning |

Skenario 4 & 5 adalah kasus di mana **LLM seharusnya unggul** dari rule-based karena butuh reasoning multi-faktor.

## Verification Plan

### Automated
- Backend bisa dijalankan: `python main.py` → server running di `localhost:8000`
- Semua 7 tool endpoints return valid JSON
- Dashboard bisa diakses di browser

### Manual
- User bisa memilih skenario dan melihat perbandingan keputusan
- Tool call trace tervisualisasi dengan benar
- LLM explanation readable dan masuk akal

## Tech Stack

| Component | Technology | Alasan |
|-----------|-----------|--------|
| Backend | Python + FastAPI | Cepat, async, auto-docs (Swagger) |
| LLM | Ollama (local) / Simulated | Gratis, privacy, no API key |
| Database | SQLite (in-memory) | Simple, no setup |
| Frontend | Vanilla HTML/CSS/JS | Tanpa build step, langsung buka |
| Data | Synthetic (Python random + numpy) | Realistis tapi terkontrol |
