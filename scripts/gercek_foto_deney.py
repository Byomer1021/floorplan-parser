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

İkinci set (2026-12-09, HEIC, klasör başına bir plan): ``--liste`` ile
``foto_seti_bol.py``'nin çıktısı verilir, kimlik listeden gelir, buruşuk
klasörlerde cevap esnek taşınır. ``--bolum test`` yalnız yöntem
dondurulduktan sonra.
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
from scipy.ndimage import map_coordinates

import floorplan_parser.foto as foto_modul
from floorplan_parser.arayuz import Sonuc, coz, foto_oku, gri_yap, rgb_yap, sonuc_goruntusu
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
IKILE: dict = {}  # foto_ikile seçenekleri (--zayif, --pay), boşsa varsayılan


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


def _ncc(a: np.ndarray, b: np.ndarray) -> float:
    a, b = a - a.mean(), b - b.mean()
    return float((a * b).sum() / max(np.sqrt((a * a).sum() * (b * b).sum()), 1e-9))


def esnek_hizala(sayfa: np.ndarray, sablon: np.ndarray, h: np.ndarray):
    """Homografiden sonra kalan yerel kayma (buruşuk kâğıt tek düzlem değil).
    Homografiyle sayfaya taşınmış şablondan sayfaya DIS optik akışı, küçültülmüş
    ve bulanık mürekkep görüntülerinde. Akış yumuşatılır (boş kâğıtta akış
    komşudan gelir). Dönüş: (nokta taşıyıcı, homografi korelasyonu, akışlı
    korelasyon, akışın 95. yüzdelik büyüklüğü px). Yalnız ölçüm için."""
    k = HIZA_K
    yuk, gen = sayfa.shape
    bw = cv2.warpPerspective(sablon, h, (gen, yuk), borderValue=255)
    a = cv2.resize(sayfa, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    b = cv2.resize(bw, a.shape[::-1], interpolation=cv2.INTER_AREA)
    a = cv2.GaussianBlur(255 - a, (0, 0), 2)
    b = cv2.GaussianBlur(255 - b, (0, 0), 2)
    dis = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_MEDIUM)
    akis = dis.calc(b, a, None)
    akis = cv2.GaussianBlur(akis, (0, 0), 6)
    ys, xs = np.mgrid[0 : a.shape[0], 0 : a.shape[1]].astype(np.float32)
    a_geri = cv2.remap(a, xs + akis[..., 0], ys + akis[..., 1], cv2.INTER_LINEAR)
    cc_h = _ncc(a.astype(np.float32), b.astype(np.float32))
    cc_a = _ncc(a_geri.astype(np.float32), b.astype(np.float32))
    buyukluk = float(np.percentile(np.linalg.norm(akis, axis=2), 95) / k)

    def tasi(p: np.ndarray) -> np.ndarray:
        q = homografi_uygula(h, p)
        yx = [q[:, 1] * k, q[:, 0] * k]
        dx = map_coordinates(akis[..., 0], yx, order=1, mode="nearest")
        dy = map_coordinates(akis[..., 1], yx, order=1, mode="nearest")
        return q + np.column_stack([dx, dy]) / k

    return tasi, cc_h, cc_a, buyukluk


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
        s, duz, hom, _, _, _ = fotograftan_coz(f.goruntu, kose, olcek=True, stil=True, **IKILE)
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
    ap.add_argument("--cikti", default="gercek_foto.csv", help="results/gercek_foto altında")
    ap.add_argument(
        "--referanssiz", action="store_true", help="tarama ve sentetik satırlarını atla"
    )
    ap.add_argument("--adaylar", default="", help="kimlikte yalnız bu sayfalar, örn. P1,P8")
    ap.add_argument(
        "--kimlik",
        default="",
        help="elle kimlik, örn. 224623=P1,224703=P8 (dosya adında geçen parça=sayfa)",
    )
    ap.add_argument(
        "--esnek", action="store_true", help="cevabı homografi + optik akışla taşı (buruşuk)"
    )
    ap.add_argument(
        "--kose-ayrisma", type=float, default=None, help="foto._KOSE_AYRISMA deneme değeri"
    )
    ap.add_argument("--zayif", type=int, default=None, help="foto_ikile histerezis eşiği")
    ap.add_argument("--pay", type=int, default=1, help="histerezisin güçlü çevresi payı")
    ap.add_argument(
        "--kapi-nicelik",
        type=float,
        default=None,
        help="fotoğrafta kapı yarıçapı niceliği (olcek.KAPI_NICELIK_FOTO)",
    )
    ap.add_argument(
        "--liste",
        default="",
        help="foto_seti_bol.py çıktısı: FOTO altındaki klasör, dosya, sayfa, bölüm",
    )
    ap.add_argument(
        "--bolum", default="gelistirme", help="--liste ile hangi yarı (test: dondurmadan sonra)"
    )
    a = ap.parse_args()
    if a.kapi_nicelik is not None:
        foto_modul.KAPI_NICELIK_FOTO = a.kapi_nicelik
    if a.zayif is not None:
        IKILE.update(zayif=a.zayif, pay=a.pay)
    if a.kose_ayrisma is not None:
        foto_modul._KOSE_AYRISMA = a.kose_ayrisma
    baski = Path(a.baski)
    bilgi = json.loads((baski / "baski_bilgi.json").read_text(encoding="utf-8"))
    adaylar = set(a.adaylar.split(",")) if a.adaylar else set(bilgi)
    # Buruşuk sayfada mürekkep örtüşmesi şaşabiliyor. Sayfanın altındaki
    # etiket (P1 IIa_AP3401, P8 esyali) fotoğrafta okunuyor, kimlik elle.
    elle_kimlik = dict(p.split("=") for p in a.kimlik.split(",")) if a.kimlik else {}
    pngler, sablonlar = {}, {}
    for ad in bilgi:
        pngler[ad] = np.asarray(foto_oku(next(baski.glob(f"{ad}_*.png"))))
        sablonlar[ad] = gri_yap(pngler[ad])
    cvc = {o.ad: o for o in ornekler(bolum="gelistirme")}
    gorsel = Path(a.gorsel) if a.gorsel else None
    if gorsel:
        gorsel.mkdir(parents=True, exist_ok=True)
    if a.liste:
        with open(a.liste, encoding="utf-8") as f:
            kayitlar = [k for k in csv.DictReader(f) if k["bolum"] == a.bolum]
        isler = [(Path(a.foto) / k["klasor"] / k["dosya"], k) for k in kayitlar]
    else:
        isler = [(yol, None) for yol in sorted(Path(a.foto).glob("*.jpg"))]
    satirlar = []
    for yol, kayit in isler:
        rgb = foto_oku(yol)
        gri = gri_yap(rgb)
        satir = {"foto": yol.name, "boyut": f"{gri.shape[1]}x{gri.shape[0]}"}
        if kayit:
            satir |= {"klasor": kayit["klasor"], "kagit_durum": kayit["kagit"]}
        try:
            # Önce yalnız gri turlar: kâğıdın renk turunda bulunduğu kaydedilsin.
            # İkinci çağrı gri turları yineler, sonuç uygulamanınkiyle aynı.
            kose, tur = kagit_bul(gri), "gri"
            if kose is None:
                kose, tur = kagit_bul(gri, renkli=rgb_yap(rgb)), "renk"
            if kose is None:
                satirlar.append({**satir, "kagit": 0})
                print(yol.name, "kâğıt bulunamadı", flush=True)
                continue
            satir["kagit_turu"] = tur
            kenar = np.linalg.norm(np.roll(kose, -1, 0) - kose, axis=1)
            sayfa, _ = fotograftan_sayfa(gri, kose)
            if kayit:
                elle = [kayit["sayfa"]]
            else:
                elle = [s for p, s in elle_kimlik.items() if p in yol.stem]
            bu = set(elle) if elle else adaylar
            ad, r, ortusme = kimlik(sayfa, {k: v for k, v in sablonlar.items() if k in bu})
            sablon = np.ascontiguousarray(np.rot90(sablonlar[ad], r))
            try:
                h_hiza, cc, kayma = hizala(sayfa, sablon)
            except cv2.error:
                # Kâğıt yanlış bulunduysa sayfa şablona benzemiyor, ECC yakınsamıyor.
                satirlar.append({**satir, "kagit": 1, "sayfa": ad, "hiza_cc": "yakinsamadi"})
                print(yol.name, ad, "hizalama yakınsamadı (kâğıt yanlış?)", flush=True)
                continue
            if a.esnek or (kayit and kayit["kagit"] != "duz"):
                sayfaya, cc_h, cc_a, akis_px = esnek_hizala(sayfa, sablon, h_hiza)
                satir |= {"cc_homografi": round(cc_h, 3), "cc_akis": round(cc_a, 3)}
                satir |= {"akis_p95_px": round(akis_px, 1)}
            else:
                sayfaya = lambda p, h=h_hiza: homografi_uygula(h, p)
            t0 = time.perf_counter()
            s, duz, _, o, st, _ = fotograftan_coz(gri, kose, olcek=True, stil=True, **IKILE)
            sure = round(time.perf_counter() - t0, 2)
            m = o.matris if o is not None else np.eye(3)
            satir |= {
                "kagit": 1,
                "kagit_uzun_kenar": round(float(kenar.max())),
                "sayfa": ad,
                "donus": r,
                "ortusme": round(ortusme, 3),
                "hiza_cc": round(cc, 3),
                "hiza_kayma_px": round(kayma, 1),
                "carpan": round(o.carpan if o is not None else 1.0, 3),
                "kapi_olcegi": None if o is None or o.kapi is None else round(o.kapi, 3),
                "duvar_olcegi": None if o is None or o.olcek is None else round(o.olcek, 3),
                "stil": None if st is None else st.ad,
                **ozet(s),
                "sure_s": sure,
            }
            h_png, w_png = sablonlar[ad].shape

            def tasi(p, r=r, w=w_png, h=h_png, m=m, f=sayfaya):
                return homografi_uygula(m, f(dondur(np.asarray(p, float).reshape(-1, 2), r, w, h)))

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
                cv2.imwrite(
                    str(gorsel / f"{yol.stem}_{ad}.jpg"), cv2.cvtColor(g, cv2.COLOR_RGB2BGR)
                )
        except Exception as e:  # noqa: BLE001
            # Tek fotoğraftaki hata koşuyu durdurmasın. Kayda geçer: arayüzde
            # de aynı fotoğraf hata verir.
            satirlar.append({**satir, "hata": f"{type(e).__name__}: {e}"[:200]})
            print(yol.name, "HATA", type(e).__name__, e, flush=True)

    for ad, b in bilgi.items():
        if b["kaynak"] == "cvc-fp" and not a.referanssiz:
            satirlar += referans(ad, pngler[ad], cvc[b["ad"]])
    SONUC.mkdir(parents=True, exist_ok=True)
    with (SONUC / a.cikti).open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for s in satirlar for k in s)))
        w.writeheader()
        w.writerows(satirlar)
    print("->", SONUC / a.cikti)


if __name__ == "__main__":
    main()
