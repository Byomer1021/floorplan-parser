"""Fotoğraftan sayfaya: kâğıdı bul, perspektifi düzelt, ışığı düzelt.

Masadaki bir kat planının açılı telefon fotoğrafı, akışın beklediği taranmış
sayfaya çevrilir (kararlar K-010). Kâğıt düz bir yüzey olduğu için açılı
fotoğrafı tek bir homografi düzeltir. Bütün adımlar klasik: eşikleme,
morfoloji, kontur, doğru uydurma, homografi. Öğrenilmiş model yok (K-002).

Varsayım: kâğıt masadan açık ya da renkçe ayrı (renksiz kâğıt, renkli masa,
``kagit_bul``'un renk turu) ve dört köşesi fotoğrafın içinde. Kâğıt
boyutu A4 kabul edilir ve sayfa 300 dpi'a (CVC-FP taramalarının ölçeği)
düzeltilir. Başka boyutta kâğıt ya da başka ölçekte çizim için
``fotograftan_coz(..., olcek=True)`` (``olcek.normallestir``, K-014).
"""

import math

import cv2
import numpy as np

from floorplan_parser.akis import PlanSonucu, plani_coz
from floorplan_parser.olcek import ALT_FOTO, KAPI_NICELIK_FOTO, Olcek, olcek_karari, olcekle
from floorplan_parser.renk import Renk, renk_uygula
from floorplan_parser.stil import Stil, foto_duvar_doldur

A4_300DPI = (2480, 3508)  # kısa, uzun kenar (piksel)
_KUCUK = 1000  # kâğıt aramada görüntünün uzun kenarı

# Buruşuk ve katlanmış kâğıt (olcumler §28). Bileşenin dolu dış konturu /
# dışbükey zarfı: düz kâğıt fotoğraflarında 0.987-0.995, buruşukta
# 0.886-0.964, masaya sızmış Otsu bileşeninde 0.787.
_KATILIK = 0.85
# Köşeye yakın kenar parçası: köşeden kenar uzunluğunun bu oranları arası ve
# kenar yönünden en çok bu kadar derece sapan kontur noktaları.
_YEREL = (0.03, 0.2)
_YEREL_ACI = 25.0
# Yerel köşe iki koşulla alınır (olcumler §28). (1) Komşu kenarlardan biri
# kıvrık: kenar noktalarının bütün kenar doğrusuna dik uzaklığının 80.
# yüzdeliği _KENAR_KIVRIK pikselden büyük. Düz gerçek fotoğrafta en çok 3.3,
# buruşuk ve katlanmış kâğıdın bükük kenarında 9-20. (2) Bütün kenardan ve
# köşeye yakın parçadan bulunan köşeler _KOSE_AYRISMA pikselden çok ayrışıyor.
# Düz kâğıtta ayrışma en çok 6.9 px, katlanmış kâğıdın bükük kenarında
# 200-370 px. 15 ile 60 denendi: hafif buruşuk P1'de 60 daha iyi (köşe eski
# yöntemde kalıyor), P8'i ölçek kararsızlığı ayırt ettirmiyor. Yalnız (2)
# yetmedi: bir sentetik fotoğrafta arka plandaki ışık bandı yerel parçayı
# çekti, düz kenarda köşe 62 px kaydı. Örneklerin yarısından çoğunda bantta
# basamak yoksa (en dik geçiş _BASAMAK_YOK gri seviyeden küçük) kenar da
# kıvrık sayılır. Düz gerçek fotoğrafların 96 kenarında bu oran 95'inde 0,
# birinde yüzde 17.
_KENAR_KIVRIK = 6.0
_BASAMAK_YOK = 2.0
_KOSE_AYRISMA = 60.0
# Renk turu (olcumler §32). Krem bahçe masasında, parlamada ya da beyaz
# yüzeyde kâğıt griden ayrılmıyor. Kâğıt renksiz, masa çoğunlukla değil. Lab
# kroması bu çarpanla gri seviyeye ölçeklenir, kenarı gri kenara eklenir. 3 ile
# 4 aynı sonucu verdi, 6 daha az kâğıt buldu.
_KROMA_CARPAN = 4.0
# Dörtgenin karşılıklı kenar ortalamaları oranı bundan büyükse kâğıt değil,
# o tur boş sayılır (olcumler §33). A4 1.41. Doğru bulunan 646 gerçek ve
# sentetik kâğıtta en çok 1.87. Çıtalı masada bir çıta 13.6 ile kâğıt sanıldı.
_EN_BOY = 4.0


