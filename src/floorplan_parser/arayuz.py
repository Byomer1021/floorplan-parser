"""Arayüz: fotoğraf ya da tarama yükle, kâğıdın köşelerini gör ya da
işaretle, sonucu al (kararlar K-012).

Gradio yalnız ``uygulama()`` içinde yüklenir, çekirdek fonksiyonlar Gradio
olmadan test edilir. Ekrandaki metinler İngilizce (demo ve sunum İngilizce).

Başlatma: ``uv run --group arayuz python scripts/arayuz.py``
"""

import functools
import json
import multiprocessing as mp
import os
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from floorplan_parser.akis import PlanSonucu, plani_coz
from floorplan_parser.foto import fotograftan_coz, kagit_bul, kose_sirala
from floorplan_parser.gorsel import (
    VARSAYILAN_LEJANT,
    graf_sozluk,
    katmanlar,
    kenar_ortasi,
    kenar_sayilari,
    lejant,
)
from floorplan_parser.oda import DIS
from floorplan_parser.olcek import Olcek, olcekli_coz
from floorplan_parser.renk import Renk, renk_uygula
from floorplan_parser.stil import Stil, a4_olcekle, duvar_doldur

ONIZLEME = 1600  # köşe ekranının uzun kenarı (piksel)
SONUC_BOYU = 2000  # sonuç görüntülerinin uzun kenarı
OTOMATIK, ELLE, TARAMA = "auto", "manual", "scan"
# Dijital plan görüntüsünde kâğıt bulunamıyor. Tarama kipi elle köşe
# seçmekten daha iyi sonuç veriyor ve 4 kat hızlı (olcumler §21).
DIJITAL_IPUCU = " A digital plan image or a scan, not a photo? Tick 'Input is a scan' instead."
# Arayüzde bir çözümün en uzun süresi (saniye). Gerçek dünyadan bir planda
# (tuğla desenli duvar) akış 441 s sürdü, sayfa donuk kaldı (olcumler §23).
SURE_SINIRI = float(os.environ.get("FLOORPLAN_SURE_SINIRI", "90"))
# Şüpheli sonuç eşikleri. Geliştirmenin 62 dolu planında bulunan en çok
# kapı 18, pencere 15, oda 17. Gerçek dünya setinde çöp çıkan sonuçlarda
# kapı 25-169, pencere 33-144, oda 30-67 (olcumler §23).
UYARI_KAPI, UYARI_PENCERE, UYARI_ODA = 25, 40, 30


@dataclass
class Sonuc:
    sayfa: np.ndarray  # akışın çalıştığı gri sayfa (düzeltilmiş ya da tarama)
    plan: PlanSonucu
    kose: np.ndarray | None  # fotoğraftaki köşeler, tarama kipinde None
    kose_kaynagi: str  # OTOMATIK, ELLE ya da TARAMA
    sure: float
    olcek: Olcek | None = None  # ölçek normalleştirme kapalıysa None
    stil: Stil | None = None  # duvar stili adımı kapalıysa None
    renk: Renk | None = None  # renk adımı kapalıysa ya da renkli piksel yoksa None


STIL_ADI = {
    "dolu": "solid",
    "taralı": "hatched",
    "çift çizgi": "double line",
    "taralı ve çift çizgi": "hatched and double line",
    "ince çift çizgi": "thin double line",
    "bilinmiyor": "unknown",
}


def gri_yap(goruntu: np.ndarray) -> np.ndarray:
    """RGB, RGBA ya da gri görüntüden gri uint8."""
    g = np.asarray(goruntu)
    if g.ndim == 3:
        g = cv2.cvtColor(g[..., :3], cv2.COLOR_RGB2GRAY)
    return g.astype(np.uint8)


def rgb_yap(goruntu: np.ndarray) -> np.ndarray | None:
    """RGB ya da RGBA görüntüden RGB uint8, gri görüntüde None. Kâğıt
    bulmanın renk turu için (``foto.kagit_bul``)."""
    g = np.asarray(goruntu)
    if g.ndim != 3 or g.shape[2] < 3:
        return None
    return g[..., :3].astype(np.uint8)


def _kucult(g: np.ndarray, uzun: int) -> tuple[np.ndarray, float]:
    k = min(1.0, uzun / max(g.shape[:2]))
    if k == 1.0:
        return g.copy(), 1.0
    return cv2.resize(g, None, fx=k, fy=k, interpolation=cv2.INTER_AREA), k


