# Ölçümler

Numaralı ölçüm kaydı. Her bölüm: ne ölçüldü, nasıl, sayı, ne anlama
geliyor. Sayı değişirse eski satır silinmez, yeni bölüm açılır.

---

## §1 Ortam (2026-10-17)

- Python 3.12.10, uv 0.11.0. Kilitte 53 paket (proje dahil).
- opencv-python 5.0.0, numpy 2.5.4, scikit-image 0.26.0, scipy 1.18.1,
  networkx 3.7, matplotlib 3.11.2.
- `uv sync`: 42 s (önbellekte paketlerin bir kısmı vardı). `.venv` 460 MB.
- **OpenCV 5.0.0, Windows, ASCII olmayan yol:** `cv2.imwrite` False,
  `cv2.imread` None döndürüyor, hata vermiyor. `goruntu.oku/yaz` bu yüzden
  bayt okuyup `imdecode/imencode` kullanıyor.

## §2 Ön işleme, sentetik plan (2026-10-17)

Plan: 600x400, 10 piksel duvar, 2 piksel ince çizgi, bir kapı (60 piksel
boşluk, kanat ve çeyrek yay), bir pencere (100 piksel, üç paralel çizgi).
Duvar maskesi 17300 piksel. Gürültü: her piksel %1 olasılıkla ters.

**Temiz plan, `kalin_ayir(ikile(g), 5)`:**

| | değer |
|---|---|
| kalın vs duvar IoU | 0.9991 |
| fazla (duvar dışı kalın) | 16 piksel |
| eksik (kalın olmayan duvar) | 0 |
| ince çizgilerin ince tarafta kalan payı | 1338 / 1354 |

16 fazla piksel ince çizginin duvara değdiği yerlerde.

**Gürültülü plan, 5 tohum:**

| tohum | duvardaki delik | önce açma: eksik | önce açma: fazla | önce 3x3 kapama: eksik | önce 3x3 kapama: fazla |
|---|---|---|---|---|---|
| 0 | 207 | 911 | 16 | 0 | 1237 |
| 1 | 176 | 626 | 16 | 0 | 1219 |
| 2 | 177 | 684 | 17 | 0 | 1229 |
| 3 | 184 | 707 | 16 | 0 | 1219 |
| 4 | 161 | 643 | 16 | 0 | 1220 |

- Önce açma: her delik çevresiyle birlikte gidiyor, eksik delik sayısının
  3.6-4.4 katı.
- Önce kapama: duvar tam, ama pencere bölgesi (100x12 ≈ 1200 piksel) duvar
  olarak çıkıyor. Temiz planda da aynı: pencere bölgesinde kalın oranı
  kapama olmadan 0, 3x3 kapamayla 1.
- 3x3 açma arka plan gürültüsünü (5 tohumda 2129-2225 piksel) siliyor;
  kalan 0-2 piksel ince çizgiye yapışık, çizimden 2 pikselden uzakta 0.

Karar: [K-004](kararlar.md).

## §3 CVC-FP envanteri (2026-10-17)

`scripts/cvcfp_envanter.py` → `results/cvcfp_envanter.csv`. 122 plan, 20 s.
Cevap istatistiği; sistem çıktısı yok, bu yüzden 122 planın hepsine bakıldı.

| grup | n | genişlik (px) | duvar | kapı | pencere | oda | duvar kalınlığı (px) | duvar dolgusu |
|---|---|---|---|---|---|---|---|---|
| I-II | 90 | 2479-3508 | 40.5 [19-85] | 9 [3-20] | 10 [4-18] | 10 [5-18] | 22.6 [6.5-34.3] | 0.950 [0.254-0.986] |
| sayi | 10 | 1027-2218 | 60.5 [24-71] | 10 [4-13] | 10 [2-14] | 11 [5-13] | 10.1 [5.2-18] | 0.559 [0.520-0.573] |
| image | 18 | 5671 | 79 [66-93] | 10.5 [8-13] | 12.5 [12-13] | 12.5 [10-15] | 24.9 [22.6-27.4] | 0.291 [0.233-0.343] |
| p | 4 | 2550 | 35 [27-43] | 6.5 [4-9] | 5.5 [3-8] | 6.5 [4-9] | 22.5 [20-23.9] | 0.339 [0.325-0.355] |

Plan başına medyan [en az-en çok]. Kalınlık: duvar poligonu başına
2·alan/çevre, plan medyanı. Dolgu: cevaptaki duvar piksellerinin Otsu ile
mürekkep çıkan payı.

- **Dolgu stili ayırıyor.** I-II'de 86/90 plan ≥ 0.8 (dolu siyah duvar);
  4'ü 0.25-0.34 (içi boş: IIa_A01001, IIa_DL0701, IIa_GL0401, IIa_GT0602).
  Diğer üç grup 0.23-0.57: taralı ya da çift çizgi. Kalın/ince ayrımı yalnız
  dolu duvarda anlamlı: veri setinin 86/122'si (%70).
- Dolu planlarda plan medyan kalınlığı %5/50/95: 12.2 / 22.6 / 32.5 px.
- **Yöntemin tavanı:** mürekkep seçen bir yöntemin IoU'su en fazla dolgu
  oranı kadar olabilir (cevabın mürekkep olmayan kısmı bulunamaz). Dolu
  planlarda medyan 0.95.

**Duvar başına kalınlık** (dolu planlar, geliştirme, 2543 duvar).
2·alan/çevre kısa duvarda kalınlığı düşük gösterir (kare parça 25x25 →
12.5), alt aralıklar kısa parçalarla şişkin:

| kalınlık (px) | duvar | alan payı |
|---|---|---|
| < 6 | 5.2% | 1.0% |
| 6-9 | 19.5% | 5.0% |
| 9-12 | 9.6% | 3.6% |
| 12-16 | 4.7% | 1.3% |
| 16-24 | 16.8% | 13.8% |
| 24-40 | 41.6% | 65.0% |
| ≥ 40 | 2.4% | 10.2% |

**Kapı boyu** (geliştirme, kapı poligonunun en küçük döndürülmüş
dikdörtgeninin uzun kenarı, px, %1 / 5 / 50 / 95): I-II 91 / 94 / 102 /
146, en küçük 77; sayi 43 / 44 / 67 / 105; image 192 / 192 / 197 / 246;
p 137 / 142 / 152 / 177. `max_bosluk` için üst sınır.

**Cevap maskesi hatası (düzeltildi):** `cv2.fillPoly` birden çok poligonu
tek-çift kuralıyla dolduruyor; cevapta duvarlar köşede üst üste bindiği için
üst üste binen yerler delik çıkıyordu. 122 planda duvar piksellerinin
%1.0'ı (45 968 878 yerine 45 499 667). Poligonlar artık tek tek çiziliyor;
envanter düzeltmeden sonra yeniden çalıştırıldı, dolgu en çok 0.006 değişti.

## §4 Duvar parçaları, sentetik plan (2026-10-17)

`duvar.duvarlari_bul` (iskelet + olasılıksal Hough, K-006), varsayılanlar:
`max_bosluk` 20, Hough eşiği 10, en kısa 15 px. Eşleme: açı ≤ 5°, iki uç
≤ 2 px. Cevap 7 duvar (en uzun düz parçalar, köşe ucu orta çizgi kesişimi).

| durum | doğru / fazla / eksik | kalınlık | parça maskesi IoU |
|---|---|---|---|
| düz, duvar 10 / 16 / 22 px | 7 / 0 / 0 (üçü de) | tam | 0.9994 |
| 7°, 15°, 30°, 45°, 60° döndürülmüş | 7 / 0 / 0 (hepsi) | ±0.25 | 0.970-0.995 |
| `max_bosluk` 50 | 7 / 0 / 0 | | |
| `max_bosluk` 70 (kapı 60 px) | 5 / 1 / 2 | | |

Döndürülmüşte parça IoU'su kalın maskeninkinden (0.996-0.999) düşük; büyük
ihtimalle en yakın komşu döndürmenin merdivenli kenarı ile düz dikdörtgen
farkı. Doğrulanmadı.

Kalınlık ölçümü önce tam piksel adımlıydı: eğik duvarda ±1 px sapma, parça
IoU 0.92-0.98. Çeyrek piksel adımla ±0.25.

**Gürültülü plan** (%1 piksel ters, 5 tohum):

| ön işleme | doğru / fazla / eksik, tohum 0-4 |
|---|---|
| önce açma (`kalin_ayir`) | 7/3/0, 6/5/1, 7/2/0, 6/5/1, 5/8/2 |
| önce 3x3 kapama | 5/1/2 hepsinde (pencere duvar oluyor) |
| delik doldur (≤ 4 px) + açma | 7/0/0, 7/0/0, 7/0/0, 7/0/0, 7/1/0 |
| delik doldur (≤ 10 px) + açma | 7/0/0, 6/2/1, 7/0/0, 7/0/0, 7/1/0 |
| delik doldur (≤ 50 px) + açma | 7/0/0, 6/2/1, 6/1/1, 7/0/0, 7/1/0 |

600x400 planda süre ~60 ms.

## §5 Duvar, CVC-FP geliştirme bölümü (2026-10-17)

`scripts/duvar_deney.py`, varsayılan akış (`duvar_adayi`: Otsu → delik
doldur ≤ 4 → k×k açma). Yalnız geliştirme (86 plan). IoU cevaptaki
duvar maskesiyle, plan başına; medyan [%10-%90].

**Açma çekirdeği taraması, kalın maske IoU:**

| k | I-II dolu (62) | I-II boş (1) | sayi (7) | image (13) | p (3) |
|---|---|---|---|---|---|
| 5 | 0.832 [0.764-0.860] | 0.174 | 0.278 | 0.001 | 0.307 |
| 7 | **0.844** [0.770-0.870] | 0.175 | 0.153 | 0.000 | 0.004 |
| 9 | 0.774 [0.710-0.831] | 0 | 0.036 | 0 | 0.003 |
| 11 | 0.799 [0.731-0.853] | 0 | 0.000 | 0 | 0 |
| 13 | 0.841 [0.759-0.900] | 0 | 0 | 0 | 0 |
| 15 | **0.844** [0.764-0.903] | 0 | 0 | 0 | 0 |
| 17 | 0.844 [0.764-0.903] | 0 | 0 | 0 | 0 |

- Dolu olmayan stillerde yöntem duvar bulmuyor. Beklenen; artık sayıyla.
- I-II dolu planlarda k=9'da çukur. Hata ayrışımı (ilk 20 dolu plan,
  fazla / kesişim, eksik / kesişim): k=7 0.112 / 0.081, k=9 0.101 / 0.200,
  k=13 0.017 / 0.200.
- Görsel (IIa_BK0701, `results/ara/duvar_hata_kesit.png`, depoda değil):
  ~7-8 px dolu bölme duvarlar k≥9'da tamamen kayboluyor; k=7'de merdiven
  çizgisi duvar olarak kalıyor. İki aile tek çekirdekle ayrılmıyor (K-007).
- Tavan (§3): medyan 0.95.

**Hough parçaları** (`max_bosluk` 20; I-II dolu 62 plan):

| k | kalın maske IoU | parça maskesi IoU | vektör kaybı | parça / cevap duvarı | süre / plan |
|---|---|---|---|---|---|
| 7 | 0.844 [0.770-0.870] | 0.796 [0.738-0.839] | 0.036 | 3.08 | 1.1 s (en çok 3.1) |
| 13 | 0.841 [0.759-0.900] | 0.812 [0.744-0.856] | 0.027 | 0.67 | 0.6 s (en çok 2.4) |

- Parça / cevap oranı yalnız işaret: cevaptaki duvar poligonu ile en uzun
  düz parça aynı birim değil.
- Ic_MT0601'de k=7'nin 104 parçasının 69'u plan alanı dışında (başlık
  yazısı vb.); k=13'te 0. Plan alanını ayırmak ayrı bir adım olabilir.
- Görsel: `results/ara/duvar_parcalar_ornek.png` (depoda değil). Dış
  duvarlar pencerelerde doğru bölünüyor, köşe uçları kesişimde.

## §6 İnce bölme duvarlar: iki ölçek (2026-10-17)

K-007 (a). Yalnız geliştirme, I-II dolu duvarlı 62 plan.

**Aday incelemesi** (`scripts/ince_aday_ozellik.py`): ince aday = k_ince
açmasından kalan, kalın maskenin (k=13) 1 px genişletilmişi dışındaki kısım;
Hough parçalarına bölünür. Etiket: parçanın dikdörtgeninin cevaptaki duvarla
örtüşmesi ≥ 0.5. Örtüşme ikiye ayrık: 4729 parça < 0.1, 851 parça ≥ 0.7,
arası yok.

| k_ince | aday | duvar | duvarın alan payı |
|---|---|---|---|
| 7 | 5580 | 851 (%15.3) | %38.4 |
| 5 | 6944 | 898 (%12.9) | %36.5 |

Özellik dağılımı, k_ince=7, yüzdelik 10 / 50 / 90:

| özellik | duvar | duvar değil |
|---|---|---|
| uzunluk (px) | 75 / 184 / 365 | 29 / 37 / 59 |
| kalınlık (px) | 7 / 7 / 8 | 10.5 / 13 / 36 |
| kalınlık değişimi (IQR/medyan) | 0 / 0 / 0 | 0.03 / 0.84 / 2.0 |
| doluluk | 1 / 1 / 1 | 0.73 / 1 / 1 |
| yakın paralel parça | 0 / 0 / 1 | 0 / 1 / 4 |
| uca en yakın kalın duvar (px) | 1 / 2 / 299 | 27 / 167 / 373 |

- Duvar olmayan kalın adaylar (kalınlık 13-37) başlık yazısının kalın
  harfleri (IIa_BK0701'de "Plan du Rez de Chaussée", görüntüyle bakıldı).
- Gerçek bölme duvarların yarısı bir ucuyla kalın duvara değiyor (≤ 2 px);
  kalanı başka bölme duvarlara bağlanıyor. Bağlantı kuralı bu yüzden
  "kalın duvara değer" olamaz; graf gerekir. Şimdilik gerekmedi (aşağıda).
- Zor yanlış: merdivenin taban çizgisi (IIa_BK0701) uzun, düz, 7 px, tek;
  kurallar bunu geçiriyor.

**Kural taraması** (alanca, adaylar içinde; 4 eşik, kaba ızgara, aynı
geliştirme planlarında seçildi, iyimser olabilir):

| k_ince | kural | seçilen | doğru | kesinlik | duyarlılık |
|---|---|---|---|---|---|
| 7 | uzunluk ≥ 45, kalınlık ≤ 10, değişim ≤ 0.2, paralel ≤ 1 | 829 | 827 | 0.998 | 0.987 |
| 5 | aynı | 893 | 856 | 0.989 | 0.962 |

Seçilen: k_ince=7 ve bu kural (`duvar.InceKural`).

**Sentetik plan** (24 px dış, 8 px bölme duvar, 8 px'lik 6 merdiven
basamağı; `plan_ciz(duvar=24, ic_duvar=8, merdiven=True)`):

| akış | doğru / fazla / eksik |
|---|---|
| tek çekirdek k=7 | 7 / 6 / 0 (basamaklar duvar) |
| tek çekirdek k=13 | 5 / 0 / 2 (bölme duvar yok) |
| iki ölçek | 7 / 0 / 0, parça IoU 0.9996 |

Basamakların paralel komşu sayısı 3-5. Bölme duvarın uçları kalın duvarın
orta çizgisine çekiliyor (49.4; cevap 49.5).

**CVC-FP, iki ölçek** (`duvar_deney.py --yontem iki --kalinlik 13 --k-ince 7`):

| akış | maske IoU | parça IoU | süre / plan |
|---|---|---|---|
| tek k=7 (§5) | 0.844 [0.770-0.870] | 0.796 [0.738-0.839] | 1.1 s |
| tek k=13 (§5) | 0.841 [0.759-0.900] | 0.812 [0.744-0.856] | 0.6 s |
| **iki ölçek** | **0.926** [0.845-0.946] | **0.880** [0.821-0.929] | 1.3 s (en çok 2.8) |

- Plan başına fark (iki - tek): k=7'ye göre maske +0.078 medyan
  [%10 +0.059, %90 +0.104], 61/62 planda daha iyi; k=13'e göre +0.081,
  62/62.
- Tavana oran (maske IoU / dolgu) medyan 0.977.
- k=7'den kötü tek plan IIa_BK0703: 0.9002'ye 0.9008, pratikte eşit. Hata
  haritası: kalan hata duvar kenarlarında ince şeritler (cevap poligonu
  mürekkepten biraz geniş) ve bir kısa duvar parçası.
- Maske ile parça IoU arası 0.046: ince parçalar kalın duvara 1 px kala
  bitiyor; kısa ve dikdörtgen olmayan parçalar kayboluyor. Ayrıştırılmadı.

## §7 Bağlantı kuralları: merdiven çizgisi elenemedi (2026-10-17)

K-007'de kalan iki yanlış (geliştirmede 2751 px, ikisi de merdivenin parçası:
IIa_BK0701'de taban çizgisi, Ic_MT0601'de döner merdivenin dikmesi) için
denenen kurallar. Hepsi yerel kuraldan geçen 829 ince parça üzerinde, alanca.

| kural | elenen yanlış | kaybedilen gerçek duvar | duyarlılık |
|---|---|---|---|
| yalnız yerel kural | — | — | 0.987 |
| kalın duvara graf (temas + aynı doğruda 150 px) | 2 | 38 parça, 43 189 px | 0.952 |
| ışınla graf (uçtan 150 px) | 0 | 106 parça, 107 321 px | 0.900 |
| ışınla iki uç | 2 | 490 parça, 661 903 px | 0.448 |
| en az bir uç kavşakta | 2 | 65 parça, 84 679 px | — |
| temas, iki yönlü (uç gövdeye ya da gövde uca) | 2 | 39 parça, 46 742 px | — |
| düzenli basamak dizisi (≥ 5 kesişme, aralık CV < 0.1) | 1 (dikmede kesişme yok) | 12 parça | — |

- Gerçek bölme duvarların ~%5'i hiçbir duvara değmiyor: iki kapı arasında
  ya da ince çizgiyle çizilmiş dolapların yanında duruyor. Topolojik kural
  bunları merdiven çizgisinden ayıramıyor.
- Merdiveni sınırlayan gerçek duvarlarda da basamaklar düzenli aralıkla
  bitiyor (12 duvar); basamak işareti de ayırmıyor.
- Işın kuralının ilk sürümünde hata vardı: etiket görüntüsünde kesişen
  dikdörtgenler birbirinin üstüne yazılıyor, kavşaktan çıkan ışın komşuyu
  görmüyordu. Sonuç tablodaki gibi kötü; düzeltilmiş hali denenmedi, çünkü
  temas kuralı (aynı bilgiyi geometriyle veren) da kaybettiriyor.

Sonuç: bağlantı kuralı yok. Yanlış alan, ince duvar alanının %0.2'si.
Test: `test_bilinen_sinir_serbest_cizgi_duvar_sayilir`.

## §8 Kapı ve pencere (2026-10-17)

`aciklik.py`, `scripts/aciklik_deney.py`. Geliştirme, I-II dolu duvarlı 62
plan; cevapta 555 kapı, 574 pencere. Eşleme: poligon IoU ≥ 0.5, bire bir.
Kapı poligonu açılma alanı (menteşe + çeyrek yay), pencere poligonu boşluk
dikdörtgeni ya da kanatlı pencerede açılma alanı.

**Sürümler:**

| sürüm | kapı D/F/E | kapı K / D / F1 | pencere D/F/E | pencere F1 |
|---|---|---|---|---|
| 1. parça boşlukları, yay ≥ 0.6 (ışın hatalı) | 391/135/164 | 0.743 / 0.705 / 0.723 | 308/94/266 | 0.631 |
| 1a. ışın yalnız serbest uçlardan | 350/108/205 | 0.764 / 0.631 / 0.691 | 307/86/267 | 0.635 |
| 2. boşluk = ışının boş aralığı, kavşak ucunda aynı doğrultu | 345/91/210 | 0.791 / 0.622 / 0.696 | 280/70/294 | 0.606 |
| köşede yay merkezi (menteşe dışbükey köşede) | 240/514/315 | 0.318 / 0.432 / 0.367 | 243/8/331 | 0.589 |
| 2 + raster köşelerinden boşluk, yay ≥ 0.6 | 443/283/112 | 0.610 / 0.798 / 0.692 | 219/55/355 | 0.517 |
| **3. + yay ≥ 0.8, kapı yarıçapı ≥ 75, küçük yay kanatlı pencere** | **422/12/133** | **0.972 / 0.760 / 0.853** | **335/91/239** | **0.670** |
| 4. köşe boşluğunu orta çizgiye taşı, pencereyi her boşlukta dene | 376/8/179 | 0.979 / 0.677 / 0.801 | 325/204/249 | 0.589 |
| 3 + yarı açık kapı (yay + kanat), eşik 0.95 | 450/73/105 | 0.860 / 0.811 / 0.835 | 296/89/278 | 0.617 |
| 3 + yarı açık kapı, eşik 0.90 | 452/93/103 | 0.829 / 0.814 / 0.822 | 295/89/279 | 0.616 |

Seçilen: 3. Eşikler (0.8, 75 px) bu planlarda seçildi; test bölümünde
bir kez ölçülecek. §9'daki ince duvar kapsam düzeltmesinden sonra 3:
kapı 421/10/134, K 0.977 / D 0.759 / F1 0.854; pencere 335/89/239, F1
0.671 (duvar IoU değişmedi).

- **Menteşe her zaman dışbükey köşede değil:** kapı boşluğu bir duvar ucu
  ile dik duvarın düz yüzü arasında olabilir ve menteşe o yüzde durur.
  Köşeler yay merkezi olarak değil, boşluk aramanın başlangıcı olarak işe
  yarıyor.
- **Kanatlı pencere:** yay çizilmiş küçük pencereler (WC, banyo dış duvarı)
  cevapta Window. Yarıçap, %5 / medyan / %95: kapı 89 / 91 / 102 px,
  kanatlı pencere 60 / 73 / 86 px. Sınır 75 px; cevaptaki en küçük kapı
  77 px (§3). Bu piksel eşiği CVC-FP I-II'nin tarama ölçeğine bağlı.
- Yay skoru eşiğe yakın yığılıyor: tam yay örneklemesi 24 örnekten 2°
  adımlı 38 örneğe çıkınca fazla kapı 12'den 116'ya çıktı. Eşikler mevcut
  örneklemeyle geçerli.
- Kavşağa çekmede düzeltilen hata: kesişim ucun gerisindeyse (parçanın
  ortasındaki T-kavşağı) uç oraya çekilip duvar 20-60 px kısalıyordu.
  Duvar IoU'su değişmedi (§6 yeniden ölçüldü: 0.926 / 0.880).

**Sürüm 3'ün kalan hataları** (`scripts/aciklik_hata.py`, kapsam
düzeltmesinden sonra):

| eksik kapı (134) | | fazla kapı (10) | |
|---|---|---|---|
| yay zayıf (aday var, en iyi pay < 0.8) | 95 | cevapta pencere | 3 |
| aday yok | 35 | geometri (0.1 ≤ IoU < 0.5) | 3 |
| geometri | 3 | boşta | 4 |
| diğer | 1 | | |

- Cevaptaki 555 kapının 520'sinde (%94) parça ya da köşe boşluğu adayı var.
- "Yay zayıf" kapıların (düzeltmeden önceki 96 kapı) en iyi payı %10 / 50 / 90: 0.33 / 0.58 / 0.75.
  Görüntüyle bakılan 8 örneğin çoğu yarı açık çizilmiş kapı (kanat 30-60°,
  yay o açıya kadar); denenen kısmi varsayım net kazanç vermedi (tablo).

## §9 Oda grafı (2026-10-17)

