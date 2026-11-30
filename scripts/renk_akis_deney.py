"""Renk adımı akışta (kararlar K-015, olcumler §26).

``renk_deney`` ile aynı 8 geliştirme planı ve aynı dolgular (yok, pastel,
orta, ahşap). İki kip:

- ``tarama``: renkli sayfa, ``renk.renk_uygula`` (açık) ya da düz gri
  (kapalı), sonra ``akis.plani_coz``.
- ``foto``: renkli sayfanın 25 derece eğimli sentetik fotoğrafı (her kanal
  ``foto_benzetim.foto_uret`` ile aynı tohumla, geometri ve ışık aynı), kâğıt
  otomatik bulunur, ``foto.fotograftan_coz`` (renkli fotoğraf verilirse
  açık).

"yok" dolgusunda (gri plan) açık ve kapalı birebir aynı olmalı.

Kullanım: uv run python scripts/renk_akis_deney.py [--is 2]
"""

import argparse
import csv
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np
from olcek_deney import tablo
from renk_deney import PLANLAR, RENKLER, boya

from floorplan_parser.akis import plani_coz
from floorplan_parser.cvcfp import maske, ornekler, yukle
from floorplan_parser.degerlendirme import plan_puani
from floorplan_parser.foto import fotograftan_coz, homografi_uygula, kagit_bul
from floorplan_parser.foto_benzetim import FotoAyar, cevap_tasi, foto_uret
from floorplan_parser.renk import renk_uygula

SONUC = Path(__file__).resolve().parents[1] / "results" / "renk"


def renkli_foto(rgb: np.ndarray, ayar: FotoAyar):
    """Her kanal aynı tohumla: aynı homografi, ışık ve gürültü."""
    kanallar = [foto_uret(np.ascontiguousarray(rgb[..., i]), ayar) for i in range(3)]
    return np.stack([k.goruntu for k in kanallar], 2), kanallar[0]


def is_yap(gorev: tuple) -> list[dict]:
    ad, dolgu = gorev
    o = next(o for o in ornekler(bolum="gelistirme") if o.ad == ad)
    g, c = yukle(o)
    cevap_duvar = maske(c, "Wall")
    rgb = np.repeat(g[..., None], 3, 2) if dolgu == "yok" else boya(g, c, dolgu, 1)
    gri = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    out = []
    for acik in (False, True):
        sayfa = renk_uygula(gri, rgb)[0] if acik else gri
        s = plani_coz(sayfa)
        out.append(
            {
                "ad": ad,
                "dolgu": dolgu,
                "kip": "tarama",
                "renk": int(acik),
                **plan_puani(s, c, cevap_duvar),
            }
        )
    foto_rgb, f = renkli_foto(rgb, FotoAyar(egim=25, tohum=PLANLAR.index(ad) + 1))
    foto_gri = cv2.cvtColor(foto_rgb, cv2.COLOR_RGB2GRAY)
    kose = kagit_bul(foto_gri)
    for acik in (False, True):
        if kose is None:
            out.append({"ad": ad, "dolgu": dolgu, "kip": "foto", "renk": int(acik), "kagit": 0})
            continue
        s, sayfa, hom, _, _, _ = fotograftan_coz(foto_gri, kose, renkli=foto_rgb if acik else None)
        ct = cevap_tasi(c, lambda p, hom=hom: homografi_uygula(hom, f.tasi(p)), sayfa.shape[::-1])
        out.append(
            {
                "ad": ad,
                "dolgu": dolgu,
                "kip": "foto",
                "renk": int(acik),
                "kagit": 1,
                **plan_puani(s, ct, maske(ct, "Wall")),
            }
        )
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--is", dest="isci", type=int, default=2)
    a = ap.parse_args()
    gorevler = [(ad, d) for ad in PLANLAR for d in ["yok", *RENKLER]]
    with Pool(a.isci) as havuz:
        satirlar = [r for rs in havuz.imap_unordered(is_yap, gorevler) for r in rs]
    SONUC.mkdir(parents=True, exist_ok=True)
    with (SONUC / "renk_akis.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=list(dict.fromkeys(k for s in satirlar for k in s)))
        w.writeheader()
        w.writerows(sorted(satirlar, key=lambda s: (s["kip"], s["dolgu"], s["renk"], s["ad"])))
    for kip in ("tarama", "foto"):
        r = [
            dict(s, anahtar=f"{s['dolgu']}/{'acik' if s['renk'] else 'kapali'}")
            for s in satirlar
            if s["kip"] == kip and "kapi_dogru" in s
        ]
        print(f"\nkip: {kip}")
        tablo(
            [dict(s, sure_s=0.0) for s in sorted(r, key=lambda s: (s["dolgu"], s["renk"]))],
            "anahtar",
        )


if __name__ == "__main__":
    main()
