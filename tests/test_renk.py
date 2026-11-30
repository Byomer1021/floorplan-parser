"""Renk adımı: koyu renkli dolgu kâğıda çekilir (kararlar K-015)."""

import cv2
import numpy as np

from floorplan_parser.arayuz import coz
from floorplan_parser.renk import renk_uygula
from floorplan_parser.sentetik import ev_ciz


def _renkli_sayfa() -> np.ndarray:
    """A4 yatay RGB: kahverengi oda dolgusu, siyah duvar, dolgunun üstünde
    ince siyah çizgi (kapı yayı gibi)."""
    g = np.full((2480, 3508, 3), 255, np.uint8)
    cv2.rectangle(g, (400, 400), (1800, 1600), (186, 140, 92), -1)  # ahşap rengi
    cv2.rectangle(g, (400, 400), (1800, 1600), (0, 0, 0), 30)  # duvar
    cv2.line(g, (600, 1000), (1600, 1000), (0, 0, 0), 2, cv2.LINE_AA)  # ince çizgi
    return g


def test_gri_girdide_aynen_doner():
    gri = ev_ciz().goruntu
    yeni, bilgi = renk_uygula(gri, np.repeat(gri[..., None], 3, 2))
    assert yeni is gri and bilgi is None


def test_koyu_dolgu_kagit_cizgi_kalir():
    rgb = _renkli_sayfa()
    gri = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    yeni, bilgi = renk_uygula(gri, rgb)
    assert bilgi is not None and bilgi.dolgu_pay > 0
    assert gri[700, 1000] < 160 and yeni[700, 1000] == 255  # dolgu kâğıt oldu
    assert yeni[400, 1000] == gri[400, 1000] == 0  # siyah duvar değişmedi
    assert yeni[999:1002, 1000].min() < 100  # dolgunun üstündeki çizgi koyu kaldı


def test_acik_dolguya_dokunulmaz():
    g = np.full((2480, 3508, 3), 255, np.uint8)
    cv2.rectangle(g, (400, 400), (1800, 1600), (230, 248, 224), -1)  # pastel
    gri = cv2.cvtColor(g, cv2.COLOR_RGB2GRAY)
    yeni, bilgi = renk_uygula(gri, g)
    assert yeni is gri and bilgi is None


def test_arayuz_gri_planda_renk_secenegi_etkisiz():
    e = cv2.cvtColor(ev_ciz().goruntu, cv2.COLOR_GRAY2RGB)
    a = coz(e, tarama=True, olcek=True, stil=True)
    b = coz(e, tarama=True, olcek=True, stil=True, renk=True)
    assert b.renk is None
    assert np.array_equal(a.plan.duvar_maske, b.plan.duvar_maske)
    assert len(a.plan.kapilar) == len(b.plan.kapilar)
    assert len(a.plan.pencereler) == len(b.plan.pencereler)
