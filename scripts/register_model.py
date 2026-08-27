"""Registrasi GGUF Qwen2.5-3B ke Ollama sebagai 'qwen2.5:3b'.

Menjawab kondisi jaringan yang memblokir storage blob Ollama (R2):
GGUF resmi Qwen diunduh dari HuggingFace, lalu didaftarkan via
`ollama create` sehingga hasilnya setara tag qwen2.5:3b resmi.

Jalankan SETELAH GGUF selesai diunduh:
    python scripts/register_model.py <path.gguf>
"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    gguf = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    if not gguf or not gguf.exists():
        print("Pemakaian: python scripts/register_model.py <path.gguf>")
        sys.exit(1)

    modelfile = ROOT / "scripts" / "Modelfile"
    modelfile.write_text(
        f"FROM {gguf}\nPARAMETER temperature 0\nPARAMETER num_ctx 8192\n",
        encoding="utf-8",
    )
    print(f"Modelfile ditulis: {modelfile}")
    print("Mendaftarkan model sebagai qwen2.5:3b ...")
    r = subprocess.run(["ollama", "create", "qwen2.5:3b", "-f", str(modelfile)],
                       capture_output=True, text=True)
    if r.returncode != 0:
        print("GAGAL:", r.stdout, r.stderr)
        sys.exit(1)
    print(r.stdout.strip()[-500:])
    lst = subprocess.run(["ollama", "list"], capture_output=True, text=True)
    print(lst.stdout)


if __name__ == "__main__":
    main()
