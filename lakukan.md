## ⚡ Saran 3: Perhatikan Latensi Model 3B

Setiap LLM call di CPU-only memakan **5–15 detik**. Multi-agent menambah call:

```
Single-agent:  classify(1) + gather(1-5) + analyze(1) = 3-7 calls
Multi-agent:   router(0-1) + gather(1-5) + analyze(1) = 2-7 calls
```

### Optimasi yang bisa dilakukan:
1. **Router keyword-first** — jika keyword match, skip LLM sepenuhnya (0 detik vs 5-15 detik)
2. **Prompt yang lebih pendek** — domain-specific prompt lebih efisien karena LLM tidak perlu memproses instruksi domain lain
3. **`num_ctx` yang tepat** — saat ini set 8192; jika prompt specialist lebih pendek, bisa turunkan per-agent untuk speed
4. **Catat latensi per komponen** — gunakan `tracer.py` yang sudah ada, perluas untuk mencatat latensi router, gather, analyze secara terpisah

---