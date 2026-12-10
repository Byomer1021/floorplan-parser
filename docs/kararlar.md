# Kararlar

Her tasarım kararı bir kayıt: ne seçildi, alternatifler, gerekçe, neyle
değişir. Değişen karar silinmez, üstü çizilir ve yeni kayda bağlanır.

Durum: **geçerli**, **açık** (karar bekliyor), **öneri** (onay bekliyor),
**değişti** (→ K-NNN).

---

## K-001: Proje konumu ve depo, geçerli (2026-10-17)

- Yerel: `D:\floorplan-parser`. C'de 17 GB boş, D'de 580 GB.
- Uzak: `github.com/Byomer1021/floorplan-parser`, 2026-10-18'den beri
  **public**. Veri seti depoda değil, yalnız indirme betiği var (K-003).
- Geliştirme makinesinde uv önbelleği D'de: `UV_CACHE_DIR=D:\.cache\uv`.
  Projeye yazılmadı, makineye özel.

## K-002: Öğrenilmiş model yok, geçerli (2026-10-17)

Dersin şartı: YOLO ve benzerleri kullanılmayacak.

**Kapsam dışı:** derin öğrenme (CNN, YOLO, Mask R-CNN, U-Net, SAM vb.),
önceden eğitilmiş her türlü ağırlık, veriden parametre öğrenen
sınıflandırıcılar.

**Kullanılan:** eşikleme, morfoloji, bağlı bileşen, iskelet çıkarma, kenar
bulma, Hough (çizgi ve çember), LSD, şablon eşleme, RANSAC gibi sağlam
kestirim. OpenCV, scikit-image, scipy.

**Gri bölge, hocaya sorulacak:**

- Çizgileri k-means / DBSCAN gibi kümelemeyle gruplamak.
- Eşikleri küçük bir doğrulama kümesinde ızgara aramasıyla seçmek.

**Uygulama:** `tests/test_ortam.py` kilit dosyasında derin öğrenme
kütüphanesi bulursa düşer.

**2026-11-25, Habil hocayla görüşme (Ömer Can aktardı):** şart, hazır CNN,
YOLO ve benzeri modelleri kullanmamak. Kapsam dışı listesi aynı kalıyor.
Fotoğraf girdisi için eklenen adımlar da klasik (K-010).

## K-003: Veri seti: CVC-FP, geçerli (2026-10-17)

**2026-10-17: CVC-FP alındı** (gerekirse başka set sonradan eklenir). İndirme, sha256, lisans ve içerik:
[data/README.md](../data/README.md). Lisans cümlesi sayfada çelişkili
(BY / BY-NC); ticari olmayan kullanım varsayılıyor. Dört stilin ölçümü
[olcumler §3](olcumler.md).

Seçim öncesi değerlendirme:

| | ne | cevap | not |
|---|---|---|---|
| **CVC-FP** | 122 taranmış plan, 4 alt küme (köken ve çizim stili farklı) | duvar, kapı, pencere, oda, oda ayırıcı; SVG | araştırma topluluğuna serbest bırakıldı (de las Heras vd., 2015); sayfada lisans metni görülmedi |
| CubiCasa5K | 5000 plan, çoğu Finlandiya emlak ilanından; 4200/400/400 bölünmüş | 80+ sınıf, poligon, SVG | lisans adı doğrulanmadı |

**Öneri: CVC-FP ile başla.** Küçük, taranmış (gürültü gerçek), klasik
yöntemlerin karşılaştırıldığı set ve cevabı duvar/kapı/pencere düzeyinde.
CubiCasa5K stil çeşitliliği için ikinci set olabilir.

**Doğrulanmadı:** CubiCasa5K'nın bağlantısı ve lisansı.

Kaynaklar: [CVC-FP sayfası](https://dag.cvc.uab.es/dataset/cvc-fp-database-for-structural-floor-plan-analysis/),
[CubiCasa5K makalesi](https://arxiv.org/abs/1904.01920),
[CubiCasa5K Zenodo](https://zenodo.org/records/2613548).

## K-004: Ön işleme sırası, öneri (2026-10-17)

Sentetik planda ölçülen ödünleşim ([olcumler §2](olcumler.md)): gürültülü
planda kalın/ince ayrımı (5x5 açma) önce gelirse duvar delikleri büyüyor;
3x3 kapama önce gelirse pencerenin paralel çizgileri birleşip duvar oluyor.

**Seçenekler:**

- a) **Önce küçük delik doldurma, sonra açma** (`onisleme.duvar_adayi`).
  Dört yanı mürekkep, alanı ≤ 4 piksel kâğıt bölgeleri dolar; pencere
  şeritleri (100+ piksel) ve odalar kalır. Sentetik gürültülü planda duvar
  parçaları 5 tohumun 4'ünde tam, birinde 1 fazla ([olcumler §4](olcumler.md)).
  Eşik büyüyünce (10, 50) kötüleşiyor: gürültü pencere şeridini küçük
  parçalara bölüyor, parçalar doluyor.
- b) Önce açma: 5 tohumda 2-8 fazla parça. Önce kapama: her tohumda 1 fazla
  2 eksik (pencere duvar oluyor).
- c) Medyan filtre, sonra ikileme. Denenmedi.

**Öneri: (a), varsayılan akış.** CVC-FP'de sıralar karşılaştırılmadı;
taramadaki gürültü bağımsız piksel çevirmeye benzemeyebilir.

## K-005: Geliştirme / test bölmesi, geçerli (2026-10-17)

CVC-FP'nin resmî bölmesi yok. Her gruptan %30'u test: grup içinde ada göre
sha1 sırası, ilk `round(0.3 n)` (`cvcfp.ayrilan_test_adlari`). 86
geliştirme, 36 test (I-II 63/27, sayi 7/3, image 13/5, p 3/1).

- Eşik ve yöntem seçimi yalnız geliştirmede. Test bir kez, sonda.
- Envanter (§3) cevap istatistiği olarak 122 planın hepsine baktı; sistem
  çıktısı değil.
- Stili görmek için 6 planın görüntüsüne bakıldı, ikisi testte
  (`1`, `IIa_A01001`). Bu planlara göre eşik seçilmedi.
- I-II'nin içi boş 4 planından 3'ü teste düştü (rastgele).

**2026-10-18, test ölçüldü** ([olcumler §17](olcumler.md)): yöntem
donduruldu, kod `dee7a09`, bir kez. Dolu duvarlı 24 test planında duvar IoU
0.913, kapı F1 0.904, pencere F1 0.830, oda F1 0.770, kenar F1 0.502.
**Bundan sonra eşik ya da yöntem değişirse test sayıları geçersiz
sayılır**; yeni bir test ölçümü yapılmaz, değişiklik geliştirmede raporlanır.

## K-006: Duvar vektörleştirme: iskelet + olasılıksal Hough, geçerli (2026-10-17)

Kalın maske → iskelet → `HoughLinesP` → eşdoğrusal birleştirme → uçları
maskeye uzatma → kavşağa çekme → enine kalınlık ölçümü (`duvar.py`).

- Hough iskelette: her duvar tek orta çizgi verir, iki yüzü ayrı ayrı
  eşlemek gerekmez.
- `max_bosluk` kapı genişliğinden küçük olmalı: sentetik planda 60 piksellik
  kapı, 70'te köprüleniyor. CVC-FP I-II geliştirmede en küçük kapı 77
  piksel (%1'lik dilim 91), varsayılan 20.
- Kalınlık enine çeyrek piksel adımla ölçülüyor; tam piksel adımı eğik
  duvarda ±1 piksel sapıyordu.

**Karşılaştırılmadı:** Canny + Hough ile iki yüzü eşleme, LSD, iskelet
takibiyle parçalara bölme. Raporda "neden Hough" sorusu için en az biri
gerekli.

## K-007: İnce bölme duvarlar: iki ölçek, geçerli (2026-10-17)

CVC-FP dolu duvarlı planlarda iki duvar ailesi var: ~25 piksel dış/taşıyıcı
ve ~7-8 piksel dolu siyah bölme duvar. Merdiven çizgisi gibi çizimler de bu
kalınlıkta (bir örnekte görüldü). Tek çekirdekle açma ikisini ayıramıyor ([olcumler §5](olcumler.md)):
k=7 bölme duvarı tutuyor ama merdiveni de duvar sayıyor, k≥9 bölme duvarı
kaybediyor.

**Seçenekler:**

- a) **İki ölçek** (`duvar.iki_olcekli_duvarlar`): kalın maske (k=13) her
  zaman duvar; ince aday (k=7 maskesi eksi kalın) Hough parçalarına bölünür,
  parça kurala uyarsa duvar: uzunluk ≥ 45, kalınlık ≤ 10, kalınlık değişimi
  (IQR/medyan) ≤ 0.2, yakın paralel komşu ≤ 1 (merdiven). İnce parçanın ucu
  kalın duvarın orta çizgisine çekilir.
