"""Duvar stili: taralı ve çift çizgili duvarı boyayıp dolu duvar akışına
hazırlar (kararlar K-011, olcumler §22).

Akış dolu (içi siyah) duvar varsayıyor: duvar kalın mürekkepten bulunuyor.
Taralı duvarda iki ince kontur ve arada çapraz tarama, çift çizgili duvarda
iki paralel çizgi ve arada beyaz kanal var. Kalın mürekkep yok, akış duvar
bulamıyor. Bu modül duvarın içini siyaha boyar, akışa dokunulmaz.

Çözümleme sayfanın uzun kenarı ``A4_UZUN`` olacak şekilde ölçeklenmiş bir
kopyada yapılır (eşikler A4 300 dpi'a göre), boyama maskesi özgün boyuta
taşınır.

1. **Kapı.** Kalın mürekkep (``KALIN`` piksellik kare açmadan sonra kalan)
   sayfanın ``DOLU_ESIK``'inden fazlaysa plan dolu sayılır, görüntüye
   dokunulmaz. Geliştirmenin 62 dolu planında en az 0.016, taralı ve çift
   çizgili planlarda en çok 0.0022.
2. **Tarama.** Tarama çizgileri beyazı birbirinin aynısı minik hücrelere
   böler. Alanı ``HUCRE_EN_COK``'tan küçük beyaz bileşenlerin yoğun olduğu
   bölge taralı duvar. Bu bölge sayfanın ``TARAMA_ESIK``'inden azsa (yazı
   harflerinin içi) boyanmaz.
3. **Çift çizgi.** Duvarın içi uçları kapatılmış ince uzun bir beyaz
   bileşen: genişliği (uzaklık dönüşümünün iki katı) en çok ``KANAL_EN_COK``,
   alanı genişliğinin karesinin en az ``KANAL_UZUN`` katı, kenar çizgisi en
   az ``KANAL_KENAR`` piksel kalın. Kalınlık şartı tablo satırlarını,
   merdiven basamaklarını ve pencerenin ince çizgilerini ayırıyor.

4. **Fotoğrafta bulanık tarama** (``acik_seritler``, yalnız fotoğraf yolu).
   A4'te 2-3 piksel aralıklı sık tarama fotoğrafta açık gri bir şeride
   döner. Otsu onu mürekkep sayar (kapı "dolu" der), fotoğraf ikilemesi
   (kâğıttan 50 seviye koyu, ``foto.foto_ikile``) kâğıt sayar, akış duvarı
   görmez. Otsu eşiği kâğıt-50'nin üstündeyse sayfadaki kalın ve dar
   (``SERIT_EN_COK``) koyu şeritlerin açık kısmı siyaha boyanır. Dolu
   duvarlı fotoğraflarda Otsu eşiği kâğıt-50'nin altında (geliştirmede 151-
   157 ile 201), adım hiçbir şey yapmaz.

Boyanan planda ölçek katmanı (K-014) atlanır, sayfa A4 boyutunda kalır:
geliştirmede boyanan 16 planda ölçek katmanı sonucu kötüleştirdi (taralıda
doldurulan duvar ince görünüp sayfa büyütüldü, çift çizgide kapıya göre
küçültülüp pencerenin ince çizgileri kayboldu).
"""

from dataclasses import dataclass, replace

import cv2
import numpy as np
from scipy import ndimage

from floorplan_parser.onisleme import ikile

A4_UZUN = 3508
KALIN = 9
DOLU_ESIK = 0.005
HUCRE_EN_COK = 100  # piksel, A4 ölçeğinde
HUCRE_PENCERE = 9
HUCRE_YOGUNLUK = 0.3
TARAMA_ESIK = 0.008
KANAL_EN_AZ, KANAL_EN_COK = 4, 40  # genişlik, piksel
KANAL_UZUN = 4.0
KANAL_KENAR = 5.0
SERIT_FARK = 50  # foto.foto_ikile'nin kâğıt farkı
SERIT_KAGIT = 25  # şerit eşiği: Otsu ya da kâğıttan bu kadar koyu
SERIT_EN_COK = 60  # şerit genişliği en çok (piksel, A4)
INCE_BOY = 80  # ince çift çizgi yedeği: uzun yatay/dikey çizgi en az (piksel, A4)
INCE_ARALIK = (4, 60)  # çift çizgi aralığı (piksel, A4)
INCE_TOL = 0.25  # en sık aralığa göre pay
INCE_EN_AZ = 0.002  # boyanan alan sayfanın bundan azıysa yok sayılır


