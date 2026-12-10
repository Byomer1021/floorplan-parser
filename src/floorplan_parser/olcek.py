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
İnternetten bulunan eşyalı bir planda tersi: kapıya göre duvar CVC-FP'dekinin
2.2 katı ince. Plan A4'e açılınca duvar CVC-FP kalınlığına geliyor, kapılar
2.2 kat büyük kalıyor (olcumler §21). Bu yüzden akış önce özgün ölçekte
çalışır ve kapılara her planda bakılır (``olcek_karari``). Kapı genişliği
gerçekte her planda 80-90 cm civarı. Plan başına kapı ölçeği taramada
yarıçapların ortancası, fotoğrafta üst çeyreği: telefonla çekilen sayfada
mobilya kavisleri ve kopuk yaylar küçük yarıçapla bulunup ortancayı aşağı
çekiyordu (olcumler §31). Kapı az bulunup duvarla çelişirse akış kapının
önerdiği ölçekte bir kez daha çalışır (teyit yoklaması, olcumler §33).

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
# Basılıp telefonla çekilen sayfada duvar taramadakinden ince ölçülüyor: 15
# gerçek fotoğrafta fotoğraf/tarama kestirim oranı ortanca 0.970 (0.950-0.992).
# Sentetik fotoğrafta bu sapma yok (62 plan, oran ortanca 1.001). Doğru ölçekte
# basılmış planların yarısı ALT'ın altına düşüp 1.11 kat büyütülüyordu, oda F1
# o fotoğraflarda 0.62'den 0.53'e iniyordu (olcumler §27). Fotoğrafta duvar
# kararının alt sınırı bu kadar aşağıda (0.97 x 0.97). Kapı ölçeğinde sapma
# görülmedi, kapıya göre karar ALT ile kalır.
ALT_FOTO = 0.94
EN_AZ, EN_COK = 0.3, 3.0  # çarpan sınırları
EN_COK_PIKSEL = 36e6  # ölçeklenmiş sayfa en çok (A4 300 dpi'ın 4 katı kadar)
EN_AZ_ALAN = 0.001  # kalın mürekkep görüntü alanının bundan azıysa kestirim yok
# Geliştirme planlarında bulunan 485 kapının yarıçap ortancası (piksel). Plan
# başına ortanca bunun 0.99-1.15 katı (olcumler §20).
KAPI_REFERANS = 91.1
EN_AZ_KAPI = 3
# Plan başına kapı ölçeği yarıçapların bu niceliğinden. Taramada ortanca.
KAPI_NICELIK = 0.5
# Fotoğrafta üst çeyrek. Telefonla çekilen sayfada mobilya kavisleri, kopuk
# yaylar ve çift kanadın tek yaprağı gerçek kapılardan küçük yarıçapla
# bulunuyor, ortancayı aşağı çekiyordu. Farklı ölçekte basılmış iki planın
# 11 fotoğrafında çarpan ortancayla 0.62 ile 1.43, üst çeyrekle 0.59 ile
# 0.83 arasında (olcumler §31). Taramada bırakıldı: eşyalı planda doğru
# kararı bozdu.
KAPI_NICELIK_FOTO = 0.75
# Duvar ve kapı ölçeği bundan fazla ayrışırsa kapıya güvenilir. Sentetik
# ölçeklenmiş planlarda ayrışma hiç bu kadar olmadı (186 satır), örnek evde
# 1.5 kat.
AYRISMA = 1.25
# Özgün ölçekte az kapı bulununca akış bu katta bir kez daha çalışır: CVC-FP
# boyunun 2.2 ile 4.4 katı arasındaki kapılar arama sınırına girer.
YOKLAMA = 0.5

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


def _carpan(olcek: float, piksel: int, alt: float = ALT) -> float:
    """Kestirilen ölçekten uygulanacak çarpan (ölü bölge ve sınırlar)."""
    if alt <= olcek <= UST:
        return 1.0
    f = float(np.clip(HEDEF / olcek, EN_AZ, EN_COK))
    return min(f, float(np.sqrt(EN_COK_PIKSEL / piksel)))


def olcek_belirle(gri: np.ndarray, alt: float = ALT) -> Olcek:
    """Gri sayfanın duvar kalınlığından ölçek çarpanı. ``alt``: ölü bölgenin
    alt sınırı (fotoğrafta ``ALT_FOTO``)."""
    t = kalinlik_kestir(delik_doldur(ikile(gri), 4))
    if t is None:
        return Olcek(None, None, 1.0)
    s = t / REFERANS
    return Olcek(t, s, _carpan(s, gri.size, alt))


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


def _kapi_olcegi(yaricaplar: list[float], nicelik: float | None) -> float:
    q = KAPI_NICELIK if nicelik is None else nicelik
    if q == 0.5:
        return float(np.median(yaricaplar)) / KAPI_REFERANS
    return float(np.quantile(yaricaplar, q)) / KAPI_REFERANS


