"""Duvar stili: taralı ve çift çizgili planlarda akış (kararlar K-011, olcumler §22).

Geliştirme bölümünün dolu olmayan planları: image (taralı), p (çift çizgi),
sayi (küçük taramalar, konturlu ve yarı dolu), I-II'de içi boş olan
(cevap dolgusu 0.8'in altında). Test bölümüne dokunulmaz (kararlar K-005).

Bu gruplarda çizim ölçeği de farklı (kapı ortancası I-II 102, image 197, p
152, sayi 67 piksel, olcumler §3). Stil ölçekten ayrı ölçülsün diye:

- ``kahin``: plan cevaptaki kapıların uzun kenar ortancasına göre I-II
  ölçeğine getirilir (102 piksel). Yalnız stilin etkisi.
- ``a4``: plan A4 300 dpi sayfaya sığdırılır (uzun kenar 3508), basılı
  planın taranmış ya da düzeltilmiş hâli gibi.
- ``a4_katman``: ``a4`` ve ölçek katmanı (K-014), uygulamadaki gibi.
- ``foto``: plan A4 sayfaya sığdırılıp 25 derece eğimli sentetik fotoğrafı
  çekilir (``foto_benzetim``), kâğıt otomatik bulunur, uygulamadaki
  ``foto.fotograftan_coz`` (ölçek katmanı açık).

``--doldur``: önce ``stil.duvar_doldur``. ``foto`` kipinde uygulamadaki gibi
boyandıysa ölçek katmanı atlanır, öteki kiplerde atlanmaz (ölçüm için).

Cevap aynı çarpanla taşınır. ``--dolu``: 62 dolu duvarlı plan (bozmama
kontrolü, ``kahin`` yerine özgün ölçek).

Kullanım: uv run python scripts/stil_deney.py [--kip kahin,a4,a4_katman] [--is 2] [--dolu]
"""

import argparse
import csv
import time
import zlib
from multiprocessing import Pool
from pathlib import Path

import cv2
import numpy as np
from foto_deney import dolu_planlar
from olcek_deney import tablo

from floorplan_parser.akis import plani_coz
from floorplan_parser.cvcfp import maske, ornekler, yukle
from floorplan_parser.degerlendirme import plan_puani
from floorplan_parser.foto import fotograftan_coz, homografi_uygula, kagit_bul
from floorplan_parser.foto_benzetim import FotoAyar, cevap_tasi, foto_uret
from floorplan_parser.olcek import olcekle, olcekli_coz
from floorplan_parser.onisleme import ikile
from floorplan_parser.stil import duvar_doldur

SONUC = Path(__file__).resolve().parents[1] / "results" / "stil"
KAPI_I_II = 102.0  # I-II'de kapı uzun kenarı ortancası (olcumler §3)
A4_UZUN, A4_KISA = 3508, 2480


def stil_planlari() -> list:
    """Dolu olmayan geliştirme planları (grup, ad sırasıyla)."""
    out = []
    for o in ornekler(bolum="gelistirme"):
        if o.grup == "I-II":
            g, c = yukle(o)
            if float((ikile(g)[maske(c, "Wall") > 0] > 0).mean()) >= 0.8:
                continue
        out.append(o)
    return sorted(out, key=lambda o: (o.grup, o.ad))


def grup_adi(o, dolu: bool) -> str:
    if o.grup == "I-II":
        return "I-II dolu" if dolu else "I-II bos"
    return o.grup


def kapi_boyu(c) -> float | None:
    boy = [max(cv2.minAreaRect(np.asarray(n.noktalar, np.float32))[1]) for n in c.sinif("Door")]
    return float(np.median(boy)) if boy else None