@dataclass
class Stil:
    ad: str  # "dolu", "taralı", "çift çizgi", "taralı ve çift çizgi", "ince çift çizgi", "bilinmiyor"
    kalin_pay: float  # kalın mürekkep / sayfa (A4 ölçeğinde)
    tarama_pay: float = 0.0  # boyanan tarama bölgesi / sayfa
    kanal_pay: float = 0.0  # boyanan kanal / sayfa
    serit_pay: float = 0.0  # fotoğrafta boyanan açık şerit / sayfa
    ince_pay: float = 0.0  # ince çift çizgi yedeğinin boyadığı / sayfa

    @property
    def boyandi(self) -> bool:
        return self.tarama_pay > 0 or self.kanal_pay > 0 or self.serit_pay > 0 or self.ince_pay > 0


def a4_olcekle(gri: np.ndarray) -> tuple[np.ndarray, float]:
    """Uzun kenarı ``A4_UZUN`` olacak şekilde (görüntü, çarpan)."""
    f = A4_UZUN / max(gri.shape[:2])
    if abs(f - 1) < 1e-9:
        return gri, 1.0
    yontem = cv2.INTER_AREA if f < 1 else cv2.INTER_LINEAR
    return cv2.resize(gri, None, fx=f, fy=f, interpolation=yontem), f


def kalin_pay(ikili: np.ndarray) -> float:
    acik = cv2.morphologyEx(ikili, cv2.MORPH_OPEN, np.ones((KALIN, KALIN), np.uint8))
    return cv2.countNonZero(acik) / ikili.size


def tarama_bolgesi(etiket: np.ndarray, alan: np.ndarray) -> np.ndarray:
    """Minik beyaz hücrelerin yoğun olduğu bölge (bool)."""
    minik = alan <= HUCRE_EN_COK
    minik[0] = False  # 0: mürekkep
    hucre = minik[etiket]
    yog = cv2.blur(hucre.astype(np.float32), (HUCRE_PENCERE, HUCRE_PENCERE))
    # Bölgenin kendisi değil yoğun bölgedeki hücreler: hücreler konturun
    # içinde, boyama duvarın dışına taşmaz. Bir piksel genişletme aradaki
    # tarama çizgilerini de kapatır.
    hucre = (hucre & (yog >= HUCRE_YOGUNLUK)).astype(np.uint8)
    return cv2.dilate(hucre, np.ones((3, 3), np.uint8)) > 0


def kanallar(ikili: np.ndarray, etiket: np.ndarray, istat: np.ndarray) -> np.ndarray:
    """Çift çizgili duvarın içi olan beyaz bileşenler (bool)."""
    n = len(istat)
    idx = np.arange(n)
    beyaz = (etiket > 0).astype(np.uint8)
    uzak = cv2.distanceTransform(beyaz, cv2.DIST_L2, 3)
    gen = 2 * ndimage.maximum(uzak, etiket, idx)
    alan = istat[:, cv2.CC_STAT_AREA].astype(np.float64)
    x, y, w, h = (istat[:, i] for i in range(4))
    yuk, gen_s = ikili.shape
    icerde = (x > 0) & (y > 0) & (x + w < gen_s) & (y + h < yuk)
    aday = (
        (gen >= KANAL_EN_AZ)
        & (gen <= KANAL_EN_COK)
        & (alan >= KANAL_UZUN * np.maximum(gen, 1) ** 2)
        & icerde
    )
    aday[0] = False
    if not aday.any():
        return np.zeros(ikili.shape, bool)
    # Kenar çizgisi kalınlığı: mürekkebin uzaklık dönüşümü çizgi ortasında
    # yarı kalınlık, 7x7 en büyükle kenara yayılır. Bileşenin çevresindeki
    # mürekkep piksellerinin ortancası.
    murekkep = cv2.distanceTransform((ikili > 0).astype(np.uint8), cv2.DIST_L2, 3)
    kalinlik = cv2.dilate(murekkep, np.ones((7, 7), np.uint8)) * 2
    komsu = cv2.dilate(etiket.astype(np.float32), np.ones((3, 3), np.uint8)).astype(np.int32)
    halka = (ikili > 0) & aday[komsu]
    hl, hk = komsu[halka], kalinlik[halka]
    sira = np.argsort(hl, kind="stable")
    hl, hk = hl[sira], hk[sira]
    sec = np.nonzero(aday)[0]
    bas, son = np.searchsorted(hl, sec), np.searchsorted(hl, sec, side="right")
    kabul = np.zeros(n, bool)
    for i, b, e in zip(sec, bas, son, strict=True):
        if e > b and np.median(hk[b:e]) >= KANAL_KENAR:
            kabul[i] = True
    return kabul[etiket]


