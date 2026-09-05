# Diagram Arsitektur Multi-Agent Parent Graph

Diagram ini diekspor secara otomatis dari struktur compiled `StateGraph` sistem Multi-Agent Pertanian Cerdas (Dokumen 17).

## 📊 Visualisasi Alur Parent Graph (Mermaid)

```mermaid
---
config:
  flowchart:
    curve: linear
---
graph TD;
	__start__([<p>__start__</p>]):::first
	router(router)
	irrigation(irrigation)
	disease(disease)
	fertilizer(fertilizer)
	general(general)
	human_review(human_review)
	act(act)
	__end__([<p>__end__</p>]):::last
	__start__ --> router;
	disease --> human_review;
	fertilizer --> human_review;
	general --> human_review;
	human_review --> act;
	irrigation --> human_review;
	router -.-> disease;
	router -.-> fertilizer;
	router -.-> general;
	router -.-> irrigation;
	act --> __end__;
	classDef default fill:#f2f0ff,line-height:1.2
	classDef first fill-opacity:0
	classDef last fill:#bfb6fc

```

## 🔍 Penjelasan Komponen Alur (Bab 3 Skripsi)

| Node | Tipe | Peran & Tanggung Jawab |
|---|---|---|
| `__start__` | Entry | Menerima query awal petani dan menginisialisasi `AgentState`. |
| `router` | Supervisor | Klasifikasi hybrid (keyword-first 0ms, fallback LLM jika ambigu). |
| `irrigation` | Specialist Sub-graph | Menganalisis kebutuhan air tanah (FAO 56 Water Balance, cuaca, prediksi hujan). |
| `disease` | Specialist Sub-graph | Diagnosis penyakit & hama tanaman berbasis knowledge base. |
| `fertilizer` | Specialist Sub-graph | Rekomendasi dosis dan waktu pemupukan berimbang spesifik fase tanaman. |
| `general` | Fallback Sub-graph | Menangani pertanyaan umum atau bertindak sebagai fallback saat spesialis gagal. |
| `human_review` | HITL Interrupt | Menghentikan alur sementara (pause) untuk meminta validasi atau revisi petani. |
| `act` | Action Executor | Menjalankan aksi fisik simulasi (misal menyalakan pompa irigasi) jika disetujui. |
| `__end__` | Terminal | Mengembalikan output akhir dan rekaman latensi ke antarmuka pengguna. |
