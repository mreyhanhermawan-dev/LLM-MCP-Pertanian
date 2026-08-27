# Dokumen Diskusi Skripsi
## Rancang Bangun AI Agent Berbasis Large Language Model dengan Model Context Protocol untuk Sistem Rekomendasi Irigasi Cerdas

**Disusun oleh:** [Nama Anda]  
**Program Studi:** Ilmu Komputer  
**Tanggal:** Agustus 2026  

---

## 1. Latar Belakang Masalah

Irigasi di Indonesia masih banyak dilakukan secara manual berdasarkan jadwal tetap atau intuisi petani, yang menyebabkan **pemborosan air hingga 30-50%** (FAO, 2020). Sistem irigasi cerdas berbasis IoT dan Machine Learning sudah banyak diteliti, namun mayoritas menggunakan pendekatan **rule-based** (IF-THEN) atau **klasifikasi ML sederhana** untuk memutuskan siram atau tidak.

**Keterbatasan pendekatan existing:**

| Pendekatan | Kelebihan | Keterbatasan |
|---|---|---|
| Rule-based (IF moisture < 30% THEN siram) | Cepat, sederhana | Tidak bisa menangani banyak faktor secara bersamaan; tidak bisa menjelaskan alasan keputusan ke petani |
| ML Classifier (Decision Tree, SVM) | Akurat untuk pola yang sudah dilatih | Butuh re-training jika kondisi berubah; output hanya label (siram/tidak) tanpa penjelasan |

**Gap yang ingin diisi:** Belum ada penelitian yang menggunakan **AI Agent berbasis LLM** (Large Language Model) dengan **Model Context Protocol (MCP)** untuk mengkoordinasikan multiple data sources dan menghasilkan rekomendasi irigasi yang **explainable** (bisa dijelaskan dalam bahasa natural ke petani).

---

## 2. Rumusan Masalah

1. Bagaimana merancang dan membangun AI Agent berbasis LLM yang menggunakan Model Context Protocol untuk mengakses data sensor dan prediksi cuaca secara terstruktur?
2. Bagaimana performa AI Agent berbasis LLM dibandingkan dengan sistem rule-based dalam menghasilkan rekomendasi irigasi, terutama pada skenario dengan faktor keputusan yang kompleks?
3. Bagaimana kualitas penjelasan (explainability) yang dihasilkan AI Agent terhadap keputusan irigasi?

---

## 3. Tujuan Penelitian

1. Merancang dan membangun prototipe AI Agent yang mengintegrasikan LLM dengan MCP untuk rekomendasi irigasi cerdas
2. Mengevaluasi akurasi keputusan AI Agent dibandingkan sistem rule-based pada berbagai skenario
3. Mengevaluasi kualitas penjelasan (explainability) AI Agent terhadap keputusan irigasi

---

## 4. Hipotesis

> *AI Agent berbasis LLM dengan Model Context Protocol mampu menghasilkan rekomendasi irigasi yang lebih akurat dan explainable dibandingkan sistem rule-based, terutama pada skenario dengan faktor keputusan yang kompleks.*

---

## 5. Konsep Kunci

### 5.1 Apa itu LLM (Large Language Model)?
Model AI berukuran besar yang mampu memahami dan menghasilkan teks. Dalam skripsi ini, LLM **tidak dilatih dari nol** — melainkan menggunakan model open-source yang sudah ada (contoh: Mistral-7B, Qwen2.5) dan dijalankan secara lokal menggunakan **Ollama**.

### 5.2 Apa itu AI Agent?
Sistem yang menggabungkan LLM dengan kemampuan **bertindak** — yaitu memanggil tools/API secara otonom untuk mengambil data, menganalisisnya, dan mengambil keputusan. Bedanya dari chatbot: agent bisa **mengambil aksi nyata**, bukan hanya menjawab pertanyaan.

### 5.3 Apa itu MCP (Model Context Protocol)?
Standar terbuka (dikembangkan oleh Anthropic, diadopsi oleh Google, Microsoft, dll) yang mendefinisikan **bagaimana LLM mengakses tools dan data eksternal** secara terstruktur. MCP menggunakan:
- **JSON-RPC 2.0** sebagai format komunikasi
- **Tool Discovery** — LLM bisa mengetahui tools apa saja yang tersedia secara otomatis
- **Standar schema** untuk input/output setiap tool

**Referensi resmi:** https://modelcontextprotocol.io

### 5.4 Perbedaan MCP dengan REST API Biasa

| Aspek | REST API Biasa | MCP |
|---|---|---|
| Format | HTTP + JSON | JSON-RPC 2.0 |
| Tool discovery | Manual (hard-code) | Otomatis (server mendeklarasikan tools) |
| Standarisasi | Tidak ada standar universal | Ada spesifikasi resmi |
| Integrasi LLM | Perlu adapter custom | Native support untuk LLM agents |
| Dirancang untuk | Komunikasi antar-service | Komunikasi LLM ↔ External tools |

---

## 6. Arsitektur Sistem