- b) Uçların duvara bağlılığını da isteyen graf kuralı. Gerçek bölme
  duvarların yarısı kalın duvara değil başka bölme duvara bağlanıyor, bu
  yüzden bağlantı tek tek değil graf üzerinden bakılmalı. Denenmedi.
- c) Plan başına kalınlık histogramından iki tepe bulup eşiği plana göre
  seçmek. Denenmedi.

**Seçilen: (a), 2026-10-17.** Geliştirmede maske IoU 0.84 → 0.926, parça
IoU 0.81 → 0.880; tavana oran 0.977 ([olcumler §6](olcumler.md)). Eşikler
aynı geliştirme planlarında seçildi; test bölümünde bir kez ölçülecek.

**Bilinen yanlış:** tek başına duran, uzun, düz, duvar kalınlığındaki çizgi
(merdiven taban çizgisi, döner merdivenin dikmesi) duvar sayılıyor.

**2026-10-17, (b) denendi, reddedildi.** Beş bağlantı/temas kuralı ve bir
basamak dizisi kuralı denendi; her biri en çok 2 yanlışı elerken en az 12,
çoğu 38-490 gerçek duvarı kaybettirdi ([olcumler §7](olcumler.md)). Gerçek bölme
duvarların ~%5'i hiçbir duvara değmiyor. Yanlış alan ince duvar alanının
%0.2'si; kabul edildi, test bunu belgeliyor.

**2026-10-18, eğik ince duvarlar** ([olcumler §16](olcumler.md)): cevaptaki
20 px'ten ince eğik duvarların hiçbiri maskede değildi (25 duvar, 12 plan).
Kare yapı elemanı yöne duyarlı: 7 px kare 45° eğik bandı ancak ~10 px
kalınlıkta tutar. Eklenenler:

- `InceKural.yonsuz="ek"`: kare açmanın aday maskesi aynen kalır; 7 px
  disk açmasının kareye göre fazlası ayrı maske. Oradan eksenlere 10°'den
  açılı ve ince kurallarını geçen parçalar ince duvara eklenir.
- `InceKural.min_uzunluk` 45 → 30 (kısa bölme ve eğik parçalar).

Geliştirmede oda F1 0.760 → 0.783, kapı F1 0.885 → 0.892, kenar F1 0.386
→ 0.392, duvar IoU 0.908 → 0.909.

**Denenip bırakılan:** disk iki ölçekte de (kalın başlık yazısının
kıvrımları duvar oldu, duvar IoU 0.908 → 0.888, pencere F1 −0.018); disk
yalnız ince ölçekte, birleşik maskeyle (mevcut çizgilerin uçları kayınca
parçalar değişti; bir planda 323 px'lik bölme duvar düştü, kenar F1
0.358).

**Bilinen gerileme:** MR0601'de bulunan eğik duvar, koridoru holden ayıran
kirişi yan süzgecine takıyor. Koridor birleşiyor; 1 oda ve 7 kenar
kaybı. Kenar F1'in yalnız uzunluk değişikliğine göre (0.408) geride kalması
bu tek plandan.

## K-008: Kapı ve pencere: boşluk + yay testi, geçerli (2026-10-17)

`aciklik.aciklik_bul`:

1. Boşluk adayları: parça uçlarından ve duvar maskesinin ~90° dışbükey
   köşelerinden, duvar yüzü boyunca ışın; ışın duvardan çıkıp 40-200 px
   sonra yeniden duvara giriyorsa arası boşluk. Kavşaktaki uçta karşıdaki
   duvar aynı doğrultuda olmalı (T-kavşağından odanın karşısına boşluk
   açılmasın).
2. Yay: dört varsayım (menteşe iki uçtan biri, açılma iki yandan biri),
   menteşenin yüze göre yeri ve yarıçap küçük aralıkta taranır; çeyrek yay
   örneklerinin ince mürekkebe yakın payı. Bilinen geometrili şablon eşleme.
3. Pay ≥ 0.8 ve yarıçap ≥ 75 px kapı; yarıçap < 75 kanatlı pencere.
   Örtüşen yaylardan skoru yüksek kalır.
4. Yay olmayan parça boşlukları: duvar bandında ≥ 2 paralel ince çizgi
   pencere.

Geliştirmede kapı F1 0.854 (K 0.977, D 0.759), pencere F1 0.671
([olcumler §8](olcumler.md)).

**Denenip bırakılan:** menteşeyi yalnız dışbükey köşede aramak (F1 0.37);
köşe boşluğunu orta çizgiye taşımak (kapı D 0.68); yarı açık kapı varsayımı
(F1 0.82-0.84). Hough çember dönüşümü denenmedi: kapı yayı çeyrek çember ve
merkezi (menteşe) duvar ucunda; boşluktan türetilen varsayımlar aramayı
daraltıyor.

**2026-10-18, yarı açık kapı ikinci deneme, reddedildi** ([olcumler
§11](olcumler.md)): kısmi varsayımın yanlışları dış duvardaki pencere
çerçevesi; kanat için "tek çizgi" testi ve pencere çizgili boşlukta kısmiyi
kapatmak yanlışı 66'dan 40'a indirdi, ama uçtan uca oda F1 +0.006, kenar
F1 0. Kısmi kapalı; seçenekler (`kismi_*`) kodda duruyor.

**2026-10-18, pencere ikinci tur** ([olcumler §13](olcumler.md)): hata
sınıflandırması (`scripts/pencere_hata.py`) iki büyük kalem gösterdi:
200 px'ten geniş pencereler hiç aday olmuyordu (113 eksik) ve çift kanatlı
pencerelerin cevap poligonu dikdörtgen + iki açılma alanıydı (53 eksik, 70
fazla, IoU ~0.40). Eklenenler:

- Çift kanat: boşluğun iki ucunda menteşe, yarım genişlikte iki çeyrek yay;
  ikisinin küçük payı ≥ 0.8 ve tek yaydan iyiyse çift kanatlı pencere.
  Poligon dikdörtgen + iki açılma alanı.
- Tek kanatlı pencerenin poligonuna dikdörtgen de katılır.
- Açıklıklarla örtüşmeyen geniş boşluklarda (150-450 px) çift kanat ve
  paralel çizgi denenir. Karşı duvar parçaya dönüşmemiş kısa bir ayaksa
  yerel test (enine genişlik ≈ kalınlık, ışına ortalı) kabul eder. Bu test
  yalnız pencere aramada; oda grafının geniş boşlukları değişmedi.

Geliştirmede pencere F1 0.671 → 0.839 (K 0.869, D 0.810). Kapı, duvar
aynı; oda ve kenar F1 ±0.001.

**Sınır (yeni):** garaj kapısı (cevapta Parking, Door ya da Window değil)
geniş boşlukta pencere bulunuyor: 29 fazla. Sürgülü pencereden ayrımı
birkaç piksellik taşmaya dayanıyor; kural yazılmadı.

**2026-10-18, kapı üçüncü tur** ([olcumler §15](olcumler.md)): kaçan 134
kapının 89'unda iki yanındaki odalar bizde tek bölgeydi. Kapı, oda ve kenar
için asıl kaldıraç. Eklenenler:

