import cv2
import numpy as np
import pytest

from floorplan_parser.foto import (
    duzelt,
    foto_ikile,
    homografi_uygula,
    isik_duzelt,
    kagit_bul,
    kose_hatasi,
    kose_sirala,
)
from floorplan_parser.foto_benzetim import FotoAyar, foto_uret
from floorplan_parser.sentetik import plan_ciz


def _sayfa() -> np.ndarray:
    """Sentetik plan, A4 oranlı beyaz sayfanın ortasında."""
    p = plan_ciz().goruntu
    sayfa = np.full((1400, 990), 255, np.uint8)
    y, x = (1400 - p.shape[0]) // 2, (990 - p.shape[1]) // 2
    sayfa[y : y + p.shape[0], x : x + p.shape[1]] = p
    return sayfa


def test_kose_sirala_donmus_dortgende():
    kose = np.array([[90, 10], [10, 0], [0, 80], [100, 95]], float)
    assert kose_sirala(kose).tolist() == [[10, 0], [90, 10], [100, 95], [0, 80]]


@pytest.mark.parametrize("egim", [0, 30])
@pytest.mark.parametrize("tohum", range(3))
def test_kagit_bul_koseleri_bir_iki_pikselde(egim, tohum):
    f = foto_uret(_sayfa(), FotoAyar(egim=egim, tohum=tohum))
    kose = kagit_bul(f.goruntu)
    assert kose is not None
    assert kose_hatasi(kose, f.kose) < 3


def test_duzelt_gercek_koselerle_sayfayi_geri_getirir():
    sayfa = _sayfa()
    f = foto_uret(sayfa, FotoAyar(egim=35, tohum=1))
    _, hom = duzelt(f.goruntu, f.kose, boyut=(990, 1400))
    p = np.array([[100, 100], [500, 700], [900, 1300]], float)
    assert np.abs(homografi_uygula(hom, f.tasi(p)) - p).max() < 0.5


def test_isik_duzelt_kagidi_esit_parlak_yapar():
    sayfa = _sayfa().astype(np.float32)
    x = np.linspace(1.0, 0.5, sayfa.shape[1], dtype=np.float32)
    golgeli = (sayfa * 0.9 * x[None]).astype(np.uint8)
    duz = isik_duzelt(golgeli)
    kagit = sayfa == 255
    assert golgeli[kagit].std() > 30
    assert duz[kagit].std() < 5
    assert duz[sayfa == 0].mean() < 60  # mürekkep koyu kalır


def test_foto_ikile_ince_soluk_cizgiyi_tutar():
    sayfa = np.full((300, 300), 250, np.uint8)
    sayfa[100:130, 20:280] = 40  # kalın duvar
    sayfa[200, 20:280] = 170  # bulanıklaşmış ince çizgi
    _, otsu = cv2.threshold(sayfa, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    duz, siki = foto_ikile(sayfa)
    assert (otsu[200] > 0).sum() == 0  # Otsu ince çizgiyi kaybeder
    assert (duz[200, 20:280] == 0).all()  # kâğıda göre eşik tutar
    assert (siki[100:130, 20:280] > 0).all() and (siki[200] == 0).all()


def test_elle_dikdortgen_secimde_oran_korunur():
    from floorplan_parser.foto import dikdortgen_mi, duzelt

    g = np.full((900, 1600), 255, np.uint8)
    secim = np.array([[100, 100], [1500, 100], [1500, 900 - 100], [100, 900 - 100]], float)
    assert dikdortgen_mi(secim)
    sayfa, _ = duzelt(g, secim, oranini_koru=True)
    assert sayfa.shape[1] == 3508 and sayfa.shape[0] == round(3508 * 700 / 1400)
    sayfa, _ = duzelt(g, secim)  # varsayılan: A4
    assert sayfa.shape == (2480, 3508)
    egik = secim + np.array([[60, 0], [-60, 0], [0, 0], [0, 0]])  # perspektif
    assert not dikdortgen_mi(egik)
    sayfa, _ = duzelt(g, egik, oranini_koru=True)
    assert sayfa.shape == (2480, 3508)


def test_kucuk_kagit_bulunur():
    # Kâğıt bölgesi karenin yüzde 10'undan küçük (olcumler §27).
    rng = np.random.default_rng(0)
    g = np.clip(rng.normal(140, 8, (2000, 1200)), 0, 255).astype(np.uint8)
    gercek = np.array([[420, 820], [800, 840], [790, 1240], [400, 1220]], float)
    cv2.fillPoly(g, [gercek.astype(np.int32)], 230)
    cv2.rectangle(g, (470, 900), (720, 1150), 30, 8)
    assert cv2.contourArea(gercek.astype(np.float32)) / g.size < 0.1
    kose = kagit_bul(g)
    assert kose is not None
    assert kose_hatasi(kose, gercek) < 3


def test_kagit_yoksa_none():
    rng = np.random.default_rng(1)
    g = np.clip(rng.normal(140, 8, (2000, 1200)), 0, 255).astype(np.uint8)
    assert kagit_bul(g) is None