`oda.py`, `scripts/oda_deney.py`, `scripts/oda_hata.py`. Geliştirme, I-II
dolu duvarlı 62 plan; cevapta 602 oda, kapılı `access` ilişkisi (Door,
Room, Room) 434, duvarsız ayrım ilişkisi (Room, Room, Separation) 131.

Akış: duvar maskesi + kapı ve pencere kirişleri; bina ayak izi (duvar
maskesinin büyük kareyle kapanmışı, delikleri dolu) içindeki boş alanın
4-bağlı bileşenleri oda (≥ 5000 px); her kapının iki yanındaki oda kenar.

Eşleme: oda bölgesi ile cevap Room poligonu IoU ≥ 0.5, bire bir. Kenar
doğru: kapısı cevap kapısıyla eşleşmiş ve iki odası o kapının `access`
ilişkisindeki iki odayla eşleşmiş.

| ayak izi çekirdeği | sınıflanmamış boşlukları da kapat | oda D/F/E | oda K / D / F1 | kenar D/F/E | kenar F1 |
|---|---|---|---|---|---|
| yok (dış = kenara değen) | hayır | 184/11/418 | 0.944 / 0.306 / 0.462 | 21/20/413 | 0.088 |
| yok | evet | 282/576/320 | 0.329 / 0.468 / 0.386 | 19/209/415 | 0.057 |
| **151** | **hayır** | **246/74/356** | **0.769 / 0.409 / 0.534** | **74/119/360** | **0.236** |
| 151 | evet | 277/527/325 | 0.345 / 0.460 / 0.394 | 16/196/418 | 0.050 |
| 251 | hayır | 243/123/359 | 0.664 / 0.404 / 0.502 | | |
| 301 | hayır | 263/132/339 | 0.666 / 0.437 / 0.528 | | |
| 401 | hayır | 264/144/338 | 0.647 / 0.439 / 0.523 | | |

Seçilen: çekirdek 151, sınıflanmamış boşluklar açık. Kapı kenarlarının
112'sinin bir yanı bina dışı (cevapta karşılığı yok, sayılmadı).

- **Bütün boşluk adaylarını kapatmak odaları bölüyor** (576 fazla oda):
  adayların bir kısmı açıklık değil, oda ortasından geçen kiriş üretiyor.
- **Dış = resmin kenarına değen bileşen** tanımında kapanmamış tek açıklık
  bütün iç mekânı dışarı akıtıyordu; ayak izi bunu kesiyor.
- Düzeltilen iki hata: ince duvar kalın duvara 1-2 px yarıkla değiyordu
  (ince parça kapsamı kavşağa çekilen uca uzatıldı; duvar IoU değişmedi,
  kapı F1 0.853 → 0.854); ayak izinde kapama resmin kenarına yapışıyordu
  (kenar payı eklendi).

**Kaçan 356 odanın nedeni** (`scripts/oda_hata.py`, çekirdek 151):

| neden | oda |
|---|---|
| dış sayıldı (ayak izinin dışında kaldı) | 204 |
| komşuyla birleşti, aralarında cevapta kapı var (kapı bulunamadı ya da açıklık kapanmadı) | 101 |
| komşuyla birleşti, aralarında duvarsız ayrım var (bu yöntemle bulunamaz) | 30 |
| komşuyla birleşti, cevapta ilişki yok | 20 |
| kısmi (IoU < 0.5) | 1 |

Görüntüyle bakılan 3 planda (IIa_BK0701, IIa_AP3401, Ib_RI0501):

- Dış duvarda 150 px'ten geniş açıklık (porte-fenêtre) ayak izini deliyor;
  daha büyük çekirdek bunu kapatıyor ama sundurma ve teras gibi içbükey dış
  alanları içeri alıyor (tablo: doğru oda artıyor, fazla daha çok artıyor).
- Bazı bölme duvarlar 2-3 px çizgiyle çizilmiş (Ib_RI0501: HALL, CUISINE,
  SEJOUR arası); ince duvar adımı 7 px'ten inceyi atıyor, odalar birleşiyor.

## §10 Oda grafı, ikinci tur (2026-10-17)

Aynı 62 plan, aynı eşleme (§9). `scripts/oda_deney.py --varyant`, tek
geçişte birden çok oda varyantı; `scripts/oda_hata.py`,
`scripts/kenar_hata.py` hata dökümü.

**Kenar kaybı nereden** (§9 ayarı, `kenar_hata.py`): cevaptaki 434 kapı
kenarının 255'inde iki odadan biri bulunamamış, 105'inde kapı bulunamamış,
74'ü doğru; kapı ve iki oda bulunduğunda yanlış bağlanan 0. Kenar, oda
duyarlılığına bağlı: iki odanın ikisi de bulunmalı.

**"Dış" sayılan odalar:** çevrelerinin medyan %68'i duvar/kirişte (bulunan
odalarda %92), ayak izi içinde kalan payları medyan 0. Neden (IIa_BA0710,
görüntüyle): dış duvarda tek bir çok geniş açıklık (garaj kapısı, 250+ px)
151 px kapamayla köprülenmiyor, dışarıdan doldurma içeri girip bütün evi dış
yapıyor. Ayak izi 414 bin px, yalnız duvarlar 264 bin px.

| varyant | oda D/F/E | oda K / D / F1 | kenar D/F/E | kenar F1 |
|---|---|---|---|---|
| §9 seçilen (çekirdek 151) | 246/74/356 | 0.769 / 0.409 / 0.534 | 74/119/360 | 0.236 |
| ayak izi parça boşluklarıyla kapanmış duvardan | 241/75/361 | 0.763 / 0.400 / 0.525 | 72/134/362 | 0.225 |
| ayak izi bütün boşluklar kapanmış duvardan, oda bölmede parça boşlukları | 282/185/320 | 0.604 / 0.468 / 0.528 | 75/161/359 | 0.224 |
| ayak izi bütün boşluklardan + ince sınır çizgileri (iki ucu duvara değen) | 249/314/353 | 0.442 / 0.414 / 0.427 | 67/159/367 | 0.203 |
| çekirdek 301 + duvar payı ≥ 0.6 | 263/69/339 | 0.792 / 0.437 / 0.563 | 61/200/373 | 0.176 |
| çekirdek 401 + duvar payı ≥ 0.7 | 260/58/342 | 0.818 / 0.432 / 0.565 | 47/222/387 | 0.134 |
| geniş açıklıklar (sınır + oda bölme), 151, pay 0.6 | 271/67/331 | 0.802 / 0.450 / 0.577 | 68/176/366 | 0.201 |
| geniş + parça boşlukları, 151, pay 0.7 | 313/127/289 | 0.711 / 0.520 / 0.601 | 85/176/349 | 0.245 |
| geniş + parça + köşe boşlukları, 151, pay 0.6 | 331/583/271 | 0.362 / 0.550 / 0.437 | 27/247/407 | 0.076 |
| geniş + parça, 251, pay 0.7 | 322/132/280 | 0.709 / 0.535 / 0.610 | 90/194/344 | 0.251 |
| **geniş + parça, 301, pay 0.8** | **328/118/274** | **0.735 / 0.545 / 0.626** | **94/196/340** | **0.260** |
| geniş + parça, 401, pay 0.7 | 336/134/266 | 0.715 / 0.558 / 0.627 | 96/212/338 | 0.259 |
| geniş + parça, 501, pay 0.7 | 341/136/261 | 0.715 / 0.566 / 0.632 | 98/218/336 | 0.261 |
| geniş + parça, 601, pay 0.8 | 333/121/269 | 0.733 / 0.553 / 0.631 | 96/206/338 | 0.261 |

- **Geniş açıklık:** parça ucundan 150-450 px ötede, aynı doğrultuda (≤ 10°,
  orta çizgi ≤ yarım kalınlık + 4 px) sürüyorsa kapatılır. Aynı doğrultu
  şartı ışının odanın karşı duvarına çarpmasını önlüyor.
- **Duvar payı:** ayak izi içindeki bölgenin çevre pikselleri duvar/kirişe mi
  ayak izi dışına mı komşu; payı eşiğin altındaki bölge dış (sundurma,
  teras).
- Çekirdek 301'den sonra plato (farklar ≤ 0.006 F1). En yükseği değil,
  platonun başı seçildi: daha küçük çekirdek ölçeğe daha az bağlı ve hızlı.
- Bu tabloda sınır ve oda bölme kaynakları dışında her şey aynı; eşikler
  aynı geliştirme planlarında seçildi.

**Seçilenin kalan hataları:**

| kaçan oda (274) | | bulunamayan kenar (340) | |
|---|---|---|---|
| kapısı kapanmadığı için birleşti | 99 | odalardan biri yok | 215 |
| duvarsız ayrım yüzünden birleşti (bulunamaz) | 91 | kapı yok | 105 |
| dış | 40 | yanlış oda çiftine bağlandı | 20 |
| başka nedenle birleşti | 33 | | |
| kısmi | 11 | | |

- Duvarsız ayrım 91 odayı birleştiriyor: bu yöntemle oda duyarlılığının
  üst sınırı yaklaşık (602 - 91) / 602 = 0.85.
- "Yanlış oda" 20: parça boşluğu kirişi kapının yanından geçince kapının bir
  yanı yanlış bölgede kalıyor (§9'da 0'dı).

**Uçtan uca doğrulama:** `scripts/degerlendir.py` (`akis.plani_coz` + bütün
ölçüler) geliştirmede ayrı deneylerin sayılarını birebir verdi: duvar 0.926
/ 0.880, kapı 421/10/134, pencere 335/89/239, oda 328/118/274, kenar
94/196/340. Plan başına süre medyan 2.1 s.

## §11 Yarı açık kapı (ikinci deneme) ve havza bölütleme (2026-10-18)

Aynı 62 geliştirme planı.

**Yarı açık kapı.** §8'deki kısmi açılma varsayımıyla bulunan 88 kapının
hepsi 30° varsayımından (45° ve 60° hiç seçilmedi); 28 doğru, 60 yanlış.
Yanlışların görüntüsü (12 örnek): dış duvardaki pencere çerçevesi; 30°'de
aranan yay parçası (6-26°) çerçevenin duvara dik kısa kenarıyla çakışıyor.
20°'lik yay 90 px yarıçapta düz çizgiden ~1.4 px sapıyor, yerel olarak
ayırt edilemiyor. Kanat için "tek çizgi" testi (kanadın 7 px iki yanında
mürekkep payı ≤ eşik) eklendi:

| ayar | kapı D/F/E | kapı F1 | pencere F1 |
|---|---|---|---|
| kısmi kapalı (varsayılan) | 421/10/134 | 0.854 | 0.671 |
| kısmi 0.95, 30/45/60°, kanat testi yok, pencere çizgili boşlukta kapalı | 449/66/106 | 0.839 | 0.626 |
| kısmi 0.95, yalnız 45/60° | 421/10/134 | 0.854 | 0.671 |
| kısmi 0.95, kanat yanı ≤ 0.3 | 441/62/114 | 0.834 | 0.620 |
| kısmi 0.95, kanat yanı ≤ 0.15 | 438/47/117 | 0.842 | 0.636 |
| kısmi 0.90, kanat yanı ≤ 0.15, pencere çizgili boşlukta kapalı | 438/40/117 | 0.848 | 0.645 |

Son ayar uçtan uca (`degerlendir.py --kismi 0.9:0.15:0`, bağlı bileşen oda
bölmeyle): oda F1 0.626 → 0.632, kenar F1 0.260 → 0.260. 17 kapı daha
bulunuyor ama oda ve kenar kıpırdamıyor. Kısmi açılma kapalı kaldı.

**Kapısı olan iki oda neden birleşik** (`plani_coz`, bağlı bileşen): 95 oda
çiftinin 59'unda kapı bulunamamış; 36'sında kapı bulunmuş, kirişi doğru
yerde, odalar başka bir yoldan (kapanmamış ikinci açıklık, girinti) sızıyor
(3 örnek görüntüyle). Sızıntı yolları planlara göre değişiyor; tek tek
yamamak yerine bölütleme değişti.

**Havza bölütleme** (`oda.havza_bolutle`): boş alanın uzaklık dönüşümü;
duvara uzaklığı ≥ eşik olan bileşenler çekirdek (oda ortası); watershed
havzaları dar geçitlerde (kapı, kapanmamış açıklık) buluşur. İki komşu
havza, aradaki eyer küçük tepenin `birlesme` katından yüksekse (geniş geçit:
L biçimli oda) birleşir. Çekirdeksiz küçük bileşen kendi işaretçisi.

| oda bölme (geniş + parça boşlukları, ayak izi 301, pay 0.8) | oda D/F/E | oda K / D / F1 | kenar D/F/E | kenar F1 |
|---|---|---|---|---|
| bağlı bileşen (§10) | 328/118/274 | 0.735 / 0.545 / 0.626 | 94/196/340 | 0.260 |
| havza, eşik 35, birleşme 0.8 | 390/120/212 | 0.765 / 0.648 / 0.701 | 121/194/313 | 0.323 |
| **havza, eşik 45, birleşme 0.8** | **393/118/209** | **0.769 / 0.653 / 0.706** | **121/197/313** | **0.322** |
| havza, eşik 55, birleşme 0.8 | 395/115/207 | 0.775 / 0.656 / 0.710 | 119/197/315 | 0.317 |
| havza 45, birleşme 0.6 | 391/115/211 | 0.773 / 0.650 / 0.706 | 121/197/313 | 0.322 |
| havza 45, birleşme 0.9 | 393/119/209 | 0.768 / 0.653 / 0.706 | 121/197/313 | 0.322 |

Eşik 35-55 ve birleşme 0.6-0.9 arasında oda F1 0.701-0.710: parametreye
duyarsız. Eşik 45 (yaklaşık yarım kapı genişliği) seçildi.

Havza ile öteki ayarların etkileşimi (havza 45 / 0.8):

| değişen | oda F1 | kenar F1 |
|---|---|---|
| hiçbiri (varsayılan) | 0.706 | 0.322 |
| oda bölmede parça boşlukları kapanmıyor | 0.687 (K 0.872, D 0.566) | 0.290 |
| ayak izi çekirdeği 151 | 0.685 | 0.321 |
| ayak izi ham duvardan | 0.704 | 0.328 |
| duvar payı filtresi yok | 0.643 (234 fazla oda) | 0.316 |

Varsayılan değişmedi.

**Uçtan uca** (`scripts/degerlendir.py --bolum gelistirme`, ayrı deneylerle
birebir aynı): duvar 0.926 / 0.880; kapı 421/10/134 (F1 0.854); pencere
335/89/239 (F1 0.671); oda 393/118/209 (F1 0.706); kenar 121/197/313 (F1
0.322). Plan başına süre medyan 4.2 s (havza 2.1 s ekliyor).

**Kalan hatalar:**

| kaçan oda (209) | | bulunamayan kenar (313) | |
|---|---|---|---|
| duvarsız ayrım yüzünden birleşti (bulunamaz) | 79 | odalardan biri yok | 184 |
| kapısı kapanmadığı için birleşti | 62 | kapı yok | 105 |
| dış | 40 | yanlış oda çiftine bağlandı | 24 |
| kısmi | 13 | | |
| başka nedenle birleşti | 15 | | |

## §12 Literatürle kıyas için: bütün stiller, kutu IoU (2026-10-18)

`scripts/degerlendir.py --bolum gelistirme --stil {dolu,hepsi}`. Akış ve
eşikler §11 ile aynı; değişen yalnız ölçüm. Eklenenler:

- `--stil hepsi`: geliştirme bölümünün 86 planının hepsi (taralı, çift
  çizgili, içi boş dahil).
- **Kutu IoU:** kapı ve pencere poligonlarının eksen hizalı sınır kutusuyla
  eşleme, IoU ≥ 0.5, bire bir. Nesne tespiti yayınları kutu ölçüyor.
- **Havuzlanmış duvar IoU:** bütün planların kesişim toplamı / birleşim
  toplamı.

Kıyas: [literatur.md](literatur.md).

| | dolu (62) | hepsi (86) |
|---|---|---|
| duvar maske IoU medyan / ortalama | 0.926 / 0.908 | 0.876 / 0.666 |
| duvar IoU havuzlanmış | 0.906 | 0.407 |
| kapı, poligon D/F/E, K / D / F1 | 421/10/134, 0.977 / 0.759 / 0.854 | 425/14/363, 0.968 / 0.539 / 0.693 |
| kapı, kutu D/F/E, K / D / F1 | 423/8/132, 0.981 / 0.762 / 0.858 | 427/12/361, 0.973 / 0.542 / 0.696 |
| pencere, poligon D/F/E, F1 | 335/89/239, 0.671 | 335/137/490, 0.517 |
| pencere, kutu D/F/E, K / D / F1 | 246/178/328, 0.580 / 0.429 / 0.493 | 246/226/579, 0.521 / 0.298 / 0.379 |
| oda D/F/E, F1 | 393/118/209, 0.706 | 410/129/455, 0.584 |
| kenar D/F/E, F1 | 121/197/313, 0.322 | 121/201/509, 0.254 |

"dolu" satırları §11'deki uçtan uca ölçümle aynı; yeniden üretildi.

Grup başına, hepsi (`results/degerlendir_gelistirme_hepsi.csv`):

| grup | plan | duvar IoU ort | kapı D/F/E | pencere D/F/E | oda D/F/E | kenar D/F/E |
|---|---|---|---|---|---|---|
| I-II dolu | 62 | 0.908 | 421/10/134 | 335/89/239 | 393/118/209 | 121/197/313 |
| I-II içi boş | 1 | 0.195 | 4/0/2 | 0/4/5 | 4/1/3 | 0/2/4 |
| sayi (taralı) | 7 | 0.109 | 0/4/71 | 0/29/69 | 13/10/61 | 0/2/55 |
| image (taralı dolgu) | 13 | 0.000 | 0/0/139 | 0/15/163 | 0/0/165 | 0/0/124 |
| p (çift çizgi) | 3 | 0.002 | 0/0/17 | 0/0/14 | 0/0/17 | 0/0/13 |

- Dolu olmayan 24 planda yöntem neredeyse hiçbir şey bulmuyor. Doğru
  kapıların 421/425'i, doğru pencerelerin hepsi, doğru odaların 393/410'u
  dolu planlardan.
- Havuzlanmış IoU'yu `image` grubu belirliyor: 13 plan, her biri
  5671x7383 ve hepsinde IoU 0.
- Pencerede kutu IoU'lu doğru sayısı poligon IoU'lu doğru sayısından az
  (246 ve 335). Nedeni incelenmedi.
- Kapı kenarı duyarlılığı yaklaşık olarak üç olasılığın çarpımı: kapı
  bulunur ve iki oda bulunur, 0.76 × 0.65 × 0.65 ≈ 0.32. Bağımsızlık
  varsayımıyla bu bir kaba hesap. Ölçülen 0.28.
- Oda duyarlılığının tavanı (duvarsız ayrımla birleşen 79 oda bulunamaz):
  (602 - 79) / 602 ≈ 0.87. §10'daki 0.85 o zamanki 91 odayla
  hesaplanmıştı.

## §13 Pencere: çift kanat, geniş boşluk (2026-10-18)

Geliştirme, I-II dolu duvarlı 62 plan; cevapta 574 pencere. Hata
sınıflandırması: `scripts/pencere_hata.py` (sınıf tanımları betikte).

**Başlangıç (§11 akışı), 335/89/239:**

| eksik (239) | | fazla (89) | |
|---|---|---|---|
| aday yok | 113 | geometri (0.1 ≤ IoU < 0.5) | 70 |
| geometri | 53 | cevapta kapı | 10 |
| çizgi testi geçmedi | 39 | boş | 9 |
| yalnız köşe boşluğu | 18 | | |
| bir yay tutmuş | 16 | | |
| duvar sayılmış | 0 | | |

- "Aday yok"ların 109'u 200 px'ten geniş (medyan 283 px); boşluk arama
  200 px'te kesiyordu. 56'sının çevresinde geniş boşluk (150-450) vardı.
- Geometri hataları görüntüyle: çoğu çift kanatlı pencere. Cevap poligonu
  boşluk dikdörtgeni + iki kanadın açılma alanı (medyan ~144 × 117 px),
  bizimki yalnız dikdörtgen (~140 × 43): IoU ~0.40. Tek kanatlı pencerede
  de cevap dikdörtgen + açılma alanı.

