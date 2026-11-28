"""Ölçek normalleştirme (kararlar K-014)."""

import cv2
import numpy as np
import pytest

from floorplan_parser.olcek import (
    EN_COK_PIKSEL,
    HEDEF,
    KAPI_REFERANS,
    REFERANS,
    Olcek,
    ikili_olcekle,
    kalem_kalinligi,
    kalinlik_kestir,
    kapiyla_dogrula,
    normallestir,
    olcek_belirle,
)


def _plan(kalin: int, ince: int, boyut=(1400, 1000)) -> np.ndarray:
    """Gri sayfa: kalın dış duvar, iki ince iç duvar, biraz ince çizgi ve yazı."""
    g = np.full(boyut, 255, np.uint8)
    h, w = boyut
    m = h // 8
    cv2.rectangle(g, (m, m), (w - m, h - m), 0, kalin)
    cv2.line(g, (w // 2, m), (w // 2, h - m), 0, ince)
    cv2.line(g, (m, h // 2), (w - m, h // 2), 0, ince)
    for i in range(5):  # kalem çizgileri (ölçü çizgisi, mobilya)
        cv2.line(g, (m + 40, m + 60 + 30 * i), (w // 2 - 60, m + 60 + 30 * i), 0, 2)
    cv2.putText(g, "ROOM 12.4 m2", (m + 60, h - m - 80), cv2.FONT_HERSHEY_SIMPLEX, 1.2, 0, 3)
    return g


def _ikili(g: np.ndarray) -> np.ndarray:
    return np.where(g < 128, 255, 0).astype(np.uint8)


def test_kalinlik_dis_duvara_duser():
    # Dış duvar alanı iç duvarlardan büyük: üst çeyrek dış duvar kalınlığında.
    t = kalinlik_kestir(_ikili(_plan(44, 26)))
    assert t == pytest.approx(44, abs=3)


def test_kalinlik_olcekle_orantili():
    g = _plan(44, 26, (2000, 1400))
    t1 = kalinlik_kestir(_ikili(g))
    yarim = cv2.resize(g, None, fx=0.5, fy=0.5, interpolation=cv2.INTER_AREA)
    t05 = kalinlik_kestir(_ikili(yarim))
    assert t05 / t1 == pytest.approx(0.5, abs=0.06)


def test_ince_cizgili_planda_kestirim_yok():
    g = np.full((1000, 800), 255, np.uint8)
    cv2.rectangle(g, (100, 100), (700, 900), 0, 3)
    cv2.line(g, (400, 100), (400, 900), 0, 3)
    assert kalinlik_kestir(_ikili(g)) is None
    o = olcek_belirle(g)
    assert o.kalinlik is None and o.carpan == 1.0


def test_olu_bolgede_dokunulmaz():
    g = _plan(round(REFERANS), 26)
    s, o = normallestir(g)
    assert o.carpan == 1.0 and s is g


def test_ince_duvar_buyutulur_kalin_duvar_kucultulur():
    # Hedef: CVC-FP ölçeğinin HEDEF katı (iyi bandın ortası).
    ince = _plan(22, 12, (1000, 800))
    s, o = normallestir(ince)
    assert o.carpan == pytest.approx(HEDEF * REFERANS / 22, rel=0.12)
    assert s.shape[0] == round(ince.shape[0] * o.carpan)

    kalin = _plan(88, 50, (2800, 2000))
    _, o = normallestir(kalin)
    assert o.carpan == pytest.approx(HEDEF * REFERANS / 88, rel=0.12)


def test_buyutme_piksel_sayisiyla_sinirli():
    g = _plan(15, 9, (3508, 2480))  # A4 300 dpi, çok ince duvar: 3 kat isterdi
    o = olcek_belirle(g)
    assert o.carpan * o.carpan * g.size <= EN_COK_PIKSEL * 1.001
    assert o.carpan < HEDEF * REFERANS / o.kalinlik


def test_matris_ozgun_koordinati_tasir():
    _, o = normallestir(_plan(22, 12, (1000, 800)))
    p = o.matris @ np.array([100.0, 200.0, 1.0])
    assert p[:2] == pytest.approx([100 * o.carpan, 200 * o.carpan])


def _cizgi_kalinligi(ikili: np.ndarray, x: int, y: int) -> int:
    """(x, y) yakınındaki yatay çizginin o sütundaki kalınlığı (piksel)."""
    return int((ikili[y - 12 : y + 12, x] > 0).sum())


def test_buyutme_kalem_kalinligini_korur():
    # Kalın duvar ölçeklenir, ince çizgi (kapı kanadı gibi) özgün kalınlıkta kalır.
    ikili = 255 - _plan(22, 12, (1000, 800))
    for i in range(6):
        cv2.line(ikili, (150, 300 + 40 * i), (600, 300 + 40 * i), 255, 4)
    assert kalem_kalinligi(ikili) is not None
    once = _cizgi_kalinligi(ikili, 375, 340)
    sonra = ikili_olcekle(ikili, 1.8)
    assert sonra.shape == (1800, 1440)
    assert abs(_cizgi_kalinligi(sonra, 675, 612) - once) <= 1
    duz = np.where(cv2.resize(ikili, None, fx=1.8, fy=1.8) > 127, 255, 0).astype(np.uint8)
    assert _cizgi_kalinligi(duz, 675, 612) >= once + 3  # düz büyütme kalınlaştırırdı
    assert kalinlik_kestir(sonra) == pytest.approx(1.8 * kalinlik_kestir(ikili), rel=0.1)


def test_kapilar_beklenen_boydaysa_olceklenmez():
    o = Olcek(kalinlik=28.0, olcek=28 / REFERANS, carpan=1.6)
    dogru_boy = [KAPI_REFERANS * x for x in (0.95, 1.0, 1.05, 1.1)]
    assert kapiyla_dogrula(o, dogru_boy).carpan == 1.0
    kucuk = [KAPI_REFERANS * 0.8] * 4  # plan gerçekten küçük çizilmiş
    assert kapiyla_dogrula(o, kucuk).carpan == 1.6
    assert kapiyla_dogrula(o, dogru_boy[:2]).carpan == 1.6  # az kapı: karar vermez
