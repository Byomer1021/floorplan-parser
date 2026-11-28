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

Kalem kalınlığı korunur. Görüntüyü düz büyütmek ince çizgileri de
kalınlaştırır. Fotoğrafta 4 piksellik kapı kanadı 1.63 katta 8 piksel olup
ince duvar eşiğini (7) geçti, kapılar duvar sayıldı (olcumler §20). Bu
yüzden ölçeklemeden sonra kalın yapılar (duvar) olduğu gibi kalır, ince
mürekkep iskelete indirilip özgün piksel kalınlığında yeniden çizilir.
"""

from collections.abc import Callable
from dataclasses import dataclass, replace

import cv2
import numpy as np
from skimage.morphology import skeletonize

from floorplan_parser.onisleme import delik_doldur, ikile

REFERANS = 43.8  # geliştirme planlarında q75 kalınlığının ortancası (piksel)
NICELIK = 0.75
KALEM = 9  # bundan ince yapılar kalınlık dağılımına girmez (piksel)
HEDEF = 1.07  # normalleştirilen sayfanın CVC-FP'ye göre ölçeği
ALT, UST = 0.97, 1.15  # kestirilen ölçek bu aralıktaysa dokunulmaz
EN_AZ, EN_COK = 0.3, 3.0  # çarpan sınırları
EN_COK_PIKSEL = 36e6  # ölçeklenmiş sayfa en çok (A4 300 dpi'ın 4 katı kadar)
EN_AZ_ALAN = 0.001  # kalın mürekkep görüntü alanının bundan azıysa kestirim yok
# Geliştirme planlarında bulunan 485 kapının yarıçap ortancası (piksel). Plan
# başına ortanca bunun 0.99-1.15 katı (olcumler §20).
KAPI_REFERANS = 91.1
EN_AZ_KAPI = 3

_BOYUTLAR = np.unique(np.round(KALEM * 1.04 ** np.arange(80)).astype(int))
_BOYUTLAR = _BOYUTLAR[_BOYUTLAR <= 200]


@dataclass
class Olcek:
    kalinlik: float | None  # kestirilen duvar kalınlığı (piksel), None: kestirilemedi
    olcek: float | None  # kalınlık / REFERANS: planın CVC-FP'ye göre ölçeği
    carpan: float  # uygulanan çarpan, 1.0: dokunulmadı
    kapi: float | None = None  # özgün ölçekte bulunan kapılardan ölçek (bakıldıysa)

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


def _kalin_ince(ikili: np.ndarray, k: int) -> tuple[np.ndarray, np.ndarray]:
    """(``k`` açmasından sağ çıkan kalın mürekkep, kalanı ince mürekkep)."""
    kalin = cv2.morphologyEx(ikili, cv2.MORPH_OPEN, np.ones((k, k), np.uint8))
    return kalin, cv2.bitwise_and(ikili, cv2.bitwise_not(kalin))


def kalem_kalinligi(ikili: np.ndarray) -> float | None:
    """İnce mürekkebin (``KALEM``'den ince) ortalama kalınlığı, piksel: alan
    bölü iskelet uzunluğu. İnce mürekkep yoksa None."""
    _, ince = _kalin_ince(ikili, KALEM)
    uzunluk = int(skeletonize(ince > 0).sum())
    if uzunluk < 500:
        return None
    return cv2.countNonZero(ince) / uzunluk


def ikili_olcekle(ikili: np.ndarray, carpan: float) -> np.ndarray:
    """Mürekkebi (255) ``carpan`` ile yeniden boyutlandırır, ince çizgilerin
    piksel kalınlığını korur: kalın kısım ölçeklenir, ince kısım iskelete
    indirilip özgün kalınlıkta yeniden çizilir. Kalın kısmın 2 piksel
    yakınındaki mürekkep olduğu gibi kalır (ince çizginin duvara değen ucu)."""
    yontem = cv2.INTER_AREA if carpan < 1 else cv2.INTER_LINEAR
    yeni = cv2.resize(ikili, None, fx=carpan, fy=carpan, interpolation=yontem)
    yeni = np.where(yeni > 127, 255, 0).astype(np.uint8)
    kalem = kalem_kalinligi(ikili)
    if kalem is None:
        return yeni
    k = 2 * round(KALEM * carpan / 2) + 1
    kalin, ince = _kalin_ince(yeni, k)
    iskelet = skeletonize(ince > 0).astype(np.uint8) * 255
    n = max(1, round(kalem))
    yeniden = cv2.dilate(iskelet, np.ones((n, n), np.uint8))
    uc = cv2.bitwise_and(yeni, cv2.dilate(kalin, np.ones((5, 5), np.uint8)))
    return cv2.max(cv2.max(kalin, yeniden), uc)


def olcekle(gri: np.ndarray, carpan: float) -> np.ndarray:
    """Gri sayfa → ölçeklenmiş sayfa. ``carpan`` 1 ise olduğu gibi, değilse
    ikili (mürekkep 0, kâğıt 255, ``ikili_olcekle``)."""
    if carpan == 1.0:
        return gri
    return 255 - ikili_olcekle(delik_doldur(ikile(gri), 4), carpan)


def normallestir(gri: np.ndarray) -> tuple[np.ndarray, Olcek]:
    """(akışa verilecek sayfa, ölçek), yalnız duvar kalınlığından. Sonuç
    ölçeklenmiş sayfanın koordinatında. Özgün koordinata
    ``np.linalg.inv(o.matris)`` taşır."""
    o = olcek_belirle(gri)
    return olcekle(gri, o.carpan), o


def kapiyla_dogrula(o: Olcek, yaricaplar: list[float]) -> Olcek:
    """Duvar kalınlığı ölçeklemeyi önerdiyse özgün ölçekte bulunan kapılara
    bakılır. Kapı genişliği gerçekte her planda 80-90 cm civarı. En az
    ``EN_AZ_KAPI`` kapının yarıçap ortancası CVC-FP'deki gibiyse (ölçek
    ``ALT``-``UST`` arası) sayfaya dokunulmaz: duvar kapıya göre ince ya da
    kalın çizilmiş, plan ölçeği doğru. Kapı yoksa ya da uymuyorsa duvar
    kalınlığının çarpanı kalır."""
    if o.carpan == 1.0:
        return o
    k = float(np.median(yaricaplar)) / KAPI_REFERANS if len(yaricaplar) >= EN_AZ_KAPI else None
    if k is not None and ALT <= k <= UST:
        return replace(o, carpan=1.0, kapi=k)
    return replace(o, kapi=k)


def olcekli_coz(gri: np.ndarray, coz: Callable) -> tuple[object, np.ndarray, Olcek]:
    """Taranmış sayfa için: (sonuç, akışın çalıştığı sayfa, ölçek). ``coz``
    gri sayfadan ``PlanSonucu`` döner (``akis.plani_coz``). Ölçekleme
    gerekirse akış iki kez çalışır (özgün ölçekte kapı bakmak için)."""
    o = olcek_belirle(gri)
    if o.carpan == 1.0:
        return coz(gri), gri, o
    s = coz(gri)
    o = kapiyla_dogrula(o, [k.yaricap for k in s.kapilar])
    if o.carpan == 1.0:
        return s, gri, o
    yeni = olcekle(gri, o.carpan)
    return coz(yeni), yeni, o