```
┌──────────────────────────────────────────────────────┐
│                    AI AGENT (Python)                  │
│                                                      │
│   ┌────────────┐    ┌─────────────────────────────┐  │
│   │    LLM     │    │        MCP CLIENT           │  │
│   │  (Ollama)  │◄──►│  • Discover available tools  │  │
│   │            │    │  • Call tools via JSON-RPC   │  │
│   │  Reasoning │    │  • Parse tool responses      │  │
│   │  & Decision│    │                             │  │
│   └────────────┘    └──────────┬──────────────────┘  │
│                                │                      │
│   ┌────────────┐               │                      │
│   │ Rule-Based │ ◄── Baseline pembanding              │
│   │   Agent    │                                      │
│   └────────────┘                                      │
└────────────────────────────────┼──────────────────────┘
                                 │ MCP Protocol
                                 │ (JSON-RPC 2.0)
┌────────────────────────────────┼──────────────────────┐
│                    MCP SERVER (Python)                 │
│                                                      │
│   Tools yang tersedia:                                │
│   ├── get_soil_moisture(zone)                        │
│   ├── get_weather(location)                          │
│   ├── predict_rain(hours_ahead)                      │
│   ├── get_irrigation_history(zone, days)             │
│   ├── get_crop_info(zone)                            │
│   └── execute_irrigation(zone, duration_minutes)     │
│                                                      │
│   Data Sources:                                      │
│   ├── NASA POWER API (data cuaca Indonesia)          │
│   ├── Water Balance Model (estimasi soil moisture)   │
│   └── SQLite Database (history & crop info)          │
└──────────────────────────────────────────────────────┘
```

### Alur Kerja Agent

```
Skenario masuk (misal: "Cek apakah zona 1 perlu disiram")
  │
  ▼
LLM berpikir → "Saya perlu cek kelembaban tanah"
  │
  ▼
MCP Client → panggil get_soil_moisture(zone=1) → hasil: 25%
  │
  ▼
LLM berpikir → "Kelembaban rendah, cek prediksi hujan"
  │
  ▼
MCP Client → panggil predict_rain(hours_ahead=3) → hasil: 80%
  │
  ▼
LLM berpikir → "Kelembaban rendah TAPI hujan 80% dalam 3 jam.
                 Cek riwayat penyiraman terakhir"
  │
  ▼
MCP Client → panggil get_irrigation_history(zone=1, days=1)
  │
  ▼
LLM mengambil keputusan + penjelasan:
  "JANGAN SIRAM. Alasan: Walaupun kelembaban tanah di zona 1
   saat ini rendah (25%), prediksi cuaca menunjukkan probabilitas
   hujan 80% dalam 3 jam ke depan. Lebih efisien menunggu hujan
   alami daripada menyiram sekarang."
```

---

## 7. Sumber Data

