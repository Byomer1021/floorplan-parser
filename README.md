# floorplan-parser

**Raster kat planlarından duvarları, kapıları ve pencereleri öğrenilmiş
model kullanmadan, yalnız klasik görüntü işlemeyle çıkaran kural tabanlı bir
çözümleyici. Çıktı, oda/duvar/kapı ilişkilerini taşıyan bir graf.**

*A rule-based parser that extracts walls, doors and windows from raster floor
plans with classical image processing only (thresholding, morphology, Hough
transforms, template matching), no learned models, and outputs a
room/wall/door graph.*

---

## Durum

GTÜ, CSE 464/564 Digital Image Processing dersi projesi (2026 güz).
Proje ve rapor: Ömer Can Atlı ([rapor/main.pdf](rapor/main.pdf)).

**Canlı demo:** https://huggingface.co/spaces/byomer1021/floorplan-parser
([K-013](docs/kararlar.md)).

**2026-11-25'ten beri girdi, masadaki basılı bir planın telefon
fotoğrafı.** Fotoğraf bir arayüzden yüklenir, kâğıt bulunur ve düzeltilir,
sonra aşağıdaki akış çalışır ([K-010, K-012](docs/kararlar.md)). Sentetik
fotoğrafla ölçüldü, gerçek fotoğrafla henüz ölçülmedi
([olcumler §18](docs/olcumler.md)). Aşağıdaki test sonucu taranmış planlarda.

**Yöntem donduruldu ve test bölümünde bir kez ölçüldü (2026-10-18, kod
`dee7a09`).** Bu sayfaya her sayı ölçüldüğü anda girer.

**Test sonucu** (CVC-FP, dolu duvarlı 24 test planı; eşikler geliştirmede
seçildi, testten sonra ayar yok; [olcumler §17](docs/olcumler.md)):

| | kesinlik | duyarlılık | F1 / IoU |
|---|---|---|---|
| duvar (piksel IoU, plan ortalaması) | | | 0.913 |
| kapı | 0.985 | 0.835 | 0.904 |
| pencere | 0.863 | 0.798 | 0.830 |
| oda | 0.825 | 0.722 | 0.770 |
| oda-kapı-oda kenarı | 0.580 | 0.441 | 0.502 |

Bütün stillerde (36 test planı): kapı F1 0.770, pencere 0.625, oda 0.651,
kenar 0.428; taralı ve çift çizgili planlarda duvar bulunmuyor. Kenar
testte geliştirmeden (0.392) belirgin yüksek; örneklem küçük ve kenar,
koridorun bulunmasına çok duyarlı.

Geliştirmede ölçülen (yöntem seçimi bunlarla yapıldı):

- **Veri:** CVC-FP, 122 plan, dört çizim stili. Duvarı dolu siyah çizilmiş
  olanlar 86 plan (%70); kalanı taralı ya da çift çizgi
  ([olcumler §3](docs/olcumler.md)).
- **Sentetik plan:** duvar adımı 7 duvarın 7'sini buluyor, düz ve 7-60°
  döndürülmüş, uç hatası ≤ 2 px, kalınlık ±0.25 px
  ([olcumler §4](docs/olcumler.md)).
- **CVC-FP, dolu duvarlı 62 geliştirme planı, iki ölçekli duvar:** duvar
  maskesinin cevapla IoU'su medyan 0.926, Hough parçalarından çizilen maske
  0.880; plan başına 1.3 s. Mürekkep seçen bir yöntemin tavanı 0.95; tavana
  oran 0.977 ([olcumler §6](docs/olcumler.md)). Tek çekirdekle 0.84'tü
  ([§5](docs/olcumler.md)): ~7-8 px'lik bölme duvarlar merdiven gibi aynı
  kalınlıktaki çizimlerden ayrılamıyordu ([K-007](docs/kararlar.md)). Eğik
  ince duvarlar (kare yapı elemanı siliyordu) eklendikten sonra medyan
  0.928 / ortalama 0.909 ([§16](docs/olcumler.md)).
- **Kapı ve pencere** (aynı 62 plan): kapı kesinlik 0.957, duyarlılık
  0.836, F1 0.892 ([olcumler §8, §15-16](docs/olcumler.md)); pencere
  kesinlik 0.882, duyarlılık 0.798, F1 0.838 ([§13](docs/olcumler.md); çift
  kanatlı ve geniş pencereler eklenmeden önce 0.671). Kalan kapı hatalarının
  çoğu yarı açık çizilmiş kapılar.
