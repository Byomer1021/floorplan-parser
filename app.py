"""Hugging Face Spaces girişi (kararlar K-012, K-013).

Space bu dosyayı çalıştırır. Yerelde ``scripts/arayuz.py`` kullanılır.
Paket kurulmadığı için ``src/`` yola ekleniyor.

Sunucu ``__main__`` korumasının içinde: çözüm süre sınırı için ayrı bir
süreçte çalışıyor (``arayuz.zamanli_coz``, spawn). Spawn alt süreçte bu
dosyayı yeniden yükler, koruma olmasa ikinci bir sunucu açılırdı.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from floorplan_parser.arayuz import uygulama

if __name__ == "__main__":
    uygulama().launch()