**Varyantlar** (`scripts/aciklik_deney.py`, bayraklar `AciklikKural`'da):

| varyant | pencere D/F/E | K / D / F1 |
|---|---|---|
| v0 eski (birebir §8/§11) | 335/89/239 | 0.790 / 0.584 / 0.671 |
| v4 yalnız tek kanatta dikdörtgen | 340/84/234 | 0.802 / 0.592 / 0.681 |
| v1 çift kanat | 386/41/188 | 0.904 / 0.672 / 0.771 |
| v2 çift kanat + dikdörtgen | 391/36/183 | 0.916 / 0.681 / 0.781 |
| v3 v2 + geniş boşlukta pencere | 439/64/135 | 0.873 / 0.765 / 0.815 |
| **v5 v3 + geniş boşlukta kısa ayak** | **465/70/109** | **0.869 / 0.810 / 0.839** |

Kapı beş varyantta da 421/10/134. Seçilen v5.

- Çift kanat: iki uçta menteşe, yarıçap yarım genişlik × (0.85-1.06),
  menteşe yüzde ya da orta çizgide, iki yan; skor iki yayın paylarının
  küçüğü, eşik kapıyla aynı (0.8).
- Kısa ayak: geniş boşluk ışını parçaya dönüşmemiş bir duvara (iki pencere
  arasındaki ayak, köşe çıkıntısı) çarpınca, çarpma noktasında enine duvar
  genişliği kalınlığın 0.5-1.5 katı (+6 px) ve ışına ortalıysa kabul.
  Yalnız pencere aramada; oda grafının geniş boşlukları değişmedi.

**Uçtan uca** (`degerlendir.py --stil dolu`): pencere 465/70/109, F1 0.839;
kutu IoU 369/166/205, K 0.690 / D 0.643 / F1 0.665 (önce 0.493). Duvar ve
kapı aynı. Oda 394/120/208, F1 0.706 (önce 393/118/209); kenar 121/200/313,
F1 0.321 (önce 0.322). Plan başına süre medyan 4.2 s.

Bütün stiller (`--stil hepsi`, 86 plan): pencere 465/122/360, F1 0.659
(önce 0.517); kutu IoU F1 0.523 (önce 0.379). Öteki sayılar §12 ile aynı;
oda 411/131/454. CSV'ler: `results/degerlendir_gelistirme_pencere.csv`
(dolu), `results/degerlendir_gelistirme_hepsi_pencere.csv` (hepsi).

**Kalan hatalar** (v5, 465/70/109):

| eksik (109) | | fazla (70) | |
|---|---|---|---|
| boşluk var, iki test de geçmedi | 46 | boş | 40 |
| aday yok | 27 | geometri | 20 |
| yalnız köşe boşluğu | 17 | cevapta kapı | 10 |
| geometri | 13 | | |
| bir yay tutmuş | 6 | | |

- **Garaj kapısı:** "boş" fazlaların 29'u cevapta Parking poligonunun
  içinde; hepsi geniş boşluktan. Dış duvardaki garaj açıklığı iç yüze
  oturmuş ince bir panel ve ortada enine çentikle çizilmiş; cevapta ne
  Door ne Window. Sürgülü pencereden ayrımı panelin açıklıktan birkaç
  piksel taşması. Kural yazılmadı.
- Geniş boşluktan gelenler: 74 doğru, 34 fazla. Çizgi sayısı ayırmıyor
  (2 çizgi: hem doğruların hem fazlaların çoğu); 350 px üstü 4 fazla, 0
  doğru. Eşik konmadı (dört örnek).
- Görüntüyle bakılan "iki test de geçmedi" örnekleri: yarı açık çizilmiş
  tek kanatlı pencere, sabit + kanatlı karma pencere (kanatlar boşluğun bir
  kısmında, çift kanat varsayımı tutmuyor).

## §14 Oda: kesik hattaki uçtan kiriş yok, yarı açık kapı kirişi (2026-10-18)

Geliştirme, I-II dolu duvarlı 62 plan; cevapta 602 oda. Başlangıç (§13
akışı): oda 394/120/208, F1 0.706; kenar 121/200/313, F1 0.321.

**Hata sınıflandırması** (`scripts/oda_hata.py`; fazla bölgeler de
sınıflanıyor, `--kirp` türe göre görüntü yazıyor):

| eksik (208) | | fazla (120) | |
|---|---|---|---|
| duvarsız ayrımla birleşti | 83 | bölünmüş (cevap odası eşleşmemiş) | 38 |
| kapıdan birleşti | 63 | kırıntı (cevap odası başka bölgeyle eşleşmiş) | 32 |
| dış | 33 | birleşik (≥ 2 cevap odası) | 28 |
| başka nedenle birleşti | 16 | cevapsız alan | 18 |
| kısmi | 13 | kısmi | 4 |

Görüntüyle: aşırı bölmenin (70) çoğunda odayı ya da koridoru boydan kesen
bir kiriş var. Kiriş, oda bölmede kapatılan sınıflanmamış bir parça
boşluğu.

**Kapatılan boşluklar** (`scripts/bosluk_hata.py`): kapı ya da pencere
olmayan 221 parça boşluğu. Kirişin iki yanında (yarım kalınlık + 20 px)
cevaptaki oda:

- **İç, 98:** iki yan aynı oda, zararlı.
- **Ayırıcı, 59:** iki farklı oda.
- **Dış, 64:** bir yan oda değil.

| hedef duvar | iç | ayırıcı | dış |
|---|---|---|---|
| hizalı | 14 | 23 | 37 |
| dik duvarın yüzü | 84 | 32 | 14 |
| parçasız | 0 | 4 | 13 |

Genişlik ve kiriş boyunca mürekkep ayırmıyor. Işının çıktığı uçtan iki yana
bakış (`aciklik.yan_durumu`: bitişik ≤ 3 px, yakın < 40, aralıklı 40-220,
açık) ayırıyor:

| uç yanları (dik hedef) | iç | ayırıcı | dış |
|---|---|---|---|
| aralıklı + aralıklı | 46 | 6 | 0 |
| bitişik + bitişik | 5 | 0 | 0 |
| aralıklı + bitişik | 1 | 3 | 0 |
| açık + aralıklı | 22 | 15 | 4 |
| açık + bitişik | 6 | 6 | 3 |
| açık + açık | 4 | 2 | 6 |

İki yanı da duvarlı uç (bütün hedeflerde): 60 iç, 13 ayırıcı. Uç, iki yanı
kapı boşluğuyla kesik bir duvar hattının üstünde (koridordaki T-kavşağı).

**Varyantlar** (`degerlendir.py --oda alan=deger`; r ve k koşuları dörder
paralel, süreleri karşılaştırılamaz):

| varyant | oda D/F/E | oda K / D / F1 | kenar F1 |
|---|---|---|---|
| r0 §13 akışı | 394/120/208 | 0.767 / 0.654 / 0.706 | 0.321 |
| r1 yalnız hizalı hedef (`hizali_bosluk`) | 363/60/239 | 0.858 / 0.603 / 0.708 | 0.255 |
| r2 oda grafında geniş boşlukta kısa ayak | 395/155/207 | 0.718 / 0.656 / 0.686 | 0.309 |
| r3 r1 + r2 | 363/94/239 | 0.794 / 0.603 / 0.686 | 0.229 |
| **r4 iki yanı duvarlı uçtan kiriş yok** (`yan_suzgec=duvarli`) | **383/76/219** | **0.834 / 0.636 / 0.722** | **0.343** |
| r5 yalnız iki yanı aralıklı (`aa`) | 380/88/222 | 0.812 / 0.631 / 0.710 | 0.323 |

r4 seçildi. Sonra kapıdan birleşen 84 odanın 78'inde aradaki cevap kapısı
bulunmamıştı. Yarı açık kapı denendi (r4 üstüne):

| varyant | kapı F1 | oda D/F/E | oda F1 | kenar F1 |
|---|---|---|---|---|
| k1 yarı açık kapı kapı listesinde (0.95) | 0.838 | 392/74/210 | 0.734 | 0.349 |
| **k2 yarı açık kapı yalnız oda kirişi** (`kismi_kapi_esik=0.95`) | **0.854** | **392/74/210** | **0.734** | **0.343** |
| k3 aynı, eşik 0.90 | 0.854 | 392/74/210 | 0.734 | 0.343 |

k2 seçildi: kapı F1'ine dokunmadan k1 ile aynı oda kazancı.

k2 üstünde ayak izi ve duvar payı yeniden tarandı:

| değişen | oda D/F/E | oda F1 | kenar F1 |
|---|---|---|---|
| duvar payı 0.7 | 394/90/208 | 0.726 | 0.339 |
| duvar payı 0.6 | 394/104/208 | 0.716 | 0.337 |
| ayak izi 401 | 394/76/208 | 0.735 | 0.337 |
| ayak izi 501 | 400/77/202 | 0.741 | 0.339 |

Duvar payını gevşetmek kötü. Ayak izi 301-501 plato; değişmedi.

**Uçtan uca** (`degerlendir.py`, tek başına koşu): oda 392/74/210, K 0.841 /
D 0.651 / F1 0.734; kenar 129/189/305, K 0.406 / D 0.297 / F1 0.343. Duvar,
kapı, pencere §13 ile aynı. Plan başına süre medyan 5.3 s (önce 4.2 s; yarı
açık kapı için ikinci açıklık taraması). Bütün stiller (86 plan): oda
411/79/454, F1 0.607 (önce 0.584); kenar F1 0.271 (önce 0.253).

**Kalan hatalar:**

| eksik (210) | | fazla (74) | |
|---|---|---|---|
| duvarsız ayrımla birleşti (bulunamaz) | 93 | birleşik | 26 |
| kapıdan birleşti | 76 | kırıntı | 19 |
| dış | 32 | bölünmüş | 15 |
| başka nedenle birleşti | 8 | cevapsız alan | 13 |
| kısmi | 1 | kısmi | 1 |

- Kapıdan birleşenlerin 70/76'sında aradaki kapı bulunmamış. Görüntüyle
  bakılanlar: dar WC'nin yarı açık kapısı (aday boşluk yok), çapraz (45°)
  kısa duvarlardaki kapılar (parça yok).
- Duvarsız ayrımla birleşenler bu turun başındaki 83'ten 93'e çıktı.
  Muhtemel neden: kaldırılan kirişlerin bir kısmı bu ayrımları tesadüfen
  bölüyordu. Doğrulanmadı.
- Dış sayılan odalar: garaj (garaj kapısının iki yanında parçaya dönüşmemiş
  köşe çıkıntısı), dış duvarı baştan sona ince pencere çerçevesiyle
  çizilmiş oda (ayak izi o tarafta kapanmıyor), geniş camla terasa açılan
  oturma alanı.
- Oda duyarlılığının tavanı (duvarsız ayrım): (602 - 93) / 602 ≈ 0.85.

## §15 Kapı: ince yarıçap taraması, T-kavşağı adayı (2026-10-18)

Geliştirme, I-II dolu duvarlı 62 plan; cevapta 555 kapı. Başlangıç (§14):
kapı 421/10/134, F1 0.854.

**Hata sınıflandırması** (`scripts/aciklik_hata.py`, artık `plani_coz` ile;
yeni sütunlar: kapının iki yanındaki cevap odaları bizde aynı bölgede mi,
yarı açık varsayımında pay, duvar açısı):

| eksik (134) | toplam | oda birleştiren |
|---|---|---|
| aday var, yay zayıf (< 0.8) | 95 | 60 |
| aday yok | 35 | 27 |
| geometri | 3 | 2 |
| diğer | 1 | 0 |

- Kaçan kapıların 89'u oda birleşmesiyle aynı yerde; 37'si 10°'den eğik
  duvarda.
- "Yay zayıf"ların payı 0.3-0.8 arasına yayılmış (0.75-0.8 yalnız 13).
  Yarı açık varsayımında ≥ 0.95 olan 19.
- Tek kapı ayrıntılı (BK0701, köşe adayı, kalınlık 0): gerçek yarıçap
  88 px, tarama 84 / 91 / 99 / 105 px deniyor. Payı 88'de 1.0, 91'de
  0.62. Örnek noktası toleransı 3 px, tarama adımı ~7 px. Köşe adayında
  menteşe kaydırma seçeneği de yok.
- Görüntüyle öteki tipler: yarı açık WC kapısı; eğik (45°) kısa duvar ya da
  ince bölme duvar duvar maskesine girmemiş, kapının adayı yok; T-kavşağının
  dibindeki kapı (iki dik yüz arası) aday üretilmiyor.

**Yarıçap taraması** (`aciklik_deney.py`, `--olcekler` / `--ek-olcekler`):

| tarama | kapı D/F/E | kapı K / D / F1 | pencere D/F/E | pencere F1 |
|---|---|---|---|---|
| y0 0.85, 0.92, 1.0, 1.06 (eski) | 421/10/134 | 0.977 / 0.759 / 0.854 | 465/70/109 | 0.839 |
| y1 0.83-1.07 adım 0.04, bütün yaylar | 451/17/104 | 0.964 / 0.813 / 0.882 | 451/67/123 | 0.826 |
| y2 0.80-1.10 adım 0.03 | 452/21/103 | 0.956 / 0.814 / 0.879 | 456/63/118 | 0.834 |
| y3 0.80-1.10 adım 0.02 | 453/23/102 | 0.952 / 0.816 / 0.879 | 459/62/115 | 0.838 |
| **z1 eski + 0.83-1.07 adım 0.04 yalnız yarıçap ≥ 75** | **453/20/102** | **0.958 / 0.816 / 0.881** | 458/59/116 | **0.840** |
| z2 eski + 0.80-1.10 adım 0.03 yalnız ≥ 75 | 452/22/103 | 0.954 / 0.814 / 0.879 | 456/59/118 | 0.837 |

y1'de pencerenin kaybı (`pencere_hata.py` farkı): 17 yeni fazla tek kanatlı
pencere (yanlış geometri), 7 yeni eksik. İnce tarama küçük yayda çizgili
pencereyi kanatlıya çeviriyor; z1 bunu yalnız kapı boyunda yaparak
önlüyor. §8'deki "örnekleme incelince fazla kapı patlar" burada olmadı
(10 → 20): orada yay üstündeki örnek sayısı artmıştı, burada yarıçap
adımı inceldi.

**T-kavşağı adayı** (`kavsak_aday`): kavşaktaki uçta dik duvar yüzüne
çarpan boşluk yalnız yay testine aday (oda kirişi ve pencere testi değil).
z1 üstüne kapı 453/20/102 → 456/20/99, pencere aynı.

**Tek geçiş:** oda bölme için yarı açık kapılar (§14) ayrı bir açıklık
taraması yerine aynı taramada kaydediliyor (`aciklik_bul(kismi_kayit=...)`).
62 planın 61'inde aynı yarı açık kapı kümesi; birinde ayrı tarama bir kapı
fazla buluyor. Adım süreleri (4 plan, tek koşu): açıklık 3.4 s, ayrı yarı
açık tarama 3.3 s, oda 2.1 s, duvar 1.6 s.

**Uçtan uca** (`degerlendir.py`, tek başına koşu):

| | §14 | z1 (ayrı yarı açık tarama) | z1 + T-kavşağı + tek geçiş |
|---|---|---|---|
| kapı D/F/E | 421/10/134 | 453/20/102 | 456/20/99 |
| kapı K / D / F1 | 0.977 / 0.759 / 0.854 | 0.958 / 0.816 / 0.881 | 0.958 / 0.822 / 0.885 |
| pencere F1 | 0.839 | 0.840 | 0.840 |
| oda D/F/E | 392/74/210 | 407/72/195 | 414/73/188 |
| oda K / D / F1 | 0.841 / 0.651 / 0.734 | 0.850 / 0.676 / 0.753 | 0.850 / 0.688 / 0.760 |
| kenar D/F/E | 129/189/305 | 140/190/294 | 148/184/286 |
| kenar F1 | 0.343 | 0.366 | 0.386 |
| süre medyan | 5.3 s | 8.6 s | 6.1 s |

Kutu IoU'lu kapı F1 0.858 → 0.888 (K 0.962, D 0.825), pencere 0.665 →
0.676 (K 0.714, D 0.643).

Bütün stiller (86 plan): kapı 460/25/328, F1 0.723 (önce 0.693; kutu K
0.953 / D 0.586); pencere F1 0.657 (kutu 0.529); oda 433/79/432, F1 0.629
(önce 0.607); kenar F1 0.306 (önce 0.271).

**Kalan kapı hataları** (z1 + T-kavşağı, 456/20/99):

| eksik (99) | toplam | oda birleştiren |
|---|---|---|
| yay zayıf | 62 | 20 |
| aday yok | 34 | 26 |
| geometri | 2 | 1 |
| diğer | 1 | 0 |

Fazla (20): cevapta pencere 10, boş 6, geometri 4. Oda birleştiren
kaçakların çoğu artık "aday yok": eğik kısa duvar ve ince bölme duvar duvar
maskesinde yok. Bu duvar adımının işi.

## §16 Duvar: eğik ince duvarlar (2026-10-18)

Geliştirme, I-II dolu duvarlı 62 plan. `scripts/duvar_hata.py`: cevaptaki
her duvar poligonu için en küçük döndürülmüş dikdörtgenden eksenlere sapma
ve kalınlık (kısa kenar), maskemizin kapsadığı pay ve ham mürekkep dolgusu.

| cevap duvarı | adet | kapsanan alan payı (önce) | kapsama < 0.5 | sonra |
|---|---|---|---|---|
| eksen, < 7 px | 103 | 0.815 | 17 | 0.816 |
| eksen, 7-10 px | 479 | 0.833 | 21 | 0.835 |
| eksen, 10-14 px | 237 | 0.601 | 13 | 0.604 |
| eksen, 14-20 px | 40 | 0.527 | 12 | 0.527 |
| eksen, ≥ 20 px | 1590 | 0.952 | 1 | 0.952 |
| eğik (5-45°), < 7 px | 1 | 0.025 | 1 | 0.849 |
| eğik, 7-10 px | 14 | 0.022 | 14 | **0.781** |
| eğik, 10-14 px | 2 | 0.004 | 2 | 0.595 |
| eğik, 14-20 px | 8 | 0.005 | 8 | 0.384 |
| eğik, ≥ 20 px | 69 | 0.933 | 2 | 0.939 |

- Eksen duvarlarında 10-20 px'in düşük kapsaması kaçak değil. 237 duvarın
  213'ü %50-80 kapsanıyor; cevap poligonu mürekkepten kalın. Hiç
  kapsanmayanların mürekkep dolgusu medyan %46-57, yani içi boş çizim.
- Eğik ince duvarlar (< 20 px, 25 duvar, 12 plan) hiç kapsanmıyordu;
  dolguları medyan %80. Kare açma yöne duyarlı: 7 px kare 45° eğik bandı
  ancak ~10 px kalınlıkta tutar (13 px kare ~18 px).

**Varyantlar** (`degerlendir.py --ince alan=deger`; paralel koşu):

| varyant | duvar IoU ort. | kapı F1 | pencere F1 | oda D/F/E | oda F1 | kenar F1 |
|---|---|---|---|---|---|---|
| w0 §15 | 0.908 | 0.885 | 0.840 | 414/73/188 | 0.760 | 0.386 |
| w1 kare + disk, iki ölçekte | 0.888 | 0.888 | 0.822 | 425/79/177 | 0.769 | 0.364 |
| w2 w1 + en kısa 30 px | 0.887 | 0.892 | 0.818 | 432/78/170 | 0.777 | 0.387 |
| w3 kare + disk yalnız ince ölçekte | 0.909 | 0.887 | 0.840 | 424/70/178 | 0.774 | 0.358 |
| w4 w3 + en kısa 30 px | 0.909 | 0.890 | 0.840 | 431/71/171 | 0.781 | 0.382 |
| w5 yalnız en kısa 30 px | 0.908 | 0.886 | 0.838 | 419/74/183 | 0.765 | 0.408 |
| w6 w3 + en kısa 38 px | 0.909 | 0.889 | 0.840 | 428/69/174 | 0.779 | 0.370 |
| w7 diskin fazlasından yalnız eğik parça (`ek`) | 0.909 | 0.887 | 0.840 | 423/70/179 | 0.773 | 0.372 |
| **w8 w7 + en kısa 30 px** | **0.909** | **0.892** | 0.838 | **433/71/169** | **0.783** | 0.392 |

- w1: fazladan duvar piksellerinin neredeyse hepsi cevapta duvar değil
  (bir planda 6365'in 6357'si). Kalın başlık yazısının kıvrımlarına 13 px
  disk sığıyor, kare sığmıyor.
- w3/w4: disk ince ölçekte mevcut çizgilerin uç ve kavşaklarına birkaç
  piksel ekliyor; Hough parçaları kayıyor. MN0610'da maskede 9 piksellik
  fark var, ama 323 px'lik bir bölme duvarı seçimden düştü, bir kapı
  kayboldu, koridor birleşti: 8 kenar kaybı.
- w7/w8: kare açmanın aday maskesi aynen; diskin fazlası (kalın maske ve
  kare adaylar 1 px genişletilip çıkarılmış) ayrı maske. Oradan
  eksenlere ≥ 10° açılı ve ince kurallarını geçen parçalar ekleniyor.
- w8 ile w5 farkı plan plan: oda +4 BA0710, +5 MN0605, +3 UO0701, +2
  LA0401; kenar −7 yalnız MR0601. Orada eğik duvar doğru bulunuyor, ama
  koridoru holden ayıran kiriş yan süzgecine (§14) takılıyor; koridor
  (bütün kapıların bağlandığı oda) hol, mutfak ve salonla birleşiyor.

Seçilen w8. Oda + kenar toplamı w5 ile eşit (1.175 / 1.173); kapı, oda ve
duvar w8'de daha iyi.

**Uçtan uca** (tek başına koşu): duvar maske IoU medyan 0.928 / ortalama
0.909, parça 0.882 / 0.878; kapı 464/21/91, F1 0.892 (kutu 0.898); pencere
458/61/116, F1 0.838 (kutu 0.675); oda 433/71/169, K 0.859 / D 0.719 /
F1 0.783; kenar 152/189/282, K 0.446 / D 0.350 / F1 0.392. Süre medyan
6.2 s.

Bütün stiller (86 plan): duvar IoU ortalama 0.667 / havuzlanmış 0.407;
kapı 470/29/318, F1 0.730; pencere F1 0.652; oda 450/77/415, F1 0.647;
kenar F1 0.311.

## §17 Test bölümü, tek ölçüm (2026-10-18)

[K-005](kararlar.md) gereği test bölümüne bir kez bakıldı. Kod `dee7a09`
(§16 sonrası), bütün eşikler geliştirme bölümünde seçilmişti; bu ölçümden
sonra ayar yok. `scripts/degerlendir.py --bolum test --stil {dolu,hepsi}`.
Test bölümü 36 plan: I-II 27 (24'ü dolu duvarlı), image 5, sayi 3, p 1.

| | geliştirme, dolu (62) | **test, dolu (24)** |
|---|---|---|
| duvar maske IoU medyan / ortalama | 0.928 / 0.909 | **0.926 / 0.913** |
| duvar IoU havuzlanmış | 0.908 | 0.912 |
| duvar parça IoU medyan / ortalama | 0.882 / 0.878 | 0.883 / 0.874 |
| kapı D/F/E | 464/21/91 | 197/3/39 |
| kapı K / D / F1 | 0.957 / 0.836 / 0.892 | **0.985 / 0.835 / 0.904** |
| kapı kutu IoU F1 | 0.898 | 0.904 |
| pencere D/F/E | 458/61/116 | 202/32/51 |
| pencere K / D / F1 | 0.882 / 0.798 / 0.838 | **0.863 / 0.798 / 0.830** |
| pencere kutu IoU F1 | 0.675 | 0.645 |
| oda D/F/E | 433/71/169 | 174/37/67 |
| oda K / D / F1 | 0.859 / 0.719 / 0.783 | **0.825 / 0.722 / 0.770** |
| kenar D/F/E | 152/189/282 | 83/60/105 |
| kenar K / D / F1 | 0.446 / 0.350 / 0.392 | **0.580 / 0.441 / 0.502** |
| süre medyan | 6.2 s | 7.2 s |

| bütün stiller | geliştirme (86) | **test (36)** |
|---|---|---|
| duvar IoU ortalama / havuzlanmış | 0.667 / 0.407 | 0.634 / 0.411 |
| kapı K / D / F1 | 0.942 / 0.596 / 0.730 | 0.966 / 0.640 / 0.770 |
| pencere F1 (kutu) | 0.652 (0.525) | 0.625 (0.489) |
| oda K / D / F1 | 0.854 / 0.520 / 0.647 | 0.818 / 0.540 / 0.651 |
| kenar F1 | 0.311 | 0.428 |

Test grup başına duvar IoU: I-II dolu 0.913 (24), I-II içi boş 0.228 (3),
image 0.000 (5), sayi 0.071 (3), p 0.000 (1).

- Duvar, kapı, pencere ve oda geliştirmeyle ±0.015 içinde. Eşikler
  geliştirme planlarına belirgin biçimde aşırı uymamış.
- Kenar testte belirgin yüksek (0.502 / 0.392). Testte cevapta 188 kenar
  var; kenar, merkezdeki tek odanın (koridor) bulunup bulunmamasına çok
  duyarlı (§16, MR0601). Bu farkı yöntemin iyiliği diye okumamak gerek;
  örneklem küçük ve oynak.
- Pencere kutu IoU'lu F1 testte 0.03 düşük; poligon IoU'lu F1 aynı.
- Süre farkı koşu koşullarından (aynı makine, art arda); ölçüm amaçlı
  değil.

## §18 Fotoğraf girdisi: sentetik telefon fotoğrafı (2026-11-25)

Yeni şart ([K-010](kararlar.md)): masadaki gerçek bir planın açılı
fotoğrafı arayüzden yüklenecek. Gerçek fotoğrafın cevabı yok. Bu yüzden
geliştirme bölümünün 62 dolu planından sentetik fotoğraf üretildi
(`foto_benzetim`) ve cevap aynı dönüşümle fotoğrafa taşındı. Tarama ile
fotoğraf aynı ölçüyle kıyaslanıyor. Test bölümüne dokunulmadı.
`scripts/foto_deney.py` → `results/foto/foto_deney.csv` (Otsu) ve
`foto_deney_kagit.csv` (`--ikile kagit`).

**Benzetilen:** kamera eğimi 0, 20 ve 40 derece (eğimin yönü rastgele),
kâğıdın ±8 derece dönmesi, koyu ve dokulu masa, doğrusal ışık düşüşü (%30)
ve yumuşak gölge (%25), bulanıklık (σ 0.8), gürültü (σ 4), JPEG 85.
Fotoğrafın merkezinde ölçek taramayla aynı. Kırışık: kâğıdı boydan geçen 4
ya da 10 düz iz, iz boyunca koyu çizgi ve bir yanda gölge, birkaç piksellik
yerel kayma.

**Kipler:** *ham* fotoğrafı doğrudan akışa verir. *kahin* gerçek köşelerle
perspektifi ve ışığı düzeltir (arayüzde köşeleri kullanıcının işaretlemesine
denk). *oto* köşeleri `foto.kagit_bul` ile bulur.

**Kâğıt bulma:** 372 fotoğrafın hepsinde bulundu. Gerçek köşeye en büyük
uzaklık medyan 0.97 px, %95'te 1.30, en çok 1.56.

Bugünkü akış, düzeltilmiş sayfa doğrudan akışın Otsu'suna (F1, duvar için
plan başına IoU ortalaması):

| koşul | duvar IoU | kapı | pencere | oda | kenar |
|---|---|---|---|---|---|
| tarama | 0.909 | 0.892 | 0.838 | 0.783 | 0.392 |
| ham, 0° | 0.042 | 0.847 | 0.602 | 0.672 | 0.253 |
| ham, 20° | 0.034 | 0.825 | 0.555 | 0.666 | 0.302 |
| ham, 40° | 0.024 | 0.236 | 0.410 | 0.422 | 0.081 |
| oto, 0° | 0.899 | 0.784 | 0.295 | 0.758 | 0.356 |
| oto, 20° | 0.901 | 0.746 | 0.270 | 0.733 | 0.312 |
| oto, 40° | 0.900 | 0.570 | 0.230 | 0.707 | 0.184 |
| oto, 20°, 4 kırışık | 0.897 | 0.567 | 0.198 | 0.656 | 0.192 |
| oto, 20°, 10 kırışık | 0.892 | 0.561 | 0.177 | 0.654 | 0.160 |

Tarama satırı §17'nin geliştirme sütunuyla birebir aynı (kapı 464/21/91,
pencere 458/61/116, oda 433/71/169, kenar 152/189/282). Puanlama
`degerlendirme.plan_puani`'ye taşındı, `degerlendir.py` de onu kullanıyor.

