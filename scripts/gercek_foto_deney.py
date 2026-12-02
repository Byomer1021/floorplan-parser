"""Gerçek telefon fotoğrafları (olcumler §27).

``foto_baski.py --internet`` ile basılan 8 sayfa (P1-P5 CVC-FP geliştirme
planları, P6-P8 internet planları) telefonla çekildi. Fotoğraflar depoya
girmez (masa ve çevre görünüyor).

Her fotoğraf için:

1. Kâğıt otomatik bulunur (``foto.kagit_bul``). Bulunamazsa kayıt edilir.
2. Düzeltilmiş sayfa basılan 8 PNG ile karşılaştırılır (küçültülmüş
   mürekkep maskelerinin örtüşmesi, dört dönüş). En iyi eşleşen sayfa ve
   dönüş fotoğrafın kimliği.
3. Uygulamanın varsayılanıyla çözülür (``foto.fotograftan_coz``, ölçek ve
   stil açık).
4. Doğru cevap sayfaya taşınır. Kâğıt köşesinden düzeltilen sayfa basılan
   PNG ile birebir örtüşmüyor (yazıcı sayfayı yüzde 0.4-0.8 küçültüyor,
   köşede 35 piksele varan kayma, duvar kalınlığından büyük). Bu yüzden PNG
   düzeltilmiş sayfaya ECC ile hizalanır (homografi) ve cevap o
   dönüşümle taşınır. Hizalama yalnız ölçüm için, akış onu görmez.
5. P1-P5: CVC-FP cevabıyla ``plan_puani``. P8: ``esyali_deney``'in elle
   çıkarılmış kapı ve pencere merkezleri ``baski_bilgi.json`` ile sayfaya
   taşınır, öğe öğe eşleştirme. P6, P7: yalnız sayılar.

Karşılaştırma için P1-P5'in her biri bir kez de basılan PNG'den tarama
olarak (arayüzün tarama varsayılanı) ve sentetik fotoğraftan (``foto_benzetim``,
20 derece eğim, kırışıksız ve 4 kırışık, otomatik köşe) aynı akışla çözülür.

Sonuç görüntüleri ``--gorsel`` klasörüne (depo dışında).

Kullanım: uv run python scripts/gercek_foto_deney.py FOTO_KLASÖRÜ BASKI_KLASÖRÜ [--gorsel KLASÖR]
"""

import argparse
import csv
import json
import sys
import time
import zlib
from pathlib import Path

import cv2
import numpy as np
from esyali_deney import KAPI, PENCERE

from floorplan_parser.arayuz import Sonuc, coz, foto_oku, gri_yap, sonuc_goruntusu
from floorplan_parser.cvcfp import maske, ornekler, yukle
from floorplan_parser.degerlendirme import plan_puani
from floorplan_parser.foto import (
    fotograftan_coz,
    fotograftan_sayfa,
    homografi_uygula,
    kagit_bul,
)
from floorplan_parser.foto_benzetim import FotoAyar, cevap_tasi, foto_uret

SONUC = Path(__file__).resolve().parents[1] / "results" / "gercek_foto"
HIZA_K = 0.25  # ECC bu küçültmede


def _ikili(g: np.ndarray, uzun: int = 400) -> np.ndarray:
    k = uzun / max(g.shape[:2])
    m = cv2.resize(g, None, fx=k, fy=k, interpolation=cv2.INTER_AREA) < 160
    return cv2.dilate(m.astype(np.uint8), np.ones((3, 3), np.uint8)) > 0


def kimlik(sayfa: np.ndarray, sablonlar: dict) -> tuple[str, int, float]:
    """(sayfa adı, np.rot90 dönüş sayısı, örtüşme)."""
    s = _ikili(sayfa)
    en = ("", 0, -1.0)
    for ad, t in sablonlar.items():
        for r in range(4):
            tr = np.rot90(t, r)
            if (tr.shape[0] > tr.shape[1]) != (sayfa.shape[0] > sayfa.shape[1]):
                continue
            m = _ikili(cv2.resize(tr, sayfa.shape[::-1], interpolation=cv2.INTER_AREA))
            iou = (s & m).sum() / max((s | m).sum(), 1)
            if iou > en[2]:
                en = (ad, r, float(iou))
    return en


def dondur(p: np.ndarray, r: int, w: int, h: int) -> np.ndarray:
    """PNG koordinatı (x, y) → np.rot90(png, r) koordinatı. w, h: PNG boyutu."""
    x, y = p[:, 0], p[:, 1]
    r %= 4
    if r == 0:
        return np.column_stack([x, y])
    if r == 1:
        return np.column_stack([y, w - 1 - x])
    if r == 2:
        return np.column_stack([w - 1 - x, h - 1 - y])
    return np.column_stack([h - 1 - y, x])