def onizleme(
    foto: np.ndarray, kose: np.ndarray | None, tiklanan: list[tuple[float, float]]
) -> tuple[np.ndarray, float]:
    """Köşe ekranı (RGB) ve küçültme oranı. Otomatik bulunan kâğıt yeşil
    dörtgen, kullanıcının tıkladığı noktalar numaralı turuncu. Dört nokta
    tamamlanınca turuncu dörtgen."""
    g, k = _kucult(gri_yap(foto), ONIZLEME)
    rgb = cv2.cvtColor(g, cv2.COLOR_GRAY2RGB)
    kalin = max(2, round(max(rgb.shape) / 400))
    if len(tiklanan) == 4:
        p = np.round(kose_sirala(np.array(tiklanan)) * k).astype(np.int32)
        cv2.polylines(rgb, [p], True, (255, 140, 0), kalin, cv2.LINE_AA)
    elif kose is not None:
        p = np.round(kose_sirala(kose) * k).astype(np.int32)
        cv2.polylines(rgb, [p], True, (0, 200, 0), kalin, cv2.LINE_AA)
    for i, (x, y) in enumerate(tiklanan, 1):
        merkez = (round(x * k), round(y * k))
        cv2.circle(rgb, merkez, 4 * kalin, (255, 140, 0), -1, cv2.LINE_AA)
        cv2.putText(
            rgb,
            str(i),
            (merkez[0] + 5 * kalin, merkez[1] - 5 * kalin),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5 * kalin,
            (255, 140, 0),
            kalin,
            cv2.LINE_AA,
        )
    return rgb, k


def coz(
    foto: np.ndarray,
    tiklanan: list | None = None,
    tarama: bool = False,
    olcek: bool = False,
    stil: bool = False,
    renk: bool = False,
) -> Sonuc:
    """Tek girdi için uçtan uca. ``tiklanan`` dört nokta ise köşeler onlar.
    Değilse kâğıt aranır, bulunamazsa ValueError. ``olcek``: sayfa önce
    ölçek normalleştirmeden geçer (K-014). ``stil``: taralı ve çift çizgili
    duvar boyanır (K-011). Boyandıysa ölçek normalleştirme atlanır, taramada
    sayfa A4 boyutuna getirilir. ``renk``: taramada koyu renkli dolgu kâğıda
    çekilir (K-015), gri girdide etkisiz. Fotoğrafta kullanılmaz: ışık
    düzeltmesi dolguyu zaten kâğıda yaklaştırıyor, gerçek bir planda (c05)
    renk adımı fotoğrafta kapıları 12'den 0'a düşürdü (olcumler §26)."""
    gri = gri_yap(foto)
    renkli = np.asarray(foto) if renk and np.asarray(foto).ndim == 3 else None
    t0 = time.perf_counter()
    if tarama:
        rk = None
        if renkli is not None:
            gri, rk = renk_uygula(gri, renkli)
        st = None
        if stil:
            gri, st = duvar_doldur(gri)
            if st.boyandi:
                gri, _ = a4_olcekle(gri)
                olcek = False
        if not olcek:
            s = plani_coz(gri)
            return Sonuc(gri, s, None, TARAMA, time.perf_counter() - t0, None, st, rk)
        s, sayfa, o = olcekli_coz(gri, plani_coz)
        return Sonuc(sayfa, s, None, TARAMA, time.perf_counter() - t0, o, st, rk)
    if tiklanan and len(tiklanan) == 4:
        kose, kaynak = kose_sirala(np.array(tiklanan, np.float64)), ELLE
    else:
        kose, kaynak = kagit_bul(gri, renkli=rgb_yap(foto)), OTOMATIK
        if kose is None:
            raise ValueError("paper not found: click its four corners on the photo")
    s, sayfa, _, o, st, _ = fotograftan_coz(
        gri, kose, olcek=olcek, oranini_koru=kaynak == ELLE, stil=stil
    )
    return Sonuc(sayfa, s, kose, kaynak, time.perf_counter() - t0, o, st)