- **Oda grafı** (aynı 62 plan): oda F1 0.783 (kesinlik 0.859, duyarlılık
  0.719), kapı kenarı F1 0.392 ([olcumler §9-11, §14-16](docs/olcumler.md)).
  Odalar uzaklık dönüşümü + watershed ile bölünüyor. Kaçan odaların en
  büyük payı duvarsız ayrımı olan komşuyla birleşenler (bu yöntemle
  bulunamaz); ikincisi kapısı bulunamayan komşuyla birleşenler. Kenar için
  iki odanın ikisi de bulunmalı.
- Uçtan uca `akis.plani_coz`; plan başına medyan 6.2 s.
- Eşikler geliştirme bölümünde seçildi; test bölümünde bir kez ölçüldü
  (yukarıda). Duvar, kapı, pencere ve oda geliştirmeyle ±0.015 içinde.
- **Bilinen yanlış:** merdivenin taban çizgisi gibi tek duran, duvar
  kalınlığında çizgi duvar sayılıyor; elemek için denenen kurallar daha
  çok gerçek duvar kaybettirdi ([§7](docs/olcumler.md)).
- **Kapsam dışı:** taralı ve çift çizgili stiller (36 plan); yöntem bunlarda
  duvar bulmuyor (IoU ~0). Bütün stillerde (86 geliştirme planı) duvar IoU
  ortalaması 0.667, kapı F1 0.730, pencere F1 0.652, oda F1 0.647
  ([olcumler §12-16](docs/olcumler.md)).
