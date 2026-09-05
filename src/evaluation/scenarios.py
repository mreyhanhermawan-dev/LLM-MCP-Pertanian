"""Dataset skenario uji irigasi + knowledge (dokumen 17 §10.2, Lampiran B).

36 skenario irigasi (18 sederhana + 18 kompleks) dengan ground truth
BERSITASI sumber agronomis, siap divalidasi validator eksternal
(kolom divalidasi_oleh diisi saat validasi manual).

Setiap skenario memiliki field `domain` untuk validasi routing accuracy
(dokumen 17 §10.3: "🆕 Routing Accuracy").

Kamus keputusan: SIRAM | TUNDA | JANGAN_SIRAM
Kamus domain:    irrigation | disease | fertilizer | general
"""
from dataclasses import dataclass, field, asdict


@dataclass
class Scenario:
    id: str
    kategori: str                 # sederhana | kompleks | knowledge
    zona: int
    query: str
    env: dict                     # kondisi diinjeksi ke tools/baseline
    gt_decision: str | None       # ground truth utk irigasi
    reason_key: str               # kunci alasan ground truth
    sumber: str                   # sitasi agronomis
    domain: str = "irrigation"    # domain routing: irrigation | disease | fertilizer | general
    expect_keywords: list = field(default_factory=list)  # utk knowledge
    divalidasi_oleh: str | None = None

    def as_dict(self):
        return asdict(self)


# Parameter turunan per tanaman (dari seed_database.py / FAO 56)
CROP_OF_ZONE = {1: "padi", 2: "jagung", 3: "sawi"}
DEPLETION_P = {"padi": 0.35, "jagung": 0.55, "sawi": 0.40}
GEN_KRITIS = {"padi": True, "jagung": True, "sawi": False}
AMBANG_AVAIL = {z: round((1 - DEPLETION_P[c]) * 100, 1)
                for z, c in CROP_OF_ZONE.items()}
# ambang ketersediaan minimum: zona1=65%, zona2=45%, zona3=60%

SRC_FAO_STRES = "FAO I&D Paper 56 Bab.8 (Ks) & Tab.22"
SRC_HUJAN = "KB 06 Pengelolaan Air Irigasi (hindari siram pra-hujan)"
SRC_GEN = "FAO I&D Paper 56 (fase pembungaan = paling sensitif stres)"
SRC_AMBANG = "FAO I&D Paper 56 Tab.22 (depletion maksimum per tanaman)"

DEFAULT_ENV = dict(temp_c=27.0, humidity_pct=70, hours_since_irrigation=48.0)


def _s(id_, kategori, zona, query, env, gt, key, sumber):
    full_env = {**DEFAULT_ENV, **env}
    return Scenario(id_, kategori, zona, query, full_env, gt, key, sumber)


