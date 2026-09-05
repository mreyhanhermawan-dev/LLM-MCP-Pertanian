🔧 Saran 1: Strategi Migrasi ke Multi-Agent
Karena kode single-agent sudah berfungsi, migrasi sebaiknya dilakukan secara incremental (bukan rewrite total):

Langkah migrasi yang direkomendasikan:

Tahap 1: Refactor state.py
   └─ Tambahkan field baru: routed_to, routing_method, routing_confidence, agent_trace
   └─ Field lama tetap dipertahankan (backward compatible)
Tahap 2: Ekstrak Router Agent dari classify node
   └─ Pindahkan logika keyword dari nodes.py → agent/router/keywords.py
   └─ Buat agent/router/node.py (keyword + LLM fallback)
   └─ Test router secara independen
Tahap 3: Buat subgraph_factory.py
   └─ Ekstrak pola gather → tools → analyze dari nodes.py saat ini
   └─ Jadikan factory function yang parameterized (tools, prompts)
Tahap 4: Buat 4 specialist sub-graphs
   └─ Gunakan factory + prompt spesifik per domain
   └─ Test per sub-graph secara independen
Tahap 5: Assemble parent graph
   └─ Refactor graph.py → parent_graph.py
   └─ Wiring: router → conditional → specialists → human_review → act
Tahap 6: Update API & Frontend
   └─ Tambah field routed_to di response API
   └─ Tampilkan indikator agent di frontend
TIP

Kunci sukses: Jangan hapus kode lama sebelum kode baru lolos test. Simpan graph.py lama sebagai backup sampai parent_graph.py terbukti berfungsi.

lakukan ini