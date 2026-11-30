"""Duvar stili: taralı ve çift çizgili duvarı boyama (kararlar K-011)."""

import cv2
import numpy as np

from floorplan_parser.arayuz import gri_yap, ornek_foto
from floorplan_parser.foto import fotograftan_sayfa, kagit_bul
from floorplan_parser.sentetik import ev_ciz
from floorplan_parser.stil import A4_UZUN, acik_seritler, duvar_doldur, foto_duvar_doldur, stil_coz

A4 = (2480, A4_UZUN)  # yükseklik, genişlik (yatay sayfa)


def _bos() -> np.ndarray:
    return np.full(A4, 255, np.uint8)


def _cift_cizgi(g: np.ndarray, x0: int, y0: int, x1: int, y1: int, ara: int, kalem: int) -> None:
    """Çift çizgili dikdörtgen duvar halkası: dış ve iç kontur, ``ara`` piksel
    beyaz kanal."""
    cv2.rectangle(g, (x0, y0), (x1, y1), 0, kalem)
    d = ara + kalem
    cv2.rectangle(g, (x0 + d, y0 + d), (x1 - d, y1 - d), 0, kalem)


def _tarali(g: np.ndarray, x0: int, y0: int, x1: int, y1: int, aralik: int = 4) -> None:
    """İnce konturlu, 45 derece taralı dolu dikdörtgen (bir duvar parçası)."""
    alt = np.full((y1 - y0, x1 - x0), 255, np.uint8)
    for k in range(-(y1 - y0), x1 - x0, aralik):
        cv2.line(alt, (k, 0), (k + (y1 - y0), y1 - y0), 0, 1)
    g[y0:y1, x0:x1] = np.minimum(g[y0:y1, x0:x1], alt)
    cv2.rectangle(g, (x0, y0), (x1 - 1, y1 - 1), 0, 1)


def test_dolu_planda_goruntuye_dokunulmaz():
    g = cv2.resize(ev_ciz().goruntu, (A4[1], A4[0]))
    y, st = duvar_doldur(g)
    assert st.ad == "dolu"
    assert y is g


def test_cift_cizgili_duvarin_ici_boyanir():
    g = _bos()
    _cift_cizgi(g, 300, 300, 3200, 2200, ara=28, kalem=6)
    y, st = duvar_doldur(g)
    assert st.ad == "çift çizgi"
    # kanalın ortası boyandı, odanın ortası beyaz kaldı
    assert y[300 + 6 + 14, 1500] == 0
    assert y[1200, 1700] == 255


def test_ince_cizgili_tablo_ve_pencere_boyanmaz():
    """Kanal genişliği duvar gibi ama kenar çizgisi ince (tablo satırları,
    pencerenin ince çizgileri)."""
    g = _bos()
    _cift_cizgi(g, 300, 300, 3200, 2200, ara=28, kalem=6)
    for i in range(6):  # tablo: 2 piksel çizgi, 30 piksel satır
        cv2.line(g, (600, 800 + 32 * i), (1600, 800 + 32 * i), 0, 2)
    cv2.line(g, (600, 800), (600, 800 + 32 * 5), 0, 2)
    cv2.line(g, (1600, 800), (1600, 800 + 32 * 5), 0, 2)
    y, _ = duvar_doldur(g)
    assert (y[810:950, 700:1500] == g[810:950, 700:1500]).all()


def test_tarali_duvar_boyanir():
    g = _bos()
    for x0, y0, x1, y1 in (
        (300, 300, 3200, 320),
        (300, 2180, 3200, 2200),
        (300, 300, 320, 2200),
        (3180, 300, 3200, 2200),
    ):
        _tarali(g, x0, y0, x1, y1)
    st, maske = stil_coz(g)
    assert st.ad == "taralı"
    duvar = np.zeros(A4, bool)
    duvar[300:320, 300:3200] = duvar[2180:2200, 300:3200] = True
    duvar[300:2200, 300:320] = duvar[300:2200, 3180:3200] = True
    bos = duvar & (g == 255)
    assert maske[bos].mean() > 0.8  # duvarın boş kısmı boyandı
    assert not maske[400:2100, 400:3100].any()  # oda boyanmadı


def test_stil_bulunamazsa_goruntu_ayni():
    g = _bos()
    cv2.putText(g, "PLAN", (800, 1200), cv2.FONT_HERSHEY_SIMPLEX, 3, 0, 2)
    y, st = duvar_doldur(g)
    assert st.ad == "bilinmiyor"
    assert y is g


def test_dolu_fotografta_acik_serit_yok():
    f = gri_yap(ornek_foto(1))
    sayfa, _ = fotograftan_sayfa(f, kagit_bul(f))
    assert acik_seritler(sayfa) is None
    yeni, st = foto_duvar_doldur(sayfa)
    assert yeni is sayfa and st.ad == "dolu"


def test_bulanik_tarama_seridi_boyanir():
    """Fotoğrafta sık tarama açık gri şerit olur: Otsu mürekkep der, kâğıt-50
    demez. Gri şerit alanı koyu çizgiden çok (taralı planların fotoğrafında
    Otsu eşiği 214-233)."""
    g = np.full(A4, 245, np.uint8)
    for y in range(200, 2300, 60):  # 15 piksellik açık gri şeritler (duvar)
        g[y : y + 15, 200:3300] = 215
    cv2.rectangle(g, (100, 100), (3400, 2380), 40, 2)  # ince koyu çizgi
    serit = acik_seritler(g)
    assert serit is not None
    assert serit[207, 1500] and not serit[280, 1500]
    yeni, st = foto_duvar_doldur(g)
    assert st.ad == "taralı" and st.boyandi
    assert yeni[207, 1500] == 0


def test_ince_cift_cizgi_yedegi():
    """CAD çıktısı: duvar iki ince çizgi (2 px, aralık 36), kapı boşluğunda
    uçlar kapatılmamış. Kanal kapalı değil, yedek doldurur."""
    g = _bos()
    for d in (0, 38):  # dış duvar: iki dikdörtgen
        cv2.rectangle(g, (300 + d, 300 + d), (3200 - d, 2200 - d), 0, 2)
    for x in (1700, 1738):  # ara duvar, 1100-1300 arası açık, uçlar kapalı değil
        cv2.line(g, (x, 338), (x, 1100), 0, 2)
        cv2.line(g, (x, 1300), (x, 2162), 0, 2)
    st, maske = stil_coz(g)
    assert st.ad == "ince çift çizgi" and st.boyandi
    assert maske[319, 1000] and maske[700, 1719]  # dış ve ara duvarın içi
    assert not maske[1200, 1719]  # açıklık boyanmadı
    assert not maske[1200, 1000]  # oda boyanmadı
