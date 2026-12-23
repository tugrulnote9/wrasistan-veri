"""gunluk.py testleri: hangi durumda yayın durur, hangi durumda haber verilir. Ağsız."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import gunluk


def paket(yama="7.3", gecici=()):
    kayit = [{"ad": ad, "gecici": ad in gecici} for ad in ("Zed", "Lulu")]
    return {"yama": yama, "herolar": kayit, "esyalar": [], "runler": []}


class HaberTesti(unittest.TestCase):
    def test_degisiklik_yoksa_haber_yok(self):
        self.assertIsNone(gunluk.haber(paket(), paket()))
        self.assertIsNone(gunluk.haber(paket(gecici=["Zed"]), paket(gecici=["Zed"])))  # her gün yeniden söylenmez

    def test_yeni_yamanin_islenmeyen_satirlari(self):
        satir = [{"yama": y, "id": "Kayle", "alt": "İLAHİ YÜKSELİŞ", "metin": m} for y, m in (("7.4", "Menzil: 1 → 2"), ("7.3", "Eski: 1 → 2"))]
        kacan = [{"yama": "7.4", "ad": "RUH AKTARIMI", "alt": "Gölge", "metin": f"Hasar: 1 → {n}"} for n in range(gunluk.EN_COK + 2)]
        with mock.patch("not_esle.oku", return_value={"satir": satir, "kacan": kacan, "yeni": ["Prova"], "kalkan": {"esya": ["kilic"]}}):
            h = gunluk.haber(paket(), paket("7.4"))
            for parca in ("- Kayle · İLAHİ YÜKSELİŞ · Menzil: 1 → 2", "- RUH AKTARIMI · Gölge · Hasar: 1 → 2", "… ve 2 satır daha", "- Prova", "- kilic"):
                self.assertIn(parca, h)
            self.assertNotIn("Eski", h)
            self.assertNotIn("Prova", gunluk.haber(paket(), paket(gecici=["Zed"])))  # yalnız yeni yamada

    def test_yeni_yama_ve_gecici(self):
        self.assertEqual(gunluk.haber(paket(), paket("7.4")).splitlines()[0], "Yama 7.4: yayımlandı")
        h = gunluk.haber(paket(gecici=["Zed"]), paket(gecici=["Zed", "Lulu"])).splitlines()
        self.assertEqual((h[0], "Lulu (hero)" in h[1], "Zed" in h[1]), ("Yama 7.3: yeni geçici kayıt", True, False))


class AkisTesti(unittest.TestCase):
    def setUp(self):
        self.gecici = tempfile.TemporaryDirectory()
        self.addCleanup(self.gecici.cleanup)
        self.k = Path(self.gecici.name)
        (self.k / "veri.json").write_text(json.dumps(paket()))
        self.sira = []

    def kos(self, indir=None, uret=0, test=0, yeni=None):
        def uret_main(_):
            self.sira.append("uret")
            print("✗ tarif döngüsü" if uret else "⚠ uyarı")
            if yeni:
                (self.k / "veri.json").write_text(json.dumps(yeni))
            return uret
        def not_main(_):
            self.sira.append("not")
            return 2  # not okunamadı: iş durmaz
        bildirim = self.k / "bildirim.md"
        bildirim.unlink(missing_ok=True)
        with mock.patch.object(gunluk, "PAKET", self.k), mock.patch("uret.indir", side_effect=indir), \
                contextlib.redirect_stdout(io.StringIO()), mock.patch("uret.main", uret_main), mock.patch("yama_notu.main", not_main), \
                mock.patch.object(gunluk, "testler", return_value=(test, ["çıktı", "FAIL: bir"])):
            kod = gunluk.main(["--bildirim", str(bildirim)])
        return kod, bildirim.read_text(encoding="utf-8") if bildirim.exists() else None

    def test_saglam_is_sessiz(self):
        self.assertEqual(self.kos(), (0, None))
        self.assertEqual(self.sira, ["not", "uret"])  # taban değerler paketten önce yenilenir

    def test_yeni_yama_haber_verir(self):
        kod, metin = self.kos(yeni=paket("7.4", ["Zed"]))
        self.assertEqual((kod, metin.splitlines()[0]), (0, "Yama 7.4: yayımlandı"))

    def test_her_durus_nedeniyle_yazilir(self):
        for ayar, beklenen in (({"indir": OSError("ağ yok")}, "ağ yok"), ({"uret": 1}, "tarif döngüsü"), ({"test": 1}, "FAIL: bir")):
            kod, metin = self.kos(**ayar)
            self.assertEqual((kod, metin.splitlines()[0]), (1, gunluk.BEKLIYOR))
            self.assertIn(beklenen, metin)
        self.assertEqual(self.sira, ["not", "uret", "not", "uret"])  # indirilemeyince üretim denenmez


if __name__ == "__main__":
    unittest.main()
