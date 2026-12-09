"""Ölçek: plan farklı ölçekte çizilirse akış ne kadar bozuluyor (olcumler §20)?

Geliştirme bölümünün 62 dolu duvarlı planı (``foto_deney`` ile aynı) ``s``
katına küçültülür ya da büyütülür, cevap da aynı oranda. Akışın piksel
eşikleri (duvar çekirdeği 13, kapı yarıçapı en az 75, oda alanı en az 5000
...) CVC-FP ölçeğine göre. Test bölümüne dokunulmaz (kararlar K-005).

``--katman``: ``olcek.olcekli_coz`` (K-014: duvar kalınlığı, kapıyla
doğrulama, az kapıda yarı boyutta yoklama), cevap aynı çarpanla taşınır.
``s = 1``'de 62 planın 60'ı katmansız koşuyla birebir aynı.

Kullanım: uv run python scripts/olcek_deney.py [--olcek 0.5,0.7,1,1.6] [--is 2] [--katman]
"""

import argparse
import csv
import time
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np
from foto_deney import dolu_planlar

import floorplan_parser.olcek as olcek_modul
from floorplan_parser.akis import plani_coz
from floorplan_parser.cvcfp import maske, yukle
from floorplan_parser.degerlendirme import plan_puani
from floorplan_parser.foto_benzetim import cevap_tasi
from floorplan_parser.olcek import olcekli_coz

SONUC = Path(__file__).resolve().parents[1] / "results" / "olcek"
OLCEKLER = [0.5, 0.6, 0.7, 0.85, 1.0, 1.25, 1.6]


def olcekle(g: np.ndarray, s: float) -> np.ndarray:
    if s == 1:
        return g
    yontem = cv2.INTER_AREA if s < 1 else cv2.INTER_CUBIC
    return cv2.resize(g, None, fx=s, fy=s, interpolation=yontem)


def is_yap(gorev: tuple) -> dict:
    o, s, katman, nicelik = gorev
    if nicelik is not None:
        olcek_modul.KAPI_NICELIK = nicelik  # işçi ayrı süreç, burada kurulur
    g, c = yukle(o)
    gs = olcekle(g, s)
    t0 = time.perf_counter()
    ek = {}
    f = 1.0
    if katman:
        sonuc, gs, ol = olcekli_coz(gs, plani_coz)
        f = ol.carpan
        ek = {
            "kalinlik": round(ol.kalinlik or float("nan"), 2),
            "kapi_olcegi": round(ol.kapi, 4) if ol.kapi is not None else "",
            "carpan": round(f, 4),
        }
    else:
        sonuc = plani_coz(gs)
    sure = round(time.perf_counter() - t0, 2)
    k = s * f
    # Cevap ölçeklenmiş sayfanın boyutunda (resize boyutu yuvarlar).
    cs = c if k == 1 else cevap_tasi(c, lambda p: p * k, gs.shape[::-1])
    return {
        "ad": o.ad,
        "olcek": s,
        **ek,
        **plan_puani(sonuc, cs, maske(cs, "Wall")),
        "sure_s": sure,
    }


def f1(d: int, fz: int, e: int) -> float:
    k, duy = d / max(d + fz, 1), d / max(d + e, 1)
    return 2 * k * duy / max(k + duy, 1e-9)


def tablo(satirlar: list[dict], anahtar: str) -> None:
    print(
        f"{anahtar:8} {'n':>3} {'duvar':>6} {'kapı':>6} {'pencere':>7} {'oda':>6} {'kenar':>6} {'süre':>5}"
    )
    for k in dict.fromkeys(s[anahtar] for s in satirlar):
        r = [s for s in satirlar if s[anahtar] == k]
        kapi, pencere, oda, kenar = (
            f1(*(sum(s[f"{t}_{x}"] for s in r) for x in ("dogru", "fazla", "eksik")))
            for t in ("kapi", "pencere", "oda", "kenar")
        )
        duvar = np.mean([s["duvar_maske_iou"] for s in r])
        sure = np.median([s["sure_s"] for s in r])
        print(
            f"{k!s:8} {len(r):3} {duvar:6.3f} {kapi:6.3f} {pencere:7.3f} {oda:6.3f} {kenar:6.3f}"
            f" {sure:5.1f}",
            flush=True,
        )


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--olcek", default=",".join(map(str, OLCEKLER)))
    ap.add_argument(
        "--is", dest="isci", type=int, default=2, help="bellek: büyük ölçekte iş başına 1-2 GB"
    )
    ap.add_argument("--plan", type=int, default=0, help="ilk N plan (0: hepsi)")
    ap.add_argument("--katman", action="store_true", help="önce ölçek normalleştirme (K-014)")
    ap.add_argument(
        "--kapi-nicelik", type=float, default=None, help="olcek.KAPI_NICELIK deneme değeri"
    )
    ap.add_argument("--cikti", default="", help="results/olcek altında CSV adı")
    a = ap.parse_args()
    olcekler = [float(x) for x in a.olcek.split(",")]
    planlar = dolu_planlar()
    if a.plan:
        planlar = planlar[: a.plan]
    # Büyük ölçekler önce: bellek en çok onlarda, sonda tek başına kalmasınlar.
    gorevler = [
        (o, s, a.katman, a.kapi_nicelik) for s in sorted(olcekler, reverse=True) for o in planlar
    ]
    t0 = time.perf_counter()
    satirlar = []
    with Pool(a.isci) as havuz:
        for n, r in enumerate(havuz.imap_unordered(is_yap, gorevler), 1):
            satirlar.append(r)
            if n % 20 == 0:
                print(f"{n}/{len(gorevler)} {time.perf_counter() - t0:.0f} s", flush=True)
    SONUC.mkdir(parents=True, exist_ok=True)
    ad = a.cikti or ("olcek_katman.csv" if a.katman else "olcek_deney.csv")
    with (SONUC / ad).open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for s in satirlar for k in s)))
        w.writeheader()
        w.writerows(sorted(satirlar, key=lambda s: (s["olcek"], s["ad"])))
    print(f"\n{len(planlar)} plan, {time.perf_counter() - t0:.0f} s\n")
    tablo(sorted(satirlar, key=lambda s: s["olcek"]), "olcek")


if __name__ == "__main__":
    main()
