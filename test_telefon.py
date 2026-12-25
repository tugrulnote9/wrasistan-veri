"""telefon.py: durum dosyası, istek sayacı ve hata yolu; ağ ve üretim sahte."""

import json
import os
import tempfile
import unittest
import urllib.request
from pathlib import Path
from unittest import mock

import gunluk
import telefon
import uret


class TelefonTesti(unittest.TestCase):
    def kos(self, calis):
        eski = os.getcwd()
        with tempfile.TemporaryDirectory() as k:
            try:
                os.chdir(k)
                with mock.patch.object(telefon, "iz", lambda: None), mock.patch.object(gunluk, "calis", calis), mock.patch.object(gunluk, "testler", gunluk.testler), \
                        mock.patch.object(urllib.request, "urlopen", lambda *a, **b: "yanit"):
                    kod = telefon.calis("durum.json")
                sayac = Path(telefon.ISTEK_DOSYASI)
                return kod, json.loads(Path("durum.json").read_text(encoding="utf-8")), sayac.read_text() if sayac.exists() else None
            finally:
                os.chdir(eski)

    def test_istekler_sayilir_ve_basari_yazilir(self):
        def calis():
            for _ in range(3):
                self.assertEqual(urllib.request.urlopen("x"), "yanit")
            ara = json.loads(Path("durum.json").read_text(encoding="utf-8"))
            self.assertEqual((ara["bitti"], ara["yazi"]), (False, "Kaynaklar indiriliyor"))
            return 0, None, "yama 7.3i"
        self.assertEqual(self.kos(calis), (0, {"bitti": True, "kod": 0, "yuzde": 100, "yazi": "yama 7.3i"}, "3"))

    def test_degisen_yoksa_yeniden_indirmez(self):
        """Aynı iz üç saat geçerlidir; kaynağı eksik koşu iz bırakmaz, iz okunamazsa tam koşu yapılır."""
        eski, kosu = os.getcwd(), []

        def kos(izi, saat, ozet="yama 7.3i"):
            with mock.patch.object(telefon, "iz", lambda: izi), mock.patch.object(telefon.time, "time", lambda: saat), \
                    mock.patch.object(gunluk, "testler", gunluk.testler), \
                    mock.patch.object(gunluk, "calis", lambda: kosu.append(saat) or (0, None, ozet)):
                return telefon.calis("durum.json")

        with tempfile.TemporaryDirectory() as k:
            try:
                os.chdir(k)
                os.mkdir("kaynak")
                Path("kaynak/yetenek.json").touch()
                self.assertEqual([kos("a", 0), kos("a", 1)], [0, 0])  # menzil okunamamıştı
                Path("kaynak/menzil.json").touch()
                self.assertEqual([kos("a", 2, "yama 7.3i · yama notu okunamadı"), kos("a", 3), kos("a", 4)], [0, 0, telefon.GUNCEL])
                son = json.loads(Path("durum.json").read_text(encoding="utf-8"))
                self.assertEqual((son["bitti"], son["kod"]), (True, telefon.GUNCEL))
                self.assertEqual([kos("b", 5), kos("b", 6), kos(None, 7), kos("b", 8)], [0, telefon.GUNCEL, 0, 0])
                self.assertEqual([kos("b", 8 + telefon.IZ_OMRU - 1), kos("b", 8 + telefon.IZ_OMRU)], [telefon.GUNCEL, 0])
                Path(telefon.IZ_DOSYASI).write_text("[]")
                self.assertEqual(kos("b", 9 + telefon.IZ_OMRU), 0)
                self.assertEqual(len(kosu), 9)
            finally:
                os.chdir(eski)

    def test_iz_kaynagin_ve_not_listesinin_degisimini_gorur(self):
        def bul(liste="news/game-updates/wild-rift-patch-notes-7-3i", hero=b"h"):
            with mock.patch.object(uret, "getir", lambda a, **_: liste.encode() if "news" in a else hero):
                return telefon.iz()
        self.assertEqual(bul(), bul("başka süs news/game-updates/wild-rift-patch-notes-7-3i"))
        self.assertEqual(len({bul(), bul("news/game-updates/wild-rift-patch-notes-7-4"), bul(hero=b"y")}), 3)
        with mock.patch.object(uret, "getir", side_effect=TimeoutError):
            self.assertIsNone(telefon.iz())

    def test_sertifikalar_tek_dosyada(self):
        with tempfile.TemporaryDirectory() as k, mock.patch.dict(os.environ):
            os.environ.pop("SSL_CERT_FILE", None)
            hedef, kok = Path(k) / "h.pem", Path(k) / "kok"
            telefon.sertifikalar(hedef, (kok,))
            self.assertNotIn("SSL_CERT_FILE", os.environ)
            kok.mkdir()
            (kok / "b.0").write_text("B")
            (kok / "a.0").write_text("A")
            telefon.sertifikalar(hedef, (Path(k) / "yok", kok))
            self.assertEqual((hedef.read_text(), os.environ["SSL_CERT_FILE"]), ("A\nB", str(hedef.resolve())))

    def test_hata_nedeniyle_biter(self):
        def calis():
            raise OSError("ağ yok")
        kod, durum, sayac = self.kos(calis)
        self.assertEqual((kod, durum["bitti"], durum["kod"], durum["yazi"], sayac), (1, True, 1, "OSError: ağ yok", None))


if __name__ == "__main__":
    unittest.main()