def sonuc_goruntusu(r: Sonuc) -> np.ndarray:
    """Katmanlı sonuç (RGB): odalar, duvar, kapı, pencere, oda grafı."""
    g = katmanlar(r.sayfa, r.plan)
    lejant(g, VARSAYILAN_LEJANT, olcek=max(0.6, max(g.shape) / 2200))
    g, _ = _kucult(g, SONUC_BOYU)
    return cv2.cvtColor(g, cv2.COLOR_BGR2RGB)


def graf_goruntusu(r: Sonuc) -> np.ndarray:
    """Oda grafı (RGB): odalar düğüm (oda merkezinde), kapılar kenar. Dışarı
    açılan kapı gri halka. Arkada soluk sayfa."""
    s = r.plan
    h, w = r.sayfa.shape
    fig = Figure(figsize=(10, 10 * h / w), dpi=110)
    ax = fig.subplots()
    ax.imshow(r.sayfa, cmap="gray", alpha=0.25, vmin=0, vmax=255)
    merkez = {u: d["merkez"] for u, d in s.graf.nodes(data=True) if u != DIS}
    for u, v, d in s.graf.edges(data=True):
        kapi = kenar_ortasi(s, d)
        uclar = [merkez[x] for x in (u, v) if x in merkez]
        gecis = "kapi" not in d
        for c in uclar:
            ax.plot(
                [c[0], kapi[0]],
                [c[1], kapi[1]],
                color="gray" if gecis else "black",
                lw=1.5,
                ls="--" if gecis else "-",
                zorder=2,
            )
        if DIS in (u, v):
            ax.scatter(*kapi, s=160, facecolors="none", edgecolors="gray", lw=2, zorder=3)
        if gecis:
            ax.scatter(*kapi, s=30, color="gray", marker="s", zorder=4)
        else:
            ax.scatter(*kapi, s=30, color="#dc2828", zorder=4)
    for u, c in merkez.items():
        ax.scatter(*c, s=500, color="white", edgecolors="black", lw=1.5, zorder=5)
        ax.text(*c, f"R{u}", ha="center", va="center", fontsize=9, zorder=6)
    ax.set_xlim(0, w)
    ax.set_ylim(h, 0)
    ax.set_axis_off()
    n_kapi, n_gecis = kenar_sayilari(s)
    baslik = f"{len(merkez)} rooms, {n_kapi} door connections"
    if n_gecis:
        baslik += f", {n_gecis} openings"
    ax.set_title(baslik + " (red: door, gray square: opening without door, gray ring: exit)")
    fig.tight_layout()
    tuval = FigureCanvasAgg(fig)
    tuval.draw()
    return np.asarray(tuval.buffer_rgba())[..., :3].copy()


def uyarilar(r: Sonuc) -> list[str]:
    """Sonuç şüpheliyse kullanıcıya söylenecekler (İngilizce). Eşikler
    ``UYARI_*``. Hiç oda yoksa ya da oda var ama kapı yoksa da."""
    s = r.plan
    n_oda = s.graf.number_of_nodes() - 1
    out = []
    if n_oda == 0:
        out.append(
            "No rooms found: the walls were not recognized. Thin-line CAD drawings and "
            "decorated or textured plans are not supported yet."
        )
    elif not s.kapilar:
        _, n_gecis = kenar_sayilari(s)
        if n_gecis:
            out.append(
                "No door swings found: rooms are connected only through openings in the "
                f"walls ({n_gecis}). This plan may draw doors without swing arcs."
            )
        else:
            out.append(
                "No doors found: this plan may draw doors as plain openings or symbols "
                "instead of swing arcs, so the room graph has no connections."
            )
    if n_oda > UYARI_ODA:
        out.append(
            f"Unusually many rooms ({n_oda}): furniture, hatching or decoration may be "
            "counted as rooms."
        )
    if len(s.kapilar) > UYARI_KAPI:
        out.append(
            f"Unusually many doors ({len(s.kapilar)}): curves in furniture or decoration "
            "may be taken for door swings."
        )
    if len(s.pencereler) > UYARI_PENCERE:
        out.append(
            f"Unusually many windows ({len(s.pencereler)}): parallel lines outside the "
            "walls may be taken for windows."
        )
    return out


def _coz_isci(baglanti, args: tuple) -> None:
    try:
        baglanti.send(("ok", coz(*args)))
    except Exception as e:  # noqa: BLE001  (hata ana sürece taşınır)
        baglanti.send(("hata", e))
    finally:
        baglanti.close()


