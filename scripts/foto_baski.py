"""Gerçek fotoğraf testi için basılacak planlar: seçim ve A4 PDF.

Kural (kiraz toplamamak için): beş alt gruptan (IIa, IId, Ia, Ib, Ic) birer
geliştirme planı. İkileme eşiğinin seçildiği 8 plan (olcumler §18) dışarıda.
Her grupta, taramadaki kapı F1 + pencere F1 toplamı grup medyanına en yakın
plan. Test bölümüne dokunulmaz.

Etiket (P1 ... P5 ve plan adı) çizimin dışında, ilk boş köşeye yazılır.
PDF 300 dpi, her sayfa A4. Yüzde 100 ölçekle basılmalı.

``--internet``: arkasına internetten üç plan eklenir (P6-P8, olcumler §23):
renkli bir plan (Commons c02), cumba pencereli bir daire (Commons c09) ve
elle sayılmış doğru cevabı olan eşyalı plan (§21). Görseller
``data/raw/gercek/``'ten (git dışında). Mürekkebin kapladığı alana göre
kırpılır, 1 cm kenarla A4'e sığdırılır, renk korunur. Kırpma ve ölçek
``baski_bilgi.json``'a yazılır (fotoğraftan ölçerken cevabı sayfaya
taşımak için).

Kullanım: uv run python scripts/foto_baski.py ÇIKTI_KLASÖRÜ [--internet]
"""

import csv
import json
import sys
from pathlib import Path

import cv2
import numpy as np
from PIL import Image

from floorplan_parser.cvcfp import ornekler, yukle

ESIK_PLANLARI = {
    "IIa_AP3301",
    "IIa_BS0601",
    "IIa_GZ0501",
    "IIa_SR1101",
    "IIc_UO0701",
    "IId_OZ0501",
    "Ia_GO0601_sommaire",
    "Ib_CT0601_sommaire",
}
GRUPLAR = ["IIa", "IId", "Ia", "Ib", "Ic"]


def f1(d, fz, e):
    k, du = d / max(d + fz, 1), d / max(d + e, 1)
    return 2 * k * du / max(k + du, 1e-9)


out = Path(sys.argv[1])
out.mkdir(parents=True, exist_ok=True)
gel = {o.ad: o for o in ornekler(bolum="gelistirme")}
with open(
    Path(__file__).resolve().parents[1] / "results/foto/foto_deney.csv", encoding="utf-8"
) as f:
    satir = [s for s in csv.DictReader(f) if s["kosul"] == "tarama"]
secilen = []
for gr in GRUPLAR:
    aday = [s for s in satir if s["ad"].split("_")[0] == gr and s["ad"] not in ESIK_PLANLARI]
    puan = {
        s["ad"]: f1(*(int(s[f"kapi_{x}"]) for x in ("dogru", "fazla", "eksik")))
        + f1(*(int(s[f"pencere_{x}"]) for x in ("dogru", "fazla", "eksik")))
        for s in aday
    }
    med = float(np.median(list(puan.values())))
    ad = min(sorted(puan), key=lambda a: abs(puan[a] - med))
    secilen.append(ad)

sayfalar = []
for i, ad in enumerate(secilen, 1):
    g, c = yukle(gel[ad])
    h, w = g.shape
    etiket = f"P{i}  {ad}"
    # Köşelerden biri, kenardan 1 cm (118 px). İlk boş köşeye etiket yazılır.
    yer = None
    for x0, y0 in ((w - 1018, h - 163), (118, h - 163), (118, 118), (w - 1018, 118)):
        if (g[y0 - 10 : y0 + 55, x0 - 10 : x0 + 910] > 200).mean() > 0.999:
            yer = (x0, y0)
            break
    if yer:
        cv2.putText(
            g, etiket, (yer[0], yer[1] + 35), cv2.FONT_HERSHEY_SIMPLEX, 1.2, 0, 2, cv2.LINE_AA
        )
    kapi, pencere, oda = (len(c.sinif(s)) for s in ("Door", "Window", "Room"))
    yon = "yatay" if w > h else "dikey"
    print(
        f"P{i} {ad:22} {w}x{h} {yon:5} kapı {kapi:2} pencere {pencere:2} oda {oda:2} "
        f"etiket {yer if yer else 'YOK'}"
    )
    Image.fromarray(g).save(out / f"P{i}_{ad}.png", dpi=(300, 300))
    sayfalar.append(Image.fromarray(g).convert("L"))

bilgi = {f"P{i}": {"kaynak": "cvc-fp", "ad": ad} for i, ad in enumerate(secilen, 1)}

if "--internet" in sys.argv:
    kok = Path(__file__).resolve().parents[1] / "data" / "raw" / "gercek"
    internet = [
        ("c02", kok / "commons" / "c02.jpg", "renkli, Commons CC BY-SA 4.0"),
        ("c09", kok / "commons" / "c09.jpg", "cumba pencereli daire, Commons CC BY-SA 3.0"),
        ("esyali", kok / "esyali_plan_1.png", "eşyalı plan, olcumler §21"),
    ]
    for i, (ad, yol, not_) in enumerate(internet, len(secilen) + 1):
        rgb = np.asarray(Image.open(yol).convert("RGB"))
        koyu = rgb.min(axis=2) < 200
        ys, xs = np.nonzero(koyu)
        x0, y0 = max(int(xs.min()) - 20, 0), max(int(ys.min()) - 20, 0)
        x1, y1 = min(int(xs.max()) + 21, rgb.shape[1]), min(int(ys.max()) + 21, rgb.shape[0])
        kirp = rgb[y0:y1, x0:x1]
        h, w = kirp.shape[:2]
        yuk, gen = (3508, 2480) if h >= w else (2480, 3508)
        k = min((gen - 2 * 118) / w, (yuk - 2 * 118 - 120) / h)  # altta etiket payı
        yontem = cv2.INTER_AREA if k < 1 else cv2.INTER_CUBIC
        p = cv2.resize(kirp, None, fx=k, fy=k, interpolation=yontem)
        sayfa = np.full((yuk, gen, 3), 255, np.uint8)
        oy, ox = 118, (gen - p.shape[1]) // 2
        sayfa[oy : oy + p.shape[0], ox : ox + p.shape[1]] = p
        etiket = f"P{i}  {ad}"
        cv2.putText(
            sayfa,
            etiket,
            (118, yuk - 118),
            cv2.FONT_HERSHEY_SIMPLEX,
            1.2,
            (0, 0, 0),
            2,
            cv2.LINE_AA,
        )
        print(f"P{i} {ad:22} {gen}x{yuk} ölçek {k:.2f} ({not_})")
        Image.fromarray(sayfa).save(out / f"P{i}_{ad}.png", dpi=(300, 300))
        sayfalar.append(Image.fromarray(sayfa))
        # özgün görüntü (x, y) -> sayfa: (x - kirp_x) * olcek + ofset_x
        bilgi[f"P{i}"] = {
            "kaynak": str(yol.relative_to(kok.parents[2])),
            "ad": ad,
            "not": not_,
            "kirp_x": x0,
            "kirp_y": y0,
            "olcek": round(k, 6),
            "ofset_x": ox,
            "ofset_y": oy,
            "sayfa": [gen, yuk],
        }

(out / "baski_bilgi.json").write_text(json.dumps(bilgi, indent=1, ensure_ascii=False), "utf-8")
sayfalar = [s.convert("RGB") for s in sayfalar]
sayfalar[0].save(out / "planlar_A4.pdf", save_all=True, append_images=sayfalar[1:], resolution=300)
print("->", out / "planlar_A4.pdf")