def foto_is(o, doldur: bool) -> dict:
    """Plan A4 sayfaya sığdırılır, 25 derece eğimli sentetik fotoğrafı çekilir,
    kâğıt otomatik bulunur, uygulamadaki gibi ``fotograftan_coz`` (ölçek
    katmanı açık, ``doldur`` ise stil adımı da)."""
    g, c = yukle(o)
    h, w = g.shape
    kisa, uzun = (A4_KISA, A4_UZUN) if h >= w else (A4_UZUN, A4_KISA)
    f = min(kisa / w, uzun / h)
    p = olcekle(g, f)
    sayfa = np.full((uzun, kisa), 255, np.uint8)
    y0, x0 = (uzun - p.shape[0]) // 2, (kisa - p.shape[1]) // 2
    sayfa[y0 : y0 + p.shape[0], x0 : x0 + p.shape[1]] = p
    foto = foto_uret(sayfa, FotoAyar(egim=25, tohum=zlib.crc32(o.ad.encode())))
    satir = {"ad": o.ad, "grup": grup_adi(o, False), "kip": "foto", "carpan": round(f, 4)}
    kose = kagit_bul(foto.goruntu)
    if kose is None:
        return {**satir, "kagit": 0}
    t0 = time.perf_counter()
    s, duz, hom, ol, st, _ = fotograftan_coz(foto.goruntu, kose, olcek=True, stil=doldur)
    sure = round(time.perf_counter() - t0, 2)

    def tasi(q):
        q = np.asarray(q, np.float64) * f + [x0, y0]
        return homografi_uygula(hom, foto.tasi(q))

    cs = cevap_tasi(c, tasi, duz.shape[::-1], sik=True)
    ek = {"kagit": 1, "katman_carpani": None if ol is None else round(ol.carpan, 4)}
    if st is not None:
        ek["stil"] = st.ad
    return {**satir, **ek, **plan_puani(s, cs, maske(cs, "Wall")), "sure_s": sure}


def is_yap(gorev: tuple) -> dict:
    o, kip, dolu, doldur = gorev
    if kip == "foto":
        return foto_is(o, doldur)
    g, c = yukle(o)
    if dolu:
        f = 1.0
    elif kip == "kahin":
        k = kapi_boyu(c)
        f = KAPI_I_II / k if k else 1.0
    else:
        f = A4_UZUN / max(g.shape)
    gs = olcekle(g, f)
    t0 = time.perf_counter()
    ek = {}
    if doldur:
        gs, st = duvar_doldur(gs)
        ek = {
            "stil": st.ad,
            "tarama_pay": round(st.tarama_pay, 5),
            "kanal_pay": round(st.kanal_pay, 5),
        }
    if kip == "a4_katman":
        sonuc, gs, ol = olcekli_coz(gs, plani_coz)
        f *= ol.carpan
        ek["katman_carpani"] = round(ol.carpan, 4)
    else:
        sonuc = plani_coz(gs)
    sure = round(time.perf_counter() - t0, 2)
    cs = c if f == 1 else cevap_tasi(c, lambda p: p * f, gs.shape[::-1])
    return {
        "ad": o.ad,
        "grup": grup_adi(o, dolu),
        "kip": kip,
        "carpan": round(f, 4),
        **ek,
        **plan_puani(sonuc, cs, maske(cs, "Wall")),
        "sure_s": sure,
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--kip", default="kahin,a4,a4_katman")
    ap.add_argument("--is", dest="isci", type=int, default=2)
    ap.add_argument("--dolu", action="store_true", help="62 dolu plan, özgün ölçek")
    ap.add_argument("--doldur", action="store_true", help="önce stil.duvar_doldur")
    ap.add_argument("--etiket", default="")
    a = ap.parse_args()
    kipler = ["ozgun"] if a.dolu else a.kip.split(",")
    planlar = dolu_planlar() if a.dolu else stil_planlari()
    gorevler = [(o, k, a.dolu, a.doldur) for k in kipler for o in planlar]
    # image grubu en büyük görüntüler: önce başlasın, sonda tek kalmasın.
    gorevler.sort(key=lambda g: g[0].grup != "image")
    t0 = time.perf_counter()
    satirlar = []
    with Pool(a.isci) as havuz:
        for n, r in enumerate(havuz.imap_unordered(is_yap, gorevler), 1):
            satirlar.append(r)
            print(f"{n}/{len(gorevler)} {r['ad']} {r['kip']} {r.get('sure_s')} s", flush=True)
    SONUC.mkdir(parents=True, exist_ok=True)
    ad = ("dolu" if a.dolu else "stil") + (f"_{a.etiket}" if a.etiket else "") + ".csv"
    with (SONUC / ad).open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for s in satirlar for k in s)))
        w.writeheader()
        w.writerows(sorted(satirlar, key=lambda s: (s["kip"], s["grup"], s["ad"])))
    print(f"\n{len(planlar)} plan, {time.perf_counter() - t0:.0f} s\n")
    for k in kipler:
        r = [s for s in satirlar if s["kip"] == k and "kapi_dogru" in s]
        eksik = sum(s["kip"] == k for s in satirlar) - len(r)
        print(f"kip: {k}" + (f" (kâğıt bulunamadı: {eksik} plan)" if eksik else ""))
        tablo(sorted(r, key=lambda s: s["grup"]), "grup")
        tablo([dict(s, hepsi="hepsi") for s in r], "hepsi")


if __name__ == "__main__":
    main()