- Kapı boyunda (yarıçap ≥ 75 px) ince yarıçap taraması: boşluğun 0.83-1.07
  katı, 0.04 adımla, eski 4 değere ek. Eski adım (~7 px) örnek noktası
  toleransının (3 px) iki katından büyüktü. Kalınlığı 0 olan köşe adayında
  menteşe kaydırma seçeneği de olmadığından doğru yarıçap atlanıyordu.
  Pencere boyunda ince tarama kanatlı pencereyi bozduğu için yalnız kapı
  boyunda.
- Kavşaktaki uçtan dik duvar yüzüne boşluklar yalnız yay adayı (T-kavşağı
  kapısı). Oda kirişi ve pencere testi olarak kullanılmıyor.
- Yarı açık kapılar ayrı bir tarama yerine aynı taramada kaydediliyor
  (61/62 planda aynı küme). Süre 8.6 → 6.1 s.

Geliştirmede kapı F1 0.854 → 0.885 (K 0.958, D 0.822), oda F1 0.734 →
0.760, kenar F1 0.343 → 0.386; pencere F1 0.839 → 0.840.

**Kalan:** eğik (45°) kısa duvarlar ve bazı ince bölme duvarlar duvar
maskesine girmiyor, kapıları aday bile olmuyor (34 kapı, 26'sı oda
birleştiriyor). Bu duvar adımının işi.

**Sınırlar:** piksel eşikleri (40-200, 75) CVC-FP I-II ölçeğine bağlı;
porte-fenêtre ve kanatlı pencere cevapta Window, sistemde yarıçapa göre
ayrılıyor; yarı açık çizilmiş kapıların çoğu kaçıyor.

## K-009: Oda grafı: kirişle kapat + ayak izi + bağlı bileşen, geçerli (2026-10-17)

`oda.oda_grafi`: kapı ve pencere boşlukları kirişle kapatılır; bina dışı,
duvar maskesinin 151 px kareyle kapanmışının delikleri dolu hali (ayak izi)
dışında kalan alan; içerideki boş alanın 4-bağlı bileşenleri oda; her
kapının iki yanındaki oda bir kenar (networkx MultiGraph).

Geliştirmede oda F1 0.534 (K 0.769, D 0.409), kenar F1 0.236
([olcumler §9](olcumler.md)). İlk sürüm; kalan hatanın çoğu iki yerde:

- Ayak izi: dış duvardaki 150 px'ten geniş açıklık. Büyük çekirdek
  içbükey dış alanları (sundurma, teras) da içeri alıyor. Denenecek: ayak
  izini kirişlerle kapanmış duvardan çıkarmak; içbükey bölgeyi duvar
  oranıyla elemek.
- İnce çizgiyle (2-3 px) çizilmiş bölme duvarlar. Denenecek: yalnız oda
  bölütleme için, iki ucu duvara değen uzun ince düz çizgileri sınır saymak.

**Bulunamaz:** cevaptaki duvarsız ayrımlar (131 ilişki); çizimde mürekkebi
yok.

**Denenip bırakılan:** bütün boşluk adaylarını kapatmak (576 fazla oda).

**2026-10-17, ikinci tur** ([olcumler §10](olcumler.md)): oda bölmede
kapı/pencereye ek olarak parça uçlarından bulunan bütün boşluklar ve aynı
doğrultudaki 150-450 px geniş açıklıklar kapatılır; ayak izi geniş
açıklıklar kapanmış duvardan, 301 px çekirdekle; ayak izi içinde çevresinin
%80'inden azı duvar/kiriş olan bölge dış. Geliştirmede oda F1 0.534 →
0.626, kenar F1 0.236 → 0.260. Uçtan uca: `akis.plani_coz`.

Denenip bırakılan (ikinci tur): ince sınır çizgileri (oda F1 0.427, mobilya
ve dolap çizgileri odaları bölüyor); köşe boşluklarını oda bölmede kapatmak
(583 fazla oda).

Kalan: kapısı kapanmayan birleşmeler (99 oda), kapı bulunamayan kenarlar
(105). Duvarsız ayrımlar (91 oda) bu yöntemle bulunamaz.

**Ek (2026-11-30, gerçek dünya planları, [olcumler §24](olcumler.md)):**

- **Pencere çubuğu** (`oda.pencere_cubuklari`, varsayılan açık). Modern
  planlarda pencere duvar boşluğunda iki ya da üç paralel ince çizgi. Pencere
  bulucu uzun, eğik ya da kısa duvar parçaları arasındaki pencereleri
  tanımayınca oda ayak izinin içbükey kısmına akıyor ve dış sayılıyordu (bir
  planda salon, oturma ve yemek odası). Duvarın çevresi dışındaki ince
  mürekkep 61 piksellik kareyle kapanır, paralel çizgiler çubuğa döner. Eni
  15-80, boyu en az 100 piksel, iki ucu duvara değen ve içinden boyunun en
  az %60'ı kadar bir çizgi geçen çubuk yalnız oda bölmede duvar sayılır.
  Son şart yazı satırlarını eliyor. Tek ince çizgi kapamadan sonra ince
  kalıyor, böylece ikinci turda bırakılan "ince sınır çizgileri"nin mobilya
  sorunu yok. Geliştirmede oda F1 0.783'ten 0.789'a, kenar 0.392'den
  0.395'e, duvar, kapı ve pencere aynı.
- **Geçiş kenarı** (`oda.gecis_kenarlari`, varsayılan açık). Kapı yayı
  çizilmemiş planlarda (kapı yerine boşluk, yazılı kutu) graf
  bağlantısızdı. Odaları kapatan boşluklardan iki yanında iki farklı oda
  olan, eni 50-450 piksel, kapı ve pencere boşluğu olmayanlar grafa `gecis`
  kenarı olarak girer (aralarında kapı olmayan oda çifti başına en çok bir).
  Dışa açılan boşluk geçiş sayılmaz, çoğu tanınmamış pencere. Kenar ölçüsü
  yalnız kapı kenarları (CVC-FP cevabında kenar kapıdan tanımlı), bu yüzden
  ölçüler değişmez. Görselde gri kesikli çizgi ve gri kare, JSON'da
  `"type": "opening"`.

**2026-10-18, üçüncü tur: havza bölütleme** ([olcumler §11](olcumler.md)):
bağlı bileşen yerine uzaklık dönüşümü + watershed (çekirdek eşiği 45 px,
geniş geçitte birleşme 0.8). Tek bir kapanmamış açıklık artık iki odayı
birleştiremiyor; oda F1 0.626 → 0.706, kenar F1 0.260 → 0.322. Eşik ve
birleşme oranında plato (0.701-0.710). Kirişler ve ayak izi ayarları
havzayla da gerekli (etkileşim tablosu). Süre plan başına +2.1 s.

