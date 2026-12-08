"""Arayüzün çekirdek fonksiyonları (Gradio olmadan)."""

import cv2
import numpy as np
import pytest

from floorplan_parser.akis import plani_coz
from floorplan_parser.arayuz import (
    ELLE,
    OTOMATIK,
    TARAMA,
    UYARI_PENCERE,
    coz,
    foto_oku,
    graf_goruntusu,
    json_sozluk,
    onizleme,
    ozet,
    sonuc_goruntusu,
    uyarilar,
    zamanli_coz,
)
from floorplan_parser.foto_benzetim import FotoAyar, foto_uret
from floorplan_parser.sentetik import ev_ciz, plan_ciz


def _sayfa() -> np.ndarray:
    p = plan_ciz().goruntu
    sayfa = np.full((1400, 990), 255, np.uint8)
    y, x = (1400 - p.shape[0]) // 2, (990 - p.shape[1]) // 2
    sayfa[y : y + p.shape[0], x : x + p.shape[1]] = p
    return sayfa


@pytest.fixture(scope="module")
def foto():
    return foto_uret(_sayfa(), FotoAyar(egim=25, tohum=4))


def test_otomatik_kose_ve_ciktilar(foto):
    rgb = cv2.cvtColor(foto.goruntu, cv2.COLOR_GRAY2RGB)
    r = coz(rgb)
    assert r.kose_kaynagi == OTOMATIK
    assert r.sayfa.shape == (3508, 2480)
    assert len(r.plan.kapilar) >= 1
    sonuc, graf = sonuc_goruntusu(r), graf_goruntusu(r)
    assert sonuc.ndim == 3 and sonuc.shape[2] == 3 and max(sonuc.shape) <= 2000
    assert graf.ndim == 3 and graf.shape[2] == 3
    d = json_sozluk(r)
    assert d["input"]["mode"] == "auto" and len(d["input"]["paper_corners_in_photo"]) == 4
    assert "doors" in ozet(r)


def test_elle_isaretlenen_koseler_kullanilir(foto):
    karisik = [tuple(foto.kose[i]) for i in (2, 0, 3, 1)]
    r = coz(foto.goruntu, karisik)
    assert r.kose_kaynagi == ELLE
    assert np.abs(r.kose - foto.kose).max() < 1e-6


def test_tarama_kipi_duzeltme_yapmaz():
    sayfa = _sayfa()
    r = coz(sayfa, tarama=True)
    assert r.kose_kaynagi == TARAMA and r.kose is None
    assert r.sayfa.shape == sayfa.shape


def test_olcek_secenegi_json_ve_ozete_yazilir():
    r = coz(_sayfa(), tarama=True, olcek=True)
    assert r.olcek is not None
    d = json_sozluk(r)["input"]
    assert d["scale_factor"] == pytest.approx(r.olcek.carpan, abs=1e-3)
    assert r.sayfa.shape[0] == round(1400 * r.olcek.carpan)
    assert "Scale:" in ozet(r)
    assert json_sozluk(coz(_sayfa(), tarama=True))["input"]["scale_factor"] is None


def test_stil_secenegi_dolu_planda_sonucu_degistirmez():
    e = ev_ciz().goruntu
    a = coz(e, tarama=True, olcek=True)
    b = coz(e, tarama=True, olcek=True, stil=True)
    assert b.stil is not None and b.stil.ad == "dolu"
    assert np.array_equal(a.plan.duvar_maske, b.plan.duvar_maske)
    assert (len(a.plan.kapilar), len(a.plan.pencereler)) == (
        len(b.plan.kapilar),
        len(b.plan.pencereler),
    )
    assert json_sozluk(b)["input"]["wall_style"] == "solid"
    assert "Wall style" not in ozet(b)


def test_cift_cizgili_plan_boyanir_ve_olcek_atlanir():
    # A4'ün yarısı, A4 boyutuna getirilmeli. Çizgi A4'te 5-6 piksel (p
    # planlarında 6-7). 9 pikselden kalın çizgi dolu sayılır (stil.KALIN).
    g = np.full((1240, 1754), 255, np.uint8)
    cv2.rectangle(g, (150, 150), (1600, 1100), 0, 2)
    cv2.rectangle(g, (166, 166), (1584, 1084), 0, 2)
    r = coz(g, tarama=True, olcek=True, stil=True)
    assert r.stil.ad == "çift çizgi"
    assert r.olcek is None
    assert max(r.sayfa.shape) == 3508
    assert json_sozluk(r)["input"]["wall_style"] == "double line"
    assert "Wall style: double line" in ozet(r)


def test_kagit_yoksa_hata():
    with pytest.raises(ValueError, match="corners"):
        coz(np.full((600, 800), 120, np.uint8))


def test_ornek_ev_planinin_hepsi_bulunur():
    e = ev_ciz()
    assert e.goruntu.shape == (2480, 3508)  # A4 yatay, 300 dpi
    s = plani_coz(e.goruntu)
    assert len(s.kapilar) == e.kapi_sayisi == 8
    assert len(s.pencereler) == e.pencere_sayisi == 13
    assert s.graf.number_of_nodes() - 1 == e.oda_sayisi == 8


