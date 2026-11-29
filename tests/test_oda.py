import numpy as np
import pytest

from floorplan_parser.aciklik import AciklikKural, aciklik_bul, bosluklar, kose_bosluklari
from floorplan_parser.degerlendirme import bolge_eslesmeleri, parca_maskesi
from floorplan_parser.duvar import iki_olcekli_duvarlar
from floorplan_parser.oda import DIS, OdaKural, ayak_izi, oda_grafi
from floorplan_parser.onisleme import delik_doldur, ikile
from floorplan_parser.sentetik import plan_ciz


def _akis(plan, k_kalin):
    ikili = delik_doldur(ikile(plan.goruntu), 4)
    kalin, kalin_p, ince_p = iki_olcekli_duvarlar(ikili, k_kalin=k_kalin)
    parcalar = kalin_p + ince_p
    duvar = np.maximum(kalin, parca_maskesi(ince_p, ikili.shape))
    kapilar, pencereler, _ = aciklik_bul(ikili, parcalar, duvar, AciklikKural(kapi_min_yaricap=40))
    ek = bosluklar(parcalar, duvar) + kose_bosluklari(duvar)
    return duvar, kapilar, pencereler, ek


@pytest.mark.parametrize(
    "plan, k_kalin",
    [(plan_ciz(), 5), (plan_ciz(duvar=24, ic_duvar=8, merdiven=True), 13)],
)
def test_sentetik_iki_oda_bir_kapi(plan, k_kalin):
    duvar, kapilar, pencereler, ek = _akis(plan, k_kalin)
    g, etiket = oda_grafi(duvar, kapilar, pencereler, bosluklar=ek)
    assert sorted(n for n in g.nodes if n != DIS) == [1, 2]
    assert [(u, v) for u, v in g.edges()] == [(1, 2)]
    # İki oda: iç duvarın solu ve sağı; resmin kenarındaki şerit dış.
    assert (etiket[200, 150] > 0) and (etiket[200, 450] > 0)
    assert etiket[200, 150] != etiket[200, 450]
    assert etiket[5, 5] == DIS


def test_ince_duvar_kalin_duvara_yarik_birakmaz():
    # İnce iç duvar kalın dış duvardan 1 px genişletilmiş maskeyle kesiliyor;
    # kapsam çekilen uca uzamasaydı odalar o yarıktan birbirine akardı.
    duvar, kapilar, pencereler, ek = _akis(plan_ciz(duvar=24, ic_duvar=8), 13)
    g, _ = oda_grafi(duvar, kapilar, pencereler, bosluklar=ek)
    assert g.number_of_nodes() - 1 == 2


def test_ayak_izi_kapanmamis_aciklikta_ici_disari_akitmaz():
    # Kare oda, bir duvarında 100 px açıklık; açıklık kapatılmıyor.
    m = np.zeros((400, 400), np.uint8)
    m[50:60, 50:350] = m[340:350, 50:350] = m[50:350, 50:60] = 255
    m[50:150, 340:350] = m[250:350, 340:350] = 255
    eski, _ = oda_grafi(m, [], [], OdaKural(ayak_izi_cekirdek=0))
    yeni, etiket = oda_grafi(m, [], [], OdaKural(ayak_izi_cekirdek=151))
    assert eski.number_of_nodes() - 1 == 0  # iç mekân dışarı aktı
    assert yeni.number_of_nodes() - 1 == 1
    assert etiket[200, 200] == 1 and etiket[5, 5] == DIS
    a = ayak_izi(m, 151)
    assert a[200, 200] == 255 and a[5, 5] == 0


def test_bolge_eslesmeleri():
    etiket = np.zeros((100, 100), np.int32)
    etiket[10:50, 10:50] = 1
    etiket[60:90, 60:90] = 2
    kare = np.array([[10, 10], [50, 10], [50, 50], [10, 50]], float)
    uzak = np.array([[0, 60], [20, 60], [20, 80], [0, 80]], float)
    ciftler = bolge_eslesmeleri(etiket, [kare, uzak])
    assert [(e, j) for e, j, _ in ciftler] == [(1, 0)]
    assert ciftler[0][2] > 0.9