### 7.1 Data Cuaca — NASA POWER API
- **Sumber:** NASA Prediction Of Worldwide Energy Resources (https://power.larc.nasa.gov/)
- **Cakupan:** Data cuaca harian per koordinat GPS, termasuk Indonesia
- **Parameter:** Suhu, kelembaban relatif, curah hujan, radiasi matahari, kecepatan angin
- **Ketersediaan:** Gratis, data historis tersedia dari 1981-sekarang
- **Legitimasi:** Digunakan secara luas di penelitian akademis

### 7.2 Data Soil Moisture — Water Balance Model
- Karena data soil moisture spesifik Indonesia **tidak tersedia secara publik**, soil moisture akan **diestimasi** menggunakan Water Balance Model sederhana:
  
  ```
  SM(t) = SM(t-1) + Curah_Hujan(t) - Evapotranspirasi(t) - Drainase(t)
  ```

- Input curah hujan dan suhu dari NASA POWER (data real Indonesia)
- Evapotranspirasi dihitung menggunakan **metode Hargreaves** (standar FAO)
- Model ini umum digunakan di penelitian hidrologi dan bisa disitasi

### 7.3 Data Tanaman — Literatur Pertanian
- Kebutuhan air per jenis tanaman dari pedoman Kementan/FAO
- Fase pertumbuhan dan threshold kelembaban dari literatur

---

## 8. Metodologi Pengujian

### 8.1 Skenario Uji
Disiapkan **30-50 skenario** irigasi yang terbagi dalam 2 kategori:

| Kategori | Jumlah | Contoh | Tujuan |
|---|---|---|---|
| **Sederhana** (2-3 faktor) | 20 skenario | Tanah kering + cerah → siram | Baseline: rule-based seharusnya bisa |
| **Kompleks** (4+ faktor) | 20 skenario | Tanah agak kering + mau hujan + sudah disiram tadi + fase generatif + angin kencang | LLM seharusnya unggul |

Setiap skenario memiliki **ground truth** (jawaban benar) yang ditentukan berdasarkan pedoman irigasi dari literatur agronomis.

### 8.2 Metrik Evaluasi

| Metrik | Deskripsi | Target |
|---|---|---|
| **Decision Accuracy** | % keputusan yang sesuai ground truth | ≥ 85% |
| **Tool-Calling Success Rate** | % tool calls yang benar (tool tepat, parameter tepat) | ≥ 90% |
| **Latency** | Waktu dari input skenario hingga output keputusan | < 30 detik |
| **Explainability Score** | Skor kualitas penjelasan oleh evaluator manusia (skala 1-5) | ≥ 3.5 |
| **Water Saving (simulasi)** | % air yang dihemat vs jadwal tetap dalam simulasi 30 hari | ≥ 20% |

### 8.3 Evaluator Explainability
- 3-5 orang evaluator (mahasiswa pertanian atau agronomist)
- Menilai penjelasan AI Agent dengan kuesioner (skala Likert 1-5)
- Aspek yang dinilai: kejelasan, relevansi, kelengkapan, kegunaan

### 8.4 Perbandingan

| Sistem | Deskripsi |
|---|---|
| **Rule-Based (Baseline)** | IF moisture < 30% AND rain_prob < 40% THEN siram |
| **AI Agent + MCP** | LLM reasoning + tool-calling via MCP |

Perbandingan dilakukan pada **skenario yang sama** untuk kedua sistem.

---

## 9. Teknologi yang Digunakan

| Komponen | Teknologi | Alasan |
|---|---|---|
| Bahasa Pemrograman | Python 3.11+ | Ekosistem AI/ML terlengkap |
| LLM Runtime | Ollama (lokal) | Gratis, no API key, privasi data |
| Model LLM | Mistral-7B atau Qwen2.5-3B | Open-source, bisa jalan di hardware lokal |
| MCP Framework | `mcp` Python SDK | SDK resmi dari spesifikasi MCP |
| Database | SQLite | Ringan, no setup, cukup untuk prototipe |
| Data Cuaca | NASA POWER API | Gratis, legitimate, data Indonesia |
| Dashboard | HTML + CSS + JavaScript | Tanpa build step, mudah demo |
| Versi Kontrol | Git | Standar industri |

---

## 10. Timeline Pengerjaan

| Minggu | Aktivitas | Output |
|---|---|---|
| 1-2 | Setup environment + ambil data NASA POWER | Dataset cuaca Indonesia 1 tahun |
| 3-4 | Bangun MCP Server + implementasi 6 tools | MCP server berjalan, tools bisa dipanggil |
| 5-6 | Bangun AI Agent + rule-based agent | Kedua agent bisa mengambil keputusan |
| 7-8 | Evaluasi: 30-50 skenario + kuesioner | Data hasil pengujian |
| 9-10 | Dashboard visualisasi + polish | Demo visual |
| 11-16 | Penulisan skripsi | Draft skripsi |

**Total: ~4-5 bulan development + 1.5 bulan penulisan**

---

## 11. Kontribusi Skripsi

1. **Arsitektur AI Agent + MCP untuk domain pertanian** — framework yang bisa digunakan peneliti selanjutnya
2. **Evaluasi komparatif** — data empiris perbandingan LLM agent vs rule-based pada berbagai kompleksitas skenario
3. **Identifikasi kapan LLM memberikan nilai tambah** — tidak semua skenario butuh LLM; skripsi ini mengidentifikasi batasnya

---

## 12. Keterbatasan yang Disadari

1. Data soil moisture bukan dari sensor fisik, melainkan estimasi dari water balance model
2. Sistem belum diuji di lapangan pertanian nyata
3. Performa LLM bergantung pada spesifikasi hardware yang digunakan
4. Jumlah skenario uji terbatas (30-50), belum mencakup semua kondisi real

---

## 13. Pertanyaan untuk Dosen Pembimbing

> **Berikut hal-hal yang perlu didiskusikan dan mendapatkan persetujuan:**

### Tentang Judul & Lingkup
1. Apakah judul **"Rancang Bangun AI Agent Berbasis Large Language Model dengan Model Context Protocol untuk Sistem Rekomendasi Irigasi Cerdas"** dapat diterima?
2. Apakah fokus pada **arsitektur agent + perbandingan dengan rule-based** cukup sebagai kontribusi?

### Tentang Data
3. Apakah penggunaan **data cuaca dari NASA POWER API** (data real Indonesia) dapat diterima sebagai sumber data?
4. Apakah **estimasi soil moisture via water balance model** dapat diterima, mengingat tidak ada dataset soil moisture publik untuk Indonesia?
5. Atau apakah diperlukan pengambilan data menggunakan **sensor fisik** (ESP32 + sensor)?

### Tentang Metodologi
6. Apakah perbandingan **AI Agent vs Rule-Based** pada **30-50 skenario** cukup sebagai metode evaluasi?
7. Apakah penggunaan **evaluator manusia (3-5 orang)** untuk menilai explainability dapat diterima?
8. Apakah ada metrik evaluasi tambahan yang disarankan?

### Tentang Teknologi
9. Apakah penggunaan **LLM open-source lokal (Ollama)** dapat diterima, atau harus menggunakan pendekatan lain?
10. Apakah MCP (Model Context Protocol) perlu dijelaskan lebih detail di proposal, mengingat ini teknologi yang relatif baru?

---

*Dokumen ini disusun sebagai bahan diskusi awal. Detail teknis dan metodologi akan disesuaikan berdasarkan masukan dari dosen pembimbing.*