def kapiyla_dogrula(
    o: Olcek, yaricaplar: list[float], piksel: int, nicelik: float | None = None
) -> Olcek:
    """Duvar ölçeği kapılarla sınanır. En az ``EN_AZ_KAPI`` kapının
    yarıçaplarının ``nicelik`` noktası ölçeği verir (kapı genişliği gerçekte
    her planda 80-90 cm civarı). ``nicelik`` verilmezse ``KAPI_NICELIK``
    (ortanca), fotoğrafta ``KAPI_NICELIK_FOTO``. Duvar ve kapı ölçeği
    ``AYRISMA`` katından fazla ayrışırsa ya da duvar kestirilemediyse kapıya
    güvenilir. Kapı yoksa ya da iki ölçek uyuşuyorsa duvarın kararı kalır."""
    if len(yaricaplar) < EN_AZ_KAPI:
        return o
    k = _kapi_olcegi(yaricaplar, nicelik)
    if o.olcek is not None and abs(math.log(k / o.olcek)) <= math.log(AYRISMA):
        return replace(o, kapi=k)
    return replace(o, kapi=k, carpan=_carpan(k, piksel), kapiya_gore=True)


def olcek_karari(
    gri: np.ndarray, s, coz: Callable, alt: float = ALT, nicelik: float | None = None
) -> Olcek:
    """Sayfanın ölçek çarpanı. ``s``: özgün ölçekteki sonuç (``PlanSonucu``),
    ``coz``: gri sayfadan ``PlanSonucu`` (yoklama için). ``alt``: duvar
    kararında ölü bölgenin alt sınırı (fotoğrafta ``ALT_FOTO``). ``nicelik``:
    kapı yarıçaplarının hangi noktası (fotoğrafta ``KAPI_NICELIK_FOTO``).

    Duvar kalınlığı kestirilir, özgün ölçekte bulunan kapılarla sınanır
    (``kapiyla_dogrula``). Özgün ölçekte ``EN_AZ_KAPI``'dan az kapı varsa
    kapılar arama sınırının (genişlik en çok 200 piksel) dışında olabilir:
    duvarları kapıya göre ince çizilmiş plan büyütülünce duvar CVC-FP
    kalınlığına gelirken kapı yarıçapı 200 pikseli geçer (eşyalı planda 2.7
    katta 220 piksel, olcumler §21). O zaman akış ``YOKLAMA`` katında bir kez
    daha çalışır, kapılara orada bakılır.

    Teyit yoklaması, öbür yön: yoklamada da yeterli kapı yok, duvar büyütme
    diyor ama özgün ölçekte bulunan az sayıdaki kapı duvarın ölçeğinden
    ``AYRISMA`` katından fazla büyük. Duvarı kapıya göre ince çizilmiş planda
    büyütme kapıları da büyütüp kaybettiriyordu (olcumler §33). Akış bu
    kapıların önerdiği çarpanda bir kez daha çalışır. Orada en az
    ``EN_AZ_KAPI`` kapı bulunursa onlarla sınanır, yoksa duvarın kararı kalır.
    Tek bir sahte yay kararı çeviremez: küçük çizilmiş CVC-FP planlarında
    özgün ölçekte bulunan sahte yayın önerdiği çarpanda hiç kapı çıkmadı.
    """
    o = olcek_belirle(gri, alt)
    ozgun = [k.yaricap for k in s.kapilar]
    yaricap = ozgun
    if len(yaricap) < EN_AZ_KAPI:
        y = coz(olcekle(gri, YOKLAMA))
        yaricap = [k.yaricap / YOKLAMA for k in y.kapilar]
    if len(yaricap) < EN_AZ_KAPI and ozgun and o.carpan > 1 and o.olcek is not None:
        k = _kapi_olcegi(ozgun, nicelik)
        f = _carpan(k, gri.size)
        if k > o.olcek * AYRISMA and f != 1.0:
            t = coz(olcekle(gri, f))
            yaricap = [r.yaricap / f for r in t.kapilar]
    return kapiyla_dogrula(o, yaricap, gri.size, nicelik)


def olcekli_coz(gri: np.ndarray, coz: Callable) -> tuple[object, np.ndarray, Olcek]:
    """Taranmış sayfa için: (sonuç, akışın çalıştığı sayfa, ölçek). ``coz``
    gri sayfadan ``PlanSonucu`` döner (``akis.plani_coz``). Akış önce özgün
    ölçekte çalışır, ölçekleme gerekirse bir kez daha."""
    s = coz(gri)
    o = olcek_karari(gri, s, coz)
    if o.carpan == 1.0:
        return s, gri, o
    yeni = olcekle(gri, o.carpan)
    return coz(yeni), yeni, o
