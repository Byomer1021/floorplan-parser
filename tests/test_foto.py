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


def test_kose_sirala_45_derecede_ayni_noktayi_iki_kez_almaz():
    # İkinci gerçek fotoğraf setindeki kaba dörtgen: x+y kuralı (96, 392)'yi
    # hem sol üst hem sol alt seçiyordu, kâğıt bulma tekil matrisle çöktü.
    kose = np.array([[400, 132], [708, 582], [425, 713], [96, 392]], float)
    assert kose_sirala(kose).tolist() == [[96, 392], [400, 132], [708, 582], [425, 713]]


def test_kagit_bul_45_dereceye_yakin_donmus_kagit():
    # Aynı dörtgen iki kat büyük çizilir. Eski sıralamayla tekil matris.
    gercek = np.array([[400, 132], [708, 582], [425, 713], [96, 392]], float) * 2
    g = np.full((1600, 1600), 70, np.uint8)
    cv2.fillPoly(g, [gercek.astype(np.int32)], 225)
    cv2.line(g, (700, 500), (1000, 900), 30, 8)
    kose = kagit_bul(cv2.GaussianBlur(g, (0, 0), 1.5))
    assert kose is not None
    uzak = np.linalg.norm(np.asarray(kose)[:, None] - gercek[None], axis=2)
    assert len(set(uzak.argmin(1))) == 4 and uzak.min(1).max() < 3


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


def test_foto_ikile_histerezis_kopuk_cizgiyi_tamamlar():
    # Kâğıt 250. Güçlü eşik 200, zayıf 220. Kapı yayı bulanık fotoğrafta
    # kesik kesik: koyu parçalar (150) arasında soluk parçalar (210).
    sayfa = np.full((300, 300), 250, np.uint8)
    sayfa[100:130, 20:280] = 40  # kalın duvar
    sayfa[130, 20:280] = 210  # duvar kenarında bulanıklık payı
    sayfa[200, 20:280] = 210  # soluk ince çizgi
    sayfa[200, 20:60] = 150  # çizginin koyu ucu
    sayfa[250:254, 100:104] = 210  # kopuk soluk leke
    eski, _ = foto_ikile(sayfa)
    duz, _ = foto_ikile(sayfa, zayif=30, pay=1)
    assert (eski[200, 60:280] == 255).all()  # tek eşikte çizgi kesik
    assert (duz[200, 20:280] == 0).all()  # histerezisle tam
    assert (duz[250:254, 100:104] == 255).all()  # bağsız leke eklenmez
    assert (duz[130, 20:280] == 255).all()  # duvar kenarı kalınlaşmaz
    assert (foto_ikile(sayfa, zayif=None)[0] == eski).all()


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


def _zemin(tohum: int) -> np.ndarray:
    rng = np.random.default_rng(tohum)
    return np.clip(rng.normal(140, 8, (2000, 1500)), 0, 255).astype(np.uint8)


def _katlanmis() -> tuple[np.ndarray, np.ndarray]:
    # Ortadan katlanıp açılmış kâğıt: üst ve alt kenar katta bükük, kenar düz
    # değil (olcumler §28).
    g = _zemin(2)
    gercek = np.array([[200, 500], [1300, 480], [1320, 1300], [180, 1280]], float)
    kat_ust, kat_alt = [750, 650], [760, 1350]
    cokgen = np.array([gercek[0], kat_ust, gercek[1], gercek[2], kat_alt, gercek[3]])
    cv2.fillPoly(g, [cokgen.astype(np.int32)], 230)
    cv2.rectangle(g, (350, 750), (1150, 1150), 30, 12)
    return g, gercek


def test_katlanmis_kagitta_yerel_kose(monkeypatch):
    from floorplan_parser import foto

    g, gercek = _katlanmis()
    monkeypatch.setattr(foto, "_KOSE_AYRISMA", float("inf"))  # yalnız bütün kenar
    assert kose_hatasi(kagit_bul(g), gercek) > 10
    monkeypatch.setattr(foto, "_KOSE_AYRISMA", 0.0)  # yalnız köşeye yakın parça
    assert kose_hatasi(kagit_bul(g), gercek) < 3