- **Ham fotoğraf çalışmıyor.** Otsu masayı mürekkep sayıyor, duvar IoU
  0.02-0.04. 40 derecede kapı 0.236: perspektifte yay elipse dönüyor,
  duvarlar eksene hizalı değil.
- **Perspektif ve ışık düzeltmesi duvarı ve odayı geri getiriyor** (0.90,
  0.71-0.76). Otomatik köşe kahin kadar iyi.
- **Kapı ve pencere düşük kalıyor.** Sebep ince çizgi. Taramada 1-2
  piksellik çizgi (kapı yayı, pencerenin paralel çizgileri) fotoğrafta
  bulanıklaşıp açık griye dönüyor ve Otsu onu kesik kesik bırakıyor. Ham
  fotoğrafta kapının daha iyi çıkması da bunu destekliyor: koyu masa Otsu
  eşiğini yukarı çekiyor, ince çizgi bütün kalıyor.

**İkileme seçimi** (`scripts/foto_esik_deney.py`, 8 geliştirme planı,
kahin köşe, ışık düzeltilmiş). *kagitN*: kâğıdın parlaklığından (sayfa
medyanı) N gri seviye koyu her piksel mürekkep. *_kirp*: çıktıdaki duvar
maskesi Otsu mürekkebiyle kırpılır. *karma40_H*: Otsu mürekkebi ve düşük
eşikten gelenler, kalın mürekkebin H piksellik çevresi hariç.

| yöntem | duvar 0° | kapı 0° | pencere 0° | duvar 40° | kapı 40° | pencere 40° | oda 40° | kenar 40° |
|---|---|---|---|---|---|---|---|---|
| otsu | 0.907 | 0.715 | 0.222 | 0.905 | 0.495 | 0.208 | 0.727 | 0.296 |
| kagit25 | 0.837 | 0.853 | 0.724 | 0.814 | 0.827 | 0.679 | 0.681 | 0.442 |
| kagit40 | 0.858 | 0.882 | 0.734 | 0.854 | 0.895 | 0.689 | 0.807 | 0.598 |
| kagit60 | 0.869 | 0.829 | 0.730 | 0.875 | 0.861 | 0.612 | 0.770 | 0.460 |
| kagit40_kirp | 0.867 | 0.882 | 0.734 | 0.865 | 0.895 | 0.689 | 0.807 | 0.598 |
| **kagit50_kirp** | 0.872 | 0.899 | 0.795 | 0.872 | 0.887 | 0.700 | 0.800 | 0.684 |
| sauvola | 0.691 | 0.869 | 0.190 | 0.681 | 0.800 | 0.207 | 0.684 | 0.286 |
| karma40_1 | 0.901 | 0.851 | 0.742 | 0.897 | 0.832 | 0.676 | 0.792 | 0.362 |
| karma40_3 | 0.902 | 0.846 | 0.755 | 0.900 | 0.840 | 0.703 | 0.795 | 0.438 |

- Kâğıda göre eşik ince çizgiyi bütün tutuyor. Bedeli, kalın çizginin
  kenarındaki bulanıklık payının da mürekkep sayılması. Kırpma duvar
  IoU'suna yalnız +0.01 getiriyor, kalan kayıp başka yerden (pencere
  çerçevesi gibi duvara yapışık ince çizgiler duvara karışıyor olabilir,
  bakılmadı).
- Karma duvarı geri getiriyor ama kapıyı ve kenarı düşürüyor. Sauvola
  duvarı da pencereyi de bozuyor.
- **kagit50_kirp seçildi** (`foto.foto_ikile`). 8 planda kenar çok oynak
  (kagit60'ta 0.283, kagit50'de 0.673). Seçim bu 8 plana dayanıyor ve bu
  planlar aşağıdaki 62'nin içinde, hafif iyimserlik payı var.

Kâğıda göre eşikle (`--ikile kagit`, uygulamadaki `foto.fotograftan_coz`):

| koşul | duvar IoU | kapı | pencere | oda | kenar |
|---|---|---|---|---|---|
| tarama | 0.909 | 0.892 | 0.838 | 0.783 | 0.392 |
| oto, 0° | 0.872 | 0.882 | 0.789 | 0.768 | 0.421 |
| oto, 20° | 0.870 | 0.875 | 0.793 | 0.748 | 0.374 |
| oto, 40° | 0.869 | 0.872 | 0.769 | 0.762 | 0.393 |
| oto, 40°, ışık düzeltmesiz | 0.881 | 0.842 | 0.609 | 0.748 | 0.372 |
| kahin, 40° | 0.867 | 0.863 | 0.744 | 0.733 | 0.410 |
| oto, 20°, 4 kırışık | 0.867 | 0.857 | 0.729 | 0.731 | 0.364 |
| oto, 20°, 10 kırışık | 0.864 | 0.848 | 0.668 | 0.714 | 0.325 |

40 derecede oto, D/F/E: kapı 460/40/95 (taramada 464/21/91), pencere
420/99/154 (458/61/116), oda 439/111/163 (433/71/169).

- **Fotoğraf yolu taramaya yaklaşıyor.** 40 derecede kapı −0.020, pencere
  −0.069, oda −0.021, duvar IoU −0.040. Kapıda kayıp fazla tespitten
  (21 → 40). Pencerede hem fazla (61 → 99) hem eksik (116 → 154) artıyor.
- Eğim 0'dan 40'a çıkınca neredeyse hiç değişmiyor. Kâğıt düz olduğu sürece
  homografi perspektifi tamamen alıyor.
- Işık düzeltmesi pencerede +0.16 (40 derece).
- **Kırışık pencereyi ve odayı düşürüyor.** 10 izde pencere 0.668, oda
  0.714, kenar 0.325. Kahin köşede de aynı (kayıp homografinin dışında
  kalan yerel kayma ve iz çizgilerinden, köşe bulmadan değil).

**Sınırlar:**

- Sentetik. Parlama, odak bulanıklığı, lens bozulması, kâğıdın kıvrılması
  (düz olmayan yüzey) ve açık renkli masa benzetilmedi.
- Kırışık düz bir iz. Gerçek buruşturma daha düzensiz ve iz sayısı çok daha
  fazla.
- Ölçek: düzeltilmiş sayfa A4 300 dpi kabul ediliyor ve plan sayfaya
  CVC-FP'deki gibi basılmış. Başka kâğıt boyutunda ya da çizim ölçeğinde
  akışın piksel eşikleri tutmaz, ölçek kestirimi gerekir.
- Sıradaki ölçüm gerçek fotoğraf: birkaç geliştirme planını basıp çekmek.
  Cevabı taşımak için düzeltilmiş fotoğraf orijinal taramaya kayıtlanır
  (özellik eşleme ve RANSAC homografisi, klasik).

## §19 Renkli kat planı: oda dolgusu (2026-11-26)

