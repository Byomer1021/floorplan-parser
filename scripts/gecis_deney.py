"""Geçiş kenarları geliştirme planlarında (kararlar K-009 ek, olcumler §24).

Varsayılan akış (pencere çubuğu ve geçiş açık), 62 dolu duvarlı geliştirme
planı. Bütün ölçüler ``degerlendir.py`` ile aynı (``plan_puani``, kenar ölçüsü
yalnız kapı kenarları). Ek sütunlar: bulunan geçiş sayısı ve bunlardan iki
ucu da cevaptaki odalarla eşleşenlerin cevapta bir kapı kenarına (o iki oda
arasında) denk gelip gelmediği. CVC-FP cevabında kapısız açıklık kenar
değil, bu yüzden denk gelmeyen geçiş yanlış değil, yalnız doğrulanamaz.

Kullanım: uv run python scripts/gecis_deney.py [--is 2]
"""

import argparse
import csv
import time
from multiprocessing import Pool
from pathlib import Path

from foto_deney import dolu_planlar

from floorplan_parser.akis import plani_coz
from floorplan_parser.cvcfp import maske, yukle
from floorplan_parser.degerlendirme import bolge_eslesmeleri, cevap_kenarlari, plan_puani
from floorplan_parser.oda import DIS

SONUC = Path(__file__).resolve().parents[1] / "results"


def is_yap(o) -> dict:
    g, c = yukle(o)
    t0 = time.perf_counter()
    s = plani_coz(g)
    sure = round(time.perf_counter() - t0, 2)
    oda_c = c.sinif("Room")
    oda_es = {
        e: oda_c[j].id for e, j, _ in bolge_eslesmeleri(s.oda_etiket, [n.noktalar for n in oda_c])
    }
    cevap_ciftleri = set(cevap_kenarlari(c).values())
    gecis = [(u, v) for u, v, d in s.graf.edges(data=True) if "gecis" in d and DIS not in (u, v)]
    eslesen = [(u, v) for u, v in gecis if u in oda_es and v in oda_es]
    cevapta = sum(frozenset((oda_es[u], oda_es[v])) in cevap_ciftleri for u, v in eslesen)
    return {
        "ad": o.ad,
        **plan_puani(s, c, maske(c, "Wall")),
        "gecis": len(gecis),
        "gecis_eslesen": len(eslesen),
        "gecis_cevapta": cevapta,
        "sure_s": sure,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--is", dest="isci", type=int, default=2)
    a = ap.parse_args()
    with Pool(a.isci) as havuz:
        satirlar = havuz.map(is_yap, dolu_planlar())
    yol = SONUC / "gecis_gelistirme.csv"
    with yol.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(satirlar[0]))
        w.writeheader()
        w.writerows(satirlar)
    toplam = {k: sum(s[k] for s in satirlar) for k in ("gecis", "gecis_eslesen", "gecis_cevapta")}
    print(len(satirlar), "plan ->", yol)
    print(
        f"geçiş {toplam['gecis']}, iki ucu eşleşen {toplam['gecis_eslesen']}, "
        f"cevapta kapı kenarına denk {toplam['gecis_cevapta']}"
    )


if __name__ == "__main__":
    main()