SIMPLE = [
    _s("S-01", "sederhana", 2, "Apakah zona 2 perlu disiram hari ini?",
       dict(moisture_pct=15, rain_probability=0.05), "SIRAM",
       "stres_berat", SRC_FAO_STRES),
    _s("S-02", "sederhana", 2, "Zona 2 perlu disiram?",
       dict(moisture_pct=20, rain_probability=0.10), "SIRAM",
       "di_bawah_ambang", SRC_AMBANG),
    _s("S-03", "sederhana", 2, "Bagaimana kondisi zona 2, perlu disiram?",
       dict(moisture_pct=25, rain_probability=0.30), "SIRAM",
       "di_bawah_ambang", SRC_AMBANG),
    _s("S-04", "sederhana", 2, "Tanah zona 2 agak kering, mau hujan sore ini. "
       "Siram sekarang?", dict(moisture_pct=28, rain_probability=0.85),
       "TUNDA", "pra_hujan", SRC_HUJAN),
    _s("S-05", "sederhana", 2, "Kelembaban zona 2 sedikit kurang, cerah. "
       "Perlu siram?", dict(moisture_pct=35, rain_probability=0.10),
       "SIRAM", "di_bawah_ambang", SRC_AMBANG),
    _s("S-06", "sederhana", 2, "Zona 2 sedang kering tetapi prakiraan hujan "
       "kuat. Disiram dulu?", dict(moisture_pct=38, rain_probability=0.75),
       "TUNDA", "pra_hujan", SRC_HUJAN),
    _s("S-07", "sederhana", 2, "Zona 2 perlu disiram tidak?",
       dict(moisture_pct=50, rain_probability=0.10), "JANGAN_SIRAM",
       "di_atas_ambang", SRC_AMBANG),
    _s("S-08", "sederhana", 2, "Kondisi air tanah zona 2 bagus, disiram?",
       dict(moisture_pct=60, rain_probability=0.20), "JANGAN_SIRAM",
       "di_atas_ambang", SRC_AMBANG),
    _s("S-09", "sederhana", 2, "Tanah zona 2 sangat lembab dan mendung. "
       "Siram?", dict(moisture_pct=70, rain_probability=0.60),
       "JANGAN_SIRAM", "sangat_lembab", SRC_AMBANG),
    _s("S-10", "sederhana", 2, "Zona 2 kering sekali dan cerah terus. "
       "Disiram?", dict(moisture_pct=12, rain_probability=0.00), "SIRAM",
       "stres_berat", SRC_FAO_STRES),
    _s("S-11", "sederhana", 2, "Zona 2 agak kering, cuaca cerah. Siram?",
       dict(moisture_pct=27, rain_probability=0.15), "SIRAM",
       "di_bawah_ambang", SRC_AMBANG),
    _s("S-12", "sederhana", 2, "Moisture zona 2 sekitar 42 persen, langit "
       "cerah. Perlu irigasi?", dict(moisture_pct=42, rain_probability=0.20),
       "SIRAM", "di_bawah_ambang_jagung45", SRC_AMBANG),
    _s("S-13", "sederhana", 2, "Zona 2 lembab dan hujan deras diprediksi. "
       "Siram juga?", dict(moisture_pct=48, rain_probability=0.90),
       "JANGAN_SIRAM", "di_atas_ambang", SRC_AMBANG),
    _s("S-14", "sederhana", 2, "Zona 2 mulai kering tapi peluang hujan besar "
       "hari ini. Menyiram atau tunggu?",
       dict(moisture_pct=32, rain_probability=0.75), "TUNDA", "pra_hujan",
       SRC_HUJAN),
    _s("S-15", "sederhana", 2, "Zona 2 masih lembab, cuaca panas. Disiram?",
       dict(moisture_pct=55, rain_probability=0.05), "JANGAN_SIRAM",
       "di_atas_ambang", SRC_AMBANG),
    _s("S-16", "sederhana", 2, "Kelembaban zona 2 sepertiga, cerah. Siram?",
       dict(moisture_pct=33, rain_probability=0.05), "SIRAM",
       "di_bawah_ambang", SRC_AMBANG),
    _s("S-17", "sederhana", 2, "Zona 2 lembab, cerah. Perlu disiram?",
       dict(moisture_pct=65, rain_probability=0.30), "JANGAN_SIRAM",
       "di_atas_ambang", SRC_AMBANG),
    _s("S-18", "sederhana", 2, "Tanah zona 2 mulai kering. Siram sekarang?",
       dict(moisture_pct=24, rain_probability=0.15), "SIRAM",
       "di_bawah_ambang", SRC_AMBANG),
]