def zamanli_coz(
    foto: np.ndarray,
    tiklanan: list | None = None,
    tarama: bool = False,
    olcek: bool = False,
    stil: bool = False,
    sure: float | None = None,
    renk: bool = False,
) -> Sonuc:
    """``coz`` ayrı bir süreçte, en çok ``sure`` saniye (varsayılan
    ``SURE_SINIRI``). Aşılırsa süreç durdurulur, TimeoutError. İş parçacığı
    dışarıdan durdurulamadığı için süreç. Windows ve Linux aynı davransın
    diye spawn (süreç başlatma 1-3 s ekler)."""
    sure = SURE_SINIRI if sure is None else sure
    ctx = mp.get_context("spawn")
    alici, verici = ctx.Pipe(duplex=False)
    p = ctx.Process(
        target=_coz_isci, args=(verici, (foto, tiklanan, tarama, olcek, stil, renk)), daemon=True
    )
    p.start()
    verici.close()
    try:
        if not alici.poll(sure):
            raise TimeoutError(f"parsing took longer than {sure:.0f} s and was stopped")
        durum, deger = alici.recv()
    finally:
        if p.is_alive():
            p.terminate()
        p.join(5)
        alici.close()
    if durum == "hata":
        raise deger
    return deger


def ozet(r: Sonuc) -> str:
    """Sonucun kısa İngilizce özeti (Markdown)."""
    s = r.plan
    kaynak = {
        OTOMATIK: "paper found automatically",
        ELLE: "corners marked by hand",
        TARAMA: "scan, no paper detection",
    }[r.kose_kaynagi]
    n_oda = s.graf.number_of_nodes() - 1
    n_kapi, n_gecis = kenar_sayilari(s)
    gecis = f", {n_gecis} openings" if n_gecis else ""
    metin = (
        f"**{len(s.kapilar)} doors, {len(s.pencereler)} windows, {n_oda} rooms, "
        f"{n_kapi} door connections{gecis}** in {r.sure:.1f} s ({kaynak})."
    )
    o = r.olcek
    if o is not None:
        if o.kalinlik is None:
            metin += " Scale: no thick walls found, page not rescaled."
        elif o.carpan != 1.0 and o.kapiya_gore:
            metin += (
                f" Scale: walls {o.kalinlik:.0f} px and door sizes disagree, page rescaled "
                f"×{o.carpan:.2f} from the doors."
            )
        elif o.carpan != 1.0:
            metin += f" Scale: walls {o.kalinlik:.0f} px, page rescaled ×{o.carpan:.2f}."
        elif o.kapiya_gore:
            metin += (
                f" Scale: walls {o.kalinlik:.0f} px suggested rescaling, but door sizes "
                "match the expected scale, not rescaled."
            )
        elif o.kapi is not None:
            metin += (
                f" Scale: walls {o.kalinlik:.0f} px and door sizes agree, within range,"
                " not rescaled."
            )
        else:
            metin += f" Scale: walls {o.kalinlik:.0f} px, within range, not rescaled."
    st = r.stil
    if st is not None and st.boyandi:
        metin += (
            f" Wall style: {STIL_ADI[st.ad]}, wall interiors filled before parsing,"
            " scale normalization skipped."
        )
    elif st is not None and st.ad == "bilinmiyor":
        metin += " Wall style: no solid, hatched or double-line walls found."
    rk = r.renk
    if rk is not None:
        metin += (
            f" Colors: {100 * rk.dolgu_pay:.0f}% of the page was dark colored fill, "
            "lightened to paper before parsing."
        )
    for u in uyarilar(r):
        metin += f"\n\n**Warning:** {u}"
    return metin


