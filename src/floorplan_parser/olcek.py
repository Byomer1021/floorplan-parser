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
yapılar).

Akış küçültmeye çok duyarlı, büyütmeye daha az (olcumler §20): oda F1 0.95
katta 0.586, 1.0-1.15 katta 0.78 civarı, 1.25 katta 0.708. Kapı yarıçapı
eşiği 75, CVC-FP'de kapıların %5'lik dilimi 89 piksel. Bu yüzden:

- Hedef CVC-FP ölçeğinin ``HEDEF`` katı (iyi bandın ortası). Kestirim
  birkaç yüzde yanılsa da sayfa uçurumun altına düşmez.
- Ölü bölge asimetrik: kestirilen ölçek ``ALT`` ile ``UST`` arasındaysa
  görüntüye dokunulmaz.
- Büyütme piksel sayısıyla sınırlı (bellek ve süre).

Duvar kalınlığı ölçeği her planda göstermez. Kodla çizilen örnek evde duvar
ince, kapılar CVC-FP boyunda: duvar 0.65 diyor, plan aslında doğru ölçekte.
Bu yüzden ölçekleme önerilirse akış önce özgün ölçekte çalışır ve kapılara
bakılır (``kapiyla_dogrula``). Kapı genişliği gerçekte her planda 80-90 cm
civarı.

Denenip bırakılan: büyütmede kalem çizgilerini özgün kalınlıkta yeniden
çizmek (iskelet ve genişletme). CVC-FP'nin ince bölme duvarları (7-13
piksel) kalem eşiğinin altına düşüp çizgiye dönüştü, ölçeklenen planlarda oda
F1 0.75'ten 0.15'e indi (olcumler §20).
"""

import math
from collections.abc import Callable
from dataclasses import dataclass, replace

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
# Geliştirme planlarında bulunan 485 kapının yarıçap ortancası (piksel). Plan
# başına ortanca bunun 0.99-1.15 katı (olcumler §20).
KAPI_REFERANS = 91.1
EN_AZ_KAPI = 3
# Duvar ve kapı ölçeği bundan fazla ayrışırsa kapıya güvenilir. Sentetik
# ölçeklenmiş planlarda ayrışma hiç bu kadar olmadı (186 satır), örnek evde
# 1.5 kat.
AYRISMA = 1.25

_BOYUTLAR = np.unique(np.round(KALEM * 1.04 ** np.arange(80)).astype(int))
_BOYUTLAR = _BOYUTLAR[_BOYUTLAR <= 200]


@dataclass
class Olcek:
    kalinlik: float | None  # kestirilen duvar kalınlığı (piksel), None: kestirilemedi
    olcek: float | None  # kalınlık / REFERANS: planın CVC-FP'ye göre ölçeği
    carpan: float  # uygulanan çarpan, 1.0: dokunulmadı
    kapi: float | None = None  # özgün ölçekte bulunan kapılardan ölçek (bakıldıysa)
    kapiya_gore: bool = False  # duvar ve kapı ayrıştı, çarpan kapıdan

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


def _carpan(olcek: float, piksel: int) -> float:
    """Kestirilen ölçekten uygulanacak çarpan (ölü bölge ve sınırlar)."""
    if ALT <= olcek <= UST:
        return 1.0
    f = float(np.clip(HEDEF / olcek, EN_AZ, EN_COK))
    return min(f, float(np.sqrt(EN_COK_PIKSEL / piksel)))


def olcek_belirle(gri: np.ndarray) -> Olcek:
    """Gri sayfanın duvar kalınlığından ölçek çarpanı."""
    t = kalinlik_kestir(delik_doldur(ikile(gri), 4))
    if t is None:
        return Olcek(None, None, 1.0)
    s = t / REFERANS
    return Olcek(t, s, _carpan(s, gri.size))


def olcekle(gri: np.ndarray, carpan: float) -> np.ndarray:
    if carpan == 1.0:
        return gri
    yontem = cv2.INTER_AREA if carpan < 1 else cv2.INTER_LINEAR
    return cv2.resize(gri, None, fx=carpan, fy=carpan, interpolation=yontem)


def normallestir(gri: np.ndarray) -> tuple[np.ndarray, Olcek]:
    """(akışa verilecek sayfa, ölçek), yalnız duvar kalınlığından. Sonuç
    ölçeklenmiş sayfanın koordinatında. Özgün koordinata
    ``np.linalg.inv(o.matris)`` taşır."""
    o = olcek_belirle(gri)
    return olcekle(gri, o.carpan), o


def kapiyla_dogrula(o: Olcek, yaricaplar: list[float], piksel: int) -> Olcek:
    """Duvar kalınlığı ölçeklemeyi önerdiyse özgün ölçekte bulunan kapılara
    bakılır. En az ``EN_AZ_KAPI`` kapının yarıçap ortancası ölçeği verir.
    Duvar ve kapı ölçeği ``AYRISMA`` katından fazla ayrışırsa kapıya
    güvenilir (kapı CVC-FP boyundaysa sayfaya dokunulmaz). Kapı yoksa ya da
    iki ölçek uyuşuyorsa duvarın çarpanı kalır."""
    if o.carpan == 1.0 or o.olcek is None:
        return o
    if len(yaricaplar) < EN_AZ_KAPI:
        return o
    k = float(np.median(yaricaplar)) / KAPI_REFERANS
    if abs(math.log(k / o.olcek)) <= math.log(AYRISMA):
        return replace(o, kapi=k)
    return replace(o, kapi=k, carpan=_carpan(k, piksel), kapiya_gore=True)


def olcekli_coz(gri: np.ndarray, coz: Callable) -> tuple[object, np.ndarray, Olcek]:
    """Taranmış sayfa için: (sonuç, akışın çalıştığı sayfa, ölçek). ``coz``
    gri sayfadan ``PlanSonucu`` döner (``akis.plani_coz``). Ölçekleme
    önerilirse akış önce özgün ölçekte çalışır (kapılara bakmak için)."""
    o = olcek_belirle(gri)
    if o.carpan == 1.0:
        return coz(gri), gri, o
    s = coz(gri)
    o = kapiyla_dogrula(o, [k.yaricap for k in s.kapilar], gri.size)
    if o.carpan == 1.0:
        return s, gri, o
    yeni = olcekle(gri, o.carpan)
    return coz(yeni), yeni, o
