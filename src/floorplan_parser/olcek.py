"""Ölçek normalleştirme: planı akışın ayarlandığı ölçeğe getirir (kararlar K-014).

Akışın piksel eşikleri CVC-FP ölçeğine göre: duvar çekirdeği 13, kapı
yarıçapı en az 75, oda alanı en az 5000 piksel gibi. CVC-FP'de duvar
kalınlığı planlar arasında neredeyse sabit. Başka ölçekte çizilmiş planda
eşikleri tek tek değiştirmek yerine görüntü tek bir çarpanla yeniden
boyutlandırılır, akışa dokunulmaz.

Kalınlık granülometriyle kestirilir. Artan boyutta kare açmalardan sonra
kalan mürekkep alanı, mürekkebin alanla ağırlıklı kalınlık dağılımını verir.
Bu dağılımın üst çeyreği (q75) dış duvar sınıfına düşer. CVC-FP'de iki duvar
kalınlığı var (iç 27, dış 43-45 piksel), ortanca ikisinin arasında
kararsız kalıyor. Kalem çizgisi ve yazı sayılmaz (``KALEM`` pikselden ince
yapılar). Basılı çizginin kalınlığı çizim ölçeğinden bağımsız: 300 dpi'da
0.5 mm 6 piksel.

Akış küçültmeye çok duyarlı, büyütmeye daha az (olcumler §20): oda F1 0.95
katta 0.586, 1.0-1.15 katta 0.78 civarı, 1.25 katta 0.708. Kapı yarıçapı
eşiği 75, CVC-FP'de kapıların %5'lik dilimi 89 piksel. Bu yüzden:

- Hedef CVC-FP ölçeğinin ``HEDEF`` katı (iyi bandın ortası). Kestirim
  birkaç yüzde yanılsa da sayfa uçurumun altına düşmez.
- Ölü bölge asimetrik: kestirilen ölçek ``ALT`` ile ``UST`` arasındaysa
  görüntüye dokunulmaz.
- Büyütme piksel sayısıyla sınırlı (bellek ve süre).
"""

from dataclasses import dataclass

import cv2
import numpy as np

from floorplan_parser.onisleme import delik_doldur, ikile

REFERANS = 43.8  # geliştirme planlarında q75 kalınlığının ortancası (piksel)
NICELIK = 0.75
KALEM = 9  # bundan ince yapılar kalınlık dağılımına girmez (piksel)
HEDEF = 1.07  # normalleştirilen sayfanın CVC-FP'ye göre ölçeği
ALT, UST = 0.97, 1.15  # kestirilen ölçek bu aralıktaysa dokunulmaz
EN_AZ, EN_COK = 0.3, 3.0  # çarpan sınırları
EN_COK_PIKSEL = 36e6  # ölçeklenmiş sayfa en çok (A4 300 dpi'ın 4 katı kadar)
EN_AZ_ALAN = 0.001  # kalın mürekkep görüntü alanının bundan azıysa kestirim yok

_BOYUTLAR = np.unique(np.round(KALEM * 1.04 ** np.arange(80)).astype(int))
_BOYUTLAR = _BOYUTLAR[_BOYUTLAR <= 200]


@dataclass
class Olcek:
    kalinlik: float | None  # kestirilen duvar kalınlığı (piksel), None: kestirilemedi
    olcek: float | None  # kalınlık / REFERANS: planın CVC-FP'ye göre ölçeği
    carpan: float  # uygulanan çarpan, 1.0: dokunulmadı

    @property
    def matris(self) -> np.ndarray:
        """Özgün görüntü → ölçeklenmiş görüntü (3x3)."""
        f = self.carpan
        return np.array([[f, 0, 0], [0, f, 0], [0, 0, 1]], np.float64)


def kalinlik_kestir(ikili: np.ndarray) -> float | None:
    """Mürekkebin (255) alanla ağırlıklı kalınlık dağılımının ``NICELIK``
    noktası, piksel. Kalın mürekkep yoksa (ince çizgili, taralı plan) None."""
    kalin = None
    for k in _BOYUTLAR:
        cekirdek = np.ones((k, k), np.uint8)
        kalan = cv2.countNonZero(cv2.morphologyEx(ikili, cv2.MORPH_OPEN, cekirdek))
        if kalin is None:
            if kalan < EN_AZ_ALAN * ikili.size:
                return None
            kalin, onceki = kalan, (int(k), 0.0)
            continue
        oran = 1 - kalan / kalin
        if oran >= NICELIK:
            k0, o0 = onceki
            return float(k0 + (k - k0) * (NICELIK - o0) / max(oran - o0, 1e-9))
        onceki = (int(k), oran)
    return None  # en büyük açmadan sonra bile çok alan kalıyor: duvar değil, dolu blok


def olcek_belirle(gri: np.ndarray) -> Olcek:
    """Gri sayfanın ölçek çarpanı (ölü bölge ve sınırlar uygulanmış)."""
    t = kalinlik_kestir(delik_doldur(ikile(gri), 4))
    if t is None:
        return Olcek(None, None, 1.0)
    s = t / REFERANS
    if ALT <= s <= UST:
        return Olcek(t, s, 1.0)
    f = float(np.clip(HEDEF / s, EN_AZ, EN_COK))
    f = min(f, float(np.sqrt(EN_COK_PIKSEL / gri.size)))
    return Olcek(t, s, f)


def olcekle(gri: np.ndarray, carpan: float) -> np.ndarray:
    if carpan == 1.0:
        return gri
    yontem = cv2.INTER_AREA if carpan < 1 else cv2.INTER_LINEAR
    return cv2.resize(gri, None, fx=carpan, fy=carpan, interpolation=yontem)


def normallestir(gri: np.ndarray) -> tuple[np.ndarray, Olcek]:
    """(akışa verilecek sayfa, ölçek). Sonuç ölçeklenmiş sayfanın
    koordinatında. Özgün koordinata ``np.linalg.inv(o.matris)`` taşır."""
    o = olcek_belirle(gri)
    return olcekle(gri, o.carpan), o
