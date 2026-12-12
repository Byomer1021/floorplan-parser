# Rapor (IEEE, İngilizce)

`main.tex` IEEEtran konferans şablonu. Kaynakça `refs.bib`, şekiller
`sekiller/`. Teslimatlar İngilizce (ders: Görüntü İşleme).

## Derleme

Yerelde LaTeX kurulumu yok, taşınabilir tectonic kullanılır (`D:\tools\tectonic`):

```
cd rapor
set TECTONIC_CACHE_DIR=D:\tools\tectonic\cache
D:\tools\tectonic\tectonic.exe -X compile main.tex
```

İlk derleme gereken paketleri indirir (önbellek D'de). Overleaf'te: bu
klasörü (main.tex, refs.bib, sekiller/) yükleyip pdfLaTeX ile derle.

## Şekiller

```
uv run python scripts/sekiller.py            # hepsi
uv run python scripts/sekiller.py --yalniz photo,failures
```

Rapor şekilleri: `photo.png` (fotoğraf yolu), `pipeline.png`,
`door_radius.png`, `test_example.png`, `failures.png`. Depoya yalnız
sentetik fotoğraf ve CVC-FP şekilleri girer. Gerçek fotoğraflar (masa, oda)
raporda şekil olarak yer almaz, onların yalnız sayıları tablolarda.

Sayılar `docs/olcumler.md`'den elle girildi (CVC-FP §16 geliştirme ve §17
test, ikinci fotoğraf setinin test yarısı §34). Ölçüm değişirse tablolar
elle güncellenir. Yöntem `yontem-dondurma` etiketinde donduruldu, test
yarıları yeniden koşulmaz.

## Sunum ve demo

- Sunum (İngilizce, 14 slayt, konuşmacı notlu) repo dışında tutuluyor.
  Görselleri
  `scripts/sekiller.py` üretir (`slide_input.png`, `slide_output.png` ve
  rapor şekilleri).
- Demo: `uv run python scripts/demo.py --cvcfp IIa_LZ1101` (sunumdaki
  plan). Sunumdan önce bir kez çalıştırılmalı.

## Sürümler

Rapor tek yazarlı: Ömer Can Atlı.