İnternetteki planların çoğu renkli (pastel oda dolgusu, ahşap zemin,
mobilya). CVC-FP siyah beyaz. Etkiyi görmek için 8 geliştirme planının
(§18'deki ikileme planları) odaları cevaptaki oda poligonlarıyla boyandı,
çizgiler çarpma karışımıyla üstte kaldı. Fotoğraf yok, sayfa doğrudan.
`scripts/renk_deney.py`.

Dolgunun gri karşılığı: pastel 233-240, orta 200-209, ahşap 131-160
(çizgili doku). *doygun*: renkli pikseller (HSV doygunluk > 60, parlaklık >
60) önce kâğıt sayılır, sonra kâğıda göre eşik.

| dolgu | ikileme | duvar IoU | kapı | pencere | oda | kenar |
|---|---|---|---|---|---|---|
| yok | otsu | 0.915 | 0.895 | 0.766 | 0.800 | 0.440 |
| pastel | otsu, kagit, doygun | 0.915 | 0.895 | 0.766 | 0.800 | 0.440 |
| orta | otsu | 0.915 | 0.895 | 0.766 | 0.800 | 0.440 |
| orta | kagit | 0.850 | 0.595 | 0.643 | 0.525 | 0.105 |
| orta | doygun | 0.881 | 0.752 | 0.732 | 0.689 | 0.235 |
| ahşap | otsu | 0.124 | 0.000 | 0.613 | 0.000 | 0.000 |
| ahşap | kagit | 0.124 | 0.000 | 0.547 | 0.000 | 0.000 |
| ahşap | doygun | 0.915 | 0.895 | 0.766 | 0.800 | 0.440 |

- **Pastel dolgu etkisiz.** Kâğıda göre eşiğin altında kalmıyor.
- **Koyu ve dokulu dolgu akışı tamamen bozuyor.** Ahşap zemin mürekkep
  sayılıyor: duvar IoU 0.124, kapı ve oda 0.
- **Orta ton fotoğraf yolunu bozuyor, taramayı bozmuyor.** Otsu eşiği
  dolgunun altına düşüyor, kâğıda göre eşik (kâğıttan 50 koyu) dolguyu
  mürekkep sayıyor.
- **Doygunlukla eleme ahşapı tamamen kurtarıyor**, orta tonu kısmen (kapı
  0.752). Az doygun tonlar (gri pembe, doygunluk 49) elemeden geçiyor.
- Fotoğraf yolu şu an gri çalışıyor (`arayuz.gri_yap`). Doygunluk elemesi
  için renkli görüntünün düzeltmeden geçmesi gerekir. Yapılmadı.
- Sınır: renk sentetik ve yalnız oda dolgusu. Mobilya, gölge, 3B çizim ve
  koyu zeminde açık çizgi (mavi kopya) denenmedi.

## §20 Ölçek: duyarlılık ve normalleştirme (2026-11-29)

Hocanın planı CVC-FP ölçeğinde olmayabilir, kâğıdı A4 olmayabilir. 62 dolu
duvarlı geliştirme planı (`foto_deney` ile aynı) `s` katına küçültüldü ya
da büyütüldü, cevap da aynı oranda. Tarama, fotoğraf yok.
`scripts/olcek_deney.py`, sonuçlar `results/olcek/`.

**Duvar kalınlığı.** Cevaptaki duvar poligonlarında (iskelet üzerinde iki
kat uzaklık dönüşümü, alanla ağırlıklı ortanca) 62 planın ortancası 43.6
piksel, yüzde 90'ı 40-46 arası. CVC-FP'de çizim ölçeği neredeyse sabit, akış
tek bir ölçeğe ayarlı. Granülometri spektrumunda iki tepe var: iç duvar 27,
dış duvar 43-45 piksel. Kodla çizilen örnek evde 15 ve 29.

**Katmansız.** Akış olduğu gibi.

| s | duvar IoU | kapı | pencere | oda | kenar |
|---|---|---|---|---|---|
| 0.5 | 0.781 | 0.000 | 0.553 | 0.146 | 0.000 |
| 0.6 | 0.807 | 0.000 | 0.639 | 0.182 | 0.000 |
| 0.7 | 0.819 | 0.011 | 0.692 | 0.177 | 0.000 |
| 0.85 | 0.836 | 0.490 | 0.808 | 0.203 | 0.024 |
| 0.9 | 0.872 | 0.636 | 0.831 | 0.406 | 0.096 |
| 0.95 | 0.892 | 0.797 | 0.825 | 0.586 | 0.196 |
| 1.0 | 0.909 | 0.892 | 0.838 | 0.783 | 0.392 |
| 1.1 | 0.882 | 0.872 | 0.794 | 0.784 | 0.430 |
| 1.15 | 0.876 | 0.891 | 0.781 | 0.776 | 0.450 |
| 1.25 | 0.861 | 0.866 | 0.743 | 0.708 | 0.404 |
| 1.4 | 0.838 | 0.826 | 0.770 | 0.571 | 0.258 |
| 1.6 | 0.770 | 0.492 | 0.696 | 0.075 | 0.000 |

- 1.0 satırı §17'deki geliştirme sayılarıyla birebir aynı.
- **Küçültmede uçurum.** Yüzde 5 küçülmede oda F1 0.2 düşüyor, yüzde 15'te
  0.203. Kapı yarıçapı eşiği 75 piksel, kapıların yüzde 5'lik dilimi 89
  (§8). Kapı kaybolunca oda sınırı kapanmıyor, odalar birleşiyor.
- **Büyütmede yavaş düşüş.** İyi bant 1.0-1.15, 1.6 katta oda F1 0.075.

**Kalınlık kestirimi.** Kare açmalı granülometri, 9 pikselden kalın
mürekkep, alanla ağırlıklı dağılımın üst çeyreği (q75). Ölçek 1'de 62 planın
hepsinde 40.9-48.5 (ortanca 43.8, yüzde 90'ı 42.8-44.2). Spektrumun tepesi
ve ortancası iç ve dış duvar arasında atlıyor, q75 atlamıyor. Plan 0.5, 0.7
ve 1.6 katına getirilince kestirim aynı oranda değişiyor: oran ortancası
1.034, 1.017 ve 0.997, en kötü planda 1.088, 1.051 ve 0.917.

**Katmanlı** (`olcek.olcekli_coz`, kararlar K-014). Kestirilen ölçek
0.97-1.15 arasındaysa dokunulmaz, değilse sayfa CVC-FP ölçeğinin 1.07 katına
getirilir (düz yeniden boyutlandırma). Ölçekleme önerilirse akış önce özgün
ölçekte çalışır, duvar ve kapı ölçeği 1.25 kattan fazla ayrışırsa kapıya
güvenilir. Cevap aynı çarpanla taşınır. Tablo son sürümün. İlk sürüm (kapı
kontrolü yok) 434 satırın 434'ünde birebir aynı sonucu verdi: kapı ölçeği
hesaplanan 186 satırın hiçbirinde ayrışma 1.25'i geçmedi.

| s | duvar IoU | kapı | pencere | oda | kenar | katman sonrası ölçek |
|---|---|---|---|---|---|---|
| 0.5 | 0.886 | 0.789 | 0.493 | 0.734 | 0.336 | 0.92-1.08 |
| 0.7 | 0.887 | 0.852 | 0.620 | 0.750 | 0.358 | 0.93-1.10 |
| 0.85 | 0.882 | 0.856 | 0.714 | 0.746 | 0.362 | 0.96-1.12 |
| 0.95 | 0.883 | 0.863 | 0.783 | 0.769 | 0.405 | 0.95-1.14 |
| 1.0 | 0.908 | 0.892 | 0.836 | 0.783 | 0.392 | 1.00-1.15 |
| 1.25 | 0.883 | 0.872 | 0.798 | 0.756 | 0.409 | 0.96-1.25 |
| 1.6 | 0.884 | 0.875 | 0.787 | 0.778 | 0.415 | 0.97-1.25 |

- **Oda ve kapı kurtarılıyor.** Bütün ölçeklerde oda F1 0.73-0.78, kapı
  0.79-0.89.
- **Ölçek 1'de 60 plana dokunulmuyor**, sonuçları katmansızla birebir aynı.
  Dokunulan iki plan: IId_OZ0501 (1.15 kat, pencere 1'den 4 doğruya, oda 3'ten
  4'e) ve Ic_DE0901 (1.10 kat, pencere 4'ten 2 doğruya). Toplamda pencere F1
  0.838'den 0.836'ya, duvar IoU 0.909'dan 0.908'e.
- **Pencere küçültülmüş planda kurtarılmıyor.** 0.85 katta katmansız 0.808,
  katmanla 0.714. 0.5 katta 0.553 ve 0.493. Küçültmede ince pencere
  çizgileri piksel altına iniyor, büyütme geri getirmiyor. Sentetik
  küçültme kalem çizgisini de inceltiyor, gerçek çizimde kalem kalınlığı
  çizim ölçeğinden bağımsız. Gerçek planda ölçülmedi.
- **Süre** (ortanca, bu makinede). Ölçek 1'de katmansız 6.5 s, katmanla
  8.3 s (kestirim yaklaşık 1 s). Ölçeklenen koşullarda akış iki kez
  çalışıyor (önce özgün ölçekte, kapı için): 0.5 katta 8.7 s, 1.25 katta
  19.7 s, 1.6 katta 24.1 s. Kapı kontrolü olmadan 9.0, 9.9 ve 10.6 s idi.
- **Örnek ev planı** (`sentetik.ev_ciz`, duvar 28, kapı 90-105 piksel).
  Duvar kalınlığından ölçek 0.65, kapılardan 0.98. Kapı kontrolü olmadan
  sayfa 1.64 kat büyütülüyordu: taramada 8 kapı, 12 pencere, 8 oda
  (katmansız 8, 13, 8), fotoğrafta 0 kapı, 13-16 pencere, 17-20 oda (üç
  fotoğraf). Fotoğrafta düz büyütme 4 piksellik kalem çizgisini 8 piksele
  çıkarıyor, ince duvar eşiğini (7) geçiyor, ince duvar parçası 1'den 57'ye.
  Kapı kontrolüyle ölçeklenmiyor: üç fotoğrafta ve taramada 8, 13, 8.

**Denenip bırakılan: kalem kalınlığını korumak.** Ölçeklemeden sonra 9
pikselden ince mürekkep iskelete indirilip özgün kalınlıkta yeniden çizildi
(kapı kontrolüyle birlikte). Örnek ev düzeldi, 62 planda ölçeklenen
koşullar çöktü:

| s | duvar IoU | kapı | pencere | oda | kenar |
|---|---|---|---|---|---|
| 0.5 | 0.832 | 0.455 | 0.847 | 0.144 | 0.008 |
| 0.85 | 0.807 | 0.446 | 0.788 | 0.142 | 0.012 |
| 0.95 | 0.827 | 0.519 | 0.814 | 0.245 | 0.043 |
| 1.25 | 0.814 | 0.497 | 0.755 | 0.178 | 0.032 |
| 1.6 | 0.870 | 0.850 | 0.755 | 0.745 | 0.391 |

CVC-FP'nin ince bölme duvarları (7-13 piksel) 9 piksel sınırının altında
kalıp 3 piksellik çizgiye dönüştü, odalar birleşti (IIa_AP3301, 0.85 kat:
düz ölçeklemede 12 oda, kalem korumalı 2). Kalem ile ince duvarı tek bir
piksel eşiği ayıramıyor.

**Kapıya her planda bakmak ve kapı yoklaması (§21'den sonra).** Aynı koşu
yeni kodla tekrarlandı. 434 satırın hepsinde bütün ölçüler ve çarpan
önceki sürümle birebir aynı. Değişen tek sütun kapı ölçeği. Kapıya artık
her planda bakıldığı için ölçek 1'de 62 planın 61'inde dolu, 0.99 ile 1.14
arası. Ayrışma sınırına (1.25) yaklaşan yok. Kalan planda (Ic_MT0601)
yarım boyutta da 3 kapı bulunmuyor. Koşunun süreleri yüzde 25-40 uzun
çıktı. Aynı kod yolundaki 8 satır tek işlemle yeniden ölçülünce eski
değerlerden iki yönde de en çok yüzde 16 farklı. Uzama koşu sırasındaki
makine yükünden.

## §21 Eşyalı internet planı: ölçek ve kapı yoklaması (2026-11-29)

Ömer Can internetten bulduğu eşyalı bir planı canlı demoya yükledi. Dijital
çizim, fotoğraf değil: 2556 × 1174 piksel, plan tuvalin sol yarısında,
dolu siyah duvar, yatak, kanepe, yemek masası, mutfak, küvet, piyano, raf.
Görüntü depoya girmez (`data/raw/gercek/`). Demoda kâğıt bulunamadı, köşeler
elle plana göre işaretlendi, ölçek seçeneği açıktı. Sonuç 1 kapı, 22
pencere, 43 oda, 41.7 s. Eşyaların içleri oda sayılıyor, kapılar kaçıyordu.

`scripts/esyali_deney.py`, çıktı `results/olcek/esyali_deney.txt`.

**Doğru cevap** elle, öğe öğe: 6 kapı (5 tek kanatlı, alt duvarda 1 çift
kanatlı), 9 pencere (üst duvarda 3, solda 1, sağda 1, altta 4), 5 oda.
Bulunan her kapı ve pencerenin kutu merkezi özgün görüntüye taşındı, en
yakın doğru öğeyle 50 piksel içinde eşleştirildi (kapı yarıçapı 81 piksel).
Oda yalnız sayıyla karşılaştırıldı.

**Sayı yanıltıyor.** Plan kendi ölçeğinde, katmansız: 6 kapı, 9 pencere, 5
oda, yani sayılar doğru cevapla aynı. Öğe öğe bakınca iki hata birbirini
götürüyor. Piyanonun kapağı kapı sayılıyor, çift kanatlı kapı pencere
sayılıyor, yatak odasının üst penceresi kaçıyor. Bu yüzden aşağıdaki tablo
eşleştirmeyle.

**Teşhis: eşya değil ölçek.** Plan kendi ölçeğinde verilince eşyalara
rağmen 5 oda bulunuyor. Bu planda duvar 18, kapı yarıçapı 81 piksel.
CVC-FP'de 43.8 ve 91.1, yani kapıya göre duvar 2.2 kat ince. Demo plan
bölgesini A4'e açıyor (yaklaşık 2.4 kat). Duvar o zaman CVC-FP kalınlığına
geliyor ve duvar kalınlığı "ölçek doğru" diyor (oranı korunan sayfada
0.97, demodaki A4'e gerilmiş sayfada 50 piksel, 1.14). Kapı yarıçapı ise
200 piksel civarına çıkıyor, kapı aramanın sınırı bu. Eşyaların içi de oda
sayılıyor. Büyütme eşya çizgilerini de kalınlaştırıyor. Kalınlaşan kalem
çizgisinin ince duvar sayıldığı §20'deki örnek evde görülmüştü, bu planda
ayrıca ölçülmedi.

**Değişiklikler** (kararlar K-014 ek 2, K-010 ek, K-012 ek):

1. Ölçek katmanında kapıya her planda bakılıyor (`olcek.olcek_karari`).
2. Özgün ölçekte 3'ten az kapı bulunursa akış yarım boyutta bir kez daha
   çalışıyor, kapı ölçeği oradan.
3. Elle seçilen dörtgen dikdörtgense sayfa A4'e gerilmiyor, seçilen
   bölgenin oranı korunuyor (`foto.duzelt(..., oranini_koru=True)`).
4. Köşe ekranı dijital plan için "Input is a scan" seçeneğini öneriyor.

**Sonuç** (son kod, bu makinede, tek işlem). Kapı ve pencerede bulunan
doğru öğe / doğru cevap, artı fazla.

| Girdi | Katman | Kapı | Pencere | Oda (5) | Süre |
|---|---|---|---|---|---|
| Tarama kipi, bütün görüntü | yok | 5/6 +1 | 8/9 +1 | 5 | 3.5 s |
| | var, ×1.18 | 5/6 +0 | 9/9 +1 | 5 | 7.9 s |
| Elle köşe, plan çerçevesi | yok | 0/6 +1 | 7/9 +18 | 37 | 22.1 s |
| | var, ×0.49 | 4/6 +0 | 9/9 +2 | 6 | 31.1 s |
| Elle köşe, geniş çerçeve | yok | 0/6 +1 | 8/9 +14 | 41 | 19.9 s |
| | var, ×0.50 | 5/6 +0 | 9/9 +3 | 7 | 28.4 s |
| Plan ×2.7, tarama | yok | 0/6 +1 | 7/9 +3 | 6 | 6.6 s |
| | var, ×0.44 | 5/6 +0 | 9/9 +2 | 5 | 14.0 s |
| A4'e sığdırılmış, sentetik fotoğraf 1 | yok | 5/6 +1 | 8/9 +9 | 5 | 8.7 s |
| | var, ×0.59 | 5/6 +0 | 9/9 +2 | 7 | 12.9 s |
| Fotoğraf 2 | yok | 5/6 +0 | 7/9 +3 | 7 | 8.2 s |
| | var, ×0.59 | 5/6 +0 | 9/9 +5 | 5 | 12.6 s |
| Fotoğraf 3 | yok | 5/6 +0 | 7/9 +4 | 6 | 8.0 s |
| | var, ×0.59 | 5/6 +0 | 9/9 +3 | 6 | 12.4 s |

- **Kapıda katman her girdide iyi ya da eşit**, yanlış kapı yok.
  **Pencerede** 9'un hepsi her girdide bulunuyor. Fazla pencere 2 numaralı
  fotoğrafta artıyor (3'ten 5'e), ötekilerde azalıyor ya da aynı kalıyor.
  **Odada karışık:** sentetik fotoğraflarda katmanlı 7, 5, 6 oda,
  katmansız 5, 7, 6.
- **Kapı yoklaması** elle köşede ve ×2.7 taramada çalıştı. Kapı ölçeği
  2.16 ve 2.41 çıktı. Tarama kipinde duvar ölçeği 0.41, kapı 0.91, ayrıştı
  ve sayfa kapıya göre 1.18 kat büyütüldü. Sentetik fotoğrafta duvar 0.82,
  kapı 1.8, sayfa 0.59 kat.
- **Çift kanatlı kapı hiçbir girdide kapı değil.** Akış CVC-FP'nin
  geleneğine göre çalışıyor: orada boşluktaki iki çeyrek yay çift kanatlı
  pencere (§13). Bu planda aynı çizim kapı. Çizimden ayırt edilemiyor.
  Fazla pencerelerin biri her girdide bu.
- **Fazla pencerelerin kalanı eşya:** duvara dayalı raf, iki yatak
  odasındaki masalar, klozet (konumlar görüntüyle karşılaştırıldı).
- **Elle köşede giriş kapısı.** Plan çerçevesinden seçilince giriş
  kapısının yayı dışarıda kalıyor (yay çerçevenin üstüne taşıyor). Yayı da
  içine alan geniş çerçevede bulunuyor.
- **Süre.** Elle köşede akış üç kez çalışıyor: A4 boyutunda özgün sayfa,
  yoklama, ölçeklenmiş sayfa. Bu makinede 31 s, katmansızın 1.4 katı.
  Space'te ölçülmedi (eski sürüm orada aynı girdide 41.7 s). Tarama kipinde
  7.9 s.
- **Elle köşe ile tarama kipi.** Dijital görüntüde tarama kipi aynı ya da
  daha iyi sonuç veriyor ve 4 kat hızlı. Arayüz bu yüzden tarama kipini
  öneriyor.

**Sınırlar:** tek plan, dijital çizim. Fotoğraflar sentetik
(`foto_benzetim`), gerçek baskı ve fotoğrafla denenmedi. Doğru cevap tek
kişinin elle sayımı, oda sınırları eşleştirilmedi. Yeni eşik yalnız
yoklama katı (0.5), öteki eşikler §20'deki gibi. Yine de düzeltme tek
görüntüyle doğrulandı.

## §22 Duvar stili: taralı ve çift çizgi (2026-11-29)

Akış dolu (içi siyah) duvar varsayıyor. Taralı duvarda iki ince kontur ve
arada çapraz tarama, çift çizgili duvarda iki paralel çizgi ve arada beyaz
kanal var. Kalın mürekkep yok, akış duvar bulamıyor. Geliştirme bölümünün
dolu olmayan 24 planı: image 13 (taralı, 7383 × 5671 piksel), p 3 (çift
çizgi), sayi 7 (küçük taramalar, konturlu ve yarı dolu), I-II'de içi boş 1
(IIa_GT0602, dış duvar çift çizgi, iç duvarların bir kısmı dolu). Test
bölümüne dokunulmadı (K-005). `scripts/stil_deney.py`, sonuçlar
`results/stil/`.

Bu gruplarda çizim ölçeği de farklı (kapı ortancası I-II 102, image 197, p
152, sayi 67 piksel, §3). Kipler:

- `kahin`: plan cevaptaki kapı boyuna göre I-II ölçeğine getirilir.
- `a4`: plan A4 300 dpi'a sığdırılır (uzun kenar 3508), basılmış planın
  taranmış ya da düzeltilmiş hâli gibi.
- `a4_katman`: `a4` ve ölçek katmanı (K-014).
- `foto`: plan A4 sayfaya sığdırılıp 25 derece eğimli sentetik fotoğrafı
  çekilir, kâğıt otomatik bulunur, uygulamadaki `fotograftan_coz`.

**Bugünkü akış** (stil adımı yok):

| kip | grup | n | duvar IoU | kapı | pencere | oda | kenar |
|---|---|---|---|---|---|---|---|
| a4 | image | 13 | 0.000 | 0.000 | 0.000 | 0.000 | 0.000 |
| a4 | p | 3 | 0.119 | 0.583 | 0.000 | 0.095 | 0.000 |
| a4 | sayi | 7 | 0.212 | 0.578 | 0.009 | 0.381 | 0.120 |
| a4 | I-II içi boş | 1 | 0.196 | 0.800 | 0.000 | 0.667 | 0.000 |
| a4_katman | hepsi | 24 | 0.130 | 0.286 | 0.049 | 0.197 | 0.053 |

**Teşhis, beyaz bileşenler** (A4 ölçeğinde, cevaptaki duvarla etiketli):

- Taralı duvarda tarama çizgileri beyazı birbirinin aynısı minik hücrelere
  bölüyor. image001 ve image030'da duvarın boş piksellerinin %73-78'i alanı
  31-100 piksel olan bileşenlerde, bu boydaki bileşenlerin %94-95'i duvarda.
  İlk denemede üst sınır 30 seçildi, duvarın yalnız %4-11'i doldu.
- Çift çizgili duvarın içi, uçları kapatılmış ince uzun bir beyaz bileşen.
  Genişlik tek başına ayırmıyor: p1'de duvar kanalları 30 ve 10 piksel,
  duvar olmayanlar (alan tablosu satırları, merdiven basamakları) 34 ve 42.
  Kenar çizgisinin kalınlığı ayırıyor: p planlarında duvar çizgisi 6-7,
  tablo ve merdiven çizgisi 3 piksel. Kenar en az 5, genişlik en çok 40,
  alan genişliğin karesinin en az 4 katı olan kanallarda p1, p2 ve p3'te
  kesinlik (alanla) %97-100. sayi'de %21-88: taranmış, her çizgi kalın.
- Kalın mürekkep payı (9 piksellik kare açmadan sonra kalan, A4'te):
  62 dolu planda en az 0.0163. sayi 0.0127-0.034, GT0602 0.0022, p en
  çok 0.0002, image en çok 0.0002. Tarama bölgesi payı: image 0.016-0.069,
  ötekiler en çok 0.0034.

**Stil adımı** (`stil.py`, kararlar K-011). Çözümleme A4 boyutuna
getirilmiş kopyada, boyama maskesi özgün boyuta taşınır.

1. Kalın mürekkep payı 0.005'ten fazlaysa plan dolu, görüntüye dokunulmaz
   (aynı nesne döner).
2. Tarama: alanı en çok 100 piksel olan beyaz bileşenlerin 9 × 9 pencerede
   yoğunluğu en az 0.3 ise o hücreler boyanır (bir piksel genişletilerek,
   aradaki tarama çizgileri de kapanır). Tarama bölgesi sayfanın 0.008'inden
   azsa boyanmaz. İlk sürüm bölgenin kendisini boyuyordu, boyama duvarın
   dışına taşıyordu.
3. Çift çizgi: yukarıdaki kanal kuralı.

Stil kararı 24 planın 24'ünde doğru: image 13 taralı, p 3 ve GT0602 çift
çizgi, sayi 7 dolu (dokunulmuyor). Mürekkebin duvarla örtüşmesi image001'de
0.218'den 0.614'e, image021'de 0.225'ten 0.686'ya, p1'de 0.205'ten 0.527'ye.
Yeni boyanan piksellerin %87-100'ü duvarda.

**Stil adımıyla:**

| kip | grup | n | duvar IoU | kapı | pencere | oda | kenar |
|---|---|---|---|---|---|---|---|
| kahin | image | 13 | 0.650 | 0.000 | 0.014 | 0.351 | 0.000 |
| kahin | p | 3 | 0.684 | 0.875 | 0.235 | 0.429 | 0.000 |
| a4 | image | 13 | 0.747 | 0.000 | 0.107 | 0.448 | 0.000 |
| a4 | p | 3 | 0.826 | 0.970 | 0.636 | 0.750 | 0.273 |
| a4 | I-II içi boş | 1 | 0.247 | 0.800 | 0.000 | 0.727 | 0.000 |
| a4_katman | image | 13 | 0.732 | 0.000 | 0.065 | 0.418 | 0.000 |
| a4_katman | p | 3 | 0.784 | 0.875 | 0.444 | 0.516 | 0.105 |

- **Ölçek katmanı boyanan planlarda kötüleştiriyor.** image'da kapı
  bulunamadığı için karar duvardan, doldurulan duvar ince görünüyor, 13
  planın 8'inde sayfa 1.95 kat büyütülüyor (süre ortancası 12'den 40 s'ye).
  p'de kapılar
  CVC-FP'nin 1.6 katı, sayfa 0.58-0.68 kata küçültülüyor, p3'te doğru oda
  8'den 4'e iniyor. `kahin` de `a4`'ten kötü: küçültmede pencerenin ince
  çizgileri kayboluyor. Bu yüzden uygulamada boyanan planda ölçek katmanı
  atlanıyor, tarama kipinde sayfa A4 boyutuna getiriliyor. Dayanak 16 plan.
- **Taralı planlarda kapı hiç bulunmuyor.** image grubunda kapı kasası
  ince çift çizgili küçük bir parça (kenarı ince olduğu için doldurulmuyor),
  kapı kanadı çizgi değil ince bir dikdörtgen. Kapı yayı ikilemeden sağ
  çıkıyor ama boşluk yaydan geniş görünüyor.
- **Uygulama ayarıyla, tarama kipi** (boyandıysa `a4`, değilse
  `a4_katman`), 24 plan: duvar IoU 0.130'dan 0.574'e, kapı 0.286'dan
  0.369'a, pencere 0.049'dan 0.100'e, oda 0.197'den 0.459'a, kenar
  0.053'ten 0.076'ya. sayi birebir aynı.

**Bozmama kontrolü.** Stil kapısı 62 dolu geliştirme planında (özgün), 10
planın 40 derecelik sentetik fotoğraf sayfasında, örnek evin taramasında ve
üç fotoğrafında, eşyalı planın taramasında ve elle köşe sayfasında "dolu"
dedi (kalın mürekkep payı en az 0.0163). Dolu planda fonksiyon girdinin
kendisini döndürüyor, akışa aynı görüntü gidiyor. Kapının süresi 0.01 s.

**Fotoğraf** (`foto` kipi, 25 derece, otomatik köşe, uygulamadaki
`fotograftan_coz`, ölçek katmanı açık). İlk sürümde stil adımı fotoğrafta
taralı planı tanımadı: 13 planın 8'i dolu, 5'i çift çizgi sanıldı, duvar
IoU 0.046. Sık tarama (A4'te 2-3 piksel aralık) bulanıklık ve JPEG ile açık
gri bir şeride dönüyor (kâğıt 251, şerit 215-230). Otsu onu mürekkep sayıyor
(eşik 214-233), fotoğraf ikilemesi (kâğıt-50, 201) kâğıt sayıyor, akış
duvarı görmüyor. Eklenen adım (`stil.acik_seritler`): Otsu eşiği
kâğıt-50'nin üstündeyse kalın (9 piksellik açma) ve dar (en çok 60 piksel)
koyu şeritlerin açık kısmı boyanır. Şerit iki eşikle aranır (Otsu+2 ve
kâğıt-25), sonuç eşiğe çok duyarlı: Otsu'nun "≤ eşik"i yerine "< eşik"
almak image007'de duvarın mürekkep payını 0.80'den 0.70'e düşürdü.

- Dolu planlarda Otsu eşiği 151-157, kâğıt-50 201: adım hiçbir şey yapmıyor.
  62 dolu planın 20 ve 40 derecelik fotoğraflarında 124 sayfanın hiçbirine
  dokunulmadı (`results/stil/dolu_foto_kontrol.txt`).
- Taralı fotoğraflarda duvarın mürekkep payı 0.11-0.37'den 0.31-0.97'ye
  (ortanca yaklaşık 0.67), boyananın %79-94'ü duvarda.

| grup | n | stil adımı | duvar IoU | kapı | pencere | oda | kenar |
|---|---|---|---|---|---|---|---|
| image | 13 | yok | 0.052 | 0.000 | 0.000 | 0.040 | 0.000 |
| image | 13 | var | 0.314 | 0.000 | 0.000 | 0.264 | 0.000 |
| p | 3 | yok | 0.009 | 0.000 | 0.000 | 0.000 | 0.000 |
| p | 3 | var | 0.766 | 0.941 | 0.071 | 0.340 | 0.160 |
| hepsi | 24 | yok | 0.098 | 0.177 | 0.005 | 0.187 | 0.059 |
| hepsi | 24 | var | 0.334 | 0.267 | 0.009 | 0.317 | 0.072 |

- image'da sonuç ikiye bölünüyor: 5 planda duvar IoU 0.50-0.60 (doğru oda
  3-9), 2 planda 0.28-0.33, 6 planda 0.06-0.18. Fotoğrafta stil 12
  planda taralı, 1 planda çift çizgi.
- p'de fotoğraf taramadan kötü (oda 0.340 ile 0.750, pencere 0.071 ile
  0.636): bulanıklık pencerenin ince çizgilerini siliyor.
- GT0602 fotoğrafta "bilinmiyor" (kanal bulunamadı), sonuç stil adımı
  olmadan aynı.
- sayi birebir aynı (dolu).

**Sınırlar:** fotoğraflar sentetik. Gerçek telefon fotoğrafında taramanın
çözülüp çözülmeyeceği kamera çözünürlüğüne ve uzaklığa bağlı (A4'te 0.2-0.3
mm aralık), ölçülmedi. Kurallar 16 planla seçildi (taralının hepsi image
grubu), test bölümünde ölçülmedi. Renkli dolgulu planla birlikte
denenmedi.

## §23 Gerçek dünyadan planlar: Wikimedia Commons, 15 plan (2026-11-30)

Soru: hoca internetten rastgele bir plan basıp getirirse ne olur? Önceki
bütün ölçümler CVC-FP'den (tek veri seti, çoğu aynı tarzda). Wikimedia
Commons'tan (açık lisanslı) 16 plan indirildi, biri 145 piksel genişliğinde
olduğu için çıkarıldı. Görseller depoya girmez (`data/raw/gercek/commons/`,
kaynak ve lisans `manifest.json`'da). Seçim küçük önizlemelere bakılarak,
tarz çeşitliliği için yapıldı. Commons'taki ev planlarının çoğu tarihi
çizim, modern internet planı az.

Her görsel A4 sayfaya sığdırıldı (100 piksel kenar). İki kip: A4 tarama ve
25 derece sentetik fotoğraf (otomatik köşe). Uygulama varsayılanları
(ölçek ve stil açık). Cevap yok: değerlendirme sonuç görüntüsüne bakarak,
kapı ve oda için kaba elle sayımla. Karar: **iyi** (duvar doğru, odaların
ve kapıların çoğu bulunuyor, az yanlış), **kısmi** (duvar doğru ama
odaların ya da kapıların önemli bir kısmı eksik ya da çok yanlış var),
**başarısız** (kullanılabilir çıktı yok ya da yanlış baskın).

| | kaynak (Commons dosyası) | tarz | elle: kapı, oda | tarama: kapı, pencere, oda | karar | fotoğraf: kapı, pencere, oda | karar |
|---|---|---|---|---|---|---|---|
| c01 | 1930s state house | dolu, eski, 512 piksel | ~10, ~11 | 14, 8, 23 | kısmi | 13, 40, 50 | başarısız |
| c02 | 2 bhk Bungalow floor plan | renkli, eşyalı, modern | 7, 10 | 6, 7, 9 | iyi | 8, 9, 10 | iyi |
| c03 | 30BY35 home plan | ince çift çizgi (CAD) | 9, 10 | 0, 0, 0 | başarısız | 0, 0, 0 | başarısız |
| c04 | 3d home drawings | renkli bloklar, kapı yazılı kutu | 13, 12 | 0, 5, 7 | başarısız | 0, 19, 55 | kısmi |
| c05 | A Divided Apartment | dolu, renkli eşya, 1024 piksel | ~14, ~18 | 0, 13, 25 | kısmi | 12, 17, 26 | kısmi |
| c06 | Abbas kaynaan is alider calan | ince çift çizgi, 587 piksel | 3, 6 | 1, 6, 36 | kısmi | 0, 1, 0 | başarısız |
| c07 | BALLARAT Waller Estate | dolu, modern | ~12, 11 | 9, 10, 9 | iyi | 10, 11, 12 | iyi |
| c08 | Beverley Hills Apartment 21-63 | dolu, modern | ~5, ~6 | 1, 10, 5 | kısmi | 0, 9, 5 | kısmi |
| c09 | Beverley Hills Apartment 8-61 | dolu, modern | 3, ~8 | 2, 7, 3 | başarısız | 2, 6, 5 | başarısız |
| c11 | Bünker 1902, Winkler Haus | kalın duvar, eski baskı | açıklık, 5 | 0, 11, 4 | kısmi | 4, 33, 41 | başarısız |
| c12 | Chatsworth | açık gri duvar, tarihi | açıklık, ~20 | 2, 24, 18 | kısmi | 0, 3, 31 | kısmi |
| c13 | Chodowiecki Basedow Tafel 35 | taralı duvar, üstte cephe | açıklık, ~10 | 25, 130, 30 | kısmi | 40, 103, 33 | kısmi |
| c14 | Clifford O. Reid, S Type House | karmaşık renkli CAD | sayılmadı | 28, 21, 9 | başarısız | 10, 18, 8 | başarısız |
| c15 | Cottage houses (1899) | dolu, eski, çatı taraması | açıklık, ~9 | 9, 17, 17 | kısmi | 30, 36, 49 | başarısız |
| c16 | Orman-Tekke, Beçin | tuğla desenli duvar | açıklık, ~18 | 169, 144, 67 | başarısız | ölçülmedi | |

"Açıklık": kapı yay olarak çizilmemiş, duvarda boşluk. Toplam: taramada 2
iyi, 8 kısmi, 5 başarısız. Fotoğrafta 2 iyi, 5 kısmi, 7 başarısız (c16
hariç).

**İyi çalışan:** dolu siyah duvarlı, kapıları yayla çizilmiş modern planlar
(c02, c07), renkli ve eşyalı olsa da. CVC-FP'nin çizim geleneği.

**Hata türleri** (sıklık sırasıyla):

1. **Kapı yay olarak çizilmemiş:** açıklık, yazılı kutu ya da harf (c04,
   c11, c12, c13, c15, c16). Akış kapıyı yaydan buluyor, bu planlarda oda
   grafı bağlantısız.
2. **Oda ince pencere çizgisinden dışarı sızıyor:** c08 (yatak odası), c09
   (salon, oturma, yemek), c07 (salon). Modern planlarda pencere duvar
   boşluğunda ince çift çizgi. Eğik cumba pencerelerini pencere bulucu
   tanımıyor, boşluk kapanmıyor.
3. **İnce çizgili CAD** (1-2 piksel çift çizgi): c03 iki kipte, c06
   fotoğrafta. Stil kuralı kalın kenar istiyor (tablo ve merdiveni ayırmak
   için, §22).
4. **Fotoğrafta küçük ve eski görseller bozuluyor:** c01, c06, c11, c15.
   Görsel 3-6 kat büyütülüp bulanıklaşınca, eski baskılarda yarım ton
   dokusu gürültüye dönüyor.
5. **Koyu renkli dolgu taramada duvar sanılıyor:** c04. Fotoğrafta kâğıda
   göre eşik bunu önlüyor.
6. **Plan dışı çizim** (cephe, ağaç, araba, çatı taraması) sahte kapı ve
   pencere üretiyor: c13, c14, c15.
7. **Süre:** c16 taramada 441 s (tuğla çizgileri ince duvar sanılıp sayfa 2
   kat büyütülüyor, 67 oda, 169 kapı). c13 93 s, c11 fotoğrafta 76 s, c04
   fotoğrafta 68 s. Arayüzde süre sınırı yok, demoda sayfa donuk kalır.

**Sınırlar:** tek kişinin bakışla kararı, cevap yok, sayılar kaba. Seçim
Commons'ta bulunanla sınırlı, çoğu tarihi. Fotoğraflar sentetik.

**Demo güvenliği (eklendi, K-012 ek 2).** Arayüzde çözüm ayrı bir süreçte,
en çok 90 s (`arayuz.zamanli_coz`). Aşılırsa süreç durdurulur, kullanıcıya
plan tarzının desteklenmediği söylenir. Şüpheli sonuçta uyarı
(`arayuz.uyarilar`): hiç oda yok, oda var ama kapı yok, oda 30'dan, kapı
25'ten, pencere 40'tan fazla. Eşikler geliştirmenin 62 dolu planında
bulunan en çok sayıların (kapı 18, pencere 15, oda 17) üstünde. Bu setin
sayılarına uygulanınca (ölçüm değil, kuralın kâğıt üstünde uygulanması):
"iyi" çıkan 4 sonucun hiçbirinde uyarı yok. Taramada "başarısız" 5 planın
4'ünde, fotoğrafta 7'sinin 5'inde uyarı var. Kaçanlar c09 (odalar dışarı
sızıyor, sayılar olağan) ve c14 fotoğrafta.

## §24 Pencere çubuğu ve geçiş kenarı (2026-11-30)

§23'ün en sık iki hatası: oda tanınmayan pencereden dışarı sızıyor,
kapısı yay olarak çizilmemiş planda graf bağlantısız (kararlar K-009 ek).

**Pencere çubuğu.** Teşhis (c09): salonun çevresinin büyük kısmı ince çift
çizgili cumba penceresi. Pencere bulucu uzun (sol duvarda 535 piksel, geniş
boşluk aralığı 150-450) ve kısa köşe parçaları arasındaki pencereleri
tanımıyor. Boşluk kapanmayınca salon, ayak izinin (301 piksellik kapama)
cumbanın dışında kalan içbükey kısmına akıyor. Birleşen bölgenin çevresinin
%80'inden azı duvar olduğu için dış sayılıyor (§10'daki kural). Prototipte:

- 15 piksellik kapama pencerenin iki çizgisini birleştirmedi (aralık
  yaklaşık 40, çaprazda 57 piksel). 61 piksel gerekti.
- Duvarın 5 piksel çevresini çıkarmak yetmedi, pencerenin dış çizgisi köşe
  parçasının etrafından dolaşıp yandaki pencereye bağlanıyordu. 13 piksel.
- c02'de başlık yazısı ("GROUND FLOOR PLAN") çubuk oldu, bina ile yazı
  arasında iki sahte oda çıktı. Mürekkep doluluğu ayırmıyor (pencere
  0.13-0.36, yazı 0.31). İçinden çubuk boyunun en az %60'ı kadar bir ince
  çizgi geçme şartı ayırıyor.

| | oda D/F/E | oda F1 | kenar D/F/E | kenar F1 |
|---|---|---|---|---|
| geliştirme, önce | 433/71/169 | 0.783 | 152/189/282 | 0.392 |
| geliştirme, çubukla | 440/73/162 | 0.789 | 154/191/280 | 0.395 |

- 62 planın 8'i değişti: 6'sında oda düzeldi, 2'sinde birer fazla oda, birinde
  doğru kenar 3'ten 1'e. Duvar, kapı ve pencere birebir aynı.
- Sentetik fotoğraf, kâğıda göre ikileme, ilk 20 plan (240 satır, `results/
  foto/foto_deney_kagit_cubuk20.csv`): duvar, kapı, pencere aynı, oda F1
  0.817'den 0.820'ye, kenar 0.489'dan 0.492'ye. Değişen 15 satırın hiçbirinde
  fazla oda artmadı.
- Gerçek dünya (A4 tarama): c09'da oda 3'ten 6'ya (salon, oturma, yemek tek
  oda olarak bulunuyor, plan açık düzen). c01, c02, c05, c07, c08, c11, c15
  aynı.

**Geçiş kenarı.** Geliştirmede kenar ölçüsü değişmiyor (yalnız kapı
kenarları sayılıyor, 62 planda bütün ölçüler çubuklu koşuyla birebir aynı,
`scripts/gecis_deney.py`). 112 geçiş bulundu. 56'sının iki ucu cevaptaki
odalarla eşleşiyor, bunların 17'si cevapta o iki oda arasındaki bir kapı
kenarına denk (kapı yayı bulunamamış, bağlantı geçişle geliyor). Kalan 39
doğrulanamıyor: CVC-FP cevabında kapısız açıklık kenar değil.

Gerçek dünya (A4 tarama, görüntüyle): c02'de 3 geçiş, üçü de gerçek kapısız
açıklık (salon ile merdiven, mutfak ve koridor), graf tamamen bağlı. c15'te
(kapılar boşluk olarak çizilmiş) 14 geçiş, yatak odası ve salon
arasındakiler doğru, merdiven basamakları ayrı oda sanıldığı için oradakiler
gürültü. c12'de 7, c11'de 0.

## §25 İnce çift çizgi yedeği ve gerçek dünya setinde son durum (2026-11-30)

**İnce çift çizgi** (CAD çıktısı, c03 ve c06). Duvar 1-2 piksellik iki
paralel çizgi, aralık c03'te A4'te 37 piksel. Stil adımının kanal kuralı
kalın kenar istiyor (tablo ve merdiveni ayırmak için, §22), bu çizgiler
tablo çizgisi kadar ince. Ağ özelliği denendi (duvar kanalları birbirine
bağlı, kutuları seyrek): c03'te hiç aday kanal yok, c06'da kanallar kolon
kareleriyle bölünmüş dolu dikdörtgenler. Teşhis (c03): duvar uçları kapı
boşluğunda kapatılmamış, kanal odaya açılıyor ve 3.8 milyon piksellik oda
bileşenine karışıyor. Kapalı kanal arayan yöntem burada çalışmaz.

Seçilen (`stil.ince_cift_cizgi`, yalnız yedek): stil adımı başka hiçbir şey
bulamadığında ("bilinmiyor") uzun yatay ve dikey ince çizgiler (80
piksellik açma) ayrılır, aralarındaki dik beyaz koşulardan en sık aralığa
%25 yakın olanlar doldurulur, köşe ve kavşaklar en sık aralık kadar bir
kapamayla kapanır. Boyanan alan sayfanın 0.002'sinden azsa yok sayılır.

- c03: hiçbir şey bulunamıyordu. Şimdi duvarların hepsi ve 4 oda (otopark,
  küçük oda, mutfak ve geri kalanı tek bölge). Kapılar sarı çizilmiş,
  griye çevrilince kâğıda yakın kalıyor ve kayboluyor. Kapı boşlukları da
  kapanmıyor, salon, yatak odaları ve banyo birleşiyor. Taramada ve
  fotoğrafta aynı.
- c06 değişmedi: küçük görsel (587 piksel) A4'e 4 kat büyütülünce çizgiler
  kalınlaşıyor, kapı planı dolu sayıyor, yedeğe sıra gelmiyor.
- Geliştirmenin 24 stil planında taramada etkisi yok (hiçbiri "bilinmiyor"
  değil). Fotoğrafta yalnız image006 değişti (açık şerit boyandıktan sonra
  kalan, yedekle dolduruldu): duvar IoU 0.149'dan 0.295'e, bir fazla oda.
  24 planda duvar 0.334'ten 0.340'a, oda 0.317'den 0.316'ya.

**Gerçek dünya seti, §23'ten bu yana** (güvenlik, pencere çubuğu, geçiş,
ince çift çizgi yedeği). Sayılar değişen planlar, karar görüntüyle:

| | önce: kapı, pencere, oda | sonra: kapı, pencere, oda, geçiş | karar |
|---|---|---|---|
| c02 tarama | 6, 7, 9 | 6, 7, 9, 3 | iyi (3 gerçek açıklık eklendi) |
| c03 tarama | 0, 0, 0 | 0, 0, 4, 2 | başarısız → kısmi |
| c03 fotoğraf | 0, 0, 0 | 0, 0, 4, 2 | başarısız → kısmi |
| c09 tarama | 2, 7, 3 | 2, 7, 6, 2 | başarısız → kısmi |
| c09 fotoğraf | 2, 6, 5 | 2, 6, 8, 4 | başarısız → kısmi |
| c15 tarama | 9, 17, 17 | 9, 17, 17, 14 | kısmi (graf bağlandı) |
| c16 | 441 s | 90 s sınırına takılır (c16 ile denenmedi, sınır testle doğrulandı) | başarısız |

Toplam: taramada 2 iyi, 10 kısmi, 3 başarısız (önce 2, 8, 5). Fotoğrafta 2
iyi, 7 kısmi, 5 başarısız (önce 2, 5, 7, c16 hariç). Çöp çıkan sonuçlarda
(c01, c04, c11, c12, c15 fotoğrafta) geçişler de gürültü (23-48), bu
sonuçlarda arayüz uyarı veriyor.

**Hâlâ açık:** renkli kapı çizgisi griye çevrilince kayboluyor (c03 sarı).
Küçük görseller fotoğrafta gürültüye dönüyor (c01, c06, c11, c15). Plan dışı
çizimler (c13 cephe, c14 ağaç ve araba). Kapı yazılı kutu olarak çizilmiş
plan (c04). Kesin sayı için gerçek dünya setinin elle çizilmiş cevabı yok.

## §26 Renkli plan akışta (2026-11-30)

§19'un 8 geliştirme planı ve aynı sentetik dolgular (yok, pastel, orta,
ahşap). İki kip: tarama (renkli sayfa) ve renkli sentetik fotoğraf (her
kanal `foto_uret` ile aynı tohumla, 25 derece, otomatik köşe).
`scripts/renk_akis_deney.py`, sonuçlar `results/renk/renk_akis.csv`.
Kararlar K-015.

