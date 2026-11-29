"""Eşyalı internet planı: ölçek ve kapı yoklaması (olcumler §21).

İnternetten bulunan, eşyalı çizilmiş tek bir plan (dijital görüntü). Görüntü
depoya girmez (``data/raw/gercek/``, git dışında). Doğru cevap elle, özgün
görüntü koordinatında öğe merkezleri olarak aşağıda: 6 kapı (biri çift
kanatlı), 9 pencere, 5 oda.

Bulunan her kapı ve pencerenin kutu merkezi özgün koordinata taşınır, en
yakın doğru öğeyle ``TOL`` piksel içinde açgözlü eşleştirilir. Oda yalnız
sayıyla karşılaştırılır.

Girdiler: tarama kipi (bütün görüntü), elle köşe (plan çerçevesi ve giriş
kapısının yayını içine alan geniş çerçeve), plan 2.7 kat büyütülmüş tarama,
plan A4'e sığdırılıp sentetik fotoğrafı çekilmiş (``foto_benzetim``, 20
derece, üç tohum). Her biri ölçek katmanıyla ve katmansız.

Kullanım: uv run python scripts/esyali_deney.py [--yol data/raw/gercek/esyali_plan_1.png]
"""

import argparse
import sys
import time
from pathlib import Path

import cv2
import numpy as np

from floorplan_parser.akis import plani_coz
from floorplan_parser.arayuz import coz, foto_oku
from floorplan_parser.foto_benzetim import FotoAyar, foto_uret
from floorplan_parser.olcek import olcekli_coz

KOK = Path(__file__).resolve().parents[1]
TOL = 50  # piksel, özgün görüntüde (kapı yarıçapı 81)

KAPI = {
    "banyo": (202, 334),
    "küçük oda": (179, 615),
    "yatak 1": (1051, 219),
    "yatak 2": (1057, 510),
    "giriş": (922, 43),
    "çift kanat": (376, 820),
}
PENCERE = {
    "banyo üst": (154, 77),
    "mutfak üst": (546, 77),
    "yatak 1 üst": (1215, 77),
    "sol": (48, 478),
    "sağ": (1449, 234),
    "alt 1": (162, 857),
    "alt 2": (556, 858),
    "alt 3": (904, 858),
    "alt 4": (1260, 857),
}
PLAN_CERCEVESI = [(30, 60), (1465, 60), (1465, 880), (30, 880)]
GENIS_CERCEVE = [(20, 0), (1475, 0), (1475, 890), (20, 890)]


def merkezler(liste, tasi) -> list[np.ndarray]:
    m = []
    for o in liste:
        p = np.asarray(o.poligon(), float).reshape(-1, 2)
        m.append(tasi((p.min(0) + p.max(0)) / 2))
    return m


def esle(bulunan: list[np.ndarray], dogru: dict) -> tuple[int, list, list]:
    """(doğru sayısı, fazla merkezler, eksik adlar)."""
    kalan = dict(dogru)
    fazla = []
    for b in bulunan:
        uzak = {a: float(np.hypot(*(b - np.array(c)))) for a, c in kalan.items()}
        ad = min(uzak, key=uzak.get) if uzak else None
        if ad is not None and uzak[ad] <= TOL:
            del kalan[ad]
        else:
            fazla.append(tuple(int(v) for v in b))
    return len(dogru) - len(kalan), fazla, sorted(kalan)


def yaz(ad: str, s, tasi, sure: float, o=None) -> None:
    kd, kf, ke = esle(merkezler(s.kapilar, tasi), KAPI)
    pd, pf, pe = esle(merkezler(s.pencereler, tasi), PENCERE)
    oda = s.graf.number_of_nodes() - 1
    ek = f" | çarpan {o.carpan:.2f}" if o is not None else ""
    print(
        f"{ad:44} kapı {kd}/6 +{len(kf)} | pencere {pd}/9 +{len(pf)} | oda {oda:2}"
        f" | {sure:5.1f} s{ek}",
        flush=True,
    )
    print(f"{'':44} eksik kapı {ke}, eksik pencere {pe}", flush=True)
    print(f"{'':44} fazla kapı {kf}, fazla pencere {pf}", flush=True)