def kose_sirala(kose: np.ndarray) -> np.ndarray:
    """Dört noktayı sol üst, sağ üst, sağ alt, sol alt sırasına koyar.

    x+y ve y-x'in en küçüğü ve en büyüğüyle. Kâğıt karede 45 dereceye yakın
    dönmüşse aynı nokta iki kez seçilebiliyor (ikinci gerçek fotoğraf
    setinde kâğıt bulma bu yüzden çöktü). O zaman noktalar merkez çevresinde
    açıya göre, görüntüde saat yönünde dizilir, x+y'si en küçük olandan
    başlanır. Kural dört ayrı nokta verdiyse sıra eskisiyle aynı."""
    kose = np.asarray(kose, np.float64).reshape(4, 2)
    toplam, fark = kose.sum(1), kose[:, 1] - kose[:, 0]
    sira = [np.argmin(toplam), np.argmin(fark), np.argmax(toplam), np.argmax(fark)]
    if len(set(sira)) == 4:
        return kose[sira]
    merkez = kose.mean(0)
    dongu = list(np.argsort(np.arctan2(kose[:, 1] - merkez[1], kose[:, 0] - merkez[0])))
    bas = dongu.index(np.argmin(toplam))
    return kose[dongu[bas:] + dongu[:bas]]


def _dogru_kesisimi(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """(vx, vy, x0, y0) biçimindeki iki doğrunun kesişimi."""
    (ax, ay, ax0, ay0), (bx, by, bx0, by0) = a, b
    m = np.array([[ax, -bx], [ay, -by]])
    t, _ = np.linalg.solve(m, [bx0 - ax0, by0 - ay0])
    return np.array([ax0 + t * ax, ay0 + t * ay])


def _parlak_bolge(kucuk: np.ndarray) -> np.ndarray:
    """Otsu ile açık bölge. Çizim çizgileri kapamayla kapanır."""
    _, acik = cv2.threshold(kucuk, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    return cv2.morphologyEx(acik, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))


def _kroma(kucuk_rgb: np.ndarray) -> np.ndarray:
    """Lab kroması (a ve b'nin 128'den uzaklığı) ``_KROMA_CARPAN`` ile gri
    seviyeye ölçekli. Renksiz kâğıt koyu, renkli masa açık çıkar."""
    lab = cv2.cvtColor(kucuk_rgb, cv2.COLOR_RGB2LAB).astype(np.float32)
    kroma = np.hypot(lab[..., 1] - 128, lab[..., 2] - 128) * _KROMA_CARPAN
    return np.clip(kroma, 0, 255).astype(np.uint8)


def _kenarla_kapali_bolge(
    kucuk: np.ndarray, genis: int = 5, kroma: np.ndarray | None = None
) -> np.ndarray:
    """Kenarlarla çevrili bölge: Canny kenarları kalınlaştırılır, görüntünün
    çerçevesinden kenara çarpmadan ulaşılabilen her yer masa sayılır, gerisi
    kâğıt. Masa bir yerde kâğıttan parlaksa Otsu kâğıdı masaya sızdırır. Kâğıdın
    kenarı ise ışıktan bağımsız güçlü bir basamak. ``genis``: kalınlaştırma
    çekirdeği, kâğıt kenarındaki boşluğu kapatır. ``kroma`` verilirse
    (``_kroma``) onun Canny kenarları da eklenir: griyle aynı parlaklıktaki
    renkli masada kâğıdın sınırı ancak böyle kapanıyor."""
    kenar = cv2.Canny(kucuk, 20, 60)
    if kroma is not None:
        kenar |= cv2.Canny(kroma, 20, 60)
    kenar = cv2.dilate(kenar, np.ones((genis, genis), np.uint8))
    _, etiket = cv2.connectedComponents((kenar == 0).astype(np.uint8), connectivity=4)
    cerceve = np.unique(np.concatenate([etiket[0], etiket[-1], etiket[:, 0], etiket[:, -1]]))
    # Bilinen tuhaflık: etiket 0 kenar piksellerinin kendisi. Çerçeveye hiç
    # kenar değmezse kenar bandı da bölgeye katılır (gerçek fotoğrafta çerçevede
    # hep kenar var). Düzeltmek 430 sentetik fotoğrafın 9'unda köşeyi 0.2-0.6
    # piksel oynattığı için bırakıldı (olcumler §28).
    bolge = ~np.isin(etiket, cerceve)
    return cv2.morphologyEx(bolge.astype(np.uint8) * 255, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))