def hizala(sayfa: np.ndarray, sablon: np.ndarray) -> tuple[np.ndarray, float, float]:
    """``sablon`` (sayfayla aynı boyutta, dönmüş PNG) → ``sayfa`` homografisi
    (tam çözünürlük), ECC korelasyonu ve sayfa köşelerindeki en büyük kayma (px)."""
    k = HIZA_K
    a = cv2.resize(sayfa, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    b = cv2.resize(sablon, a.shape[::-1], interpolation=cv2.INTER_AREA)
    a = cv2.GaussianBlur(255 - a, (0, 0), 2).astype(np.float32)
    b = cv2.GaussianBlur(255 - b, (0, 0), 2).astype(np.float32)
    w = np.eye(3, dtype=np.float32)
    kriter = (cv2.TERM_CRITERIA_EPS | cv2.TERM_CRITERIA_COUNT, 300, 1e-7)
    cc, w = cv2.findTransformECC(b, a, w, cv2.MOTION_HOMOGRAPHY, kriter, None, 5)
    s = np.diag([k, k, 1.0])
    h = np.linalg.inv(s) @ w.astype(np.float64) @ s
    yuk, gen = sayfa.shape
    kose = np.array([[0, 0], [gen, 0], [gen, yuk], [0, yuk]], np.float64)
    kayma = np.linalg.norm(homografi_uygula(h, kose) - kose, axis=1).max()
    return h, float(cc), float(kayma)


def merkezler(liste) -> list[np.ndarray]:
    out = []
    for o in liste:
        p = np.asarray(o.poligon(), float).reshape(-1, 2)
        out.append((p.min(0) + p.max(0)) / 2)
    return out


def esle(bulunan, dogru: dict, tol: float) -> tuple[int, int]:
    kalan = dict(dogru)
    fazla = 0
    for b in bulunan:
        uzak = {a: float(np.linalg.norm(b - c)) for a, c in kalan.items()}
        ad = min(uzak, key=uzak.get) if uzak else None
        if ad is not None and uzak[ad] <= tol:
            del kalan[ad]
        else:
            fazla += 1
    return len(dogru) - len(kalan), fazla


def ozet(s) -> dict:
    return {
        "kapi": len(s.kapilar),
        "pencere": len(s.pencereler),
        "oda": s.graf.number_of_nodes() - 1,
    }


def referans(ad_sayfa: str, png_rgb: np.ndarray, o) -> list[dict]:
    """Aynı CVC-FP planı: basılan PNG'den tarama ve sentetik fotoğraf."""
    satirlar = []
    g, c = yukle(o)
    t0 = time.perf_counter()
    r = coz(png_rgb, tarama=True, olcek=True, stil=True, renk=True)
    m = r.olcek.matris if r.olcek is not None else np.eye(3)
    ct = cevap_tasi(c, lambda p, m=m: homografi_uygula(m, p), r.sayfa.shape[::-1])
    satirlar.append(
        {
            "foto": "tarama",
            "sayfa": ad_sayfa,
            **ozet(r.plan),
            **plan_puani(r.plan, ct, maske(ct, "Wall")),
            "sure_s": round(time.perf_counter() - t0, 2),
        }
    )
    for buruk in (0, 4):
        tohum = (zlib.crc32(o.ad.encode()) + 1009 * 20 + 7919 * buruk) % (2**31)
        f = foto_uret(g, FotoAyar(egim=20, buruk=buruk, tohum=tohum))
        kose = kagit_bul(f.goruntu)
        if kose is None:
            satirlar.append({"foto": f"sentetik_e20_k{buruk}", "sayfa": ad_sayfa, "kagit": 0})
            continue
        t0 = time.perf_counter()
        s, duz, hom, _, _, _ = fotograftan_coz(f.goruntu, kose, olcek=True, stil=True)
        ct = cevap_tasi(
            c,
            lambda p, hom=hom, f=f: homografi_uygula(hom, f.tasi(p)),
            duz.shape[::-1],
            sik=buruk > 0,
        )
        satirlar.append(
            {
                "foto": f"sentetik_e20_k{buruk}",
                "sayfa": ad_sayfa,
                "kagit": 1,
                **ozet(s),
                **plan_puani(s, ct, maske(ct, "Wall")),
                "sure_s": round(time.perf_counter() - t0, 2),
            }
        )
    for st in satirlar:
        print(
            st["foto"],
            ad_sayfa,
            {k: st.get(k) for k in ("kapi_dogru", "pencere_dogru", "oda_dogru", "duvar_maske_iou")},
            flush=True,
        )
    return satirlar


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("foto")
    ap.add_argument("baski")
    ap.add_argument("--gorsel", default="")
    a = ap.parse_args()
    baski = Path(a.baski)
    bilgi = json.loads((baski / "baski_bilgi.json").read_text(encoding="utf-8"))
    pngler, sablonlar = {}, {}
    for ad in bilgi:
        pngler[ad] = np.asarray(foto_oku(next(baski.glob(f"{ad}_*.png"))))
        sablonlar[ad] = gri_yap(pngler[ad])
    cvc = {o.ad: o for o in ornekler(bolum="gelistirme")}
    gorsel = Path(a.gorsel) if a.gorsel else None
    if gorsel:
        gorsel.mkdir(parents=True, exist_ok=True)
    satirlar = []
    for yol in sorted(Path(a.foto).glob("*.jpg")):
        gri = gri_yap(foto_oku(yol))
        satir = {"foto": yol.name, "boyut": f"{gri.shape[1]}x{gri.shape[0]}"}
        kose = kagit_bul(gri)
        if kose is None:
            satirlar.append({**satir, "kagit": 0})
            print(yol.name, "kâğıt bulunamadı", flush=True)
            continue
        kenar = np.linalg.norm(np.roll(kose, -1, 0) - kose, axis=1)
        sayfa, _ = fotograftan_sayfa(gri, kose)
        ad, r, ortusme = kimlik(sayfa, sablonlar)
        sablon = np.ascontiguousarray(np.rot90(sablonlar[ad], r))
        h_hiza, cc, kayma = hizala(sayfa, sablon)
        t0 = time.perf_counter()
        s, duz, _, o, st, _ = fotograftan_coz(gri, kose, olcek=True, stil=True)
        sure = round(time.perf_counter() - t0, 2)
        m = o.matris if o is not None else np.eye(3)
        donusum = m @ h_hiza
        satir |= {
            "kagit": 1,
            "kagit_uzun_kenar": round(float(kenar.max())),
            "sayfa": ad,
            "donus": r,
            "ortusme": round(ortusme, 3),
            "hiza_cc": round(cc, 3),
            "hiza_kayma_px": round(kayma, 1),
            "carpan": round(o.carpan if o is not None else 1.0, 3),
            "stil": None if st is None else st.ad,
            **ozet(s),
            "sure_s": sure,
        }
        h_png, w_png = sablonlar[ad].shape

        def tasi(p, r=r, w=w_png, h=h_png, d=donusum):
            return homografi_uygula(d, dondur(np.asarray(p, float).reshape(-1, 2), r, w, h))

        b = bilgi[ad]
        if b["kaynak"] == "cvc-fp":
            _, cevap = yukle(cvc[b["ad"]])
            ct = cevap_tasi(cevap, tasi, duz.shape[::-1], sik=True)
            satir |= plan_puani(s, ct, maske(ct, "Wall"))
        elif b["ad"] == "esyali":

            def basili(p, b=b):
                p = np.asarray(p, float)
                return np.array(
                    [
                        (p[0] - b["kirp_x"]) * b["olcek"] + b["ofset_x"],
                        (p[1] - b["kirp_y"]) * b["olcek"] + b["ofset_y"],
                    ]
                )

            kapi = {k: tasi(basili(v))[0] for k, v in KAPI.items()}
            pencere = {k: tasi(basili(v))[0] for k, v in PENCERE.items()}
            tol = 50 * b["olcek"] * satir["carpan"]
            kd, kf = esle(merkezler(s.kapilar), kapi, tol)
            pd, pf = esle(merkezler(s.pencereler), pencere, tol)
            satir |= {"esyali_kapi": f"{kd}/6 +{kf}", "esyali_pencere": f"{pd}/9 +{pf}"}
        satirlar.append(satir)
        print(
            yol.name,
            ad,
            f"hiza cc {cc:.2f} kayma {kayma:.0f}",
            f"çarpan {satir['carpan']:.2f}",
            f"kapı {satir['kapi']} pencere {satir['pencere']} oda {satir['oda']}",
            {
                k: satir.get(k)
                for k in ("kapi_dogru", "pencere_dogru", "oda_dogru", "duvar_maske_iou")
            }
            if b["kaynak"] == "cvc-fp"
            else satir.get("esyali_kapi", "") + " " + satir.get("esyali_pencere", ""),
            f"{sure} s",
            flush=True,
        )
        if gorsel:
            g = sonuc_goruntusu(Sonuc(duz, s, kose, "auto", sure, o, st))
            cv2.imwrite(str(gorsel / f"{yol.stem}_{ad}.jpg"), cv2.cvtColor(g, cv2.COLOR_RGB2BGR))
    for ad, b in bilgi.items():
        if b["kaynak"] == "cvc-fp":
            satirlar += referans(ad, pngler[ad], cvc[b["ad"]])
    SONUC.mkdir(parents=True, exist_ok=True)
    with (SONUC / "gercek_foto.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for s in satirlar for k in s)))
        w.writeheader()
        w.writerows(satirlar)
    print("->", SONUC / "gercek_foto.csv")


if __name__ == "__main__":
    main()