def json_sozluk(r: Sonuc) -> dict:
    """Graf JSON'u ve girdinin nasıl işlendiği. Koordinatlar düzeltilmiş
    sayfada (piksel, A4 300 dpi), ölçek normalleştirildiyse ölçeklenmiş
    sayfada (``scale_factor`` kat)."""
    d = graf_sozluk(r.plan)
    o = r.olcek
    d["input"] = {
        "mode": r.kose_kaynagi,
        "paper_corners_in_photo": None
        if r.kose is None
        else [[round(float(x), 1), round(float(y), 1)] for x, y in r.kose],
        "page_size_px": [int(r.sayfa.shape[1]), int(r.sayfa.shape[0])],
        "wall_thickness_px": None if o is None or o.kalinlik is None else round(o.kalinlik, 1),
        "scale_factor": None if o is None else round(o.carpan, 3),
        "door_scale": None if o is None or o.kapi is None else round(o.kapi, 3),
        "wall_style": None if r.stil is None else STIL_ADI[r.stil.ad],
        "colored_fill_share": None if r.renk is None else round(r.renk.dolgu_pay, 4),
        "warnings": uyarilar(r),
        "time_s": round(r.sure, 2),
    }
    return d


@functools.cache
def heif_tanit() -> bool:
    """Telefonlar fotoğrafı çoğu zaman HEIC kaydediyor, PIL tek başına
    açamıyor. pi-heif (yalnız çözücü, ``arayuz`` grubunda) kuruluysa PIL'e
    tanıtılır. Gradio yüklenen görüntüyü PIL ile açtığı için arayüz
    kurulurken de çağrılır. Kurulu değilse False."""
    try:
        from pi_heif import register_heif_opener
    except ImportError:
        return False
    register_heif_opener()
    return True


def foto_oku(yol: str | Path) -> np.ndarray:
    """Fotoğraf dosyası → RGB. Telefon fotoğrafı çoğu zaman yan kaydedilir
    ve doğru yönü EXIF etiketinde durur. Yön burada uygulanır. HEIC de
    okunur (``heif_tanit``)."""
    from PIL import Image, ImageOps

    heif_tanit()
    with Image.open(yol) as im:
        return np.asarray(ImageOps.exif_transpose(im).convert("RGB"))


def ornek_foto(tohum: int | None = None) -> np.ndarray:
    """Kamerasız deneme için sentetik fotoğraf (RGB): örnek ev planı
    (``sentetik.ev_ciz``), rastgele 15-35 derece eğimle. Plan kodla çizildiği
    için lisans sorunu yok, yerelde ve Space'te aynı örnek."""
    from floorplan_parser.foto_benzetim import FotoAyar, foto_uret
    from floorplan_parser.sentetik import ev_ciz

    rng = np.random.default_rng(tohum)
    ayar = FotoAyar(egim=float(rng.uniform(15, 35)), tohum=int(rng.integers(10**9)))
    f = foto_uret(ev_ciz().goruntu, ayar)
    return cv2.cvtColor(f.goruntu, cv2.COLOR_GRAY2RGB)