**2026-10-18, dördüncü tur** ([olcumler §14](olcumler.md)): fazla odaların
çoğu (120'nin 70'i) aşırı bölme. Kaynak, oda bölmede kapatılan
sınıflanmamış parça boşlukları. Kirişin iki yanı cevapta aynı odaysa
zararlı sayıldı (221 boşluğun 98'i). Zararlıların çoğunun ortak noktası
şu: ışının çıktığı duvar ucu, iki yanı kapı boşluğuyla kesilmiş bir
duvar hattının üstünde (koridordaki T-kavşağı) ve ışın koridoru boydan
kesiyor. Eklenenler:

- `aciklik.bosluklar(yan_suzgec="duvarli")`, yalnız oda bölmede: uçtan
  iki yana bakılıyor; iki yanda da duvar varsa (bitişik ya da 40-220 px
  aralıklı) boşluk kapatılmıyor. Oda F1 0.706 → 0.722, kenar F1 0.321 →
  0.343.
- Yarı açık çizilmiş kapılar (eşik 0.95) yalnız oda bölmede kiriş; kapı
  listesine girmiyor. Kapıdan birleşen odaların 78/84'ünde aradaki kapı
  bulunmamıştı. Oda F1 0.722 → 0.734; kapı ve kenar değişmedi. Süre
  plan başına +1.1 s (ikinci açıklık taraması).

**Denenip bırakılan (dördüncü tur):** dik duvara çarpan bütün boşlukları
kapatmamak (fazla 120 → 60, ama 31 oda kaybı ve kenar F1 0.255); oda
grafının geniş boşluklarında kısa ayak testi (35 fazla oda); yarı açık
kapıyı kapı listesine almak (kapı F1 −0.016, kenar +0.006); duvar payı
0.6-0.7 (kötü); ayak izi 401-501 (plato, değişmedi).

## K-010: Fotoğraf girdisi: kâğıdı bul, homografi, ışık ve ikileme, geçerli (2026-11-25)

Habil hocayla görüşmeden çıkan şart (Ömer Can aktardı, 2026-11-25): masadaki
gerçek bir kat planı farklı açılardan fotoğraflanıp bir arayüze yüklenecek.
Akış taranmış, düz ve sabit ölçekli sayfa varsayıyordu. Ham fotoğrafta duvar
IoU 0.02-0.04, 40 derecede kapı F1 0.236 ([olcumler §18](olcumler.md)).

**Seçilen** (`foto.fotograftan_coz`), hepsi klasik (K-002):

1. Kâğıdı bul (`kagit_bul`). Küçültülmüş görüntüde Otsu ile açık bölge,
   olmazsa Canny kenarlarıyla çevrili bölge. Çerçeveye değmeyen en büyük
   bileşenin dışbükey zarfından dörtgen, kenarlara doğru uydurma, sonra tam
   çözünürlükte kenara dik parlaklık kesitiyle köşe iyileştirme. Bulunamazsa
   arayüz köşeleri kullanıcıya sorar.
2. Perspektif düzeltme (`duzelt`). Dört köşeden homografi, A4 300 dpi sayfa.
   Kâğıt düz bir yüzey olduğu için tek homografi yeter. Her fotoğraf tek
   başına düzeltilir, birden çok açı gerekmez.
3. Işık düzeltme (`isik_duzelt`). Kâğıdın parlaklığı mürekkebi silen bir
   kapamayla kestirilir, görüntü ona bölünür.
4. İkileme (`foto_ikile`). Kâğıttan 50 gri seviye koyu olan her piksel
   mürekkep, böylece bulanıklaşmış ince çizgiler (kapı yayı, pencere) bütün
   kalır. Çıktıdaki duvar maskesi Otsu'nun sıkı mürekkebiyle kırpılır.
5. Sonrası değişmeden akış (`akis.plani_coz`).

Sentetik fotoğrafta, 40 derece, otomatik köşe: kapı 0.872, pencere 0.769,
oda 0.762, duvar IoU 0.869 (taramada 0.892 / 0.838 / 0.783 / 0.909).

**Varsayımlar:** kâğıt masadan açık renkli, dört köşesi fotoğrafın içinde,
kâğıt A4 ve plan sayfaya CVC-FP'deki ölçekte basılmış, kâğıt düz.

**Denenip bırakılan:** Sauvola (duvar IoU 0.69, pencere 0.19). Kalın
mürekkebin çevresini düşük eşikten çıkarmak (duvar geri geliyor ama kapı
ve kenar düşüyor). Otsu ile köşeyi yalnız parlak bölgeden bulmak (masanın
aydınlık bir köşesi kâğıda karıştı, bir fotoğrafta 408 px hata).

**Açık:**

- Gerçek fotoğrafla ölçüm. Sentetik benzetimde parlama, odak, lens
  bozulması ve kıvrık kâğıt yok.
- Buruşturulmuş kâğıt. Düz kırışık izleriyle benzetildi (10 izde pencere
  0.668, oda 0.714). Gerçek buruşturma daha düzensiz, tek homografi yetmez.
  Yol: duvarların düz olduğu varsayımıyla yerel düzeltme.
- Ölçek kestirimi (başka kâğıt boyutu, başka çizim ölçeği).
- Arayüz.

**Ek (2026-11-29, [olcumler §21](olcumler.md)):** elle işaretlenen dört
köşe neredeyse dikdörtgense (açılar 90 ± 3 derece) bu perspektif değil bir
bölge seçimi sayılıyor (`foto.dikdortgen_mi`). Sayfa o zaman A4'e
gerilmiyor, seçilen bölgenin oranı korunuyor, uzun kenar yine 3508 piksel
(`duzelt(..., oranini_koru=True)`). Dijital bir plan görüntüsünde plana göre
seçilen bölge A4'e gerilince kapı yayları elipse dönüyordu. Yalnız elle
seçilen köşede, otomatik bulunan kâğıt her zaman A4'e gerilir. Gerçek
fotoğrafta kâğıt tam yukarıdan çekilmişse elle köşe de dikdörtgen olur,
o zaman A4 oranı yerine fotoğraftaki oran kullanılır. Bu durumda kâğıt
zaten fotoğrafta düz duruyor.

**Ek 2 (2026-12-02, gerçek fotoğraf, [olcumler §27](olcumler.md)):** basılan
8 sayfanın 24 gerçek fotoğrafında kâğıt 22'sinde bulundu. Bulunamayan ikisi
yoğun renkli plan. Parlaklık yolu açık renkli masaya sızıyor, kenar yolunda
ise çizimin içi kenarla dolu ve bileşen yalnız kâğıdın çizimsiz kısmı
(karenin yüzde 9'u, kâğıt yüzde 24-27). Bileşen için en az yüzde 10
isteniyordu. Şimdi iki yol da yüzde 10 ile bulamazsa yüzde 5 ile bir tur
daha (`kagit_bul`). 24/24. İlk turda bulunan fotoğrafta sonuç birebir aynı.
Bedeli: kâğıt gerçekten yokken yüzde 5-10 boyunda yanlış bir bileşen dörtgen
diye dönebilir. Arayüz bulunan dörtgeni gösteriyor, kullanıcı köşeleri
elle seçebilir.

Gerçek fotoğrafla ölçüm yapıldı (açık maddelerin ilki). Buruşturulmuş kâğıt
hâlâ ölçülmedi.

**Ek 3 (2026-12-02, buruşuk ve katlanmış kâğıt, [olcumler §28](olcumler.md)):**
8 fotoğraf (P1 buruşuk 3, P8 buruşuk 2, P8 ortadan katlanmış 3). Eski
`kagit_bul` birinde kâğıdı bulamadı, birinde masanın açık bir şeridini kâğıda
kattı, katlanmış üçünde bir köşeyi 280-360 piksel kaydırdı. Kâğıt bölgesi
katlanmış fotoğraflarda doğruydu. Hata köşedeydi: katta bükülen kenara
bütün kenar boyunca doğru uyduruluyor, doğru kenarın yarısına oturup köşeyi
aşağı çekiyordu. Üç ek, hepsi klasik:

1. Bileşenin katılığı (dolu dış kontur / dışbükey zarf) 0.85 altındaysa aday
   atlanır. Düz kâğıtta 0.987-0.995, buruşukta 0.886-0.964, masaya sızmış
   Otsu bileşeninde 0.787.
2. Her köşe ayrıca köşeye yakın iki kenar parçasından (kenar uzunluğunun
   yüzde 3-20'si) bulunur. Yerel köşe iki koşul birlikte tutarsa alınır.
   Komşu kenarlardan biri kıvrık olmalı (kenar noktalarının bütün kenar
   doğrusundan sapması 6 pikselden büyük, ya da örneklerin yarısından
   çoğunda basamak yok). İki köşe de 60 pikselden çok ayrışmalı. Düz
   kâğıtta sapma en çok 3.3 piksel, ayrışma en çok 6.9 piksel.
3. Hiçbir aday yoksa kenar yolu kalın kenarla (9x9) bir kez daha denenir.

Düz 24 gerçek fotoğrafta, geliştirme planlarının 430 sentetik
fotoğrafında ve arayüzün 10 örnek evinde köşeler eski kodla birebir aynı. Eşik 15 ile 60 arasında seçim zor oldu, iki eşiğin sonucu
§28'de. 60, hafif buruşuk kâğıtta eski yöntemi bırakıyor ve yalnız bariz
kaymayı düzeltiyor. Kıvrıklık koşulu sonradan eklendi: yalnız ayrışma
eşiğiyle bir sentetik fotoğrafta arka plandaki ışık bandı yerel parçayı
çekti ve düz kenarda köşe 62 piksel kaydı.

Kenar yolunda bilinen bir tuhaflık bırakıldı. Çerçeveye hiç kenar değmezse
kenar piksellerinin kendisi de bölgeye katılıyor. Gerçek fotoğrafta
çerçevede hep kenar var. Düzeltmek 9 sentetik fotoğrafta köşeyi 0.2-0.6
piksel oynatıyordu, çalışan yolu değiştirmemek için dokunulmadı.

**Ek 4 (2026-12-10, kâğıt biçimi, [olcumler §33](olcumler.md)):** çıtalı
masada bir fotoğrafta gri tur masanın bir çıtasını kâğıt sandı. Bulunan
dörtgenin karşılıklı kenar ortalamaları oranı 13.6. Karar: bir turun
dörtgeninde bu oran 4'ten büyükse o tur boş sayılır, sıradaki tur denenir
(`foto._EN_BOY`). Kâğıdı bulunan öbür 646 dörtgende oran en çok 1.87 (A4
1.41). O fotoğrafta renk turu kâğıdı buldu. Öbürlerinde köşeler birebir
aynı. Gölgenin kestiği iki P4 fotoğrafının dörtgeni kâğıt biçiminde, bu
kontrol onları yakalamıyor.

## K-011: Duvar stili: taralı ve çift çizgi önce boyanır, geçerli (2026-11-25, 2026-11-29)

Hocanın masaya koyacağı planın stili bilinmiyor. Şimdilik dolu (içi siyah)
duvar varsayılıyor. Taralı ve çift çizgili duvarlar için yol açık
tutulacak.

CVC-FP'de bu stiller var ve cevapları da var, ölçülebilir. sayi (10),
image (18) ve p (4) grupları taralı ya da çift çizgi (duvar dolgusu
0.23-0.57), I-II'de 4 plan içi boş ([olcumler §3](olcumler.md)). Bugünkü akış
test bölümünde bunlarda duvar IoU image 0.000, sayi 0.071, p 0.000, I-II içi
boş 0.228 ([olcumler §17](olcumler.md)).

**Düşünülen (klasik):**

- Stil tespiti. Dolu duvarda kalın açmadan sonra kalan mürekkep payı yüksek,
  taralı ve çift çizgide düşük. Cevap gerekmez.
- Taralı duvar. Tarama çizgileri sık ve paralel. Çizgi aralığından büyük
  çekirdekle kapama bölgeyi doldurur, sonrası dolu duvar akışı.
- Çift çizgi. Aynı doğrultuda, duvar kalınlığı kadar aralıklı paralel
  çizgi çiftleri (Hough) bulunur ve arası doldurulur.
- Akışta duvar adımı tek fonksiyon (`duvar.iki_olcekli_duvarlar`). Stil
  başına bir ön adım eklenir, sonrası aynı kalır.

**Renkli dolgu (2026-11-26, [olcumler §19](olcumler.md)):** pastel dolgu
etkisiz. Koyu ve dokulu dolgu (ahşap zemin) akışı tamamen bozuyor. Renkli
pikselleri önce kâğıt saymak (HSV doygunluğu) ahşapı tamamen, orta tonu
kısmen kurtarıyor. Fotoğraf yoluna eklenmedi, renkli görüntünün de
düzeltmeden geçmesi gerekiyor.

**Karar (2026-11-29, [olcumler §22](olcumler.md)):** akışa dokunulmaz,
önüne bir stil adımı (`stil.py`). Taralı ve çift çizgili duvarın içi
siyaha boyanır, sonrası dolu duvar akışı. Düşünülen yollardan farklı çıktı:
kapama ve Hough yerine beyaz bileşen çözümlemesi.

- Kapı: A4'e getirilmiş sayfada 9 piksellik kare açmadan sonra kalan
  mürekkep sayfanın 0.005'inden fazlaysa plan dolu, görüntüye dokunulmaz.
  62 dolu planda en az 0.0163, taralı ve çift çizgili planlarda en çok
  0.0022.
- Taralı: tarama beyazı minik hücrelere bölüyor. Alanı en çok 100 piksel,
  yoğun bölgedeki hücreler boyanır.
- Çift çizgi: duvarın içi ince uzun bir beyaz bileşen. Genişlik en çok 40,
  uzunluk genişliğin en az 4 katı, kenar çizgisi en az 5 piksel kalın.
  Kenar kalınlığı tablo satırlarını, merdiveni ve pencerenin ince
  çizgilerini ayırıyor.
- Fotoğrafta sık tarama açık gri şeride dönüyor: Otsu mürekkep diyor,
  fotoğraf ikilemesi (kâğıt-50) demiyor. Otsu eşiği kâğıt-50'nin üstündeyse
  kalın ve dar koyu şeritler boyanır (`acik_seritler`, yalnız fotoğraf
  yolu).
- Boyanan planda ölçek katmanı (K-014) atlanır, tarama kipinde sayfa A4
  boyutuna getirilir. Geliştirmenin boyanan 16 planında ölçek katmanı
  sonucu kötüleştirdi.

**Neden beyaz bileşen:** çizgi aralığı ve duvar kalınlığı çizimden çizime
değişiyor. Beyaz koşu uzunluklarının dağılımı p1'de 25, 36 ve 45
piksellerde tepeli, tek bir duvar aralığı seçilemiyor. Duvarın içi ise her
iki stilde de ayırt edici bir bileşen: taralıda birbirinin aynısı minik
hücreler, çift çizgide uçları kapalı ince uzun bir kanal.

**Ölçülen** (geliştirme, A4 ölçeği, tarama kipi): stil kararı 24 planın
24'ünde doğru. Uygulama ayarıyla 24 planda duvar IoU 0.130'dan 0.574'e,
oda F1 0.197'den 0.459'a, kapı 0.286'dan 0.369'a. p'de (3 plan) oda 0.750,
kapı 0.970. image'da (13 plan) oda 0.448, kapı 0. sayi birebir aynı.

Sentetik fotoğrafta (25 derece, otomatik köşe) 24 planda duvar IoU
0.098'den 0.334'e, oda 0.187'den 0.317'ye, kapı 0.177'den 0.267'ye. p'de
duvar 0.766, kapı 0.941, oda 0.340. image'da 13 planın 5'inde duvar
0.50-0.60, 6'sında 0.06-0.18. 62 dolu planın 124 fotoğraf sayfasının
hiçbirine dokunulmadı.

**Uygulama:** arayüzde "Detect hatched and double-line walls", varsayılan
açık. Dolu planda sonuç birebir aynı (girdi aynen döner). Kütüphanede
(`fotograftan_coz`, `arayuz.coz`) varsayılan kapalı. JSON'da `wall_style`.

**Sınırlar:**

- Taralı planlarda kapı bulunmuyor: image grubunda kapı kasası ince çift
  çizgili küçük bir parça, kanat çizgi değil dikdörtgen.
- A4'te 9 pikselden (0.75 mm) kalın kalemle çizilmiş çift çizgi dolu
  sayılır, boyanmaz.
- Çeşitlilik az: taralı planların hepsi image grubu (hepsi aynı boyutta,
  7383 × 5671), çift çizgi 3 p planı ve 1 I-II planı.
  Kurallar bu 16 planla seçildi, test bölümünde ölçülmedi.
- sayi (taranmış, her çizgi kalın) dolu sayılıyor ve dokunulmuyor.
- Renkli dolgulu planla birlikte denenmedi.

**Ek (2026-11-30, ince çift çizgi yedeği, [olcumler §25](olcumler.md)):** CAD
çıktılarında duvar iki ince çizgi ve uçları kapı boşluğunda açık, kanal
kapalı bir beyaz bileşen değil. Stil adımı başka hiçbir şey bulamazsa
(`stil.ince_cift_cizgi`) uzun yatay ve dikey ince çizgi çiftlerinin arası,
aralıkları en sık aralığa %25 yakınsa doldurulur. Yalnız yedek olduğu için
geliştirmenin stil planlarında taramada etkisi yok. Gerçek dünyada c03'te
hiçbir şeyden duvarlar ve 4 odaya. Yalnız yatay ve dikey duvar.

## K-012: Arayüz: Gradio, geçerli (2026-11-26)

Şart (K-010): fotoğraf bir arayüzden yüklenecek. Kod `arayuz.py`, başlatma
`scripts/arayuz.py`.

**Akış:** fotoğraf ya da tarama yüklenir (telefonda dosya seçimi kamerayı da
açar). Kâğıt otomatik bulunur ve yeşil dörtgenle gösterilir. Bulunamazsa ya
da yanlışsa kullanıcı dört köşeye tıklar. "Parse" ile sonuç katmanları, oda
grafı, düzeltilmiş sayfa ve JSON (indirilebilir) gelir.

- Telefon fotoğrafının EXIF yönü uygulanıyor. Telefon çoğu fotoğrafı yan
  kaydedip doğru yönü etikete yazıyor.
- "Input is a scan" seçeneği taranmış planı düzeltmeden akışa verir.
- "Sample photo" kamerasız deneme için sentetik fotoğraf üretir.
- Ekran metinleri İngilizce, demo ve sunum İngilizce.
- Yerel ağdan erişim `--ag` ile. İnternete açık Gradio paylaşım bağlantısı
  kullanılmıyor.

**Neden Gradio:** görüntü yükleme, kamera, görüntüye tıklama (köşe
işaretleme) ve sekmeler hazır. otonomarac projesinde de kullanıldı.
Alternatif Flask ve kendi HTML sayfası: daha az bağımlılık, daha çok iş.

**Bağımlılık:** ayrı grup (`uv sync --group arayuz`), çekirdek akış onsuz
çalışır. Gradio kendi bağımlılığı olarak huggingface-hub getiriyor. Hiçbir
model indirilmiyor ya da yüklenmiyor. `tests/test_ortam.py` geçiyor (kilit
dosyasında torch, onnxruntime, transformers yok).

**Denendi:** çalışan sunucuya Gradio istemcisiyle gerçek istek. EXIF'le yan
kaydedilmiş sentetik fotoğraf yüklendi, kâğıt otomatik bulundu, 8.7 s'de 11
kapı, 12 pencere, 13 oda. Telefonla denenmedi.

**Ek (2026-11-29):** köşe ekranının mesajı dijital plan görüntüsü (ekran
görüntüsü, PDF'den alınmış plan) için "Input is a scan" seçeneğini
öneriyor. Eşyalı internet planında kâğıt bulunamıyor. Tarama kipi elle köşe
seçmekten iyi sonuç veriyor ve 4 kat hızlı ([olcumler §21](olcumler.md)).

**Ek 2 (2026-11-30, demo güvenliği, [olcumler §23](olcumler.md)):** hoca
rastgele bir plan getirecek. Gerçek dünyadan 15 planın bir kısmında sonuç
çöp, birinde akış 441 s sürdü.

- Süre sınırı: çözüm ayrı bir süreçte, en çok 90 s
  (`arayuz.zamanli_coz`, ortam değişkeni `FLOORPLAN_SURE_SINIRI`). Aşılırsa
  süreç durdurulur ve kullanıcıya plan tarzının desteklenmediği söylenir.
  İş parçacığı dışarıdan durdurulamadığı için süreç. Windows ve Linux aynı
  davransın diye spawn, süreç başlatma 1-3 s ekliyor. `app.py`'de sunucu
  `__main__` korumasının içine alındı (spawn alt süreçte dosyayı yeniden
  yüklüyor).
- Uyarı (`arayuz.uyarilar`, özette ve JSON'da `warnings`): hiç oda yok, oda
  var ama kapı yok, oda 30'dan, kapı 25'ten, pencere 40'tan fazla. Eşikler
  62 dolu geliştirme planında bulunan en çok sayıların üstünde.

## K-013: Canlı demo: Hugging Face Spaces, geçerli (2026-11-26)

Hoca demoyu yerel bir adreste görmek istemeyebilir. Seçilen: arayüz
Hugging Face Spaces'te, ücretsiz CPU katmanında (`app.py`,
`scripts/space_yukle.py`). Kalıcı HTTPS bağlantısı olduğu için telefonda
uygulamanın içinden kamera açılıyor. otonomarac'ın canlı demosu da aynı
yerde.

- Space deponun alt kümesi: `app.py` ve `src/floorplan_parser`. Veri seti,
  sonuçlar ve rapor gitmez. "Sample photo" kodla çizilen örnek evi
  kullanır (`sentetik.ev_ciz`), veri setinin lisansına takılmaz.
- Gereksinimler yerelde test edilen sürümlerle sabit. Yalnız bu
  gereksinimlerle kurulan temiz bir ortamda, 2 iş parçacığıyla, örnek
  fotoğraf 10-12 s (bu makinede, Space'in işlemcisi farklı).
- Space bir süre kullanılmazsa uyur, ilk açılış 1-2 dakika. Demodan önce
  açılmalı.
- Yedek: bilgisayardan Cloudflare tüneli (n8n tüneli zaten var). İnternet
  yoksa yerel.
- Bırakılan: respos sunucusu (restoranlar servis sırasında kullanıyor, 2 GB
  bellek), 512 MB bellekli ücretsiz barındırmalar, Gradio'nun geçici
  paylaşım bağlantısı.

**Durum:** yayında (2026-11-29),
https://huggingface.co/spaces/byomer1021/floorplan-parser. Donanım
cpu-basic, derleme 77 s. Canlı istekle denendi (`gradio_client`, gerçek
HTTP): örnek ev fotoğrafı sunucuda 10.3 s, kullanıcı için toplam 26 s
(yükleme, köşe ekranı, sonuç görüntüleri dahil). CVC-FP planından sentetik
fotoğraf sunucuda 9.0 s. İlk yüklemede ölçek katmanı örnek evi bozdu (0
kapı), düzeltildi (K-014). Telefondan denenmedi.

İkinci yükleme (2026-11-29, `a83a345`, eşyalı plan düzeltmeleri): canlı
istekle eşyalı plan tarama kipinde sunucuda 7.4 s'de 5 kapı, 10 pencere, 5
oda (yereldeki öğe eşleştirmesiyle aynı), örnek ev değişmedi (8, 13, 8,
9.6 s). Elle köşe yolu canlıda denenmedi, API'den tıklama gönderilemiyor.

## K-014: Ölçek normalleştirme: duvar kalınlığından, geçerli (2026-11-29)

Akışın piksel eşikleri CVC-FP ölçeğine göre: duvar çekirdeği 13, kapı
yarıçapı en az 75, oda alanı en az 5000 piksel ve 30 kadar başkası.
Hocanın getireceği planın çizim ölçeği ve kâğıt boyutu bilinmiyor. Akış
ölçeğe çok duyarlı ([olcumler §20](olcumler.md)). Plan yüzde 5 küçülünce oda
F1 0.783'ten 0.586'ya, yüzde 15 küçülünce 0.203'e iniyor. Büyümeye daha
dayanıklı: 1.15 katta 0.776, 1.25 katta 0.708, 1.6 katta 0.075.

**Karar:** akışa dokunulmaz, önüne bir katman eklenir (`olcek.py`).

- Duvar kalınlığı granülometriyle kestirilir. Artan boyutta kare açmadan
  sonra kalan mürekkep, alanla ağırlıklı kalınlık dağılımını verir.
  Dağılımın üst çeyreği (q75) alınır, 9 pikselden ince yapılar (kalem
  çizgisi, yazı) sayılmaz.
- Planın ölçeği = kalınlık / 43.8 (geliştirme planlarında q75 ortancası).
- Ölçek 0.97 ile 1.15 arasındaysa sayfaya dokunulmaz. Değilse sayfa CVC-FP
  ölçeğinin 1.07 katına getirilir. Büyütme 36 milyon pikselle sınırlı (A4
  300 dpi'da yaklaşık 2 kat).

**Neden q75:** CVC-FP'de iki duvar sınıfı var (iç 27, dış 43-45 piksel).
Spektrumun tepesi ve ortancası iki sınıf arasında atlıyor. q75 dış duvara
düşüyor: 62 planın hepsinde 40.9 ile 48.5 arası. Plan 0.5, 0.7 ve 1.6 katına
getirilince kestirim de aynı oranda değişiyor, tipik sapma yüzde 3, en çok
yüzde 9.

**Neden yeniden boyutlandırma:** eşikleri tek tek ölçeğe bağlamak 30 kadar
değişiklik ve her biri için yeniden ölçüm demek. Tek çarpanla akış aynı
kalıyor.

**Neden hedef 1.07, ölü bölge asimetrik:** akışın iyi bandı 1.0-1.15, alt
kenarı uçurum. Kapı yarıçapı eşiği 75, kapıların yüzde 5'lik dilimi 89
piksel. Hedef bandın ortası, kestirim birkaç yüzde yanılsa da sayfa uçurumun
altına düşmüyor.

**Ölçülen (§20, son sürüm):** küçültülmüş ve büyütülmüş planlarda oda F1
0.08-0.71 aralığından 0.73-0.78'e çıkıyor. Ölçek 1'de 62 planın 60'ına dokunulmuyor,
sonuçları birebir aynı. Dokunulan iki planda pencere biri kazandı biri
kaybetti, toplamda pencere F1 0.838'den 0.836'ya.

**Sınırlar:**

- Varsayım: duvar kalınlığının kapı genişliğine oranı CVC-FP'deki gibi.
  Kodla çizilen örnek evde duvar 28, kapı 90-105 piksel. Katman sayfayı 1.64
  kat büyütüyor: 8 kapı, 12 pencere, 8 oda (katmansız 8, 13, 8), süre 2.5
  kat.
- Küçültülmüş planlarda katman oda ve kapıyı kurtarıyor ama pencereyi
  kurtarmıyor. 0.85 katta pencere F1 katmansız 0.808, katmanla 0.714.
  Sentetik küçültme kalem çizgilerini de inceltiyor, gerçek çizimde kalem
  kalınlığı çizim ölçeğinden bağımsız. Gerçek planda bu kaybın ne kadar
  olacağı ölçülmedi.
- Taralı ve çift çizgili duvarda kalın mürekkep yok, kestirim yapılamıyor
  ve sayfaya dokunulmuyor. Duvar stili adımı (K-011) ölçekten önce gelmeli.

**Uygulama:** `foto.fotograftan_coz(..., olcek=True)`, arayüzde "Normalize
drawing scale" seçeneği. Sonuç ölçeklenmiş sayfanın koordinatında, JSON'da
`scale_factor` ve `wall_thickness_px`.

**Durum:** arayüzde varsayılan açık (2026-11-29). Hocanın planının
CVC-FP ölçeğinde (yüzde 5 içinde) olma olasılığı düşük, katmansız o zaman
odalar çöküyor. Bedeli örnek fotoğrafta bir pencere ve 2.5 kat süre.
Kütüphanede (`fotograftan_coz`, `arayuz.coz`) varsayılan kapalı.

**Ek (2026-11-29, Space'e ilk yüklemeden sonra):** canlı demoda örnek ev
fotoğrafı katmanla 0 kapı verdi (katmansız 8). Nedeni iki şey:

- Düz büyütme kalem çizgisini de kalınlaştırıyor. Fotoğrafta 4 piksellik
  kapı kanadı 1.63 katta 8 piksel oldu, ince duvar eşiğini (7) geçti, ince
  duvar parçası 1'den 57'ye çıktı. Sentetik deney bunu göstermemişti, orada
  küçültme kalem çizgisini de inceltiyor.
- Örnek evde duvar kalınlığı ölçeği yanlış gösteriyor: duvar 28 piksel
  (ölçek 0.65) ama kapılar CVC-FP boyunda (0.98). Plan aslında doğru
  ölçekte, büyütülmesi gerekmiyordu.

**Kapıyla doğrulama (geçerli).** Duvar kalınlığı ölçeklemeyi önerirse akış
önce özgün ölçekte çalışıyor ve bulunan kapılara bakılıyor. Geliştirmede
bulunan 485 kapının yarıçap ortancası 91.1 piksel, plan başına ortanca bunun
0.99-1.15 katı. En az 3 kapı varsa ve kapı ölçeği duvar ölçeğinden 1.25
kattan fazla ayrışıyorsa kapıya güveniliyor: kapı ölçeği 0.97-1.15
arasındaysa sayfaya dokunulmuyor, değilse çarpan kapıdan. Sentetik
ölçeklenmiş planlarda kapı ölçeği hesaplanan 186 satırın hiçbirinde ayrışma
1.25'i geçmedi, orada katman ilk sürümle aynı çalışıyor. Bedeli: ölçekleme
önerilen planda akış iki kez çalışıyor.

**Kalem kalınlığını korumak (denendi, bırakıldı).** Büyütmeden sonra 9
pikselden ince mürekkep iskelete indirilip özgün kalınlıkta yeniden
çizildi. Örnek ev düzeldi ama 62 planda ölçeklenen bütün koşullar çöktü:
oda F1 0.5 katta 0.734'ten 0.144'e, 0.85 katta 0.746'dan 0.142'ye, 1.25
katta 0.756'dan 0.178'e. CVC-FP'nin ince bölme duvarları (7-13 piksel) 9
piksel sınırının altına düşüp 3 piksellik çizgiye dönüştü, odalar birleşti
(§20). Kalem ile ince duvarı tek bir piksel eşiği ayıramıyor. Örnek evi
kapıyla doğrulama zaten kurtarıyor.

Kalan risk: kapıları da duvarlarıyla birlikte küçük çizilmiş gerçek bir
planda büyütme kalem çizgilerini kalınlaştırır. Bu, gerçek planla
ölçülmedi.

**Ek 2 (2026-11-29, eşyalı internet planı, [olcumler §21](olcumler.md)).**
Ömer Can internetten bulduğu eşyalı bir planı canlı demoya yükledi. Sonuç 1
kapı, 22 pencere, 43 oda, doğrusu 6 kapı, 9 pencere, 5 oda. Sorun eşya
değil ölçek. Bu planda kapıya göre duvar CVC-FP'dekinin 2.2 katı ince (duvar
18, kapı yarıçapı 81 piksel). Demo görüntüyü A4'e açınca duvar CVC-FP
kalınlığına geliyor ve duvar kalınlığı "ölçek doğru" diyor. Kapılar ise 200
piksel civarına çıkıp kapı aramanın sınırına düşüyor. Örnek evin tersi.

Değişen:

- Kapıya her planda bakılıyor. Eskiden yalnız duvar ölçeklemeyi önerince
  bakılıyordu. Duvar ölü bölgedeyken de kapı ölçeği 1.25 kattan fazla
  ayrışırsa çarpan kapıdan.
- Kapı yoklaması. Özgün ölçekte 3'ten az kapı bulunursa akış yarım boyutta
  bir kez daha çalışıyor, kapı ölçeği oradan. Yarım boyutta CVC-FP boyunun
  2.2 ile 4.4 katı arasındaki kapılar arama sınırına giriyor.
- Duvar kalınlığı kestirilemezse ve en az 3 kapı varsa çarpan kapıdan.
  Eskiden sayfaya dokunulmuyordu. Taralı ve çift çizgili planda ölçülmedi.

Ölçülen: 62 planda 7 ölçek, 434 satırın hepsinde bütün ölçüler ve çarpan
önceki sürümle birebir aynı. Eşyalı planda katmanlı sonuç kapıda her
girdide katmansızdan iyi ya da ona eşit, yanlış kapı yok. 9 pencerenin
hepsi her girdide bulunuyor, fazla pencere bir fotoğrafta 3'ten 5'e
çıkıyor.

Bedeli: özgün ölçekte 3'ten az kapı bulunan planda akış bir kez daha
çalışıyor (yarım boyutta, piksel sayısının dörtte biri). Eşyalı planda elle
köşeyle 31 s, katmansız 22 s (bu makinede).

Kalan: çift kanatlı kapı. CVC-FP'de boşluktaki iki çeyrek yay çift kanatlı
pencere (K-008, pencere ikinci tur), bu planda kapı. Çizimden ayırt
edilemiyor, planın geleneğine bağlı. Hocanın planında hangisi olduğu
bilinmiyor.

**Ek 3 (2026-12-02, gerçek fotoğraf, [olcumler §27](olcumler.md)).** Doğru
ölçekte basılmış 5 CVC-FP planının 15 gerçek fotoğrafının 7'sinde katman
sayfayı 1.11-1.13 kat büyüttü. Duvar kalınlığı gerçek fotoğrafta
taramadakinden ince ölçülüyor: kestirim oranı ortanca 0.970 (0.950-0.992).
Bunun yüzde 0.4-0.8'i yazıcının küçültmesi. Sentetik fotoğrafta bu sapma yok
(62 plan, ortanca 1.001), o yüzden önceki ölçümler görmedi. Kestirim ölü
bölgenin alt sınırının (0.97) hemen altına düşüyordu. O 7 fotoğrafta katman
kapalıyken oda F1 0.527'den 0.624'e, kenar 0.071'den 0.315'e, kapı 0.763'ten
0.803'e çıkıyor.

Karar: fotoğrafta duvar kararının alt sınırı `ALT_FOTO` = 0.94 (0.97 x
0.97). `fotograftan_coz` `olcek_karari(..., alt=ALT_FOTO)` çağırıyor. Kapı
kararı ve tarama yolu değişmedi. Sınır ölçülen sapmadan seçildi, puan
taranarak değil. 15 fotoğrafta toplam oda F1 0.659'dan 0.704'e, kenar
0.299'dan 0.393'e. Sentetik fotoğrafta 62 planın yalnız birinde karar
değişiyor, sonuç karışık (kırışıksızda biraz kötü, kırışıklıda biraz iyi).

Kalan risk: gerçekten yüzde 3-6 küçük basılmış bir planın fotoğrafı artık
büyütülmüyor. Sınır aynı 15 fotoğraftan, başka telefonla sınanmadı.

Açık (P6, renkli plan): duvar ve kapı ölçeği 1.13-1.73 arasında ayrışıyor,
ayrışma sınırı 1.25. Üç fotoğrafın birinde kapıya güvenilip (0.62) sonuç
iyi, ikisinde duvar kalıyor ve oda sayısı 19 ve 28. Karar hangi yayların
bulunduğuna bağlı.

**Ek 4 (2026-12-10, fotoğrafta kapı ölçeği üst çeyrekten,
[olcumler §31](olcumler.md)).** Ek 3'teki P6 açığının nedeni kapı
ölçeğinin yarıçap ortancasından alınması. Telefonla çekilen sayfada mobilya
kavisleri, kopuk yaylar ve çift kanadın tek yaprağı gerçek kapılardan küçük
yarıçapla bulunuyor ve ortancayı aşağı çekiyor.

Karar: fotoğraf yolunda kapı ölçeği yarıçapların üst çeyreğinden
(`KAPI_NICELIK_FOTO` = 0.75). Taramada ortanca kaldı. Üst çeyrek her yerde
denendi, eşyalı planın taramasında doğru kararı bozdu (×1.18'den ×1.00'a).

Ölçülen: CVC-FP taramaları, gerçek P1-P5 fotoğrafları ve sentetik
fotoğraflardaki ölçek kararı birebir aynı. Buruşuk P8'in beş fotoğrafında
kapı F1 0.38'den 0.69'a, pencere 0.31'den 0.40'a. İkinci setin yarı
buruşuk P8'inde (18 fotoğraf) kapı F1 0.727'den 0.768'e, pencere 0.619'dan
0.694'e. P6'nın doğru cevabı yok, sayılar fotoğraflar arasında yaklaştı.
Bilinen kayıp sentetik "sayi" stilinde bir plan (kapı 6'dan 0'a).

Kalan: P7'de duvar ve kapı ölçeği ters yönde. Kapı ölçeği hesaplanamayan
fotoğrafta duvar kararı sayfayı büyütüyor ve kapılar kayboluyor.

**Ek 5 (2026-12-10, teyit yoklaması, [olcumler §33](olcumler.md)).** Ek
4'ün kalanı. P7'de duvar büyüt, kapı küçült diyor. Kapıların yalnız 1-2'si
bulununca kapı ölçeği hesaplanmıyor ve karar duvara kalıyordu.

Karar: özgün ölçekte ve yoklamada 3'ten az kapı varsa, duvar büyütme
diyorsa ve bulunan kapıların ölçeği duvarınkinden 1.25 kattan fazla
büyükse akış bu kapıların önerdiği çarpanda bir kez daha çalışır. Orada en
az 3 kapı bulunursa ölçek onlardan sınanır, yoksa duvarın kararı kalır.
Az kapıya doğrudan güvenmek (ilk aday) elendi. Taramada 310 satırın
11'inde tek bir sahte yay doğru büyütmeyi bozuyordu.

Ölçülen: taramada CVC-FP'nin 62 planı yedi ölçekte (434
satır) aynı çarpanı veriyor. Teyit 6 satırda çalıştı, orada en çok 1 kapı
buldu. Gerçek P1-P6 fotoğrafları, sentetik
fotoğraflar ve eşyalı plan birebir aynı. İkinci setin P7'sinde 3 kapısı
da bulunan fotoğraf 11/21'den 16/21'e. Yarı buruşuk P8'de (aynı 21
fotoğraf) kapı F1 0.735'ten 0.805'e, pencere 0.671'den 0.721'e.

Kalan: P7'nin 5 fotoğrafında önerilen çarpanda 3 kapı bulunmuyor. P8'in
iki fotoğrafında biri sahte tek kapı yüzünden teyide girmiyor, öbüründe
kapı ölçeği ölü bölgeye düşüyor.

## K-015: Renkli plan: koyu renkli dolgu taramada kâğıda çekilir, geçerli (2026-11-30)

Akış gri çalışıyor, renk ilk adımda kayboluyor. Ahşap gibi koyu ve dokulu
dolgu griye çevrilince mürekkep sayılıyor, akış çöküyor (olcumler §19:
duvar IoU 0.124, kapı ve oda 0). Hoca internetten rastgele bir plan
getirecek, internet planlarının çoğu renkli.

**Karar** (`renk.py`): tarama kipinde canlı renkli pikseller (HSV
doygunluğu ve parlaklığı 60'tan büyük) dolgu sayılır ve çevredeki dolgunun
parlaklığına (15 piksellik karede en büyük) bölünerek kâğıda çekilir. Düz
dolgu kâğıt olur, dolgunun üstündeki siyah çizginin rengi almış kenarı
dolgudan koyu olduğu için koyu kalır. Dolgu zaten kâğıttan 50 seviyeden az
koyuysa (pastel, orta ton) dokunulmaz.

**Ölçülen** ([olcumler §26](olcumler.md), 8 geliştirme planı, sentetik
renkli dolgu): taramada ahşap duvar 0.124 → 0.915, kapı 0 → 0.895, oda 0 →
0.800 (gri planla birebir aynı). Pastel, orta ton ve dolgusuz planlarda
sonuç birebir aynı. Gri girdide renkli piksel yok, girdi aynen döner.

**Fotoğrafta kullanılmıyor.** Işık düzeltmesi (`foto.isik_duzelt`) geniş
dolguyu zaten kâğıda yaklaştırıyor. Fotoğrafta sentetik ahşapta kazanç
var (kapı 0.662 → 0.762) ama gerçek bir planda (c05, renkli mobilya)
kapılar 12'den 0'a düştü.

**Denenip bırakılan:**

- Renkli pikseli düz kâğıt yapmak: dolgunun üstündeki çizgilerin kenarı
  siliniyor, fotoğrafta ahşapta kapı 0.025'e düştü.
- İnce renkli çizgiyi mürekkep yapmak (sarı kapı yayı griye çevrilince
  kayboluyor). Sentetik dolguda ve fotoğraf gürültüsünde sahte mürekkep
  üretti. Çevresi kâğıt olan çizgilerle sınırlanınca gerçek planda (c03)
  ölçü ve merdiven çizgileri de mürekkep oldu, oda 4'ten 0'a düştü.

**Sınırlar:** az doygun koyu tonlar (gri dolgu, koyu gri yemek odası c04'te)
ayrılmıyor. Renkli kalın duvar dolgu sayılıp açılır. Renkli kapı yayı hâlâ
kayboluyor. Siyah beyaz basılmış renkli plan renk bilgisini kaybeder.
Arayüzde "Colored scan: lighten dark colored fills", varsayılan açık.