def test_foto_oku_exif_yonunu_uygular(tmp_path):
    from PIL import Image

    yatay = np.zeros((60, 100, 3), np.uint8)
    yatay[:, :10] = 255  # sol kenar beyaz
    exif = Image.Exif()
    exif[0x0112] = 6  # 90 derece saat yönünde döndürülerek gösterilecek
    yol = tmp_path / "telefon.jpg"
    Image.fromarray(yatay).save(yol, exif=exif)
    g = foto_oku(yol)
    assert g.shape[:2] == (100, 60)
    assert g[:10].mean() > 200  # beyaz kenar artık üstte


def test_foto_oku_heic():
    # Telefon fotoğrafı çoğu zaman HEIC (olcumler §28). Kodla üretilmiş
    # 64x48 dosya: sol yarı kırmızı, sağ yarı mavi.
    from pathlib import Path

    pytest.importorskip("pi_heif")
    g = foto_oku(Path(__file__).parent / "veri" / "kucuk.heic")
    assert g.shape == (48, 64, 3)
    assert g[24, 10, 0] > 150 and g[24, 10, 2] < 80
    assert g[24, 54, 2] > 150 and g[24, 54, 0] < 80


def test_kamera_aynalamaz_arka_kamerayi_ister():
    # Gradio varsayılanı aynalı kare gönderiyor. Masadaki plan ters gelirdi.
    gr = pytest.importorskip("gradio")
    from floorplan_parser.arayuz import uygulama

    demo = uygulama()
    giris = next(
        b for b in demo.blocks.values() if isinstance(b, gr.Image) and "webcam" in (b.sources or [])
    )
    assert giris.webcam_options.mirror is False
    assert giris.webcam_options.constraints["video"]["facingMode"] == "environment"


def test_onizleme_olcegi_tiklamayi_geri_tasir(foto):
    g, k = onizleme(foto.goruntu, foto.kose, [(100.0, 200.0)])
    assert max(g.shape[:2]) <= 1600 and g.shape[2] == 3
    assert k == pytest.approx(1600 / max(foto.goruntu.shape))


@pytest.fixture(scope="module")
def ev_sonucu():
    return coz(ev_ciz().goruntu, tarama=True)


def test_dolu_planda_uyari_yok(ev_sonucu):
    assert uyarilar(ev_sonucu) == []
    assert "Warning" not in ozet(ev_sonucu)
    assert json_sozluk(ev_sonucu)["input"]["warnings"] == []


def test_bos_sayfada_oda_yok_uyarisi():
    r = coz(np.full((1240, 1754), 255, np.uint8), tarama=True)
    u = uyarilar(r)
    assert len(u) == 1 and u[0].startswith("No rooms found")
    assert "**Warning:** No rooms found" in ozet(r)


def test_kapisiz_ve_cok_pencereli_sonuc_uyarilir(ev_sonucu):
    from dataclasses import replace

    plan = replace(
        ev_sonucu.plan,
        kapilar=[],
        pencereler=ev_sonucu.plan.pencereler * (UYARI_PENCERE // 13 + 1),
    )
    u = uyarilar(replace(ev_sonucu, plan=plan))
    assert any(x.startswith("No doors found") for x in u)
    assert any(x.startswith("Unusually many windows") for x in u)


def test_zamanli_coz_ayni_sonucu_verir(ev_sonucu):
    r = zamanli_coz(ev_ciz().goruntu, tarama=True, sure=180)
    assert len(r.plan.kapilar) == len(ev_sonucu.plan.kapilar)
    assert len(r.plan.pencereler) == len(ev_sonucu.plan.pencereler)
    assert np.array_equal(r.plan.duvar_maske, ev_sonucu.plan.duvar_maske)


def test_zamanli_coz_sure_asiminda_durur():
    with pytest.raises(TimeoutError):
        zamanli_coz(ev_ciz().goruntu, tarama=True, sure=0.5)


def test_zamanli_coz_hatayi_tasir():
    with pytest.raises(ValueError, match="corners"):
        zamanli_coz(np.full((600, 800), 120, np.uint8), sure=180)


def test_olcek_metni_kararla_tutarli():
    # Kapıya her planda bakılıyor: kapı ölçeği dolu olması duvarın büyütme
    # önerdiği anlamına gelmiyor.
    from dataclasses import replace

    from floorplan_parser.olcek import Olcek

    r = coz(_sayfa(), tarama=True)
    uyusan = ozet(replace(r, olcek=Olcek(44.0, 1.0, 1.0, kapi=1.0)))
    assert "agree, within range" in uyusan and "suggested" not in uyusan
    ayrisan = ozet(replace(r, olcek=Olcek(18.0, 0.41, 1.0, kapi=1.0, kapiya_gore=True)))
    assert "suggested rescaling" in ayrisan
    assert "within range" in ozet(replace(r, olcek=Olcek(44.0, 1.0, 1.0)))