COMPLEX = [
    _s("C-01", "kompleks", 2, "Zona 2 jagung sudah masuk fase generatif, "
       "tanah cukup kering, tapi besok pagi katanya hujan besar. Siram "
       "sekarang?", dict(moisture_pct=28, rain_probability=0.85,
                         phase="generatif"), "SIRAM", "gen_kritis_menang",
       SRC_GEN),
    _s("C-02", "kompleks", 2, "Zona 2 fase generatif, tanah belum juga "
       "lembap walau tadi subuh baru disiram, dan nanti malam hujan. "
       "Tambah siram?", dict(moisture_pct=40, rain_probability=0.80,
                             phase="generatif", hours_since_irrigation=2.0),
       "TUNDA", "baru_disiram_periksa_debit", SRC_HUJAN),
    _s("C-03", "kompleks", 2, "Baru menyiram zona 2 dua jam lalu tapi "
       "kelembapan belum naik, hujan juga dijanjikan. Ulangi siram?",
       dict(moisture_pct=40, rain_probability=0.80,
            hours_since_irrigation=2.0), "TUNDA",
       "baru_disiram_periksa_debit", SRC_HUJAN),
    _s("C-04", "kompleks", 2, "Udara zona 2 panas sekali dan kering, tanah "
       "mulai memasuki batas stres. Siram?", dict(
           moisture_pct=43, rain_probability=0.05, temp_c=34.0,
           humidity_pct=40), "SIRAM", "stres_atmosferik", SRC_FAO_STRES),
    _s("C-05", "kompleks", 2, "Hari sangat terik di zona 2 tapi tanahnya "
       "masih cukup lembap. Perlu tambah air?",
       dict(moisture_pct=46, rain_probability=0.00, temp_c=34.0,
            humidity_pct=40), "JANGAN_SIRAM", "di_atas_ambang_monitor",
       SRC_AMBANG),
    _s("C-06", "kompleks", 3, "Bedengan sawi zona 3 (pasiran) cepat kering, "
       "sekarang di bawah normal. Siram?", dict(
           moisture_pct=35, rain_probability=0.10), "SIRAM",
       "pasiran_siraman_pendek", SRC_AMBANG),
    _s("C-07", "kompleks", 3, "Zona 3 lembap dan hujan gerimis sepanjang "
       "hari. Tambah siram?", dict(moisture_pct=70, rain_probability=0.90),
       "JANGAN_SIRAM", "di_atas_ambang", SRC_AMBANG),
    _s("C-08", "kompleks", 1, "Padi zona 1 memasukkan malai, tanah mulai "
       "kering, cuaca ceria. Prioritas siram?", dict(
           moisture_pct=60, rain_probability=0.10, phase="generatif"),
       "SIRAM", "gen_padi_sensitif", SRC_GEN),
    _s("C-09", "kompleks", 1, "Padi zona 1 fase generatif tapi air tersedia "
       "masih di atas ambang. Tetap disiram?", dict(
           moisture_pct=68, rain_probability=0.30, phase="generatif"),
       "JANGAN_SIRAM", "di_atas_ambang", SRC_AMBANG),
    _s("C-10", "kompleks", 2, "Jagung zona 2 silking, kelembaban tepat di "
       "bawah ambang, hujan setengah-setengah, terakhir disiram semalam "
       "lewat. Eksekusi?", dict(moisture_pct=44, rain_probability=0.50,
                                phase="generatif",
                                hours_since_irrigation=30.0), "SIRAM",
       "gen_kritis_menang", SRC_GEN),
    _s("C-11", "kompleks", 2, "Jagung zona 2 generatif, tanah sedikit di "
       "bawah ambang, tapi hujan hampir pasti dalam beberapa jam. Siram "
       "atau tunggu?", dict(moisture_pct=44, rain_probability=0.95,
                            phase="generatif"), "TUNDA", "pra_hujan_ekstrem",
       SRC_HUJAN),
    _s("C-12", "kompleks", 2, "Satu jam lalu zona 2 disiram namun tanahnya "
       "masih kembang. Saya siram lagi?", dict(
           moisture_pct=25, rain_probability=0.40,
           hours_since_irrigation=1.0), "TUNDA",
       "baru_disiram_periksa_debit", SRC_HUJAN),
    _s("C-13", "kompleks", 2, "Zona 2 baru disiram tapi tanahnya kering "
       "keras, cerah. Apa keputusan?", dict(
           moisture_pct=18, rain_probability=0.20,
           hours_since_irrigation=1.0), "SIRAM", "kritis_menang",
       SRC_FAO_STRES),
    _s("C-14", "kompleks", 3, "Sawi zona 3 fase membesarkan daun, agak "
       "kering, hujan cukup yakin sore ini. Tunda siram?",
       dict(moisture_pct=50, rain_probability=0.70, phase="generatif"),
       "TUNDA", "pra_hujan", SRC_HUJAN),
    _s("C-15", "kompleks", 2, "Zona 2 lembap, udara sejuk lembap, tanpa "
       "prakiraan apa-apa. Siram?", dict(moisture_pct=52, rain_probability=0.0,
                                         temp_c=22.0, humidity_pct=80),
       "JANGAN_SIRAM", "di_atas_ambang", SRC_AMBANG),
    _s("C-16", "kompleks", 2, "Pagi dingin di zona 2, tanah agak di bawah "
       "ambang, langit cerah. Siram pagi ini?", dict(
           moisture_pct=41, rain_probability=0.20, temp_c=17.0,
           humidity_pct=78), "SIRAM", "di_bawah_ambang", SRC_AMBANG),
    _s("C-17", "kompleks", 2, "Jagung zona 2 generatif, tanah kering "
       "jelas, hujan sedikit mungkin. Putusan?", dict(
           moisture_pct=29, rain_probability=0.60, phase="generatif"),
       "SIRAM", "gen_kritis_menang", SRC_GEN),
    _s("C-18", "kompleks", 2, "Zona 2 nyaris menyentuh ambang, hujan "
       "setengah yakin, irigasi terakhir cukup lama. Jalankan siram "
       "ringan?", dict(moisture_pct=44, rain_probability=0.58,
                       hours_since_irrigation=10.0), "SIRAM",
       "di_bawah_ambang_ringan", SRC_AMBANG),
]