def tarama(foto: np.ndarray) -> None:
    for ol in (False, True):
        t = time.perf_counter()
        r = coz(foto, tarama=True, olcek=ol)
        c = r.olcek.carpan if r.olcek else 1.0
        ad = f"tarama kipi, {'katmanlı' if ol else 'katmansız'}"
        yaz(ad, r.plan, lambda q, c=c: q / c, time.perf_counter() - t, r.olcek)


def elle(foto: np.ndarray) -> None:
    for ad, kose in (("plan çerçevesi", PLAN_CERCEVESI), ("geniş çerçeve", GENIS_CERCEVE)):
        x0, y0 = kose[0]
        gen, yuk = kose[1][0] - x0, kose[2][1] - y0
        for ol in (False, True):
            t = time.perf_counter()
            r = coz(foto, kose, olcek=ol)
            c = r.olcek.carpan if r.olcek else 1.0
            h, w = np.array(r.sayfa.shape[:2]) / c

            def tasi(q, c=c, w=w, h=h, x0=x0, y0=y0, gen=gen, yuk=yuk):
                return np.array([x0, y0]) + q / c * np.array([gen / w, yuk / h])

            yaz(
                f"elle köşe, {ad}, {'katmanlı' if ol else 'katmansız'}",
                r.plan,
                tasi,
                time.perf_counter() - t,
                r.olcek,
            )


def buyutulmus(pad: np.ndarray, f: float = 2.7) -> None:
    gs = cv2.resize(pad, None, fx=f, fy=f, interpolation=cv2.INTER_LINEAR)
    t = time.perf_counter()
    s = plani_coz(gs)
    yaz(f"plan x{f}, tarama, katmansız", s, lambda p: p / f - 60, time.perf_counter() - t)
    t = time.perf_counter()
    s, _, o = olcekli_coz(gs, plani_coz)
    ad = f"plan x{f}, tarama, katmanlı"
    yaz(ad, s, lambda p, c=o.carpan: p / (f * c) - 60, time.perf_counter() - t, o)


def a4_foto(pad: np.ndarray) -> None:
    """Plan A4 300 dpi sayfaya sığdırılır (yatay, 100 piksel kenar), sentetik
    fotoğrafı çekilir, kâğıt otomatik bulunur."""
    a4 = np.full((2480, 3508), 255, np.uint8)
    k = min(3308 / pad.shape[1], 2280 / pad.shape[0])
    p = cv2.resize(pad, None, fx=k, fy=k, interpolation=cv2.INTER_LINEAR)
    y0, x0 = (2480 - p.shape[0]) // 2, (3508 - p.shape[1]) // 2
    a4[y0 : y0 + p.shape[0], x0 : x0 + p.shape[1]] = p
    for tohum in (1, 2, 3):
        foto = foto_uret(a4, FotoAyar(egim=20, tohum=tohum)).goruntu
        for ol in (False, True):
            t = time.perf_counter()
            r = coz(foto, olcek=ol)
            c = r.olcek.carpan if r.olcek else 1.0
            yaz(
                f"A4'e sığdırılmış foto {tohum}, {'katmanlı' if ol else 'katmansız'}",
                r.plan,
                lambda q, c=c: (q / c - np.array([x0, y0])) / k - 60,
                time.perf_counter() - t,
                r.olcek,
            )


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--yol", default=str(KOK / "data" / "raw" / "gercek" / "esyali_plan_1.png"))
    a = ap.parse_args()
    foto = foto_oku(a.yol)
    g = cv2.imread(a.yol, cv2.IMREAD_GRAYSCALE)
    # Planın kendisi (alttaki başlık yazısı ve sağdaki boşluk dışarıda), 60
    # piksel beyaz kenar.
    pad = cv2.copyMakeBorder(g[:900, :1500], 60, 60, 60, 60, cv2.BORDER_CONSTANT, value=255)
    tarama(foto)
    elle(foto)
    buyutulmus(pad)
    a4_foto(pad)


if __name__ == "__main__":
    main()
