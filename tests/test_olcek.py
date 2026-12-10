"""Ölçek normalleştirme (kararlar K-014)."""

import cv2
import numpy as np
import pytest

from floorplan_parser.olcek import (
    ALT_FOTO,
    EN_COK_PIKSEL,
    HEDEF,
    KAPI_NICELIK_FOTO,
    KAPI_REFERANS,
    REFERANS,
    YOKLAMA,
    Olcek,
    kalinlik_kestir,
    kapiyla_dogrula,
    normallestir,
    olcek_belirle,
    olcek_karari,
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


def test_kapi_duvarla_ayrisirsa_kapiya_guvenilir():
    # Örnek ev gibi: duvar ince (ölçek 0.64), kapılar CVC-FP boyunda.
    o = Olcek(kalinlik=28.0, olcek=28 / REFERANS, carpan=1.6)
    piksel = 2480 * 3508
    dogru_boy = [KAPI_REFERANS * x for x in (0.95, 1.0, 1.05, 1.1)]
    k = kapiyla_dogrula(o, dogru_boy, piksel)
    assert k.carpan == 1.0 and k.kapiya_gore
    # Kapılar da küçük: iki ölçek uyuşuyor, duvarın çarpanı kalır.
    kucuk = [KAPI_REFERANS * 0.7] * 4
    k = kapiyla_dogrula(o, kucuk, piksel)
    assert k.carpan == 1.6 and not k.kapiya_gore
    # Kapılar büyük, duvar ince: kapıya göre küçültülür.
    buyuk = [KAPI_REFERANS * 1.4] * 4
    k = kapiyla_dogrula(o, buyuk, piksel)
    assert k.carpan == pytest.approx(HEDEF / 1.4) and k.kapiya_gore
    # Az kapı: karar vermez.
    assert kapiyla_dogrula(o, dogru_boy[:2], piksel).carpan == 1.6


class _Kapi:
    def __init__(self, r):
        self.yaricap = r


class _Sonuc:
    def __init__(self, yaricaplar):
        self.kapilar = [_Kapi(r) for r in yaricaplar]


def test_az_kapida_yarim_boyutta_yoklanir():
    # Duvar ölçek uygun diyor, özgün ölçekte kapı yok. Yarım boyutta kapılar
    # CVC-FP boyunun 1.1 katı: özgün ölçekte 2.2 kat büyükler, küçültülür.
    g = _plan(round(REFERANS), 26)
    cagri = []

    def coz(sayfa):
        cagri.append(sayfa.shape)
        return _Sonuc([KAPI_REFERANS * 1.1] * 4)

    o = olcek_karari(g, _Sonuc([]), coz)
    assert len(cagri) == 1 and cagri[0][0] == round(g.shape[0] * YOKLAMA)
    assert o.kapiya_gore and o.kapi == pytest.approx(2.2)
    assert o.carpan == pytest.approx(HEDEF / 2.2)


def test_yeterli_kapi_varsa_yoklanmaz():
    g = _plan(round(REFERANS), 26)

    def coz(sayfa):
        raise AssertionError("yoklama olmamalı")

    o = olcek_karari(g, _Sonuc([KAPI_REFERANS] * 5), coz)
    assert o.carpan == 1.0 and not o.kapiya_gore


def test_az_kapi_buyutmeyle_celisirse_kapinin_olceginde_teyit(monkeypatch):
    # P7 fotoğraflarındaki gibi (olcumler §33): duvar ince (0.75), üç kapının
    # ikisi bulunuyor, CVC-FP boyunun 1.32 katı. Yarım boyutta kapılar arama
    # sınırının altına düşüyor. Akış kapının önerdiği çarpanda bir kez daha
    # çalışır, orada üç kapı bulununca karar kapıdan.
    import floorplan_parser.olcek as ol

    monkeypatch.setattr(ol, "kalinlik_kestir", lambda ikili: REFERANS * 0.75)
    g = _plan(round(REFERANS), 26)
    cagri = []

    def coz(sayfa):
        f = sayfa.shape[0] / g.shape[0]
        cagri.append(round(f, 2))
        if f < 0.6:
            return _Sonuc([])
        return _Sonuc([KAPI_REFERANS * 1.32 * f] * 3)

    ozgun = _Sonuc([KAPI_REFERANS * 1.32] * 2)
    o = olcek_karari(g, ozgun, coz, alt=ALT_FOTO, nicelik=KAPI_NICELIK_FOTO)
    assert cagri == [YOKLAMA, round(HEDEF / 1.32, 2)]
    assert o.kapiya_gore and o.kapi == pytest.approx(1.32, rel=0.01)
    assert o.carpan == pytest.approx(HEDEF / 1.32, rel=0.01)


def test_teyitte_kapi_yoksa_duvar_kalir(monkeypatch):
    # Küçük çizilmiş taramadaki gibi: özgün ölçekte tek sahte yay. Önerdiği
    # çarpanda kapı çıkmıyor, duvarın büyütmesi kalır.
    import floorplan_parser.olcek as ol

    monkeypatch.setattr(ol, "kalinlik_kestir", lambda ikili: REFERANS * 0.75)
    g = _plan(round(REFERANS), 26)
    cagri = []

    def coz(sayfa):
        cagri.append(round(sayfa.shape[0] / g.shape[0], 2))
        return _Sonuc([])

    o = olcek_karari(g, _Sonuc([KAPI_REFERANS * 1.2]), coz)
    assert cagri == [YOKLAMA, round(HEDEF / 1.2, 2)]
    assert not o.kapiya_gore and o.carpan == pytest.approx(HEDEF / 0.75)
    # Az kapı duvarla uyuşuyorsa teyit yok.
    cagri.clear()
    o = olcek_karari(g, _Sonuc([KAPI_REFERANS * 0.85]), coz)
    assert cagri == [YOKLAMA] and o.carpan == pytest.approx(HEDEF / 0.75)


def test_fotografta_alt_sinir_daha_asagida(monkeypatch):
    # Fotoğrafta duvar taramadan yüzde 3 ince ölçülüyor (olcumler §27): 0.95
    # taramada büyütülür, fotoğrafta dokunulmaz. Kapı kararı değişmez.
    import floorplan_parser.olcek as ol

    monkeypatch.setattr(ol, "kalinlik_kestir", lambda ikili: REFERANS * 0.95)
    g = _plan(round(REFERANS), 26)

    def coz(sayfa):
        raise AssertionError("yoklama olmamalı")

    tarama = olcek_karari(g, _Sonuc([KAPI_REFERANS] * 5), coz)
    foto = olcek_karari(g, _Sonuc([KAPI_REFERANS] * 5), coz, alt=ALT_FOTO)
    assert tarama.carpan == pytest.approx(HEDEF / 0.95) and foto.carpan == 1.0
    kapi = olcek_karari(g, _Sonuc([KAPI_REFERANS * 2] * 5), coz, alt=ALT_FOTO)
    assert kapi.kapiya_gore and kapi.carpan == pytest.approx(HEDEF / 2)


def test_fotografta_kapi_ust_ceyrekten():
    # Buruşuk fotoğraftaki gibi: dört sahte küçük yay (mobilya, kopuk yay),
    # üç gerçek kapı 1.6 kat büyük. Duvar 1.0 diyor. Ortanca sahte yaylara
    # düşüp duvarla uyuşur, üst çeyrek gerçek kapılara düşer.
    o = Olcek(kalinlik=REFERANS, olcek=1.0, carpan=1.0)
    piksel = 2480 * 3508
    yaricap = [KAPI_REFERANS * x for x in (0.83, 0.89, 0.90, 0.91, 1.55, 1.6, 1.65)]
    tarama = kapiyla_dogrula(o, yaricap, piksel)
    assert tarama.carpan == 1.0 and not tarama.kapiya_gore
    foto = kapiyla_dogrula(o, yaricap, piksel, KAPI_NICELIK_FOTO)
    assert foto.kapiya_gore and foto.kapi == pytest.approx(1.575, abs=0.01)
    assert foto.carpan == pytest.approx(HEDEF / foto.kapi)


def test_fotograftan_coz_ust_ceyregi_kullanir(monkeypatch):
    import floorplan_parser.foto as fm

    gelen = {}

    def karar(sayfa, s, coz, alt=None, nicelik=None):
        gelen.update(alt=alt, nicelik=nicelik)
        return Olcek(None, None, 1.0)

    monkeypatch.setattr(fm, "olcek_karari", karar)
    g = _plan(round(REFERANS), 26)
    kose = np.array(
        [[0, 0], [g.shape[1] - 1, 0], [g.shape[1] - 1, g.shape[0] - 1], [0, g.shape[0] - 1]]
    )
    fm.fotograftan_coz(g, kose.astype(np.float32), olcek=True)
    assert gelen == {"alt": ALT_FOTO, "nicelik": KAPI_NICELIK_FOTO}
