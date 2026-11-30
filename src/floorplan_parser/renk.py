"""Renkli plan: koyu renkli dolguyu kâğıda çeker (kararlar K-015, olcumler
§26).

Akış gri çalışıyor. Renkli bir plan griye çevrilince oda dolgusu gri olur.
Ahşap gibi koyu ve dokulu dolgu mürekkep sayılıyor, akış tamamen çöküyor
(olcumler §19: duvar IoU 0.124, kapı ve oda 0).

Canlı renkli pikseller (HSV doygunluğu ``DOYGUNLUK``'tan, parlaklığı
``PARLAKLIK``'tan büyük) dolgu sayılır ve çevredeki dolgunun parlaklığına
bölünür (``DOLGU_PENCERE`` karesinde en büyük). Düz dolgu kâğıda döner,
dolgunun üstündeki siyah çizginin rengi almış kenarı dolgudan koyu olduğu
için koyu kalır. Düz atamak (renkli = kâğıt) bu kenarları siliyor, kapı
yayları kayboluyordu.

Siyah ve koyu gri mürekkebin doygunluğu ya da parlaklığı düşük, dokunulmaz.
Gri girdide renkli piksel olmadığı için hiçbir şey değişmez (girdi aynen
döner). Eşikler A4 300 dpi'a göre, maske o ölçekte bir kopyada çıkarılır.

Denenip bırakılan: ince renkli çizgiyi mürekkep yapmak (sarı kapı yayı
griye çevrilince kâğıda yakın kalıp kayboluyor). Çizgi sınıfı sentetik
dolguda ve fotoğraf gürültüsünde sahte mürekkep üretti. Çevresi kâğıt
olan çizgilerle sınırlanınca da gerçek planda (c03) ölçü ve merdiven
çizgileri mürekkep oldu, stil adımı yanılıp oda sayısı 4'ten 0'a düştü
(olcumler §26).

Sınırlar: renkli (koyu olmayan) kalın duvar dolgu sayılıp açılır. Az doygun
tonlar (gri pembe, gri dolgu) ayrılmaz. Siyah beyaz basılmış renkli plan
renk bilgisini kaybeder.
"""

from dataclasses import dataclass

import cv2
import numpy as np

from floorplan_parser.stil import A4_UZUN

DOYGUNLUK = 60
PARLAKLIK = 60
DOLGU_PENCERE = 15  # dolgunun yerel parlaklığı bu karede en büyük (piksel, A4)
ACIK_PAY = 50  # dolgu kâğıttan bundan az koyuysa dokunulmaz (foto.foto_ikile farkı)


@dataclass
class Renk:
    dolgu_pay: float  # kâğıda çekilen / sayfa


def renkli_maske(rgb: np.ndarray) -> np.ndarray | None:
    """Canlı renkli pikseller (bool) ya da yoksa None."""
    if rgb.ndim != 3:
        return None
    hsv = cv2.cvtColor(np.ascontiguousarray(rgb[..., :3]), cv2.COLOR_RGB2HSV)
    m = (hsv[..., 1] > DOYGUNLUK) & (hsv[..., 2] > PARLAKLIK)
    return m if m.any() else None


def renk_uygula(
    gri: np.ndarray, rgb: np.ndarray, kagit: float | None = None, acik_koru: bool = True
) -> tuple[np.ndarray, Renk | None]:
    """(yeni gri, bilgi). ``rgb`` ``gri`` ile aynı boyutta renkli görüntü.
    Renkli dolgu çevresindeki dolgunun parlaklığına bölünüp ``kagit``
    değerine (verilmezse 255) çekilir. Renkli piksel yoksa ``gri``'nin
    kendisi ve None döner.

    ``acik_koru``: dolgu zaten kâğıt sayılacak kadar açıksa (kâğıttan
    ``ACIK_PAY``'dan az koyu) dokunulmaz. Bölmek üstündeki ince çizgiyi de
    açıyor, orta ton dolgu ise akışı zaten bozmuyor (olcumler §26)."""
    if rgb is None or rgb.ndim != 3:
        return gri, None
    f = A4_UZUN / max(rgb.shape[:2])
    kucuk = rgb
    if abs(f - 1) > 1e-9:
        yontem = cv2.INTER_AREA if f < 1 else cv2.INTER_LINEAR
        kucuk = cv2.resize(
            np.ascontiguousarray(rgb[..., :3]), None, fx=f, fy=f, interpolation=yontem
        )
    dolgu = renkli_maske(kucuk)
    if dolgu is None:
        return gri, None
    if kucuk is not rgb:
        boyut = gri.shape[1::-1]
        dolgu = cv2.resize(dolgu.astype(np.uint8), boyut, interpolation=cv2.INTER_NEAREST) > 0
    k = max(3, round(DOLGU_PENCERE / f)) | 1
    zemin = cv2.dilate(np.where(dolgu, gri, 0).astype(np.uint8), np.ones((k, k), np.uint8))
    hedef = 255.0 if kagit is None else float(kagit)
    if acik_koru:
        dolgu = dolgu & (zemin < hedef - ACIK_PAY)
    if not dolgu.any():
        return gri, None
    oran = gri[dolgu].astype(np.float32) / np.maximum(zemin[dolgu], 1)
    yeni = gri.copy()
    yeni[dolgu] = np.clip(np.round(hedef * oran), 0, 255).astype(np.uint8)
    return yeni, Renk(float(dolgu.mean()))