def uygulama():
    """Gradio arayüzü (``gr.Blocks``)."""
    import gradio as gr

    heif_tanit()

    def kose_ekrani(foto, tarama):
        if foto is None:
            return None, [], 1.0, ""
        if tarama:
            g, k = onizleme(foto, None, [])
            return g, [], k, "Scan mode: the whole image is used as the page."
        kose = kagit_bul(gri_yap(foto), renkli=rgb_yap(foto))
        g, k = onizleme(foto, kose, [])
        mesaj = (
            "Paper found (green). Click four corners on the image to override."
            if kose is not None
            else "Paper not found. Click its four corners on the image, then Parse."
        )
        return g, [], k, mesaj + DIJITAL_IPUCU

    def yuklendi(yol, tarama):
        foto = foto_oku(yol) if yol else None
        return foto, *kose_ekrani(foto, tarama)

    def ornek_yaz():
        yol = Path(tempfile.mkdtemp()) / "sample_photo.jpg"
        cv2.imwrite(str(yol), cv2.cvtColor(ornek_foto(), cv2.COLOR_RGB2BGR))
        return str(yol)

    def tiklandi(foto, tiklanan, olcek, evt: gr.SelectData):
        if foto is None:
            return None, tiklanan, ""
        x, y = evt.index
        tiklanan = ([] if len(tiklanan) >= 4 else list(tiklanan)) + [(x / olcek, y / olcek)]
        g, _ = onizleme(foto, None, tiklanan)
        kalan = 4 - len(tiklanan)
        mesaj = f"{kalan} more corner(s)." if kalan else "Four corners set (orange). Press Parse."
        return g, tiklanan, mesaj

    # Gradio ilerleme çubuğunu varsayılan değerden tanıyor.
    def calistir(foto, tiklanan, tarama, olcekle, stil, renk, ilerleme=gr.Progress()):  # noqa: B008
        if foto is None:
            raise gr.Error("Upload a photo or a scan first.")
        ilerleme(0.1, desc="Parsing")
        try:
            r = zamanli_coz(foto, tiklanan, tarama, olcekle, stil, renk=renk)
        except ValueError as e:
            raise gr.Error(str(e)) from e
        except TimeoutError as e:
            raise gr.Error(
                f"Parsing took longer than {SURE_SINIRI:.0f} s and was stopped. The drawing "
                "is probably in a style this parser does not handle (textured walls, "
                "decoration, very dense lines). Try cropping to the plan or another plan."
            ) from e
        d = json_sozluk(r)
        yol = Path(tempfile.mkdtemp()) / "floorplan_graph.json"
        yol.write_text(json.dumps(d, indent=1), encoding="utf-8")
        sayfa = cv2.cvtColor(_kucult(r.sayfa, SONUC_BOYU)[0], cv2.COLOR_GRAY2RGB)
        return sonuc_goruntusu(r), graf_goruntusu(r), sayfa, d, str(yol), ozet(r)

    with gr.Blocks(title="Floor plan parser") as demo:
        gr.Markdown(
            "# Floor plan parser\n"
            "Walls, doors, windows, rooms and the room–door graph from a photo of a "
            "printed floor plan. Classical image processing only, no trained models."
        )
        foto = gr.State(None)  # RGB, EXIF yönü uygulanmış
        tiklanan = gr.State([])
        olcek = gr.State(1.0)
        with gr.Row():
            with gr.Column(scale=1):
                # Gradio kamerası varsayılanda aynalıyor ve çekilen kareyi de
                # ters çiziyor. Masadaki kâğıt arka kamerayla çekilir, ayna
                # kapalı. facingMode ve boyutlar "ideal": arka kamerası
                # olmayan cihazda hata vermez, eldeki kamera açılır.
                giris = gr.Image(
                    label="Photo or scan",
                    type="filepath",
                    sources=["upload", "webcam", "clipboard"],
                    webcam_options=gr.WebcamOptions(
                        mirror=False,
                        constraints={
                            "video": {
                                "facingMode": "environment",
                                "width": {"ideal": 3840},
                                "height": {"ideal": 2880},
                            }
                        },
                    ),
                )
                tarama = gr.Checkbox(label="Input is a scan (skip paper detection)", value=False)
                olcekle = gr.Checkbox(
                    label="Normalize drawing scale (from wall thickness)", value=True
                )
                stil = gr.Checkbox(label="Detect hatched and double-line walls", value=True)
                renk = gr.Checkbox(
                    label="Colored scan: lighten dark colored fills (scan mode only)", value=True
                )
                with gr.Row():
                    ornek_d = gr.Button("Sample photo")
                    sifirla_d = gr.Button("Reset corners")
                coz_d = gr.Button("Parse", variant="primary")
                mesaj = gr.Markdown()
                ozet_md = gr.Markdown()
            with gr.Column(scale=2), gr.Tabs():
                with gr.Tab("Paper corners"):
                    kose_g = gr.Image(label="Click four corners to override", interactive=False)
                with gr.Tab("Result"):
                    sonuc_g = gr.Image(label="Result", interactive=False)
                with gr.Tab("Room graph"):
                    graf_g = gr.Image(label="Room graph", interactive=False)
                with gr.Tab("Rectified page"):
                    sayfa_g = gr.Image(label="Rectified page", interactive=False)
                with gr.Tab("JSON"):
                    json_g = gr.JSON(label="Graph")
                    dosya = gr.File(label="Download")

        ekran = [kose_g, tiklanan, olcek, mesaj]
        giris.change(yuklendi, [giris, tarama], [foto, *ekran])
        tarama.change(kose_ekrani, [foto, tarama], ekran)
        sifirla_d.click(kose_ekrani, [foto, tarama], ekran)
        kose_g.select(tiklandi, [foto, tiklanan, olcek], [kose_g, tiklanan, mesaj])
        ornek_d.click(ornek_yaz, None, giris)
        coz_d.click(
            calistir,
            [foto, tiklanan, tarama, olcekle, stil, renk],
            [sonuc_g, graf_g, sayfa_g, json_g, dosya, ozet_md],
        )
    return demo