- **Literatür:** dolu duvarlı planlarda bulunan tek klasik duvar sayısının
  üstünde (0.908 / 0.831). Bütün stillerde öğrenilmiş yöntemlerin
  (0.77-0.89) çok altında. Kapı (kutu IoU) dolu planlarda K 0.963 / D
  0.841, FloorYOLO bütün stillerde 0.810 / 0.786; pencere altında (kutu
  IoU'lu F1 0.675 / ~0.76). Kurulum farklarıyla birlikte:
  [docs/literatur.md](docs/literatur.md).

## Akış

| # | Adım | Yöntem | Modül | Durum |
|---|---|---|---|---|
| 1 | Okuma | bayt + `imdecode` (Windows'ta Türkçe yol) | `goruntu` | yazıldı |
| 2 | İkileme | Otsu / uyarlamalı eşik | `onisleme` | yazıldı |
| 3 | Gürültü | açma / kapama | `onisleme` | yazıldı |
| 4 | Kalın/ince ayrımı | iki ölçek: kalın açma + kurala uyan ince parçalar; eğik ince duvarlar disk açmanın fazlasından | `onisleme`, `duvar` | yazıldı |
| 5 | Duvar | iskelet + olasılıksal Hough, eşdoğrusal birleştirme, kavşağa çekme | `duvar` | ilk sürüm |
| 6 | Kapı | duvar ucundan ışınla boşluk + 4 varsayımlı çeyrek yay testi | `aciklik` | yazıldı |
| 7 | Pencere | boşlukta paralel ince çizgiler; küçük yay kanatlı, iki yarım yay çift kanatlı pencere; 150-450 px geniş boşluklar da | `aciklik` | yazıldı |
| 8 | Graf | boşlukları kirişle kapat (geniş açıklıklar ve yarı açık kapılar dahil; kesik duvar hattındaki uçtan kiriş yok) + ayak izi + uzaklık dönüşümü ve watershed; kapı iki yandaki odayı bağlar | `oda`, `akis` | yazıldı |
| 9 | Değerlendirme | duvar piksel IoU; kapı/pencere/oda IoU ≥ 0.5 eşleme; kenar = kapı + iki oda | `degerlendirme`, `cvcfp` | hepsi |

`sentetik` modülü cevabı bilinen plan çizer; her adımın testi önce orada
geçer.

### Fotoğraftan

Masadaki bir planın açılı telefon fotoğrafı, akıştan önce taranmış sayfaya
çevrilir ([K-010](docs/kararlar.md), `foto.fotograftan_coz`):

| # | Adım | Yöntem | Modül |
|---|---|---|---|
| F1 | Kâğıdı bul | Otsu ya da Canny ile kâğıt bölgesi (olmazsa Lab kroması kenarıyla), dörtgen, kenar kesitiyle köşe iyileştirme | `foto` |
| F2 | Perspektif | dört köşeden homografi, A4 300 dpi | `foto` |
| F3 | Işık | kâğıt parlaklığına bölme (flat-field) | `foto` |
| F4 | İkileme | kâğıttan 50 gri seviye koyu her piksel mürekkep, duvar maskesi Otsu ile kırpılır | `foto` |

Yöntem önce sentetik fotoğrafla ölçüldü (`foto_benzetim`). 40 derece eğimde
kapı F1 0.872, pencere 0.769, oda 0.762 (taramada 0.892 / 0.838 / 0.783).
[olcumler §18](docs/olcumler.md)

Gerçek fotoğraf: 5 geliştirme planı A4'e basıldı, her biri masada telefonla
3 kez çekildi. Kâğıt 15 fotoğrafın hepsinde otomatik bulundu. Kapı F1
0.832, pencere 0.711, oda 0.704. Aynı planlar basılan görüntüden tarama
olarak 0.900 / 0.832 / 0.804. Pencere farkı sentetik fotoğrafta görülenden
büyük. Ölçek katmanı gerçek fotoğrafta duvarı yüzde 3 ince görüp sayfayı
gereksiz büyütüyordu, fotoğrafta alt sınırı düşürüldü (K-014 ek 3).
[olcumler §27](docs/olcumler.md)

Buruşturulup açılmış kâğıt (8 fotoğraf, 2 plan): katlanmış kâğıtta bükük
kenar köşeyi kaydırıyordu, köşe artık kıvrık kenarda köşeye yakın kenar
parçasından bulunuyor (K-010 ek 3). Kâğıt 8 fotoğrafın hepsinde bulunuyor.
Buruşuk P1'de kapı F1 0.758, pencere 0.610, oda 0.829 (aynı planın düz
fotoğrafında 0.853 / 0.765 / 0.892). Eşyalı planda sonuç kötü: kırışık
izleri pencere sayılıyor, ölçek kararı kayıyor. Kırışık izi açık, ölçek
kararı aşağıdaki değişiklikle iyileşti.
[olcumler §28](docs/olcumler.md)

İkinci set: 8 plan, 381 fotoğraf, farklı masa, ışık ve açı. İçeriğe
bakmadan ikiye bölündü, test yarısı yöntem dondurulana kadar kapalı.
Geliştirme yarısının 192 fotoğrafının 44'ünde kâğıt bulunamıyordu. Krem
masada ve parlamada kâğıt griden ayrılmıyor. Gri turlar boş dönerse kâğıt
artık Lab kromasının kenarıyla bir kez daha aranıyor (renksiz kâğıt,
renkli masa), 44'ün 27'si bulunuyor. Fotoğrafta kapı ölçeği yarıçapların
üst çeyreğinden alınıyor (K-014 ek 4). Mobilya kavisleri ve kopuk yaylar
ortancayı aşağı çekiyordu. Yarı buruşuk eşyalı planda kapı F1 0.727'den
0.768'e, pencere 0.619'dan 0.694'e çıktı.
[olcumler §31, §32](docs/olcumler.md)

Bir planda duvar sayfayı büyüt, kapı küçült diyordu. Kapıların yalnız 1-2'si
bulununca karar duvara kalıyor, büyüyen sayfada kapılar da kayboluyordu.
Az kapı duvarla çelişirse akış artık kapıların önerdiği ölçekte bir kez
daha çalışıyor. Orada en az 3 kapı bulunursa karar kapıdan (K-014 ek 5).
O planda 3 kapısı da bulunan fotoğraf 21'in 11'inden 16'sına, yarı buruşuk
eşyalı planda kapı F1 0.735'ten 0.805'e çıktı. Kâğıda benzemeyen uzun
dörtgen (masa çıtası) artık kâğıt sayılmıyor (K-010 ek 4). Sınır: mavi
mozaik fayanslı bir planda fayans çizgileri sahte kapı üretiyor.
[olcumler §33](docs/olcumler.md)

Yöntem 12 Aralık'ta donduruldu ve ikinci setin test yarısı (189 fotoğraf)
bir kez koşuldu. Düz P1-P5'te kapı F1 0.773, pencere 0.696, oda 0.643
(geliştirme yarısında 0.786 / 0.694 / 0.617). 24 fotoğrafta kâğıt
bulunamadı, çoğu buruşuk. Yarı buruşuk eşyalı planda kâğıdın yanlış
bulunduğu tek bir fotoğraf kapı F1'i 0.813'ten 0.596'ya düşürüyor.
[olcumler §34](docs/olcumler.md)

### Arayüz

```
uv sync --group arayuz
uv run --group arayuz python scripts/arayuz.py         # http://127.0.0.1:7860
uv run --group arayuz python scripts/arayuz.py --ag    # aynı Wi-Fi'daki telefondan
```

Fotoğraf ya da tarama yüklenir, kâğıt otomatik bulunur (bulunamazsa dört
köşeye tıklanır), "Parse" ile sonuç katmanları, oda grafı, düzeltilmiş sayfa
ve JSON gelir. Kamerasız denemek için "Sample photo". Gradio, ayrı
bağımlılık grubunda ([K-012](docs/kararlar.md)).

"Normalize drawing scale" (varsayılan açık) planı akışın ayarlandığı
ölçeğe getirir. Ölçek duvar kalınlığından kestirilir ve kapı boyuyla
sınanır. Akış ölçeğe çok duyarlı: plan yüzde 15 küçülünce oda F1 0.783'ten
0.203'e iniyor, katmanla 0.746. 0.5-1.6 kat aralığında oda F1 0.73-0.78
([K-014](docs/kararlar.md), [olcumler §20](docs/olcumler.md)). İnternetten
bulunan eşyalı bir planda (6 kapı, 9 pencere) katmansız girdiye göre 0-5
kapı ve 7-8 pencere doğru bulunuyor. Katmanla 4-5 kapı ve 9 pencerenin
hepsi, yanlış kapı yok ([olcumler §21](docs/olcumler.md)).

Dijital plan görüntüsü (fotoğraf değil) için "Input is a scan" seçilmeli.

"Detect hatched and double-line walls" (varsayılan açık) taralı ve çift
çizgili duvarın içini akıştan önce siyaha boyar. Dolu duvarlı planda
görüntüye dokunulmaz. Geliştirmenin dolu olmayan 24 planında (taramada)
duvar IoU 0.130'dan 0.574'e, oda F1 0.197'den 0.459'a. Çift çizgide oda
0.750, kapı 0.970. Taralıda oda 0.448, kapı bulunmuyor
([K-011](docs/kararlar.md), [olcumler §22](docs/olcumler.md)).

"Colored scan: lighten dark colored fills" (varsayılan açık, yalnız tarama
kipinde) koyu renkli oda dolgusunu kâğıda çeker. Sentetik ahşap zeminli
planlarda oda F1 0'dan 0.800'e (gri planla aynı), açık renkli ve gri
planlarda sonuç değişmez ([K-015](docs/kararlar.md), [olcumler
§26](docs/olcumler.md)).

## Kısıt: öğrenilmiş model yok

YOLO, CNN, segmentasyon ağı, önceden eğitilmiş ağırlık kullanılmıyor
([K-002](docs/kararlar.md)). `tests/test_ortam.py`, `uv.lock`'ta torch,
tensorflow, ultralytics vb. bulursa düşer.

## Kurulum

```
uv sync
uv run python scripts/cvcfp_indir.py   # veri seti, ~27 MB
uv run pytest
uv run python scripts/duvar_deney.py --grup I-II --kalinlik 13 --yontem iki
uv run python scripts/aciklik_deney.py
uv run python scripts/oda_deney.py
uv run python scripts/degerlendir.py --bolum gelistirme   # uçtan uca
uv run python scripts/foto_deney.py --ikile kagit --ham 0  # sentetik fotoğrafta
uv run python scripts/demo.py --cvcfp IIa_AP3301        # demo: katmanlı görüntü + graf JSON
uv run python scripts/demo.py yol/plan.png              # herhangi bir plan görüntüsü
uv run python scripts/sekiller.py                       # rapor şekilleri → rapor/sekiller/
```

Rapor (IEEE, İngilizce): [rapor/](rapor/), derleme notu
[rapor/README.md](rapor/README.md).

Python 3.12, bağımlılıklar `uv.lock`'ta sabit.

## Düzen

```
src/floorplan_parser/   kod, adım başına bir modül
scripts/                veri indirme, envanter, deneyler
tests/                  sentetik plan ve CVC-FP okuyucu testleri
data/                   veri seti (depoya girmez, bkz. data/README.md)
docs/kararlar.md        tasarım kararları, K-NNN
docs/olcumler.md        numaralı ölçüm kaydı
docs/literatur.md       yayımlanmış sonuçlarla kıyas
docs/gunluk/            günlük çalışma kaydı
results/                deney CSV'leri; results/ara/ görseller (depoya girmez)
```

## Lisans

Kod MIT lisanslı ([LICENSE](LICENSE)). CVC-FP veri seti depoda yok, kendi
lisansı var ([data/README.md](data/README.md)).