def test_genis_bosluk_yalniz_ayni_dogrultuda():
    from floorplan_parser.aciklik import genis_bosluklar
    from floorplan_parser.duvar import Parca

    def p(x1, y1, x2, y2):
        return Parca(x1, y1, x2, y2, 10.0, (x1, y1, x2, y2))

    # Aynı doğruda 300 px açıklık (garaj kapısı gibi) ve karşı duvara dik
    # 300 px boşluk (odanın karşısı): yalnız ilki.
    sol, sag = p(20, 100, 200, 100), p(500, 100, 780, 100)
    dik_uc, karsi = p(100, 300, 100, 380), p(20, 690, 780, 690)
    parcalar = [sol, sag, dik_uc, karsi]
    duvar = parca_maskesi(parcalar, (800, 800))
    g = genis_bosluklar(parcalar, duvar)
    assert len(g) == 1
    assert abs(g[0].genislik - 300) <= 3


def test_plani_coz_sentetik():
    from floorplan_parser.akis import plani_coz

    plan = plan_ciz(duvar=24, ic_duvar=8, kapi_genislik=90)
    s = plani_coz(plan.goruntu)
    assert len(s.kapilar) == 1 and len(s.pencereler) == 1
    assert sorted(n for n in s.graf.nodes if n != DIS) == [1, 2]
    assert [(u, v) for u, v in s.graf.edges()] == [(1, 2)]


def _iki_oda_dar_gecit():
    # İki 300x300 oda, aradaki duvarda kapatılmamış 80 px açıklık.
    m = np.full((420, 760), 255, np.uint8)
    m[50:350, 50:350] = 0
    m[50:350, 410:710] = 0
    m[160:240, 340:420] = 0
    return m


def test_havza_dar_gecidi_boler():
    from floorplan_parser.oda import OdaKural, odalar

    kapali = _iki_oda_dar_gecit()
    _, baglanti = odalar(kapali, OdaKural(havza_cekirdek=0))
    _, havza = odalar(kapali, OdaKural(havza_cekirdek=45))
    assert len(baglanti) == 1
    assert len(havza) == 2


def test_havza_l_odayi_bolmez():
    from floorplan_parser.oda import OdaKural, odalar

    kapali = np.full((700, 700), 255, np.uint8)
    kapali[50:350, 50:650] = 0  # yatay kol
    kapali[50:650, 50:350] = 0  # dikey kol, 300 px geniş
    _, havza = odalar(kapali, OdaKural(havza_cekirdek=45))
    assert len(havza) == 1


def _iki_oda_aciklikli() -> np.ndarray:
    """İki oda, aradaki duvarda kapı yayı çizilmemiş 120 piksellik açıklık, bir
    oda içinde ince çift çizgili pencere. CVC-FP ölçeğinde (duvar 30 px)."""
    import cv2

    g = np.full((1400, 2000), 255, np.uint8)
    cv2.rectangle(g, (200, 200), (1800, 1200), 0, 30)
    cv2.rectangle(g, (985, 200), (1015, 640), 0, -1)  # ara duvar, 640-760 açık
    cv2.rectangle(g, (985, 760), (1015, 1200), 0, -1)
    return g


def test_kapisiz_aciklik_gecis_kenari():
    from floorplan_parser.akis import plani_coz
    from floorplan_parser.gorsel import graf_sozluk, kenar_sayilari

    s = plani_coz(_iki_oda_aciklikli())
    odalar = [n for n in s.graf.nodes if n != DIS]
    assert len(odalar) == 2
    assert kenar_sayilari(s) == (0, 1)
    ((_, _, d),) = s.graf.edges(data=True)
    assert "gecis" in d and "kapi" not in d
    kenar = graf_sozluk(s)["edges"][0]
    assert kenar["type"] == "opening" and kenar["door"] is None


def test_gecis_kapali_ise_kenar_yok():
    from dataclasses import replace

    from floorplan_parser.akis import plani_coz
    from floorplan_parser.oda import VARSAYILAN_ODA_KURAL

    s = plani_coz(_iki_oda_aciklikli(), oda_kural=replace(VARSAYILAN_ODA_KURAL, gecis_kenari=False))
    assert s.graf.number_of_edges() == 0
