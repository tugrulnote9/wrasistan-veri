#!/usr/bin/env python3
"""Günlük işin telefondaki hâli (WRAsistan K-78): uygulamanın içindeki Python çalıştırır; CI ve GitHub gerekmez.

Kullanım: python3 telefon.py DURUM      (çalışma klasörü bu dosyanın klasörüdür)
Durum dosyası her adımda baştan yazılır, tek satır JSON: {"bitti", "kod", "yuzde", "yazi"}. Uygulama onu okur, sonra
kod 0 ise paket/veri.json'ı kendi denetiminden geçirip saklar. Testler alt süreçsiz, aynı Python'da koşar.
"""

import contextlib
import io
import json
import os
import sys
import threading
import unittest
import urllib.request
from pathlib import Path

ISTEK_DOSYASI = "istek.txt"  # son başarılı koşunun istek sayısı: yüzde ona göre
ILK_ISTEK = 395
URETIM_YUZDESI = 95
KOKLER = (Path("/apex/com.android.conscrypt/cacerts"), Path("/system/etc/security/cacerts"))  # Android 14+ ve öncesi


class Durum:
    def __init__(self, dosya, beklenen):
        self.dosya, self.beklenen, self.istek = Path(dosya), max(beklenen, 1), 0
        self.kilit = threading.Lock()

    def yaz(self, yuzde, yazi, bitti=False, kod=0):
        gecici = self.dosya.with_suffix(".gecici")
        gecici.write_text(json.dumps({"bitti": bitti, "kod": kod, "yuzde": yuzde, "yazi": yazi}, ensure_ascii=False), encoding="utf-8")
        os.replace(gecici, self.dosya)

    def istendi(self):
        with self.kilit:
            self.istek += 1
            self.yaz(min(URETIM_YUZDESI - 1, URETIM_YUZDESI * self.istek // self.beklenen), "Kaynaklar indiriliyor")


def sertifikalar(hedef, kokler=KOKLER):
    """Android'in kök sertifikaları tek dosyada: klasördeki adlar OpenSSL'in aradığı özetle değildir. Android değilse dokunmaz."""
    klasor = next((k for k in kokler if k.is_dir()), None)
    if klasor:
        hedef.write_bytes(b"\n".join(d.read_bytes() for d in sorted(klasor.iterdir())))
        os.environ["SSL_CERT_FILE"] = str(hedef.resolve())


def testler():
    yazi = io.StringIO()
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
        sonuc = unittest.TextTestRunner(yazi, verbosity=0).run(unittest.defaultTestLoader.discover("."))
    return 0 if sonuc.wasSuccessful() and sonuc.testsRun else 1, yazi.getvalue().splitlines()


def calis(dosya):
    import gunluk  # klasör sys.path'e girdikten sonra
    sayac = Path(ISTEK_DOSYASI)
    durum = Durum(dosya, int(sayac.read_text()) if sayac.exists() else ILK_ISTEK)
    durum.yaz(0, "Başlıyor")
    ac = urllib.request.urlopen

    def sayarak(*a, **k):
        yanit = ac(*a, **k)
        durum.istendi()
        return yanit

    def sinama():
        durum.yaz(URETIM_YUZDESI, "Veri sınanıyor")
        urllib.request.urlopen = ac
        return testler()

    urllib.request.urlopen = sayarak
    gunluk.testler = sinama
    try:
        kod, _, ozet = gunluk.calis()
    except Exception as hata:  # noqa: BLE001 — neden uygulamada görünür
        kod, ozet = 1, f"{type(hata).__name__}: {hata}"
    finally:
        urllib.request.urlopen = ac
    if not kod:
        sayac.write_text(str(durum.istek))
    durum.yaz(100, ozet, bitti=True, kod=kod)
    return kod


if __name__ == "__main__":
    os.chdir(Path(__file__).resolve().parent)
    sys.path.insert(0, os.getcwd())
    sertifikalar(Path("kokler.pem"))
    sys.exit(calis(sys.argv[1]))
