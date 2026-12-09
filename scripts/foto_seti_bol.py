"""İkinci gerçek fotoğraf setini geliştirme ve test diye ikiye böler.

Set 2026-12-09'da geldi: 9 klasör, plan başına 26-51 HEIC fotoğraf (P1 düz
ve buruşuk, P2-P7 düz, P8 yarı buruşuk). Fotoğraflar depoya girmez.

Bölme içeriğe bakılmadan, yalnız dosya adıyla yapıldı. Her klasörde dosyalar
ad sırasıyla dizilir (telefon numarası çekim sırası), sırayla bir geliştirme
bir test. Böylece çekim sırasında değişen açı, ışık ve zemin iki yarıya da
eşit dağılır. Bedeli: art arda çekilen iki kare birbirine benzeyebilir, test
yarısı geliştirme yarısından tamamen bağımsız değil.

Test yarısına yöntem dondurulana kadar bakılmaz (CVC-FP test bölümündeki
K-005 kuralının aynısı).

Kullanım: uv run python scripts/foto_seti_bol.py FOTO_KLASÖRÜ CIKTI.csv
"""

import csv
import re
import sys
from pathlib import Path

UZANTI = {".heic", ".jpg", ".jpeg"}


def kagit_durumu(klasor: str) -> str:
    k = klasor.lower()
    if "yariburusuk" in k:
        return "yari_burusuk"
    if "burusuk" in k:
        return "burusuk"
    return "duz"


def main() -> None:
    kok, cikti = Path(sys.argv[1]), Path(sys.argv[2])
    satirlar = []
    for klasor in sorted(p for p in kok.iterdir() if p.is_dir()):
        sayfa = re.match(r"P\d", klasor.name).group()
        dosyalar = sorted(
            (p for p in klasor.iterdir() if p.suffix.lower() in UZANTI),
            key=lambda p: (len(p.stem), p.stem),
        )
        for i, p in enumerate(dosyalar):
            satirlar.append(
                {
                    "klasor": klasor.name,
                    "dosya": p.name,
                    "sayfa": sayfa,
                    "kagit": kagit_durumu(klasor.name),
                    "bolum": "gelistirme" if i % 2 == 0 else "test",
                }
            )
    cikti.parent.mkdir(parents=True, exist_ok=True)
    with cikti.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(satirlar[0]))
        w.writeheader()
        w.writerows(satirlar)
    for k in sorted({s["klasor"] for s in satirlar}):
        b = [s["bolum"] for s in satirlar if s["klasor"] == k]
        print(f"{k:15} {b.count('gelistirme'):3} geliştirme {b.count('test'):3} test")
    print("->", cikti)


if __name__ == "__main__":
    main()