def test_katlanmis_kagit_bulunur():
    # Varsayılan eşikte (60 px) bu hafif katta bütün kenar yöntemi kalıyor.
    g, gercek = _katlanmis()
    kose = kagit_bul(g)
    assert kose is not None
    assert kose_hatasi(kose, gercek) < 25


def test_masaya_sizan_parlak_bolge_atlanir():
    # Masanın açık bir şeridi kâğıda yapışık: Otsu ikisini tek bileşen yapar
    # (L biçimi, katılık düşük). Kenar yolu kâğıdı ayırır.
    g = _zemin(3)
    gercek = np.array([[300, 400], [1200, 420], [1190, 1100], [290, 1080]], float)
    cv2.line(g, (0, 1900), (1499, 1870), 60, 8)  # masa kenarı, çerçeveye değiyor
    cv2.rectangle(g, (150, 400), (300, 1700), 190, -1)
    cv2.fillPoly(g, [gercek.astype(np.int32)], 245)
    cv2.rectangle(g, (450, 600), (1000, 950), 30, 10)
    kose = kagit_bul(g)
    assert kose is not None
    assert kose_hatasi(kose, gercek) < 4


def _krem_masada_kagit() -> tuple[np.ndarray, np.ndarray]:
    # Krem masa soldan sağa açılıyor, bir yerde kâğıtla aynı gri seviyede
    # (olcumler §32). Orada kâğıdın gri basamağı yok, Otsu kâğıdı masanın açık
    # yarısına bağlıyor. Masa sarımsı, kâğıt renksiz.
    h, w = 1500, 1200
    v = np.linspace(205, 245, w)[None, :].repeat(h, 0)
    rgb = np.clip(np.stack([v + 15, v + 5, v - 60], axis=2), 0, 255).astype(np.uint8)
    gercek = np.array([[300, 350], [950, 330], [970, 1180], [280, 1200]], float)
    cv2.fillPoly(rgb, [gercek.astype(np.int32)], (230, 230, 230))
    cizim = np.array([[450, 600], [800, 600], [800, 950], [450, 950], [450, 700]], np.int32)
    cv2.polylines(rgb, [cizim], False, (30, 30, 30), 8)  # kapalı değil, oda gibi bölge açmasın
    return cv2.GaussianBlur(rgb, (0, 0), 1.5), gercek


def test_renk_turu_kremle_ayni_parlak_kagidi_bulur():
    rgb, gercek = _krem_masada_kagit()
    gri = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    assert kagit_bul(gri) is None
    kose = kagit_bul(gri, renkli=rgb)
    assert kose is not None
    # Köşe griyle iyileştiriliyor, sağ alt köşede gri basamak 7 seviye: 3.7 px.
    assert kose_hatasi(kose, gercek) < 5


def test_renk_turu_gri_turda_bulunan_kagida_dokunmaz():
    f = foto_uret(_sayfa(), FotoAyar(egim=30, tohum=1))
    rgb = np.repeat(f.goruntu[..., None], 3, axis=2)
    rgb[..., 0] = np.clip(rgb[..., 0].astype(int) + 40, 0, 255)  # renk turu çalışsa farklı görürdü
    assert np.array_equal(kagit_bul(f.goruntu, renkli=rgb), kagit_bul(f.goruntu))


def test_renkli_boyutu_farkliysa_hata():
    rgb, _ = _krem_masada_kagit()
    gri = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    with pytest.raises(ValueError):
        kagit_bul(gri, renkli=rgb[:-1])


def test_kagit_yoksa_none():
    rng = np.random.default_rng(1)
    g = np.clip(rng.normal(140, 8, (2000, 1200)), 0, 255).astype(np.uint8)
    assert kagit_bul(g) is None


def test_uzun_serit_kagit_sayilmaz(monkeypatch):
    # Çıtalı masada açık renkli bir çıta karenin yüzde 7'si, en/boyu 10'dan
    # büyük (olcumler §33). Kâğıt biçiminde değil, tur boş sayılır.
    from floorplan_parser import foto

    g = _zemin(4)
    serit = np.array([[30, 1500], [1470, 1440], [1476, 1580], [36, 1640]], float)
    cv2.fillPoly(g, [serit.astype(np.int32)], 230)
    assert kagit_bul(g) is None
    monkeypatch.setattr(foto, "_EN_BOY", float("inf"))
    kose = kagit_bul(g)
    assert kose is not None and kose_hatasi(kose, serit) < 5