def _en_buyuk_ic_bilesen(maske: np.ndarray, en_az: float = 0.1) -> np.ndarray | None:
    """Çerçeveye değmeyen, görüntünün en az ``en_az`` kadarı olan en büyük
    bileşen. Kâğıdın dört köşesi fotoğrafın içinde varsayılıyor. Çerçeveye
    değen bileşen masaya sızmıştır."""
    n, etiket, istat, _ = cv2.connectedComponentsWithStats(maske, connectivity=4)
    h, w = maske.shape
    en_iyi, en_iyi_alan = None, en_az * maske.size
    for i in range(1, n):
        x, y, gen, yuk, alan = istat[i]
        if x == 0 or y == 0 or x + gen == w or y + yuk == h:
            continue
        if alan > en_iyi_alan:
            en_iyi, en_iyi_alan = i, alan
    return None if en_iyi is None else (etiket == en_iyi).astype(np.uint8)


def kagit_bul(gri: np.ndarray, renkli: np.ndarray | None = None) -> np.ndarray | None:
    """Kâğıdın dört köşesi (sol üst, sağ üst, sağ alt, sol alt, x y), yoksa None.

    Küçültülmüş ve bulanıklaştırılmış görüntüde kâğıt bölgesi (önce parlaklık,
    olmazsa kenar), en büyük bileşenin dışbükey zarfından dörtgen. Köşeler,
    her kenara yakın kontur noktalarına uydurulan doğruların kesişimiyle, sonra
    tam çözünürlükte iyileştirilir.

    Bileşen önce görüntünün en az yüzde 10'u olarak aranır. İki yol da
    bulamazsa yüzde 5 ile bir kez daha. Kenar yolunda çizimin içi kenarla
    dolu, bileşen kâğıdın çizimsiz kısmı: yoğun renkli bir planın gerçek
    fotoğrafında kâğıt karenin yüzde 24-27'siyken bileşen yüzde 9'du
    (olcumler §27). İkinci tur yalnız ilk turun boş döndüğü fotoğrafı
    etkiler.

    Buruşuk ya da katlanmış kâğıtta (olcumler §28) üç ek. Katılığı (dolu dış
    kontur / dışbükey zarf) ``_KATILIK`` altındaki bileşen atlanır: Otsu
    bölgesi masaya sızmıştır. Köşe hem bütün kenara hem köşeye yakın kenar
    parçasına uydurulan doğrulardan bulunur. Komşu kenar kıvrıksa ve ikisi
    ``_KOSE_AYRISMA``'dan çok ayrışıyorsa yerel köşe alınır. Hiçbir aday yoksa
    kenar yolu kalın kenarla (boşluklu kâğıt kenarı) bir kez daha denenir. Düz
    kâğıdın gerçek ve sentetik fotoğraflarında bu eklerin hiçbiri devreye
    girmiyor, köşeler aynı.

    ``renkli`` (aynı boyutta RGB) verilirse ve bütün turlar boş dönerse renk
    turu (olcumler §32): kenar yolu, kenarlara Lab kromasının kenarı eklenerek
    (``_kroma``) bir kez ince, bir kez kalın kenarla. Krem ya da beyaz masada
    kâğıt griden ayrılmıyordu: ikinci fotoğraf setinin geliştirme yarısında
    192 fotoğrafın 44'ünde kâğıt bulunamadı, renk turu 27'sini buldu. Kâğıdı
    gri turlarda bulunan fotoğrafa dokunmaz.

    Bir turun dörtgeni kâğıt biçiminde değilse (karşılıklı kenarlar oranı
    ``_EN_BOY``'dan büyük, masa çıtası gibi) o tur boş sayılır.
    """
    h, w = gri.shape
    k = _KUCUK / max(h, w)
    kucuk = cv2.resize(gri, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    kucuk = cv2.GaussianBlur(kucuk, (0, 0), 2)
    maskeler = [bolge(kucuk) for bolge in (_parlak_bolge, _kenarla_kapali_bolge)]
    turlar = [(en_az, m, 0) for en_az in (0.1, 0.05) for m in maskeler]
    turlar.append((0.05, _kenarla_kapali_bolge(kucuk, genis=9), 2))
    for en_az, m, buyut in turlar:
        kose = _bilesenden_kose(gri, m, en_az, buyut, k)
        if kose is not None:
            return kose
    if renkli is None:
        return None
    renkli = np.asarray(renkli)[..., :3]
    if renkli.shape[:2] != gri.shape:
        raise ValueError("renkli ile gri aynı boyutta olmalı")
    kucuk_rgb = cv2.resize(renkli, None, fx=k, fy=k, interpolation=cv2.INTER_AREA)
    kroma = _kroma(cv2.GaussianBlur(kucuk_rgb, (0, 0), 2))
    # Köşeler griyle iyileştirilir. Gri eksi kroma görüntüsüyle iyileştirme
    # denendi: renk turunun 27 gerçek fotoğrafında hizalama kayması ortancası
    # 45.3 yerine 44.0 piksel, fark yok (olcumler §32).
    for genis, buyut in ((5, 0), (9, 2)):
        m = _kenarla_kapali_bolge(kucuk, genis=genis, kroma=kroma)
        kose = _bilesenden_kose(gri, m, 0.05, buyut, k)
        if kose is not None:
            return kose
    return None


def _bilesenden_kose(
    gri: np.ndarray, m: np.ndarray, en_az: float, buyut: int, k: float
) -> np.ndarray | None:
    """Bir turun maskesinden köşeler (``kagit_bul``), olmazsa None. ``k``
    küçültme oranı, köşeler tam çözünürlükte iyileştirilir."""
    b = _en_buyuk_ic_bilesen(m, en_az)
    if b is None or _katilik(b) < _KATILIK:
        return None
    if buyut:
        # Kalın kenar bölgeyi içeri çeker, iyileştirmenin arama bandına
        # sığması için geri büyütülür.
        b = cv2.dilate(b, np.ones((2 * buyut + 1, 2 * buyut + 1), np.uint8))
    d = _dortgen(b)
    if d is None:
        return None
    kose, kaba, noktalar = d
    if _en_boy(kose) > _EN_BOY:
        return None
    yerel = [
        (c / k, yonler, [u / k for u in uz]) for c, yonler, uz in _yerel_dogrular(noktalar, kaba)
    ]
    return _kose_iyilestir(gri, kose / k, yerel=yerel)


def _en_boy(kose: np.ndarray) -> float:
    """Dörtgenin karşılıklı kenar ortalamalarının büyüğü / küçüğü."""
    k = kose_sirala(kose)
    e = np.linalg.norm(np.roll(k, -1, 0) - k, axis=1)
    a, b = (e[0] + e[2]) / 2, (e[1] + e[3]) / 2
    return float(max(a, b) / max(min(a, b), 1e-9))


def _katilik(maske: np.ndarray) -> float:
    """En büyük dış konturun alanı / dışbükey zarfının alanı."""
    konturlar, _ = cv2.findContours(maske, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    kontur = max(konturlar, key=cv2.contourArea)
    return cv2.contourArea(kontur) / max(cv2.contourArea(cv2.convexHull(kontur)), 1.0)


def _dortgen(
    maske: np.ndarray | None,
) -> tuple[np.ndarray, np.ndarray, np.ndarray] | None:
    """Bileşenin dörtgeni: dışbükey zarfa dört köşeli yaklaşım, sonra her
    kenarın kontur noktalarına doğru uydurup kesiştirme (yaklaşımın köşesi
    kontur noktasına takılı, doğru kesişimi değil). Dönüş: (köşe, zarf
    köşesi, kontur noktaları)."""
    if maske is None:
        return None
    konturlar, _ = cv2.findContours(maske, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    kontur = max(konturlar, key=cv2.contourArea)
    zarf = cv2.convexHull(kontur)
    cevre = cv2.arcLength(zarf, True)
    for oran in (0.01, 0.02, 0.03, 0.05, 0.08):
        yaklasik = cv2.approxPolyDP(zarf, oran * cevre, True)
        if len(yaklasik) == 4:
            break
    else:
        return None
    kaba = kose_sirala(yaklasik.reshape(4, 2))

    # Her kenar: iki köşesinin arasında, kenara 3 pikselden yakın kontur
    # noktaları (köşelerin çevresi hariç, köşe yuvarlanmış olabilir).
    noktalar = kontur.reshape(-1, 2).astype(np.float64)
    dogrular = []
    for i in range(4):
        p, q = kaba[i], kaba[(i + 1) % 4]
        yon = (q - p) / np.linalg.norm(q - p)
        normal = np.array([-yon[1], yon[0]])
        t = (noktalar - p) @ yon
        uzunluk = np.linalg.norm(q - p)
        secili = noktalar[
            (np.abs((noktalar - p) @ normal) < 3) & (t > 0.1 * uzunluk) & (t < 0.9 * uzunluk)
        ]
        if len(secili) < 10:
            return kaba, kaba, noktalar
        dogrular.append(
            cv2.fitLine(secili.astype(np.float32), cv2.DIST_HUBER, 0, 0.01, 0.01).ravel()
        )
    kose = np.array([_dogru_kesisimi(dogrular[i - 1], dogrular[i]) for i in range(4)])
    return kose, kaba, noktalar


def _yerel_dogrular(
    noktalar: np.ndarray, kaba: np.ndarray
) -> list[tuple[np.ndarray, list[np.ndarray], list[float]]]:
    """Her zarf köşesi için köşeye yakın iki kenar parçasının doğrusu. Dönüş
    köşe başına (iki doğrunun kesişimi, komşu köşelere bakan iki birim yön,
    iki kenar uzunluğu). Kıvrık kenarda bütün kenara uyan doğru köşeyi
    kaydırır, köşenin hemen yanındaki parça ise kâğıdın gerçek kenarını izler."""
    cos_esik = math.cos(math.radians(_YEREL_ACI))
    sonuc = []
    for i in range(4):
        dogrular, uzunluklar = [], []
        for j in ((i - 1) % 4, (i + 1) % 4):
            p, q = kaba[i], kaba[j]
            uzunluk = float(np.linalg.norm(q - p))
            yon = (q - p) / uzunluk
            d = noktalar - p
            r = np.linalg.norm(d, axis=1)
            secili = noktalar[
                (r > _YEREL[0] * uzunluk) & (r < _YEREL[1] * uzunluk) & (d @ yon > r * cos_esik)
            ]
            if len(secili) >= 5:
                v = cv2.fitLine(secili.astype(np.float32), cv2.DIST_HUBER, 0, 0.01, 0.01).ravel()
                v = v.astype(np.float64)
                if v[:2] @ yon < 0:
                    v[:2] = -v[:2]
            else:
                v = np.array([yon[0], yon[1], p[0], p[1]])
            dogrular.append(v)
            uzunluklar.append(uzunluk)
        kose = _dogru_kesisimi(dogrular[0], dogrular[1])
        sonuc.append((kose, [v[:2] for v in dogrular], uzunluklar))
    return sonuc


def _kenar_noktalari(
    g: np.ndarray, merkez: np.ndarray, normal: np.ndarray, kayma: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Her merkezden normal boyunca parlaklık kesiti, en dik geçişin noktası
    ve o geçişin büyüklüğü (gri seviye, yarım piksel adımda)."""
    xs = (merkez[:, 0:1] + kayma[None] * normal[0]).astype(np.float32)
    ys = (merkez[:, 1:2] + kayma[None] * normal[1]).astype(np.float32)
    kesit = cv2.remap(g, xs, ys, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)
    egim = np.abs(np.diff(kesit, axis=1))
    j = egim.argmax(1)
    ofset = (kayma[j] + kayma[j + 1]) / 2
    return merkez + ofset[:, None] * normal, egim.max(1)


def _kose_iyilestir(
    gri: np.ndarray,
    kose: np.ndarray,
    yarim: float = 20.0,
    yerel: list | None = None,
) -> np.ndarray:
    """Köşeleri tam çözünürlükte iyileştirir: her kenar boyunca 60 noktada
    kenara dik parlaklık kesiti alınır, en dik geçiş (kâğıt → masa) kenar
    noktasıdır. Bu noktalara doğru uydurulup komşu doğrular kesiştirilir.

    ``yerel`` (``_yerel_dogrular``, tam çözünürlüğe ölçekli): her köşe ayrıca
    köşeye yakın iki kenar parçasından aynı yolla bulunur. Komşu kenarlardan
    biri kıvrıksa (``_KENAR_KIVRIK``) ve iki köşe ``_KOSE_AYRISMA``'dan çok
    ayrışıyorsa yerel köşe alınır."""
    g = cv2.GaussianBlur(gri, (0, 0), 1.5).astype(np.float32)
    kayma = np.arange(-yarim, yarim + 0.25, 0.5, dtype=np.float32)
    dogrular, kivrik = [], []
    for i in range(4):
        p, q = kose[i], kose[(i + 1) % 4]
        yon = (q - p) / np.linalg.norm(q - p)
        normal = np.array([-yon[1], yon[0]])
        merkez = p + np.linspace(0.1, 0.9, 60)[:, None] * (q - p)
        noktalar, tepe = _kenar_noktalari(g, merkez, normal, kayma)
        d = cv2.fitLine(noktalar.astype(np.float32), cv2.DIST_HUBER, 0, 0.01, 0.01).ravel()
        dogrular.append(d)
        uzak = np.abs((noktalar[:, 0] - d[2]) * d[1] - (noktalar[:, 1] - d[3]) * d[0])
        # Kenar dışarı taşıyorsa bant kâğıdın içinde kalır. Kâğıt beyaza
        # doymuşsa orada basamak yok, noktalar bant ucunda düz bir sıra olur.
        bos = (tepe < _BASAMAK_YOK).mean()
        kivrik.append(np.percentile(uzak, 80) > _KENAR_KIVRIK or bos > 0.5)
    son = np.array([_dogru_kesisimi(dogrular[i - 1], dogrular[i]) for i in range(4)])
    if yerel is None:
        return son
    for i, (c, yonler, uzunluklar) in enumerate(yerel):
        if not (kivrik[i - 1] or kivrik[i]):
            continue
        parca = []
        for yon, uzunluk in zip(yonler, uzunluklar):
            normal = np.array([-yon[1], yon[0]])
            merkez = c + np.linspace(*_YEREL, 30)[:, None] * uzunluk * yon
            noktalar, _ = _kenar_noktalari(g, merkez, normal, kayma)
            parca.append(
                cv2.fitLine(noktalar.astype(np.float32), cv2.DIST_HUBER, 0, 0.01, 0.01).ravel()
            )
        aday = _dogru_kesisimi(parca[0], parca[1])
        if np.linalg.norm(aday - son[i]) > _KOSE_AYRISMA:
            son[i] = aday
    return son


def dikdortgen_mi(kose: np.ndarray, tol: float = 3.0) -> bool:
    """Dört köşenin açıları 90 ± ``tol`` derece içinde mi (perspektif yok)."""
    kose = kose_sirala(kose)
    for i in range(4):
        a, b = kose[i - 1] - kose[i], kose[(i + 1) % 4] - kose[i]
        cos = float(a @ b) / max(float(np.linalg.norm(a) * np.linalg.norm(b)), 1e-9)
        if abs(math.degrees(math.acos(np.clip(cos, -1, 1))) - 90) > tol:
            return False
    return True


def duzelt(
    gri: np.ndarray,
    kose: np.ndarray,
    boyut: tuple[int, int] = A4_300DPI,
    oranini_koru: bool = False,
) -> tuple[np.ndarray, np.ndarray]:
    """Kâğıdı tam yukarıdan bakışa çevirir: (sayfa, H). H fotoğraf
    koordinatını sayfa koordinatına taşır. ``boyut`` kısa ve uzun kenar.
    yatay mı dikey mi, fotoğraftaki kenar uzunluklarından seçilir.

    ``oranini_koru``: dörtgen neredeyse dikdörtgense (``dikdortgen_mi``) bu
    perspektif değil bir bölge seçimidir (dijital plan görüntüsünde elle
    işaretlenen köşeler). Sayfa o zaman A4'e gerilmez, dörtgenin kendi oranı
    korunur, uzun kenar yine ``boyut``'un uzun kenarı. A4'e germek kapı
    yaylarını elipse çeviriyordu (olcumler §21)."""
    kose = kose_sirala(kose)
    yatay = (np.linalg.norm(kose[1] - kose[0]) + np.linalg.norm(kose[2] - kose[3])) / 2
    dikey = (np.linalg.norm(kose[3] - kose[0]) + np.linalg.norm(kose[2] - kose[1])) / 2
    kisa, uzun = boyut
    if oranini_koru and dikdortgen_mi(kose):
        kisa = round(uzun * min(yatay, dikey) / max(yatay, dikey))
    gen, yuk = (uzun, kisa) if yatay > dikey else (kisa, uzun)
    hedef = np.array([[0, 0], [gen, 0], [gen, yuk], [0, yuk]], np.float64)
    hom = cv2.getPerspectiveTransform(kose.astype(np.float32), hedef.astype(np.float32))
    sayfa = cv2.warpPerspective(
        gri, hom, (gen, yuk), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE
    )
    return sayfa, hom


def isik_duzelt(gri: np.ndarray, cekirdek: int = 61) -> np.ndarray:
    """Düzensiz ışığı ve gölgeyi giderir (flat-field düzeltme).

    Kâğıdın parlaklığı, mürekkebi silen bir kapamayla (çekirdek duvar
    kalınlığından büyük) kestirilip yumuşatılır, görüntü buna bölünür. Hız için
    dörtte bir ölçekte."""
    k = 4
    kucuk = cv2.resize(gri, None, fx=1 / k, fy=1 / k, interpolation=cv2.INTER_AREA)
    c = max(3, cekirdek // k) | 1
    arka = cv2.morphologyEx(kucuk, cv2.MORPH_CLOSE, np.ones((c, c), np.uint8))
    arka = cv2.GaussianBlur(arka, (0, 0), c / 2)
    arka = cv2.resize(arka, (gri.shape[1], gri.shape[0]), interpolation=cv2.INTER_LINEAR)
    duz = gri.astype(np.float32) / np.maximum(arka.astype(np.float32), 1) * 255
    return np.clip(duz, 0, 255).astype(np.uint8)


def fotograftan_sayfa(
    gri: np.ndarray, kose: np.ndarray | None = None, isik: bool = True, oranini_koru: bool = False
) -> tuple[np.ndarray, np.ndarray]:
    """Fotoğraf → akışa verilecek sayfa: (sayfa, H). ``kose`` verilmezse
    kâğıt aranır. Bulunamazsa ValueError (arayüz köşeleri kullanıcıya sorar)."""
    if kose is None:
        kose = kagit_bul(gri)
        if kose is None:
            raise ValueError("kâğıdın dört köşesi bulunamadı")
    sayfa, hom = duzelt(gri, kose, oranini_koru=oranini_koru)
    if isik:
        sayfa = isik_duzelt(sayfa)
    return sayfa, hom


def foto_ikile(
    sayfa: np.ndarray, fark: int = 50, zayif: int | None = None, pay: int = 1
) -> tuple[np.ndarray, np.ndarray]:
    """Fotoğraf sayfasını ikiler: (akışa verilecek sayfa, sıkı mürekkep).

    Taramada 1-2 piksellik ince çizgiler (kapı yayı, pencere çizgileri)
    fotoğrafta bulanıklaşıp açık griye döner. Otsu eşiği bunları kesik kesik
    bırakır, pencere ve kapı bulunamaz (olcumler §18). Burada kâğıdın
    parlaklığından ``fark`` gri seviye koyu olan her piksel mürekkep: ince
    çizgi bütün kalır. Bedeli, kalın çizginin kenarındaki bulanıklık payının
    da mürekkep sayılması. Çıktıdaki duvar maskesi bu yüzden Otsu'nun sıkı
    mürekkebiyle kırpılır (``fotograftan_coz``).

    ``zayif`` verilirse histerezis: kâğıttan ``zayif`` gri seviye koyu olan
    bir bileşen, ``fark`` eşiğini geçen mürekkebe dokunuyorsa o da mürekkep.
    Bulanık fotoğrafta kesik kalan ince çizgi böyle tamamlanıyor. Güçlü
    mürekkebin ``pay`` piksellik çevresi eklenmez, çizgiler kalınlaşmasın.
    Yalnız deney için, varsayılan kapalı (olcumler §30): bulanık P3'te
    kapıları geri getirdi ama renkli planda açık dolguyu, buruşuk kâğıtta
    kırışık izini de duvara bağladı.

    Dönen sayfa 0 (mürekkep) ve 255 (kâğıt). Akışın Otsu'su bunu olduğu gibi
    bırakır. Sayfa önce ``isik_duzelt``'ten geçmiş olmalı (kâğıt düz beyaz)."""
    kagit = float(np.median(sayfa))
    guclu = sayfa < kagit - fark
    if zayif is not None:
        n, etiket = cv2.connectedComponents(
            (sayfa < kagit - zayif).astype(np.uint8), connectivity=8
        )
        bagli = np.zeros(n, bool)
        bagli[np.unique(etiket[guclu])] = True
        bagli[0] = False
        ek = bagli[etiket]
        if pay:
            # Çevre payı yalnız duvar kenarında dışarıda kalsın: eklenen
            # uzak parçaya komşu çevre pikseli (çizginin güçlü ucuyla
            # birleştiği yer) geri alınır, yoksa çizgi orada kopar.
            cekirdek = np.ones((2 * pay + 1, 2 * pay + 1), np.uint8)
            uzak = ek & (cv2.dilate(guclu.astype(np.uint8), cekirdek) == 0)
            ek &= uzak | (cv2.dilate(uzak.astype(np.uint8), cekirdek) > 0)
        guclu |= ek
    duz = np.where(guclu, 0, 255).astype(np.uint8)
    _, siki = cv2.threshold(sayfa, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    return duz, siki


def fotograftan_coz(
    gri: np.ndarray,
    kose: np.ndarray | None = None,
    fark: int = 50,
    olcek: bool = False,
    oranini_koru: bool = False,
    stil: bool = False,
    renkli: np.ndarray | None = None,
    zayif: int | None = None,
    pay: int = 1,
) -> tuple[PlanSonucu, np.ndarray, np.ndarray, Olcek | None, Stil | None, Renk | None]:
    """Fotoğraf → (PlanSonucu, sayfa, H, ölçek, duvar stili, renk). Sonuç
    sayfa koordinatında, H fotoğraf koordinatını sayfaya taşır. ``olcek``:
    ölçek normalleştirme (K-014), sayfa ve H ölçeklenmiş sayfanın. Akış önce
    özgün ölçekte çalışır, kapılara bakılır (``olcek.olcek_karari``, kapı
    yarıçaplarının üst çeyreği), ölçekleme gerekirse bir kez daha.
    ``oranini_koru``: ``duzelt``'e (elle işaretlenen köşeler için).
    ``stil``: taralı ve çift çizgili duvar boyanır (``stil.duvar_doldur``,
    K-011). Boyandıysa ölçek normalleştirme atlanır.
    ``renkli``: ``gri``'nin renkli hâli (RGB). Verilirse aynı homografiyle
    düzeltilir, renkli dolgu çevresindeki dolguya bölünüp kâğıda çekilir
    (``renk.renk_uygula``, K-015). Yalnız deney için (``renk_akis_deney``):
    arayüz fotoğrafta kullanmıyor, gerçek bir planda kapıları bozdu
    (olcumler §26).
    ``zayif``, ``pay``: ``foto_ikile``'nin histerezisi."""
    sayfa, hom = fotograftan_sayfa(gri, kose, oranini_koru=oranini_koru)
    rk = None
    if renkli is not None and renkli.ndim == 3:
        rgb = cv2.warpPerspective(
            np.ascontiguousarray(renkli[..., :3]), hom, sayfa.shape[::-1], flags=cv2.INTER_LINEAR
        )
        sayfa, rk = renk_uygula(sayfa, rgb, kagit=float(np.median(sayfa)), acik_koru=False)
    st = None
    if stil:
        sayfa, st = foto_duvar_doldur(sayfa)
        if st.boyandi:
            olcek = False

    def coz(sayfa):
        duz, siki = foto_ikile(sayfa, fark, zayif, pay)
        s = plani_coz(duz)
        s.duvar_maske = cv2.bitwise_and(s.duvar_maske, siki)
        return s

    s = coz(sayfa)
    if not olcek:
        return s, sayfa, hom, None, st, rk
    o = olcek_karari(sayfa, s, coz, alt=ALT_FOTO, nicelik=KAPI_NICELIK_FOTO)
    if o.carpan == 1.0:
        return s, sayfa, hom, o, st, rk
    sayfa = olcekle(sayfa, o.carpan)
    return coz(sayfa), sayfa, o.matris @ hom, o, st, rk


def homografi_uygula(hom: np.ndarray, noktalar: np.ndarray) -> np.ndarray:
    """(n, 2) noktaya homografi."""
    p = np.asarray(noktalar, np.float64).reshape(-1, 1, 2)
    return cv2.perspectiveTransform(p, hom).reshape(-1, 2)


def kose_hatasi(kose: np.ndarray, gercek: np.ndarray) -> float:
    """İki köşe dörtlüsü arasındaki en büyük uzaklık (piksel)."""
    return float(math.sqrt(((kose_sirala(kose) - kose_sirala(gercek)) ** 2).sum(1).max()))
