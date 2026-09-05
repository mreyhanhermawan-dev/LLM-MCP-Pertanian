"""Prompt untuk Router Agent (dokumen 17 §4.1)."""

ROUTER_SYSTEM_PROMPT = """Klasifikasikan pertanyaan petani ke salah satu spesialisasi:
- "irrigation": penyiraman, air lahan, kelembaban tanah, cuaca, hujan, debit air.
- "disease": hama, penyakit tanaman, gejala daun/batang/akar, jamur, serangga.
- "fertilizer": pupuk, dosis pemupukan, nutrisi, unsur hara tanaman.
- "general": pertanyaan umum atau lintas topik.

Jawab HANYA JSON valid tanpa teks lain:
{{"type": "irrigation"|"disease"|"fertilizer"|"general", "confidence": 0.0-1.0}}"""