**Son sürüm** (taramada çevredeki dolguya bölme, açık dolguya dokunmama,
çizgi sınıfı yok):

| kip | dolgu | renk adımı | duvar | kapı | pencere | oda | kenar |
|---|---|---|---|---|---|---|---|
| tarama | ahşap | kapalı | 0.124 | 0.000 | 0.613 | 0.000 | 0.000 |
| tarama | ahşap | açık | 0.915 | 0.895 | 0.766 | 0.800 | 0.440 |
| tarama | orta, pastel, yok | kapalı ve açık | 0.915 | 0.895 | 0.766 | 0.800 | 0.440 |
| fotoğraf | ahşap | kapalı | 0.833 | 0.662 | 0.412 | 0.566 | 0.078 |
| fotoğraf | ahşap | açık (sınırsız) | 0.848 | 0.762 | 0.537 | 0.671 | 0.165 |
| fotoğraf | orta | kapalı | 0.865 | 0.887 | 0.667 | 0.800 | 0.603 |
| fotoğraf | orta | açık (sınırsız) | 0.864 | 0.893 | 0.676 | 0.802 | 0.557 |

Taramada ahşap gri planla birebir aynı sonuca çıkıyor, öteki dolgularda
hiçbir şey değişmiyor. Dolgusuz (gri) planda iki kipte de açık ve kapalı
birebir aynı (renkli piksel yok).

**Ara sürümler** (aynı tablo, neden değişti):

1. Renkli pikseli düz kâğıt yapmak, ince renkli çizgiyi mürekkep: taramada
   ahşap 0.820/0.842/0.611 (duvar/kapı/oda) ama orta ton kötüleşti
   (0.868/0.849/0.773), fotoğrafta ahşapta kapı 0.025. Dolgunun üstündeki
   siyah çizginin kenarı (yumuşatma, bulanıklık) dolgunun rengini alıp
   siliniyordu.
2. Çevredeki dolguya bölmek: fotoğrafta ahşapta kapı 0.724'e çıktı ama
   taramada orta ton yine kötü. Teşhis: kötüleşme çizgi sınıfından.
   Sentetik dolgunun çizgiler arasında kalan ince şeritleri çizgi sanılıp
   26 bin piksel sahte mürekkep oldu.
