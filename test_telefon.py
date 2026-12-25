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


class TelefonTesti(unittest.TestCase):
    def kos(self, calis):
        eski = os.getcwd()
        with tempfile.TemporaryDirectory() as k:
            try:
                os.chdir(k)
                with mock.patch.object(gunluk, "calis", calis), mock.patch.object(gunluk, "testler", gunluk.testler), \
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