def _beyaz_kosular(cizgi: np.ndarray, en_az: int, en_cok: int) -> np.ndarray:
    """Her sütunda iki çizgi pikseli arasındaki beyaz koşular, (sütun, baş,
    son) satırları. Boyu [en_az, en_cok] aralığında olanlar."""
    a = (cizgi > 0).astype(np.int8)
    fark = np.diff(
        np.vstack([np.zeros((1, a.shape[1]), np.int8), a, np.zeros((1, a.shape[1]), np.int8)]),
        axis=0,
    )
    out = []
    for x in np.flatnonzero(a.any(axis=0)):
        bas = np.flatnonzero(fark[:, x] == 1)
        son = np.flatnonzero(fark[:, x] == -1)
        if len(bas) < 2:
            continue
        b, s = bas[1:], son[:-1]  # beyaz koşu: bir çizginin sonundan sonrakinin başına
        boy = b - s
        sec = (boy >= en_az) & (boy <= en_cok)
        out.extend((x, int(p), int(q)) for p, q in zip(s[sec], b[sec], strict=True))
    return np.array(out, np.int64).reshape(-1, 3)


def ince_cift_cizgi(ikili: np.ndarray) -> np.ndarray | None:
    """İnce çift çizgili duvar yedeği (bool, A4 ölçeğinde) ya da None.

    CAD çıktılarında duvar iki ince paralel çizgi ve uçları kapı boşluğunda
    kapatılmamış. Kanal kapalı bir beyaz bileşen değil, ``kanallar`` bulamıyor
    (olcumler §25). Uzun yatay ve dikey ince çizgiler (``INCE_BOY`` piksellik
    açma) ayrılır, aralarındaki dik beyaz koşulardan en sık aralığa
    ``INCE_TOL`` kadar yakın olanlar doldurulur. Köşe ve kavşaklardaki kare
    boşluklar en sık aralık kadar bir kapamayla kapanır.
    """
    en_az, en_cok = INCE_ARALIK
    yonler = []
    for yatay in (True, False):
        se = np.ones((1, INCE_BOY), np.uint8) if yatay else np.ones((INCE_BOY, 1), np.uint8)
        cizgi = cv2.morphologyEx(ikili, cv2.MORPH_OPEN, se)
        yonler.append((yatay, _beyaz_kosular(cizgi if yatay else cizgi.T, en_az, en_cok)))
    boylar = np.concatenate([k[:, 2] - k[:, 1] for _, k in yonler])
    if len(boylar) == 0:
        return None
    mod = int(np.argmax(np.bincount(boylar, weights=None)))
    alt, ust = (1 - INCE_TOL) * mod, (1 + INCE_TOL) * mod
    dolgu = np.zeros(ikili.shape, np.uint8)
    for yatay, k in yonler:
        boy = k[:, 2] - k[:, 1]
        k = k[(boy >= alt) & (boy <= ust)]
        d = np.zeros(ikili.shape if yatay else ikili.shape[::-1], np.uint8)
        for x, p, q in k:
            d[p:q, x] = 255
        dolgu = np.maximum(dolgu, d if yatay else d.T)
    dolgu = cv2.morphologyEx(dolgu, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    dolgu = cv2.morphologyEx(dolgu, cv2.MORPH_CLOSE, np.ones((mod + 4, mod + 4), np.uint8))
    m = dolgu > 0
    return m if m.mean() >= INCE_EN_AZ else None


def stil_coz(gri: np.ndarray) -> tuple[Stil, np.ndarray | None]:
    """(stil, boyanacak maske özgün boyutta ya da None)."""
    a4, f = a4_olcekle(gri)
    ikili = ikile(a4)
    kp = kalin_pay(ikili)
    if kp >= DOLU_ESIK:
        return Stil("dolu", kp), None
    beyaz = (ikili == 0).astype(np.uint8)
    _, etiket, istat, _ = cv2.connectedComponentsWithStats(beyaz, connectivity=4)
    tarama = tarama_bolgesi(etiket, istat[:, cv2.CC_STAT_AREA])
    tp = float(tarama.mean())
    if tp < TARAMA_ESIK:
        tarama[:] = False
        tp = 0.0
    kanal = kanallar(ikili, etiket, istat)
    kn = float(kanal.mean())
    ad = {
        (True, True): "taralı ve çift çizgi",
        (True, False): "taralı",
        (False, True): "çift çizgi",
        (False, False): "bilinmiyor",
    }[(tp > 0, kn > 0)]
    stil = Stil(ad, kp, tp, kn)
    boya = tarama | kanal
    if not stil.boyandi:
        # Yedek: kapalı kanal yok ama ince çift çizgi olabilir (CAD çıktısı).
        ince = ince_cift_cizgi(ikili)
        if ince is None:
            return stil, None
        stil = Stil("ince çift çizgi", kp, ince_pay=float(ince.mean()))
        boya = ince
    # Kanal ile kenar çizgisi arasında yeniden boyutlandırmadan kalan boşluk
    # olmasın: bir piksel genişletilir.
    maske = cv2.dilate(boya.astype(np.uint8), np.ones((3, 3), np.uint8))
    if f != 1.0:
        maske = cv2.resize(maske, gri.shape[1::-1], interpolation=cv2.INTER_NEAREST)
    return stil, maske > 0


def acik_seritler(sayfa: np.ndarray) -> np.ndarray | None:
    """Fotoğraf sayfasında bulanıklaşmış taramanın kâğıt-50'den açık kısmı
    (bool) ya da None. ``sayfa`` düzeltilmiş fotoğraf sayfası (A4 300 dpi).

    Şerit iki eşikle aranır, Otsu (+2) ve kâğıt-25. Şerit çoğu zaman tam
    Otsu eşiğinde duruyor, tek eşikte bir gri seviye bile sonucu değiştiriyor.
    Kapsayıcı eşikte şeritler komşu yapılarla birleşip genişlik süzgecine
    takılabiliyor, bu yüzden iki eşik ayrı süzülüp birleştirilir."""
    kagit = float(np.median(sayfa))
    t, _ = cv2.threshold(sayfa, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    if t <= kagit - SERIT_FARK:
        return None
    maske = np.zeros(sayfa.shape, bool)
    for esik in (t + 2, kagit - SERIT_KAGIT):
        koyu = np.where(sayfa <= esik, 255, 0).astype(np.uint8)
        kalin = cv2.morphologyEx(koyu, cv2.MORPH_OPEN, np.ones((KALIN, KALIN), np.uint8))
        n, etiket = cv2.connectedComponents(kalin)
        uzak = cv2.distanceTransform((kalin > 0).astype(np.uint8), cv2.DIST_L2, 3)
        dar = 2 * ndimage.maximum(uzak, etiket, np.arange(n)) <= SERIT_EN_COK
        dar[0] = False
        maske |= dar[etiket]
    yeni = maske & (sayfa > kagit - SERIT_FARK)
    return yeni if yeni.any() else None


def foto_duvar_doldur(sayfa: np.ndarray) -> tuple[np.ndarray, Stil]:
    """Fotoğraf sayfası için: önce açık şeritler (``acik_seritler``), sonra
    ``duvar_doldur``. Şerit boyandıysa ve sonra plan dolu göründüyse stil
    taralı sayılır."""
    serit = acik_seritler(sayfa)
    if serit is not None:
        sayfa = sayfa.copy()
        sayfa[serit] = 0
    sayfa, st = duvar_doldur(sayfa)
    if serit is not None:
        ad = "taralı" if st.ad in ("dolu", "bilinmiyor", "ince çift çizgi") else st.ad
        st = replace(st, ad=ad, serit_pay=float(serit.mean()))
    return sayfa, st


def duvar_doldur(gri: np.ndarray) -> tuple[np.ndarray, Stil]:
    """Taralı ve çift çizgili duvarın içini siyaha boyar. Dolu planda ve stil
    bulunamazsa ``gri``'nin kendisi döner (kopya değil)."""
    stil, maske = stil_coz(gri)
    if maske is None:
        return gri, stil
    yeni = gri.copy()
    yeni[maske] = 0
    return yeni, stil