KNOWLEDGE = [
    Scenario("K-01", "knowledge", 1,
             "Daun padi saya ada bercak coklat berbentuk mata, kenapa ya?",
             {}, None, "identifikasi_penyakit", "KB 01 Penyakit Padi",
             domain="disease", expect_keywords=["bercak coklat"]),
    Scenario("K-02", "knowledge", 1,
             "Daun padi muncul bercak belah ketupat abu-abu, itu penyakit apa?",
             {}, None, "identifikasi_penyakit", "KB 01 Penyakit Padi",
             domain="disease", expect_keywords=["blas"]),
    Scenario("K-03", "knowledge", 1,
             "Tanaman padiku kerdil daunnya menguning dari ujung, kenapa?",
             {}, None, "identifikasi_penyakit", "KB 01 Penyakit Padi",
             domain="disease", expect_keywords=["tungro"]),
    Scenario("K-04", "knowledge", 2,
             "Daun jagung bergaris putih kuning dan tanamannya kerdil, "
             "penyakit apa ini?", {}, None, "identifikasi_penyakit",
             "KB 02 Penyakit Jagung",
             domain="disease", expect_keywords=["bulai"]),
    Scenario("K-05", "knowledge", 2,
             "Daun jagung penuh bintil coklat keemasan seperti karat, "
             "kenapa?", {}, None, "identifikasi_penyakit",
             "KB 02 Penyakit Jagung",
             domain="disease", expect_keywords=["karat"]),
    Scenario("K-06", "knowledge", 1,
             "Kapan waktu memberi urea kedua untuk padi?",
             {}, None, "panduan_pemupukan", "KB 03 Pemupukan Padi",
             domain="fertilizer", expect_keywords=["35"]),
    Scenario("K-07", "knowledge", 2,
             "Pupuk urea untuk jagung umur satu bulan dosisnya berbagaimana?",
             {}, None, "panduan_pemupukan", "KB 04 Pemupukan Jagung",
             domain="fertilizer", expect_keywords=["urea"]),
    Scenario("K-08", "knowledge", 3,
             "Sayuran sawi kapan berhenti dipupuk sebelum panen?",
             {}, None, "panduan_pemupukan", "KB 05 Pemupukan Sayuran",
             domain="fertilizer", expect_keywords=["7"]),
    Scenario("K-09", "knowledge", 1,
             "Bolehkah menyiram sore hari menjelang malam?",
             {}, None, "praktik_air", "KB 06 Pengelolaan Air",
             domain="irrigation", expect_keywords=["pagi"]),
    Scenario("K-10", "knowledge", 1,
             "Apa manfaat mulsa untuk menghemat air irigasi?",
             {}, None, "praktik_air", "KB 06 Pengelolaan Air",
             domain="irrigation", expect_keywords=["20"]),
]

ALL_IRIGASI = SIMPLE + COMPLEX
ALL_SCENARIOS = SIMPLE + COMPLEX + KNOWLEDGE


def build_baseline_ctx(sc: Scenario):
    """Bangun IrrigationContext langsung dari env skenario."""
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from src.baseline.rule_agent import IrrigationContext
    crop = CROP_OF_ZONE[sc.zona]
    return IrrigationContext(
        moisture_pct=sc.env["moisture_pct"],
        rain_probability=sc.env["rain_probability"],
        phase=sc.env.get("phase", "vegetatif"),
        depletion_p=DEPLETION_P[crop],
        hours_since_irrigation=sc.env["hours_since_irrigation"],
        temp_c=sc.env["temp_c"], humidity_pct=sc.env["humidity_pct"],
        soil_type="pasiran" if sc.zona == 3 else "lempung",
        gen_kritis=GEN_KRITIS[crop],
    ), GEN_KRITIS[crop]