3. Dolguya değen ince parçalar çizgi sayılmadı: taramada her şey düzeldi.
   Fotoğrafta orta ton hâlâ kötü (kapı 0.759). Teşhis: fotoğrafta orta
   tonun doygunluğu 61-77, gürültü dolguyu parçalıyor, parçalar çizgi
   sanıldı (sayfanın %0.44'ü sahte mürekkep).
4. Çizgi için doygunluk 120: fotoğrafta orta ton düzeldi. Ama c03'ün sarı
   kapı yayı (1-2 piksel, doygunluk ortancası 72) yakalanmadı.
5. Çizgi için çevre testi (2 piksellik çevrede doygunluk düşük): c03'te
   yaylar yakalandı ama ölçü ve merdiven çizgileri de mürekkep oldu, stil
   adımı planı çift çizgi sanıp oda sayısı 4'ten 0'a düştü. Çizgi sınıfı
   bırakıldı.

**Renkli gerçek planlar** (A4, taramada açık dolguya dokunmama, fotoğrafta
sınırsız deneme):

| plan | kip | kapalı: kapı, pencere, oda | açık: kapı, pencere, oda |
|---|---|---|---|
| c02 | tarama ve fotoğraf | 6, 7, 9 / 8, 7, 10 | aynı |
| c03 | tarama ve fotoğraf | 0, 0, 4 | aynı |
| c04 | tarama | 0, 5, 11 | 1, 7, 7 |
| c05 | tarama | 0, 14, 25 | 0, 14, 25 |
| c05 | fotoğraf | 12, 21, 26 | 0, 15, 41 |
| c14 | tarama | 28, 16, 7 | 34, 17, 8 |

- c04 taramada (görüntüyle): mutfak, salon ve yatak odaları artık duvar
  sanılmıyor. Yemek odası (doygunluğu düşük koyu gri) ve tuvaletler hâlâ
  duvar, odalar ayrılmıyor (kapılar yazılı kutu).
- c05 fotoğrafta renk adımı kapıları 12'den 0'a düşürdü (renkli mobilya).
  Bu yüzden arayüzde renk adımı yalnız taramada, fotoğrafta kapalı.

**Sınırlar:** dolgu sentetik ve yalnız oda dolgusu. Gerçek renkli plan
5 tane, karar görüntüyle. Az doygun koyu ton ve renkli kapı yayı açık.

## §27 Gerçek telefon fotoğrafı (2026-12-02)

Betik `scripts/gercek_foto_deney.py`, sonuç
`results/gercek_foto/gercek_foto.csv` (düzeltmeden önceki hâli
`gercek_foto_once.csv`). Fotoğraflar depoda yok, masa ve oda görünüyor.

**Girdi.** `foto_baski.py --internet` ile basılan 8 sayfa: P1-P5 CVC-FP
geliştirme planları (her alt gruptan bir tane, §18'deki kuralla), P6 renkli
Commons planı (c02), P7 cumba pencereli daire (c09), P8 eşyalı plan (§21).
Ömer Can her sayfayı masada telefonla 3 kez çekti, 24 fotoğraf. Fotoğraf
2268x4032 dikey. Kâğıdın uzun kenarı fotoğrafta 1924-2202 piksel, sayfa
3508 piksele açılıyor (yaklaşık 1.7 kat büyütme). Kâğıt karenin yüzde
19-32'si (ortanca 26). Buruşturulmuş kâğıt ve telefondan Space denemesi
yok.

**Ölçme yolu.**

1. Kâğıt `kagit_bul` ile otomatik. Elle köşe yok.
2. Fotoğrafın hangi sayfa olduğu düzeltilmiş sayfa basılan 8 PNG ile
   karşılaştırılarak bulunuyor (küçültülmüş mürekkep maskelerinin örtüşmesi,
   dört dönüş). 24 fotoğrafın hepsi beklenen sayfaya düştü, her sayfaya 3.
3. Akış arayüzün varsayılanıyla (`fotograftan_coz`, ölçek ve stil açık).
4. Cevap sayfaya taşınıyor. Kâğıt köşesinden düzeltilen sayfa basılan PNG
   ile birebir örtüşmüyor. Yazıcı sayfayı yatayda 0.992, dikeyde 0.996 kat
   küçültmüş (24 fotoğrafta da aynı). Köşede 25-42 piksel kayma, duvar
   kalınlığından büyük. Cevap doğrudan taşınınca duvar IoU 0.45-0.60 çıktı.
   Bu yüzden PNG düzeltilmiş sayfaya ECC ile hizalanıyor (homografi,
   korelasyon 0.97-1.00) ve cevap o dönüşümle taşınıyor. Hizalama yalnız
   ölçümde, akış onu görmüyor.
5. P1-P5 `plan_puani`. P8 öğe öğe (§21'in elle çıkarılmış 6 kapı ve 9
   pencere merkezi, `baski_bilgi.json` ile sayfaya taşınıyor). P6, P7
   görüntüyle.

Karşılaştırma için P1-P5'in her biri bir kez de basılan PNG'den tarama
olarak (arayüzün tarama varsayılanı) ve sentetik fotoğraftan (20 derece
eğim, kırışıksız ve 4 kırışık, otomatik köşe) aynı akışla çözüldü.

**Kâğıt bulma.** İlk turda 24 fotoğrafın 22'sinde bulundu. Bulunamayan
ikisi P6. Parlaklık yolu üç P6 fotoğrafında da açık renkli masaya sızıyor
(bölge çerçeveye değiyor), iş kenar yoluna kalıyor. Kenar yolunda çizimin
içi kenarla dolu, bileşen yalnız kâğıdın çizimsiz kısmı. Yoğun renkli
P6'da bu karenin yüzde 9'u (kâğıdın kendisi yüzde 24-27). `kagit_bul` en az
yüzde 10 istiyordu (eşik 56 bin piksel, bileşen 48 ve 51 bin). Üçüncü P6
fotoğrafı 59 binle geçmişti. Bileşenin dışbükey zarfı kâğıdın kendisi,
dörtgen doğru çıkıyordu. Düzeltme (K-010 ek 2): iki yol da yüzde 10 ile
bulamazsa yüzde 5 ile bir tur daha. Şimdi 24/24, iki fotoğrafta köşeler
gözle doğru. Eskiden bulunan fotoğraflarda sonuç değişmez, ikinci tur
yalnız ilk turun boş döndüğü yerde çalışır.

**Ölçek katmanı gerçek fotoğrafta yanlış büyütüyordu.** P1-P5 doğru ölçekte
basıldı, çarpan 1.0 olmalı. 15 fotoğrafın 7'sinde 1.11-1.13 çıktı. Duvar
kalınlığından kestirilen ölçek fotoğrafta taramadakinden düşük:

| | n | fotoğraf / tarama kestirim oranı |
|---|---|---|
| gerçek fotoğraf (P1-P5) | 15 | ortanca 0.970, 0.950-0.992 |
| sentetik fotoğraf (geliştirme, dolu duvarlı) | 62 | ortanca 1.001, 0.991-1.026 |

Gerçek fotoğrafta duvar yüzde 3 ince ölçülüyor. Bunun yüzde 0.4-0.8'i
yazıcının küçültmesi. Gerisinin nedenini ayırmadım (bulanıklık ve eşik
olabilir). Sentetik benzetimde bu sapma yok. Kestirim ölü bölgenin alt
sınırının (0.97) hemen altına düşünce sayfa 1.07/0.96 kat büyütülüyor.

Aynı 7 fotoğraf ölçek katmanı kapalıyken:

| 7 fotoğraf | kapı F1 | pencere F1 | oda F1 | kenar F1 |
|---|---|---|---|---|
| katman açık (1.11 kat) | 0.763 | 0.629 | 0.527 | 0.071 |
| katman kapalı | 0.803 | 0.643 | 0.624 | 0.315 |

7 fotoğrafın 6'sında kapalı daha iyi, birinde (P2, 07) biraz kötü.

Düzeltme (K-014 ek 3): fotoğrafta duvar kararının alt sınırı 0.94
(0.97 x 0.97, `olcek.ALT_FOTO`). Kapı kararı ve tarama yolu değişmedi.
Seçim bu 15 fotoğraftaki sapmadan, puandan değil. Sentetik fotoğrafta 62
planın yalnız birinde karar değişiyor (Ic_DE0901, kestirim 0.969):
kırışıksızda kapı 7→6, pencere 4→2, oda 9→8, 4 kırışıkta kapı 6→7, pencere
3→4, oda 7→8. Karışık. Tarama yolunda `olcek_karari` eski alt sınırla
çağrılıyor, testler geçiyor (123).

**Sonuç (P1-P5, toplam F1, duvar toplam IoU):**

| koşul | n | duvar | kapı | pencere | oda | kenar |
|---|---|---|---|---|---|---|
| tarama (basılan PNG) | 5 | 0.900 | 0.900 | 0.832 | 0.804 | 0.453 |
| sentetik fotoğraf, 20 derece | 5 | 0.872 | 0.843 | 0.827 | 0.778 | 0.487 |
| sentetik fotoğraf, 4 kırışık | 5 | 0.865 | 0.776 | 0.742 | 0.717 | 0.429 |
| gerçek fotoğraf, düzeltmeden önce | 15 | 0.832 | 0.817 | 0.703 | 0.659 | 0.299 |
| gerçek fotoğraf | 15 | 0.848 | 0.832 | 0.711 | 0.704 | 0.393 |

Sayfa başına (kapı / pencere / oda doğru):

| sayfa | tarama | fotoğraf 1 | fotoğraf 2 | fotoğraf 3 |
|---|---|---|---|---|
| P1 | 10/10/12 | 9/6/9 | 10/11/12 | 10/9/12 |
| P2 | 7/6/4 | 6/3/4 | 6/5/3 | 6/6/4 |
| P3 | 11/9/8 | 11/7/9 | 11/9/8 | 6/4/5 |
| P4 | 9/7/8 | 9/8/8 | 9/6/7 | 9/6/8 |
| P5 | 8/10/9 | 8/6/8 | 7/7/9 | 7/8/8 |

- Kapı ve oda gerçek fotoğrafta sentetik 20 derecenin biraz altında (kapı
  0.832 ve 0.843, oda 0.704 ve 0.778). Pencere farkı büyük (0.711 ve
  0.827). Pencerenin nedenine bakmadım.
- Aynı sayfanın fotoğrafları arasında fark büyük. P3'ün üçüncü
  fotoğrafında (16) kapı 6/13, diğer ikisinde 11/13. P5'in ilk
  fotoğrafında pencere 6/11. Bu fotoğrafların neden kötü olduğuna
  bakmadım.
- Süre: P1-P5 fotoğrafı başına 7.5-10 s (bu makinede). Düzeltmeden önce
  büyütülen fotoğraflarda 18-24 s.

**P8, eşyalı plan (öğe öğe, 3 fotoğraf):** kapı 5/6 (fazla 0, 1, 0),
pencere 9/9, 8/9, 9/9 (fazla 2, 3, 4). Çarpan 0.65-0.82. Eksik kapı her
seferinde aynı mı bakmadım.

**P6, renkli plan (görüntüyle):** üç fotoğrafta üç ayrı sonuç. Duvar
kestirimi üçünde de 0.97-0.98, kapı ölçeği 1.13, 1.73 ve 1.21. Ayrışma
sınırı 1.25 olduğu için yalnız ikinci fotoğrafta kapıya güveniliyor (çarpan
0.62). O fotoğrafta sonuç iyi: 8 odanın hepsi, 7 kapı (biri fazla), çift
kanatlı giriş kapısı pencere sayılıyor (CVC-FP geleneği, §21). Diğer
ikisinde çarpan 1.0, 19 ve 28 oda: yatak odaları eşya ve dolgu sınırından
bölünüyor, başlık yazısı duvar sanılıyor. Duvarlar üçünde de doğru. Bu
planda kapı ölçeği hangi yayların bulunduğuna göre oynuyor, karar sınırın
iki yanına düşüyor. Açık.

**P7, cumba pencereli daire (görüntüyle):** üç fotoğrafta da çarpan 0.81,
3 kapı. Duvarlar doğru, 3 kapı doğru. Cumbalı salon oda olarak çıkmıyor
(cumbanın ince pencere çizgileri kapanmıyor), yemek ve giriş birleşiyor.
Kısmi, §23'teki tarama sonucuna benzer.

**Sınırlar:** tek telefon, tek masa, tek ışık. Kâğıt düz, buruşturulmuş
fotoğraf yok. Sayfa başına 3 fotoğraf. ALT_FOTO aynı 15 fotoğraftan
seçildi, başka fotoğrafla sınanmadı.

## §28 Buruşuk ve katlanmış kâğıt, gerçek fotoğraf (2026-12-02)

Betik `scripts/gercek_foto_deney.py`, yeni seçenekler `--kimlik`, `--esnek`,
`--referanssiz`, `--cikti`, `--kose-ayrisma`. Sonuç
`results/gercek_foto/gercek_foto_burusuk.csv` (son hâl). Eski `kagit_bul` ile
`gercek_foto_burusuk_once.csv`, ayrışma eşiği 15 ile
`gercek_foto_burusuk_e15.csv`. Fotoğraflar depoda yok.

**Girdi.** Ömer Can P1 ve P8 sayfalarını buruşturup açtı ve §27'deki masada
telefonla çekti. 8 fotoğraf. Telefon HEIC kaydediyor, ölçüm için JPG'ye
çevrildi (pillow-heif, kalite 95, depo dışında). 2268x4032.

| fotoğraf | sayfa | kâğıt |
|---|---|---|
| 224623, 224630 | P1 | buruşuk |
| 224640 | P1 | buruşuk, karenin üstünde ikinci bir buruşuk kâğıt |
| 224655, 224658 | P8 | buruşuk |
| 224703, 224710, 224719 | P8 | ortadan katlanmış, üst ve alt kenar katta bükük |

**Ölçme yolu, §27'den iki fark.**

1. Kimlik elle. Mürekkep örtüşmesi katlanmış P8'leri önce P6, köşeler
   düzelince P1 sandı (örtüşme 0.08-0.10). Sayfanın altındaki etiket (P1
   IIa_AP3401, P8 esyali) fotoğrafta okunuyor.
2. Cevap homografiye ek olarak optik akışla taşınıyor (`--esnek`). Buruşuk
   kâğıt tek düzlem değil, ECC homografisi sayfayı ancak kısmen hizalıyor.
   Kalan yerel kayma 0.25 küçültülmüş, bulanık mürekkep görüntülerinde DIS
   akışıyla bulunuyor ve akış yumuşatılıyor. Korelasyon homografiyle
   0.39-0.78, akışla 0.93-0.97. Akışın 95. yüzdeliği 79-278 piksel (300 dpi
   sayfada 7-24 mm). Akışsız ilk ölçümde buruşuk P1'in iki fotoğrafında kapı
   3/12 ve 0/12, duvar IoU 0.31 ve 0.27 çıkmıştı. Akışla aynı çıktı 9/12 ve
   7/12, duvar 0.69 ve 0.69. Fark ölçüm hatasıydı. Akış yalnız ölçümde.

**Kâğıt bulma.** Eski `kagit_bul` 8 fotoğrafın birinde kâğıdı bulamadı
(224623, kenar yolunda kâğıt kenarı boşluklu). Birinde masanın açık bir
şeridini kâğıda kattı (224658, Otsu bileşeni L biçimli). Katlanmış üçünde ve
224655'te sol üst köşe 220-360 piksel aşağıdaydı. Bu dördünde kâğıt bölgesi
doğruydu, hata dörtgendeydi. `_dortgen` her kenara, kenara 3 pikselden yakın
kontur noktalarıyla doğru uyduruyor. Bükük kenarda bu noktalar kenarın
yalnız bir yarısından geliyor. Doğru o yarının eğimine gidiyor ve köşe
kesişimle aşağı kayıyor. Küçük görüntüde zarf köşesiyle doğru kesişimi
arasındaki fark düz 24 fotoğrafta en çok 3.3 piksel, bu dördünde 50-89.

Düzeltme (K-010 ek 3):

- Katılık süzgeci. Dolu dış kontur / dışbükey zarf düz kâğıtta 0.987-0.995,
  buruşukta 0.886-0.964, masaya sızmış Otsu bileşeninde 0.787. Eşik 0.85.
- Yerel köşe. Her köşe köşeye yakın iki kenar parçasından da bulunuyor.
  Komşu kenar kıvrıksa ve iki köşe 60 pikselden çok ayrışıyorsa yerel olan
  alınıyor. Kıvrıklık: kenar noktalarının bütün kenar doğrusuna dik
  uzaklığının 80. yüzdeliği (düz gerçek fotoğrafta en çok 3.3, bükük kenarda
  9-20, eşik 6) ya da örneklerin yarısından çoğunda basamak olmaması.
- Kalın kenarla son tur (Canny kalınlaştırma 9x9, bileşen 2 piksel geri
  büyütülüyor).

Şimdi 8 fotoğrafın 8'inde kâğıt bulunuyor, köşeler gözle kâğıdın
köşesinde. Düz 24 gerçek fotoğrafta köşeler eski kodla bit bit aynı.
Geliştirme bölümünün 86 planının §18'deki 5 koşulla sentetik fotoğrafında
(430 fotoğraf) ve arayüzün 10 örnek evinde de aynı. Yalnız ayrışma eşiğiyle
ilk denemede bir sentetik fotoğrafta (IIa_SR1102, 20 derece) arka plandaki
ışık bandı yerel parçayı çekmiş, düz kenarda köşe 62 piksel kaymıştı.
Kıvrıklık koşulu bunun için.

**Ayrışma eşiği: 15 mi 60 mı.** 15'te hafif buruşuk P1'in köşeleri de yerel
yönteme geçiyor.

| | P1 kapı F1 | P1 pencere F1 | P1 oda F1 | P1 duvar IoU | P8 kapı | P8 pencere |
|---|---|---|---|---|---|---|
| eşik 15 | 0.677 | 0.419 | 0.776 | 0.570 | 16/30 +18 | 36/45 +101 |
| eşik 60 | 0.758 | 0.610 | 0.829 | 0.644 | 12/30 +21 | 36/45 +152 |

P1'de seçimin değiştiği iki fotoğrafın ikisinde de 60 iyi (kapı 7→9 ve
6→7, pencere 3→6 ve 6→9, duvar 0.56→0.69 ve 0.57→0.69). P8'de 15 iyi
görünüyor ama farkın çoğu ölçek kararından. 224655'te köşelerden biri 18
piksel değişince çarpan 0.85'ten 1.43'e atlıyor, kapı 4/6'dan 1/6'ya
iniyor. P8'in ölçek kararı köşeye bu kadar duyarlıyken bu fark eşiği
ayırt etmiyor. 60 seçildi, hafif buruşuk kâğıtta eski yöntem kalıyor.
Seçim ve ölçüm aynı 8 fotoğraf, ayrı bir buruşuk test kümesi yok.

**Sonuç, P1 (kapı / pencere / oda doğru, 12'şer, + fazla, sonra duvar IoU):**

| fotoğraf | eski kod | son hâl |
|---|---|---|
| 224623 | kâğıt yok | 9 +2 / 10 +7 / 12 +4, 0.57 |
| 224630 | 9 +1 / 6 +10 / 11 +2, 0.69 | aynı |
| 224640 | 7 +2 / 9 +4 / 11 +6, 0.69 | aynı |

| P1 | n | kapı F1 | pencere F1 | oda F1 | duvar IoU |
|---|---|---|---|---|---|
| düz fotoğraf (§27, homografiyle) | 3 | 0.853 | 0.765 | 0.892 | 0.830 |
| buruşuk, son hâl (akışla) | 3 | 0.758 | 0.610 | 0.829 | 0.644 |

**Sonuç, P8 (öğe öğe, kapı /6 ve pencere /9, + fazla):**

| fotoğraf | eski kod | son hâl | çarpan | süre |
|---|---|---|---|---|
| 224655 buruşuk | 0 +2 / 7 +26 | 1 +3 / 6 +51 | 1.43 | 118 s |
| 224658 buruşuk | kâğıt yanlış | 2 +6 / 9 +30 | 1.00 | 28 s |
| 224703 katlanmış | 1 +3 / 7 +9 | 3 +5 / 8 +39 | 1.00 | 28 s |
| 224710 katlanmış | 0 +2 / 3 +16 | 3 +4 / 7 +15 | 0.88 | 42 s |
| 224719 katlanmış | 0 +5 / 6 +28 | 3 +3 / 6 +17 | 0.86 | 47 s |
| düz, §27 (3 fotoğraf) | | 5/6, 8-9/9, fazla 0-4 | 0.65-0.82 | 13-21 s |

- Buruşuk P1 düz fotoğrafın altında ama kullanılır. Oda 11-12/12, kapı
  7-9/12. Duvar IoU'nun bir kısmı ölçümden olabilir: akışla hizalama bile
  ince duvarda birkaç piksel kayıyor. Düz fotoğrafları akışla ölçmedim,
  karşılaştırma tam aynı terazide değil.
- P8 kötü. Kapı 1-3/6 (düzde 5/6), fazla pencere 15-51 (düzde 2-4). İki
  neden görünüyor. Birincisi ölçek: düz P8'de çarpanı kapı yarıçapı
  belirliyor (0.65-0.82). Buruşukta kapı yayları kırışıkla bölünüyor, kapı
  ölçeği bulunamıyor ya da değişiyor, çarpan 0.86-1.43. İkincisi kırışık
  izleri: ince koyu çizgiler duvar yanında pencere sayılıyor. Katlanmış
  sayfada bükük kenar içeri girdiği için düzeltilmiş sayfanın üstünde bir
  masa şeridi kalıyor, orada da kapı ve pencere çıkıyor. Üçü de açık.
- Kâğıdın içindeki bükülme tek homografiyle düzelmiyor. Akışın 95.
  yüzdeliği 79-278 piksel, yani akışın gördüğü sayfa da o kadar bükük.

**HEIC.** Telefon fotoğrafı HEIC kaydediyor. Arayüzün `foto_oku`'su (PIL)
HEIC açamıyordu (denendi, UnidentifiedImageError). Telefondan Space'e HEIC
dosyası yüklenince açılmazdı. Düzeltme: `arayuz` grubuna pi-heif (yalnız
çözücü, BSD-3, içindeki libheif LGPL), `arayuz.heif_tanit` onu PIL'e
tanıtıyor. Gradio yüklenen görüntüyü PIL ile açtığı için arayüz kurulurken
de çağrılıyor. 224623'ün HEIC'i `foto_oku` ile açıldı, aynı fotoğrafın JPG
çevirisiyle boyut ve yön aynı, ortalama fark 0.9 gri seviye (JPG
sıkıştırması). Gradio'nun ön işlemesinden de geçti. Tarayıcı HEIC
önizlemesini gösteremeyebilir, kâğıt köşeleri sekmesi sunucuda çizildiği
için görünür. Telefondan denenmedi.

**Sınırlar:** 8 fotoğraf, 2 sayfa, tek masa. Eşikler (katılık 0.85,
kıvrıklık 6 px, ayrışma 60 px) bu 8 fotoğraftan ve §27'nin 24 düz
fotoğrafından seçildi.

## §29 Arayüz kamerası: aynalama ve çözünürlük (2026-12-08)

**Ne oldu.** Space'te kamera kutusuyla telefondan çekilen P1 ters (aynalı)
geldi. Sonuç 18 oda, 0 kapı, 18 geçişti. Aynı sayfa yüklenen fotoğrafla 13
oda ve 11 kapı bağlantısı veriyordu.

**Aynalama bizim ayarımızdı.** Gradio 5.50'de `gr.Image` kamerası
varsayılanda aynalıyor (`WebcamOptions.mirror=True`). Ön yüz kodunda
aynalama yalnız önizlemede kalmıyor, çekilen kare de ters çiziliyor
(tuvalde `scale(-1,1)`). Sunucuya giden görüntü yani gerçekten ters.
Varsayılan istek de ideal 1920x1440, hangi kameranın açılacağı
belirtilmiyor.

**Hangisi bozdu?** Taranma-21 (P1, 2268x4032) arayüzün zinciriyle
(`foto_oku`, `coz`, ölçek ve stil açık) altı biçimde çözüldü. Yalnız sayım,
referansla eşleştirme yapılmadı. Referans 12 kapı, 12 pencere, 12 oda.

| girdi | boyut | kapı | pencere | oda | kapı bağlantısı | geçiş |
|---|---|---|---|---|---|---|
| tam | 2268x4032 | 11 | 15 | 13 | 10 | 3 |
| aynalı | 2268x4032 | 11 | 14 | 13 | 11 | 3 |
| uzun kenar 1920 | 1080x1920 | 11 | 12 | 16 | 11 | 4 |
| aynalı, 1920 | 1080x1920 | 10 | 12 | 12 | 6 | 4 |
| uzun kenar 1280 | 720x1280 | 4 | 6 | 14 | 2 | 8 |
| uzun kenar 640 | 360x640 | 0 | 0 | 14 | 0 | 14 |

- Asıl neden çözünürlük. 640'ta kapı ve pencere sıfır, geçiş 14. Bu
  kameradan gelen sonuca (0 kapı, 18 geçiş) benziyor. 1280'de kapı 4'e
  iniyor, 1920'de tam boyla aynı.
- Aynalama tam boyda sonucu değiştirmedi. 1920'de aynalı hâlde kapı
  bağlantısı 11'den 6'ya düştü. Tek fotoğraf, ama sınırdaki çözünürlükte
  akışın aynaya karşı tam simetrik olmadığını gösteriyor.
- Kameranın o çekimde hangi çözünürlükte açıldığını bilmiyorum. Ekran
  görüntüsünden ölçülemedi. Kamera karesinin bulanıklığı, sıkıştırması ve
  odağı da bu deneyde yok. Yalnız küçültme ve ayna denendi.

**Düzeltme.** `arayuz.uygulama` kamerayı `mirror=False` ile kuruyor.
İstek `facingMode: environment` ve ideal 3840x2880. Hepsi "ideal", yani
arka kamerası ya da o çözünürlüğü olmayan cihazda hata vermez, eldeki en
yakın kamera açılır. Test kurulan arayüzde ayarın durduğunu doğruluyor.
Telefonda arka kameranın açıldığı ve hangi çözünürlüğün geldiği
denenmedi.

**Öneri.** Kamera kutusu tarayıcıdan video karesi alıyor. Telefonun
kendi kamerasıyla çekilen fotoğraf tam çözünürlükte ve odaklı geliyor.
Kâğıt için yükle düğmesi, oradan da telefonun kamera seçeneği daha
güvenli.

## §30 Bulanık fotoğrafta kopan ince çizgi: histerezis denendi, alınmadı (2026-12-08)

**Soru.** §27'nin iki açığı. Aynı sayfanın fotoğrafları arasında büyük
fark var (P3'te kapı 11, 11, 6). Gerçek fotoğrafta pencere F1 0.711,
taramada 0.832.

**Bulgu.** Pencere farkı kaçan pencereden geliyor, fazladan değil. Gerçek
fotoğrafta eksik pencere 5-7'ye çıkıyor, taramada 1-4. Fotoğraflar arası
farkı iki fotoğraf belirliyor: P3-16 ve P1-18. İkisi de altı fotoğrafın en
bulanıkları ve mürekkebi en açık olanları (düzeltilmiş sayfa, Laplace
varyansı ve mürekkebin 3. yüzdeliği):

| fotoğraf | netlik | mürekkep p3 | kapı | oda |
|---|---|---|---|---|
| P3-16 | 36 | 137 | 6 | 8 |
| P3-14 | 55 | 108 | 11 | 12 |
| P3-03 | 65 | 101 | 11 | 12 |
| P1-18 | 35 | 115 | 10 | 11 |
| P1-23 | 62 | 90 | 11 | 14 |
| P1-21 | 121 | 53 | 11 | 13 |

İkilenmiş sayfada P3-16'nın üst sıradaki kapı yayları kesik kesik. P3-14'te
aynı yaylar tam. `foto_ikile` kâğıttan 50 gri seviye koyu pikseli mürekkep
sayıyor. Bulanık yayın bazı yerleri bu eşiğin altında kalıyor. Kapı
bulunmayınca oda koridorla birleşiyor (P3-16'da eksik oda 7).

**Sabit eşiği düşürmek.** Eşik 30'da P3-16'da kapı 6'dan 8'e, oda 8'den
13'e çıkıyor. Ama P3-14'te oda 15'e, P1-18'de kapı 5'e gidiyor. Düşük
eşik ince çizgiyi bulanık genişliğiyle alıyor, çizgiler ince duvar gibi
odaları bölüyor. Kalın mürekkebin kontrastı (182-214) iyi ve kötü
fotoğrafı ayırmıyor, eşiği ona bağlamak da işe yaramaz.

**Histerezis.** Canny'nin çift eşiği gibi. Kâğıttan `zayif` gri seviye koyu
olan bir bileşen, 50 eşiğini geçen mürekkebe dokunuyorsa mürekkep. Güçlü
mürekkebin 1 piksellik çevresi eklenmiyor, çizgiler kalınlaşmasın.
Eklenen parçaya komşu çevre pikseli geri alınıyor, yoksa çizgi güçlü
ucuyla birleştiği yerde kopuyordu. `foto_ikile(zayif=..., pay=...)`,
`gercek_foto_deney.py --zayif --pay`. Önce mevcut kodla koşu tekrarlandı,
`gercek_foto.csv` süre dışında birebir çıktı.

| F1 | kapı | pencere | oda | kenar | duvar IoU |
|---|---|---|---|---|---|
| gerçek P1-P5, mevcut (15) | 0.832 | 0.711 | 0.704 | 0.393 | 0.849 |
| gerçek P1-P5, zayıf 30 | 0.832 | 0.781 | 0.722 | 0.351 | 0.848 |
| gerçek P1-P5, zayıf 25 | 0.788 | 0.722 | 0.659 | 0.273 | 0.845 |
| sentetik, mevcut (10) | 0.810 | 0.786 | 0.748 | 0.459 | 0.870 |
| sentetik, zayıf 30 | 0.816 | 0.782 | 0.732 | 0.408 | 0.868 |

Tarama satırları üç koşuda da birebir aynı (tarama `foto_ikile`'den
geçmiyor). Zayıf 30'da P3-16 düzeldi (kapı 6'dan 10'a, pencere 4'ten 10'a,
oda 5'ten 8'e). Gerçek fotoğrafta pencere 0.07 arttı. Ama:

- P6 (renkli plan). Açık renkli dolgu duvara bağlı olduğu için mürekkep
  oldu. Kapı, pencere, oda sayısı 7/12/19'dan 8/25/22'ye, 7/7/8'den
  18/30/24'e, 7/21/28'den 12/28/23'e. İkinci fotoğrafta ölçek kararı da
  ×0.62'den ×1.00'e kaydı.
- Buruşuk P8. Kırışık izleri duvara bağlanıyor. Beş fotoğrafta fazla
  pencere 51/30/39/15/17'den 59/63/61/30/60'a, fazla kapı 3/6/5/4/3'ten
  9/11/26/10/20'ye çıktı.
- Kenar düştü (0.393'ten 0.351'e). P3-03'te 7'den 0'a. Kenar daha önce de
  oynaktı (§27), ama düşüş tek yönlü değil, P3-14'te 0'dan 7'ye çıktı.

**Köprü sürümü.** Yalnız ince (kalınlık 3 piksel ve altı), kısa (alan 400
ya da 1000 piksel ve altı) ve güçlü mürekkebe iki ayrı yerden değen
parça eklendi. Dolgu geniş, kırışık izi uzun diye elensin istendi. Sayımla
11 zor fotoğrafta denendi. P3-16'da kapı 6'da kaldı. Kopuk yay parçaları
duvar ağına bağlı, aradaki boşluk iki ayrı yere değmiyor. P6'da ölçek
kararı yine kaydı (×0.62'den ×0.85'e), buruşuk 224703'te kapı 8'den 14'e
çıktı.

**Bulanıklık uyarısı.** Sonuç değişmeden arayüz "fotoğraf bulanık" diye
uyarabilir miydi? Netlik ölçüsü sonucu öngörmüyor. P8-06 en düşük
netliklerden (mürekkep çevresinde 258), sonucu iyi (kapı 5/6, pencere
9/9). P2-01'in netliği en düşük (sayfada 22), sonucu aynı sayfanın öteki
fotoğraflarıyla aynı. Sentetik sayfalar başka aralıkta (70-350), ölçü
çizimin yoğunluğuna da bağlı.

**Karar.** Varsayılan değişmedi. Histerezis deney seçeneği olarak kaldı.
Açık: bulanık fotoğrafta ince çizgi kopuyor, bu fotoğraflar arası farkın
ve pencere farkının bir kısmının nedeni. Kullanıcıya öneri net fotoğraf.
Sonuçlar `results/gercek_foto/gercek_foto_h30.csv`, `_h25.csv`,
`gercek_foto_burusuk_h30.csv`.

## §31 Kapı ölçeği fotoğrafta üst çeyrekten (2026-12-10)

**Soru.** K-014 Ek 3'ün açığı. Farklı ölçekte basılmış iki planın (P6 ve
eşyalı P8) fotoğraflarında ölçek kararı tutmuyordu. P6'nın üç fotoğrafının
ikisinde duvar kararı kalıyordu (oda 19 ve 28), buruşuk P8'in bir
fotoğrafında sayfa küçültülecekken ×1.43 büyütüldü.

**Bulgu.** Plan başına kapı ölçeği yarıçapların ortancasından alınıyordu.
Telefonla çekilen sayfada mobilya kavisleri, kopuk yaylar ve çift kanadın
tek yaprağı gerçek kapılardan küçük yarıçapla bulunuyor. Ortanca aşağı
iniyor, kapı ölçeği duvar ölçeğinden 1.25 kat ayrışmıyor ve duvar kararı
kalıyor. Bu iki planın ilk setteki 11 fotoğrafında çarpan ortancayla 0.62
ile 1.43 arasında, yarıçapların üst çeyreğiyle 0.59 ile 0.83 arasında.

**Her yerde üst çeyrek.** Eşyalı planın taramasında karar ×1.18'den
×1.00'a kaydı. Pencere 9/9'dan 8/9'a indi, bir fazla kapı çıktı. Elendi.

**Yalnız fotoğrafta.** `olcek_karari(..., nicelik=KAPI_NICELIK_FOTO)`,
`fotograftan_coz` 0.75 geçiriyor. Taramada ortanca kaldı. Önce iki koşu
karşılaştırıldı. Birebir aynı kalanlar:

- CVC-FP'nin 62 planı altı ölçekte (372 satır), bütün ölçüler ve çarpan.
- Gerçek P1-P5'in 24 fotoğrafı ve referans satırları (39 satır). Bu
  planlar doğru ölçekte basılı, kapı kararı devreye girmiyor.
- CVC-FP'nin 62 sentetik fotoğrafında ölçek kararı.
- Eşyalı planın taramaları (×1.18, ×2.7 büyütülmüş plan) ve arayüzün örnek
  fotoğrafı (8 kapı, 13 pencere).

İlk sette değişenler:

| buruşuk P8, 5 fotoğraf | kapı | fazla kapı | kapı F1 | pencere | fazla pencere | pencere F1 |
|---|---|---|---|---|---|---|
| ortanca | 12/30 | 21 | 0.38 | 36/45 | 152 | 0.31 |
| üst çeyrek | 18/30 | 4 | 0.69 | 31/45 | 80 | 0.40 |

Düz P8'in üç fotoğrafında kapı aynı (15/18), pencere 26/27'den 27/27'ye.
P6'nın doğru cevabı yok. Kapı, pencere ve oda sayıları 7/12/19, 7/7/8,
7/21/28 iken 8/7/11, 7/9/10, 10/6/11 oldu, üç fotoğraf birbirine yaklaştı.

Kayıp sentetik "sayi" stilinde (yazıyla ölçülendirilmiş planlar, sentetik
fotoğraf). Yedi planın beşinde sonuç iyileşti, birinde aynı kaldı. Plan
2'de kapı 6'dan 0'a, oda 4'ten 0'a düştü. Grup F1'i kapıda 0.338'den
0.324'e, kenarda 0.143'ten 0.130'a indi, odada 0.374'ten 0.430'a çıktı.

**İkinci fotoğraf seti.** Karar bu setin geliştirme yarısına bırakılmıştı
(P1-P5 kararı tetiklemiyor, P6 ve P8 fotoğrafı lazımdı). Kâğıdı gri
turlarla bulunan 148 fotoğrafta ortanca ile üst çeyrek:

| plan | fotoğraf | kararı değişen | ortanca | üst çeyrek |
|---|---|---|---|---|
| P1, P2, P3 | 48 | 0 | | birebir aynı |
| P4 | 17 | 1 | kapı F1 0.807, oda 0.614 | kapı 0.812, oda 0.623 |
| P5 | 20 | 1 | kapı F1 0.665, oda 0.491 | kapı 0.668, oda 0.490 |
| P1 buruşuk | 9 | 1 | kapı F1 0.358, oda 0.427 | kapı 0.354, oda 0.434 |
| P8 yarı buruşuk | 18 | 17 | kapı 68/108 +11, F1 0.727 | 71/108 +6, F1 0.768 |
| | | | pencere 143/162 +157, F1 0.619 | 146/162 +113, F1 0.694 |
| P6 | 16 | 12 | pencere ortancası 47.5, oda 34.5 | pencere 28.5, oda 15 |
| P7 | 18 | 7 | | çarpan en çok 0.005 oynadı |

P6'da kararı değişen 12 fotoğrafın çarpanı ×1.00'dan ×0.61-0.84'e indi.
Bu, ilk setteki P6 kararıyla uyumlu. P8'de iki fotoğraf belirgin düzeldi
(birinde kapı 2/6 +4'ten 5/6 +0'a, ötekinde fazla pencere 34'ten 14'e).
Biri belirgin kötüleşti: çarpan 0.637'den 0.625'e indi, kapı 5/6'dan
3/6'ya, pencere 9/9'dan 7/9'a. Bu kadar küçük bir oynamanın sonucu böyle
değiştirmesi kararın kırılgan olduğunu gösteriyor.

**Karar.** Fotoğraf yolunda kapı ölçeği yarıçapların üst çeyreğinden
(`olcek.KAPI_NICELIK_FOTO` = 0.75). Taramada ortanca. Deney seçenekleri
`gercek_foto_deney.py --kapi-nicelik`, `olcek_deney.py --kapi-nicelik`.

**Açık, nicelikten bağımsız.** P7'de duvar ölçeği 0.73-0.78, kapı ölçeği
1.32-1.34, ikisi ters yönde. Kapı ölçeği hesaplanan 7 fotoğrafta karar
kapıdan (×0.80) ve hepsinde 3 kapı. 11 fotoğrafta yoklamayla da üç kapı
bulunamıyor, karar duvardan (×1.38-1.47). Sayfa büyüyor ve kapı 0-3. P8'in
iki fotoğrafında aynı durum (×1.41-1.42, eşyalı kapı 0/6).

Sonuçlar `results/gercek_foto/gercek_foto_q75.csv` ve
`gercek_foto_burusuk_q75.csv` (her yerde üst çeyrek), `gercek_foto_foto75.csv`
ve `gercek_foto_burusuk_foto75.csv` (yalnız fotoğrafta),
`set2_gelistirme_q75.csv` ve `_q50.csv`, `results/stil/stil_foto*_q50.csv` ve
`_q75.csv`, `results/olcek/olcek_katman_q75.csv`.

## §32 İkinci fotoğraf seti: köşe sıralama ve kâğıt bulmada renk turu (2026-12-10)

**Set.** 381 HEIC fotoğraf, plan başına bir klasör: P1 düz (26), P1 buruşuk
(39), P2-P7 (40-50), P8 yarı buruşuk (51). Masa, ışık, açı ve uzaklık
farklı. Zemin krem çıtalı bir masa, ahşap masa, desenli örtü ya da kumaş.
İçeriğe bakmadan bölündü (`scripts/foto_seti_bol.py`): her klasörde dosya
adı sırasıyla bir geliştirme, bir test. 192 geliştirme, 189 test
(`results/gercek_foto/foto_seti_bolum.csv`). Test yarısı yöntem 15
Aralık'ta dondurulunca bir kez koşulacak. Sınır: ardışık çekimler
birbirine benziyor, iki yarı tam bağımsız değil.

**Köşe sıralama hatası.** İlk koşu bir P1 fotoğrafında tekil matrisle
çöktü. Kâğıt karede 45 dereceye yakın dönmüştü. `kose_sirala` köşeleri x+y
ve y-x'in en küçüğü ve en büyüğüyle sıralıyor. Burada aynı noktayı hem sol
üst hem sol alt seçti, kenar sıfır uzunlukta kaldı. Arayüzde de aynı
fotoğraf hata verirdi. Düzeltme: kural dört ayrı nokta vermezse noktalar
merkez çevresinde açıya göre dizilir. 430 sentetik fotoğrafta ve örnek evin
10 fotoğrafında köşeler eskisiyle birebir. Eski 24 düz ve 8 buruşuk gerçek
fotoğrafın sonuçları da.

**Kâğıt bulunamıyor.** Geliştirme yarısında 192 fotoğrafın 44'ünde kâğıt
bulunamadı (yüzde 23). Hepsinde kâğıt gözle açıkça görünüyor.

| P1 | P1 buruşuk | P2 | P3 | P4 | P5 | P6 | P7 | P8 yarı buruşuk |
|---|---|---|---|---|---|---|---|---|
| 3/13 | 10/20 | 5/24 | 4/23 | 3/20 | 5/25 | 4/20 | 3/21 | 7/26 |

44'ünün hepsinde parlaklık bölgesi kareye değiyor, yani masaya sızmış.
Kenar yolunda kâğıdın sınırı kapanmıyor. Krem masada, parlamada ve beyaz
yüzeyde kâğıdın gri basamağı ya hiç yok ya da birkaç gri seviye. Kenar
orada kopuyor, masa kâğıdın içine akıyor. Sert gölgeler de sınırı kesiyor.

**Renk turu.** Kâğıt renksiz, masa çoğunlukla değil. Lab kromasının (a ve
b'nin 128'den uzaklığı) 4 katı gri seviye gibi alınır, Canny kenarı gri
kenara eklenir. Gerisi kenar yolunun aynısı: bir kez ince, bir kez kalın
kenarla. Yalnız eski turların hepsi boş dönerse ve renkli görüntü
verildiyse çalışır (`kagit_bul(gri, renkli=...)`). Kâğıdı gri turlarda
bulunan fotoğrafa dokunmaz.

Önce kroma maskesi denendi, bırakıldı. Otsu ile renksiz bölge alındı,
siyah sandalye ve gölge de renksiz olduğu için parlaklık şartı eklendi.
Kâğıt ince köprülerle kareye değen başka renksiz bölgelere bağlanıyordu,
artan boyutta açma denendi. 44'ün 22-24'ünü buldu ama 4-10'unda köşe
kâğıda yapışan bir çıkıntıya (parlama, gölge, çıta arası) çekildi. Büyük
kare açma döndürülmüş kâğıdın köşelerini de kırpıyor, kaba dörtgen kenarın
ortasında gerçek sınırdan 25-30 piksel içeride kalıyor.

Renk turu 44'ün 27'sini buldu. Gözle 27'si de doğru. Düzeltilmiş sayfa
baskı şablonuna hizalandı:

| fotoğraf | sayı | hizalama cc ortancası | köşe kayması ortancası (px) |
|---|---|---|---|
| P1-P5 düz, gri turla | 85 | 0.989 | 56.1 |
| P1-P5 düz, renk turuyla | 16 | 0.988 | 43.2 |

Buruşuk P1'in renk turuyla bulunan iki fotoğrafında cc 0.77 ve 0.73. Gri
turla bulunan buruşuk P1'lerde 0.13-0.72, buruşuk kâğıt düzlem değil.

Kroma çarpanı 3 ve 4 aynı sonucu verdi, 6 daha az kâğıt buldu. Köşeyi gri
eksi kroma görüntüsünde iyileştirmek de denendi, 27 fotoğrafta köşe
kayması ortancası 45.3 yerine 44.0 piksel. Fark yok, gri kaldı.

Renk turu tek başına, kâğıdı gri turlarla bulunan 148 fotoğrafta da
çalıştırıldı. 141'inde dörtgen verdi. 95'i eski köşelere 5 pikselden yakın,
27'si 20 pikselden uzak. Uzak olanların çoğunda iki dörtgen küçük ölçekte
üst üste. Üçünde eski yol yanlış: P8'in bir fotoğrafında kâğıdın altında
ince bir şerit buluyor, P4'ün ikisinde hizalama cc 0.25 ve 0.14. Renk turu
sona eklendiği için bunlara dokunmuyor.

**Tam koşu.** Kâğıdı renk turuyla bulunan 27 fotoğraf akıştan geçirildi:

| | kapı F1 | pencere F1 | oda F1 | kenar F1 | duvar IoU |
|---|---|---|---|---|---|
| P1-P5 düz, gri turla (85) | 0.782 | 0.686 | 0.622 | 0.299 | 0.718 |
| P1-P5 düz, renk turuyla (16) | 0.804 | 0.734 | 0.593 | 0.379 | 0.810 |

Renk turunun fotoğrafları öbürlerinden kötü çözülmüyor. Geliştirme
yarısının tamamında kâğıdı bulunan fotoğraf 148'den 175'e çıktı. Kalan 17:
P1 buruşuk 8, P8 yarı buruşuk 4, P1, P2, P3, P5, P6'da birer. Buruşuk
kâğıdın çoğunda bileşenin katılığı 0.85 sınırının altında kalıyor.
Arayüzde kullanıcı dört köşeye tıklayabiliyor.

Bu 27 fotoğrafta ortanca ile üst çeyrek (§31) arasında belirgin fark bir
P6 fotoğrafında (çarpan ×1.00'dan ×0.77'ye, kapı, pencere, oda 35/78/47'den
26/49/14'e) ve bir P8 fotoğrafında (kapı 4/6'dan 3/6'ya). P8'in renk
turuyla bulunan bir fotoğrafı da §31'deki P7 durumuna düştü (×1.42, kapı
0/6).

Geliştirme yarısının son durumu (üst çeyrek, renk turu):

| plan | çözülen | kapı F1 | pencere F1 | oda F1 |
|---|---|---|---|---|
| P1 | 12/13 | 0.806 | 0.731 | 0.816 |
| P1 buruşuk | 11/20 | 0.394 | 0.217 | 0.468 |
| P2 | 23/24 | 0.800 | 0.680 | 0.576 |
| P3 | 22/23 | 0.845 | 0.780 | 0.692 |
| P4 | 20/20 | 0.824 | 0.604 | 0.622 |
| P5 | 24/25 | 0.668 | 0.663 | 0.492 |
| P8 yarı buruşuk | 21/26 | 0.735 (79/126 +10) | 0.671 (165/189 +138) | |

P1 buruşukta bir, P8'de bir fotoğrafta hizalama yakınsamadı. P6 ve P7'nin
doğru cevabı yok. P6'da sayılar hâlâ çok oynak (kapı 8-31, pencere 6-66).

**Uygulama.** `foto.kagit_bul(gri, renkli=None)`, `foto._kroma`,
`_kenarla_kapali_bolge(..., kroma=...)`. Arayüz yüklenen fotoğrafın RGB'sini
veriyor (`arayuz.rgb_yap`). `gercek_foto_deney.py` kâğıdın hangi turda
bulunduğunu `kagit_turu` sütununa yazıyor. Testler: krem masada kâğıtla
aynı parlaklıkta bir şerit (gri turlar boş, renk turu 3.7 pikselde),
gri turda bulunan kâğıda renk turunun dokunmadığı, köşe sıralamanın 45
derecede iki test.

Sonuçlar `results/gercek_foto/set2_renk44_q75.csv` ve `_q50.csv` (44
fotoğraf), `set2_gelistirme_renk_q75.csv` ve `_q50.csv` (192 fotoğraf, renk
turuyla güncel).

## §33 Teyit yoklaması, kâğıt biçimi, P6 (2026-12-10)

**P7'de ölçek.** §31'de açık kalmıştı. P7'nin 21 geliştirme fotoğrafında
duvar ölçeği 0.73-0.80. Teşhis için akış her fotoğrafta özgün ölçekte,
yarım boyutta (yoklama) ve ×0.8'de çalıştırıldı. Özgün ölçekte bulunan
kapıların yarıçapı bir fotoğraf dışında 110-125 piksel, yani kapı ölçeği
tutarlı. Ama planın üç kapısının 11 fotoğrafta yalnız 1-2'si bulunuyor.
Kapı ölçeği en az 3 kapı istiyor. Karar duvara kalıyor, sayfa ×1.38-1.47
büyütülüyor ve büyüyen sayfada kapılar da kayboluyor. Yarım boyuttaki
yoklama burada işe yaramaz. Kapı yarıçapı 60 piksele iniyor, kapı
aramasının alt sınırı 75. Yoklama büyük çizilmiş kapılar için, bu durum
öbür yönü.

**İlk aday kural.** Duvar büyüt diyor ve az sayıdaki kapı duvarın
ölçeğinden 1.25 kattan fazla büyükse karar kapıdan. Taramada sınandı. 62
geliştirme planı 0.5, 0.6, 0.7, 0.85 ve 1.0 katına ölçeklenip özgün
ölçekte bulunan kapılara bakıldı (310 satır). 11 satırda karar
değişiyordu. Gerçekten küçük çizilmiş planda tek bir sahte yay (87-139
piksel) doğru ×1.8-2.1 büyütmeyi ×0.7-1.1'e çeviriyordu. Kural bırakıldı.

**Teyit yoklaması.** Az kapı duvarla çelişince akış bu kapıların önerdiği
çarpanda bir kez daha çalışır. Orada en az 3 kapı bulunursa ölçek onlardan
sınanır (`kapiyla_dogrula`), yoksa duvarın kararı kalır. Tek bir sahte yay
kararı çeviremez, önerdiği ölçekte iki kapı daha bulunmalı.

Taramada eski ve yeni kural gerçek kodla, yuvarlanmamış yarıçaplarla
karşılaştırıldı. CVC-FP'nin 62 geliştirme planı yedi ölçekte (0.5-1.6, 434
satır). Teyit 6 satırda çalıştı, önerilen çarpanda 0 ya da 1 kapı bulundu.
İki kural 434 satırın hepsinde aynı çarpanı veriyor. Akışın geri kalanı
yalnız çarpana bağlı, taramanın ölçüleri bu yüzden ayrıca koşulmadı.

Fotoğrafta az kapının duvarla çeliştiği 14 fotoğraf var (P7'de 11, P8'de
3). Önerilen çarpanda 8'inde 3-5 kapı bulundu ve karar kapıya geçti
(P7'de 6, P8'de 2). İlk deneme betiği 9 saymıştı. Fark P7'nin bir
fotoğrafında. Betik yarıçapları yuvarlayıp çarpanı 0.7925 buldu, orada 3
kapı çıktı. Akışta çarpan 0.7929 ve 2 kapı. Bu fotoğrafta 0.78 ile 0.805
arasındaki sekiz çarpanın altısında 3 kapı, ikisinde 2 kapı bulunuyor.
Üçüncü kapı sınırda gidip geliyor. Eşikle oynanmadı.

**Doğrulama.** Değişiklikten sonra fotoğraf koşuları yinelendi. Önceki
sonuçla birebir aynı kalanlar:

- Eski 24 düz gerçek fotoğraf (39 satır) ve 8 buruşuk fotoğraf.
- CVC-FP'nin 62 sentetik fotoğrafında ölçek kararı.
- Stil deneyinin fotoğraf kipi, dolgulu ve dolgusuz (24'er plan).
- Eşyalı planın bütün kipleri (süreler dışında).
- 430 sentetik fotoğrafta ve örnek evin 10 fotoğrafında kâğıt köşeleri.
- İkinci setin geliştirme yarısında P1, P1 buruşuk, P2, P3, P4, P5 ve P6.

Değişen 9 fotoğraf: P7'nin 6'sı ve P8'in 3'ü (ikisi teyitle, biri kâğıt
biçimiyle, aşağıda).

| ikinci set, geliştirme | önce | sonra |
|---|---|---|
| P7, 3 kapısı da bulunan fotoğraf | 11/21 | 16/21 |
| P7, oda sayısı | 8-31 | 8-15 |
| P8 yarı buruşuk, aynı 21 fotoğraf, kapı | 79/126 +10, F1 0.735 | 89/126 +6, F1 0.805 |
| P8 yarı buruşuk, aynı 21 fotoğraf, pencere | 165/189 +138, F1 0.671 | 167/189 +107, F1 0.721 |

P7'nin doğru cevabı yok, yalnız kapı sayısı planda belli. P8'de kâğıdı
yeni bulunan fotoğrafla birlikte 22 fotoğraf: kapı 92/132 +6 (F1 0.800),
pencere 174/198 +114 (F1 0.716).

**Kalan.** P7'nin 5 fotoğrafında önerilen çarpanda 3 kapı bulunamadı,
duvarın kararı kaldı (×1.38-1.47). P8'de iki fotoğraf. Birinde özgün
ölçekte tek kapı bulunuyor ve 91 piksel, CVC-FP kapısı boyunda. Gerçek
kapılar bu sayfada 140-165 piksel. Önerdiği çarpan 1.0, teyit çalışmıyor.
Öbüründe kapı ölçeği sahte küçük yaylarla 1.14 çıkıyor, ölü bölgeye
düşüyor ve sayfa ölçeklenmiyor.

**Fazla pencere.** İkinci setin P8'inde 138 fazla pencerenin 76'sı ölçeği
yanlış olan 4 fotoğraftan geliyordu. Teyitle düzelen ikisinde 40'tan 9'a
indi, kalan ikisi 36 veriyor. Ölçeği doğru 17 fotoğrafta fazla pencere 62,
fotoğraf başına 3.6. Buruşuk kâğıtta "kırışık pencere sayılıyor" açığının
büyük kısmı ölçekti. Kalan 62'nin ne kadarının kırışıktan geldiği ayrıca
ölçülmedi.

**Kâğıt biçimi.** Çıtalı masada bir P8 fotoğrafında gri tur masanın bir
çıtasını kâğıt sandı (§32'deki ince şerit). Bulunan dörtgenin karşılıklı
kenar ortalamaları oranı 13.6. Kâğıdı bulunan öbür 646 dörtgende (gerçek
fotoğraf 206, sentetik 430, örnek ev 10) bu oran en çok 1.87 (A4 1.41).
Oranı 4'ten büyük dörtgen artık kâğıt sayılmıyor ve o tur boş dönüyor
(`foto._EN_BOY`). O fotoğrafta gri turlar boş kaldı, renk turu kâğıdı
buldu (oran 1.38, gözle doğru). Akıştan geçti: hizalama cc 0.935, eşyalı
kapı 3/6, pencere 7/9 +7. Çarpan 0.81, aynı planın öbür fotoğraflarında
0.55-0.69. Ölçek burada da tam oturmuyor. Öbür 646 dörtgene dokunmadı
(yukarıdaki doğrulama).

P4'ün iki fotoğrafında kâğıdın bir kısmına sert gölge düşüyor. Gri tur
aydınlık kısmı buluyor, dörtgenin bir kenarı gölge sınırından geçiyor
(§32'de hizalama cc 0.25 ve 0.14). Bu dörtgen kâğıt biçiminde (oran 1.14
ve 1.29), kontrol yakalamıyor. Açık. Arayüzde bulunan köşeler fotoğrafın
üstünde gösteriliyor, kullanıcı dört köşeye tıklayıp düzeltebilir.

**P6.** Planın banyo, WC ve tuvaletinde mavi mozaik fayans var.
Fotoğrafın pozlamasına göre fayans çizgileri mürekkep sayılıyor, sahte
kapılar bu üç küçük odada toplanıyor. Kâğıdı bulunan 19 fotoğrafta kapı
8-31. Renk adımı (K-015) fotoğrafta açılıp bu 19 fotoğrafta denendi. Kapı
15'inde azaldı (birinde 28'den 10'a), 3'ünde arttı (birinde 15'ten 22'ye),
birinde aynı kaldı. Aralık 7-31 oldu. Renk adımı fotoğrafta başka bir
renkli planın kapılarını 12'den 0'a düşürmüştü (§26). Açılmadı. Renkli,
dokulu dolgu sınır olarak kalıyor.

**Uygulama.** `olcek.olcek_karari` (teyit yoklaması), `olcek._kapi_olcegi`,
`foto._en_boy` ve `foto._EN_BOY`. Testler: teyitte 3 kapı bulunursa karar
kapıya geçer, teyitte kapı yoksa ya da kapı duvarla uyuşuyorsa duvar
kalır, uzun şerit kâğıt sayılmaz ama eşik kaldırılınca bulunur. 140 test
geçiyor.

Sonuçlar `results/gercek_foto/set2_gelistirme_teyit_q75.csv` (192
fotoğraf, güncel). Teşhis betikleri depoda değil.

## §34 İkinci setin test yarısı (2026-12-12)

**Koşu.** Yöntem 12 Aralık'ta donduruldu (`yontem-dondurma` etiketi, kod
`c5364b3` ile aynı). Test yarısının 189 fotoğrafı bu kodla bir kez
koşuldu. Komut geliştirme yarısınınkiyle aynı, yalnız `--bolum test`.
Koşu bir saat sürdü, hiçbir fotoğrafta hata yok. Bundan sonra yöntemde
değişiklik yok.

| | geliştirme (192) | test (189) |
|---|---|---|
| kâğıt bulunamadı | 17 | 24 |
| kâğıt renk turuyla bulundu | 28 | 25 |
| P1-P5 düz, çözülen | 101/105 | 98/105 |
| P1-P5 düz, kapı F1 | 0.786 | 0.773 |
| P1-P5 düz, pencere F1 | 0.694 | 0.696 |
| P1-P5 düz, oda F1 | 0.617 | 0.643 |
| P1-P5 düz, kenar F1 | 0.312 | 0.339 |
| P1-P5 düz, duvar IoU | 0.733 | 0.742 |
| P1 buruşuk, çözülen | 11/20 | 9/19 |
| P1 buruşuk, kapı, pencere, oda F1 | 0.394, 0.217, 0.468 | 0.376, 0.278, 0.385 |
| P8 yarı buruşuk, kapı | 92/132 +6, F1 0.800 | 85/120 +80, F1 0.596 |
| P8 yarı buruşuk, pencere | 174/198 +114, F1 0.716 | 157/180 +274, F1 0.514 |
| P7, 3 kapısı da bulunan | 16/21 | 14/19 |

Düz P1-P5'te test yarısı geliştirmeye yakın, ölçüler arasında fark en
çok 0.03. Plan başına sayılar iki yarı arasında 0.1'e kadar oynuyor. Kapı
F1 P2'de 0.800 ve 0.703, P5'te 0.668 ve 0.729.

**P8'deki düşüş tek fotoğraftan.** Bir fotoğrafta kâğıt karenin kenarına
değiyor. Gri tur kâğıt yerine yanındaki renkli kumaştan bir bölge buldu.
Dörtgen kâğıt biçiminde (oran 1.45), §33'teki kontrol yakalamıyor.
Hizalama cc 0.03. Akış sayfayı taralı stil sandı, 70 kapı ve 171 pencere
buldu. O fotoğraf çıkarılınca P8 test yarısında kapı 85/114 +10 (F1
0.813), pencere 156/171 +104 (F1 0.724), geliştirmeyle aynı düzeyde.
Tablodaki sayı o fotoğrafı içeriyor. Bir fotoğrafta daha kapı ölçeği ölü
bölgeye düştü (1.145, §33'te kalan durum), eşyalı kapı 0/6 +3.

**Yanlış dörtgen.** Düz kâğıtta hizalama cc'si 0.5'in altında kalan
fotoğraf geliştirmede 3, testte 4. Hepsinde kâğıt gri turla bulunmuş.
Geliştirmedekilerin ikisi §33'teki gölgeli P4. Üçüncüsü bir P5 fotoğrafı
(cc 0.13, kâğıdın uzun kenarı 1554 piksel). §32 ve §33'teki listede
yoktu, gözden kaçmıştı. Testtekiler P3, P4, P6 ve yukarıdaki P8. Bu yedi
fotoğraftan yalnız P8'dekine gözle bakıldı. Cevap yanlış dörtgenle
taşındığı için ölçüleri anlamsız, tablolarda olduğu gibi sayıldılar.

**Kâğıt bulunamayan.** Testte 24 fotoğraf: P1 buruşuk 10, P8 5, P2 ve
P5'te ikişer, P1, P3, P4, P6 ve P7'de birer.

**P6 ve P7.** Doğru cevapları yok. P7'de kalan beş fotoğrafın dördünde
sayfa ×1.39-1.59 büyütüldü, teyit yoklaması bunlarda kararı çeviremedi.
Beşincisinde ölçek doğru, bir kapı eksik. P6'da kapı sayısı 5-30
(geliştirmede 8-31).

**İlk setle.** İlk setin düz P1-P5 fotoğraflarında (15 fotoğraf, §27)
kapı, pencere, oda F1 0.832, 0.711, 0.704. Aynı baskıların taraması
0.900, 0.832, 0.804. İkinci setin test yarısında 98 fotoğrafla 0.773,
0.696, 0.643. İkinci sette masa, ışık, açı ve uzaklık daha çeşitli (§32).

Sonuçlar `results/gercek_foto/set2_test_q75.csv`.
