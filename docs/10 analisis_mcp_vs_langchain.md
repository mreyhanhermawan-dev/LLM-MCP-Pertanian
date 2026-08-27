# MCP vs LangChain — Analisis untuk Skripsi Anda

## 1. Apa Itu LangChain?

**LangChain** adalah **framework/library Python** untuk membangun aplikasi berbasis LLM. Dia menyediakan:
- Koneksi ke berbagai LLM (OpenAI, Ollama, Anthropic, dll)
- Tool-calling / function-calling
- Chain (urutan langkah-langkah)
- Agent (LLM yang bisa memilih dan memanggil tools)
- Memory (riwayat percakapan)
- RAG (Retrieval Augmented Generation)

**Intinya:** LangChain = **framework untuk membuat AI Agent** di sisi aplikasi.

---

## 2. Perbedaan Fundamental: MCP vs LangChain

> [!IMPORTANT]
> **MCP dan LangChain BUKAN hal yang saling menggantikan — mereka berada di LAPISAN yang berbeda.**

```
┌──────────────────────────────────────────────────────────┐
│                    ARSITEKTUR AI AGENT                    │
│                                                          │
│   ┌──────────────────────────────────────────────────┐   │
│   │  LAPISAN 3: FRAMEWORK (cara bikin agent)         │   │
│   │                                                  │   │
│   │  → LangChain  ← framework untuk membangun agent  │   │
│   │  → LlamaIndex                                    │   │
│   │  → CrewAI                                        │   │
│   │  → AutoGen                                       │   │
│   │  → Atau: kode Python buatan sendiri              │   │
│   └───────────────────────┬──────────────────────────┘   │
│                           │ agent perlu akses tools       │
│                           ▼                               │
│   ┌──────────────────────────────────────────────────┐   │
│   │  LAPISAN 2: PROTOKOL (cara akses tools)          │   │
│   │                                                  │   │
│   │  → MCP (Model Context Protocol) ← protokol/standar│  │
│   │  → Atau: REST API biasa                          │   │
│   │  → Atau: OpenAI function calling format          │   │
│   │  → Atau: custom JSON-RPC                         │   │
│   └───────────────────────┬──────────────────────────┘   │
│                           │ tools mengakses data          │
│                           ▼                               │
│   ┌──────────────────────────────────────────────────┐   │
│   │  LAPISAN 1: DATA & TOOLS                         │   │
│   │                                                  │   │
│   │  → Sensor data (NASA POWER)                      │   │
│   │  → Forecast model                                │   │
│   │  → Database (SQLite)                             │   │
│   │  → Actuator control                              │   │
│   └──────────────────────────────────────────────────┘   │
└──────────────────────────────────────────────────────────┘
```

### Tabel Perbandingan

| Aspek | MCP | LangChain |
|---|---|---|
| **Apa** | **Protokol/standar** komunikasi | **Framework/library** Python |
| **Lapisan** | Cara agent **mengakses tools** | Cara **membangun agent** |
| **Analogi** | **USB** (standar colokan) | **Laptop** (yang pakai colokan USB) |
| **Fungsi** | Mendefinisikan format request/response antara LLM dan tools | Menyediakan kode siap pakai untuk bikin agent, chain, memory, dll |
| **Bisa berdiri sendiri?** | Ya — MCP server bisa diakses oleh agent manapun | Ya — LangChain bisa pakai tools tanpa MCP |
| **Saling butuh?** | Tidak wajib | Tidak wajib |
| **Bisa digabung?** | ✅ Ya — LangChain bisa jadi client yang mengakses MCP server | ✅ Ya |

---

## 3. Tiga Kemungkinan Arsitektur

### Opsi A: MCP Saja (Tanpa LangChain) ← Arsitektur Anda Sekarang

```
AI Agent (kode Python buatan sendiri)
  ├── LLM (via Ollama)
  ├── MCP Client → MCP Server → Tools
  └── Logic loop (buatan sendiri)
```

**Kelebihan:**
- Anda **benar-benar memahami** setiap komponen (karena bikin sendiri)
- MCP adalah **standar terbuka** — ini yang jadi novelty skripsi
- Tidak ada "black box" dari framework

**Kekurangan:**
- Harus bikin agent loop sendiri (observe → think → act → repeat)
- Harus handle parsing LLM output sendiri
- Lebih banyak kode yang ditulis manual

---

### Opsi B: LangChain Saja (Tanpa MCP)

```
AI Agent (LangChain)
  ├── LLM (via LangChain's Ollama integration)
  ├── Tools (LangChain @tool decorator) → langsung akses data
  └── AgentExecutor (otomatis dari LangChain)
```

**Kelebihan:**
- **Lebih cepat develop** — LangChain sudah sediakan agent framework
- Tool-calling sudah built-in (tidak perlu bikin protocol sendiri)
- Banyak tutorial dan dokumentasi

**Kekurangan:**
- ❌ **Tidak ada MCP** — novelty skripsi hilang. LangChain agent + tools itu sudah SANGAT UMUM
- LangChain = "black box" — Anda pakai framework orang, bukan bikin arsitektur sendiri
- Penguji bisa bilang: *"Anda cuma pakai library, mana kontribusinya?"*
- LangChain sering berubah API (breaking changes) — bisa bikin frustrasi

---

