#!/usr/bin/env python3
"""Descarcă modurile din moduri.txt în folderul dat.

Rulare: python3 descarca.py moduri.txt mods
Fișierele marcate cu TLAUNCHER se sar (vin din launcherul TLauncher).
"""
import pathlib
import sys
import urllib.parse
import urllib.request

UA = {"User-Agent": "Mozilla/5.0 (modpack-builder)"}


def main() -> int:
    if len(sys.argv) != 3:
        print("folosire: descarca.py <moduri.txt> <folder>")
        return 2
    lista = pathlib.Path(sys.argv[1])
    out = pathlib.Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)

    erori = []
    sarite = []
    for raw in lista.read_text(encoding="utf-8").splitlines():
        linie = raw.strip()
        if not linie or linie.startswith("#"):
            continue
        if "|" not in linie:
            erori.append(f"linie invalida: {linie}")
            continue
        nume, url = (x.strip() for x in linie.split("|", 1))
        if url.upper() == "TLAUNCHER":
            sarite.append(nume)
            print(f"SARIT (TLauncher): {nume}")
            continue
        dest = out / nume
        if dest.exists() and dest.stat().st_size > 1000:
            print(f"exista deja: {nume} ({dest.stat().st_size} B)")
            continue
        url = urllib.parse.quote(url, safe=":/%[]?=&+")
        print(f"descarc: {nume} ...", flush=True)
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=120) as r, open(dest, "wb") as f:
                while True:
                    b = r.read(1 << 20)
                    if not b:
                        break
                    f.write(b)
        except Exception as e:  # noqa: BLE001
            erori.append(f"{nume}: {e}  ({url})")
            if dest.exists():
                dest.unlink()
            continue
        with open(dest, "rb") as f:
            magic = f.read(2)
        if magic != b"PK":
            erori.append(f"{nume}: nu e jar/zip valid (magic {magic!r})")
            dest.unlink()
            continue
        print(f"  ok {dest.stat().st_size} B")

    print("\n=== REZUMAT ===")
    print(f"descarcate in {out}: {len(list(out.glob('*.jar')))}")
    if sarite:
        print(f"sarite (TLauncher): {', '.join(sarite)}")
    if erori:
        print("EROARE la:")
        for e in erori:
            print("  -", e)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
