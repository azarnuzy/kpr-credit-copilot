"""CLI: python -m generator --seed 42 [--scan]"""

import argparse

from .build import generate


def main() -> None:
    parser = argparse.ArgumentParser(description="Buat 30 Berkas Pengajuan KPR sintetis.")
    parser.add_argument("--seed", type=int, default=42, help="Seed angka acak (default 42).")
    parser.add_argument(
        "--out", default=None, help="Folder keluaran (default: data/, atau data/scan/ dengan --scan)."
    )
    parser.add_argument("--scan", action="store_true", help="Buat PDF tiruan hasil scan.")
    args = parser.parse_args()

    hasil = generate(seed=args.seed, out_dir=args.out, scan=args.scan)
    print(f"Selesai: {len(hasil)} berkas, seed={args.seed}")
    for row in hasil:
        temuan = ", ".join(row["temuan"]) if row["temuan"] else "-"
        print(f"{row['id']}  {row['rekomendasi']:<12}  {temuan:<40}  {row['judul']}")


if __name__ == "__main__":
    main()