### Opsi C: LangChain + MCP (Gabungan) ← Paling Kuat Secara Teknis

```
AI Agent (LangChain sebagai framework)
  ├── LLM (via LangChain's Ollama integration)  
  ├── MCP Client (via langchain-mcp-adapters) → MCP Server → Tools
  └── AgentExecutor / LangGraph (workflow dari LangChain)
```

**Kelebihan:**
- **Dua teknologi trending** digabungkan
- LangChain mempercepat development agent
- MCP tetap jadi novelty (protokol standar untuk tool access)
- Ada library resmi: `langchain-mcp-adapters` yang menjembatani keduanya

**Kekurangan:**
- Lebih kompleks (2 teknologi yang harus dipahami)
- Bisa dikritik: *"Kenapa pakai LangChain kalau bisa langsung MCP?"*
- Dependency lebih banyak

---

## 4. Dampak ke Skripsi Jika Ganti ke LangChain (Saja)

### 🔴 Yang Hilang

| Aspek | Dengan MCP | Tanpa MCP (LangChain saja) |
|---|---|---|
| **Novelty** | MCP masih jarang di skripsi Indonesia | LangChain agent sudah banyak dibahas |
| **Judul** | "...dengan Model Context Protocol..." → unik | "...dengan LangChain..." → biasa |
| **Kontribusi arsitektur** | Anda propose arsitektur MCP untuk pertanian | Anda pakai framework existing |
| **Pertanyaan sidang** | "Apa itu MCP?" → Anda jelaskan standar baru | "Kenapa LangChain?" → sulit dijawab unik |
| **Diferensiasi** | Sedikit yang implementasi MCP di Indonesia | Banyak skripsi pakai LangChain |

### 🟡 Yang Berubah

- **Judul** harus berubah:
  > *"Rancang Bangun AI Agent Berbasis LLM ~~dengan Model Context Protocol~~ Menggunakan LangChain Framework untuk Sistem Rekomendasi Irigasi Cerdas"*
  
  Ini **jauh lebih generik** dan kurang menarik.

- **Rumusan masalah** berubah — tidak lagi tentang "bagaimana MCP mengkoordinasikan tools" tapi "bagaimana LangChain membangun agent"

- **Bab tinjauan pustaka** harus menulis tentang LangChain (yang sudah banyak dibahas) alih-alih MCP (yang masih fresh)

---

## 5. Kapan LangChain Tepat Digunakan?

LangChain tepat jika:
- Anda membuat **produk/aplikasi** (bukan riset arsitektur)
- Anda butuh **cepat jadi** dan tidak peduli novelty
- Fokus skripsi bukan pada **protokol komunikasi** tapi pada **hasil/output agent**
- Anda ingin fitur tambahan seperti RAG, memory, multi-agent

LangChain **TIDAK tepat** jika:
- Anda ingin **kontribusi arsitektural** (yang Anda propose sekarang)
- Anda ingin skripsi yang **berbeda dari yang sudah ada**
- Anda ingin menunjukkan pemahaman **mendalam** tentang bagaimana agent bekerja (bukan sekadar pakai framework)

---

## 6. Analogi Sederhana

```
Situasi: Anda mau bikin rumah untuk skripsi arsitektur.

MCP = Anda MERANCANG sistem plumbing (pipa air) sendiri
      → Kontribusi: standar plumbing baru yang bisa dipakai orang lain
      → Penguji: "Menarik, ini standar baru"

LangChain = Anda MEMAKAI rumah prefab (tinggal rakit)
            → Kontribusi: "Saya rakit rumah prefab untuk petani"
            → Penguji: "Oke, tapi mana kontribusi teknis Anda?"

MCP + LangChain = Anda pakai rumah prefab TAPI dengan sistem plumbing custom
                  → Kontribusi: standar plumbing + implementasi nyata
                  → Penguji: "Bagus, tapi apa perlu keduanya?"
```

---

## 7. Rekomendasi

### Tetap Pakai MCP (Arsitektur Sekarang) ⭐⭐⭐⭐⭐

**Alasan:**
1. **Novelty paling kuat** — MCP masih sangat baru dan jarang di skripsi Indonesia
2. **Kontribusi jelas** — Anda propose arsitektur, bukan sekadar pakai framework
3. **Judul sudah matang** dan sudah melalui 9 dokumen iterasi
4. **MCP Python SDK** (`mcp` library) sudah cukup mudah dipakai — Anda tidak perlu LangChain untuk mempermudah

### Pertimbangkan LangChain + MCP Hanya Jika:
- Anda kesulitan membuat agent loop sendiri (LangChain bisa bantu di sisi agent)
- Dosen menyarankan penggunaan framework yang sudah established

### Jangan Ganti ke LangChain Saja:
- Novelty hilang
- Judul jadi generik
- Kontribusi melemah

---

## Kesimpulan

> **LangChain dan MCP bukan pengganti satu sama lain.**
> - LangChain = **cara bikin agent** (framework)
> - MCP = **cara agent berkomunikasi dengan tools** (protokol)
> 
> Mengganti MCP dengan LangChain seperti mengganti **standar colokan USB** dengan **merek laptop** — mereka bukan hal yang sama.
>
> **Untuk skripsi Anda, MCP adalah kekuatan utama. Jangan dibuang.**
