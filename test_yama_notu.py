"""yama_notu.py testleri: bölüm sınırı, satır adları, yama sırası, dokunulmayacak değer. Ağsız."""

import json
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest import mock

import not_sayfa
import oyun
import yama_notu
from test_uret import AHRI_HERO

HEROLAR = [{"id": "Irelia", "ad": "Irelia", "no": 1}, {"id": "RekSai", "ad": "Rek'Sai", "no": 2}, {"id": "Fizz", "ad": "Fizz", "no": 3}]
UZUN = "Oyunun erken safhalarında zorlandığı için dayanıklılığını biraz artırıyoruz."


def oku(*satirlar):
    """Değişiklik satırı maddedir; gerisi başlık ya da açıklama."""
    sayfa = "<body>" + "".join(f"<li>{s}</li>" if ": " in s else f"<p>{s}</p>" for s in satirlar)
    paket = {"herolar": [{**h, "yetenek": {}} for h in HEROLAR], "esyalar": [{"id": "hancer", "ad": "Hançer", "metin": ""}], "runler": []}
    return yama_notu.degisiklikler(not_sayfa.oku(sayfa, paket).satirlar)


class OkumaTesti(unittest.TestCase):
    def test_alanlar_ve_birim(self):
        d, tanimsiz = oku("IRELIA", UZUN, "Taban Nitelikler", "Taban Saldırı Gücü: 58 → 62", "Seviye Başına Zırh: 4,5 → 5", "Saldırı Hızı Oranı: 0,658",
                          "Taban Saldırı Hızı: 0,658", "Taban İlave Saldırı Hızı: 0,14", "Taban Saldırı Menzili: 5,45 → 5,75",
                          "REK'SAI", "Taban nitelikler", "Hareket Hızı: 3,45 → 3,5", "Fizz", "Taban Nitelikler:", "Hareket Hızı: 355 → 350")
        self.assertEqual(d, [("Irelia", "ad", 0, 58, 62), ("Irelia", "zirh", 1, 4.5, 5), ("Irelia", "hiz_taban", None, None, 0.658),
                             ("Irelia", "hiz", 0, None, 14), ("Irelia", "menzil", None, 545, 575),
                             ("RekSai", "yuru", None, 345, 350), ("Fizz", "yuru", None, 355, 350)])
        self.assertEqual(tanimsiz, [])

    def test_bolum_yalniz_heronun(self):
        self.assertEqual(oku("ŞAMPİYONLAR", "FIZZ", "Taban Nitelikler", "Taban Can: 1 → 2", "ÇEVİK DÖVÜŞÇÜ", "Taban Can: 3 → 4",  # yetenek
                             "HANÇER", "Taban Nitelikler", "Taban Can: 5 → 6",  # eşya, heronun ardından
                             "FIZZ", "Süper Minyonlar", "Taban Can: 800 → 1100"), ([("Fizz", "hp", 0, 1, 2)], []))
        # 6.0 büyük yaması: "Taban Nitelikler" başlığı yok, iki değişiklik tek satırda.
        self.assertEqual(oku("Dayanıklılık Değişiklikleri: Şampiyon Nitelikleri", "FIZZ", "Taban Can: 610 → 630; Seviye Başına Can: 125 → 140", "Zırh Delme: 1 → 2"),
                         ([("Fizz", "hp", 0, 610, 630), ("Fizz", "hp", 1, 125, 140)], []))

    def test_taninmayan_satir_soylenir(self):
        self.assertEqual(oku("FIZZ", "Taban Nitelikler", "Boyu: 3 → 4", "Taban Can: %5 → %6", "Zırh: 30 → 34"),
                         ([("Fizz", "zirh", 0, 30, 34)], ["Fizz: Boyu: 3 → 4", "Fizz: Taban Can: %5 → %6"]))

    def test_notun_yazim_yanlisi(self):
        self.assertEqual(oku("REK'SAI", "Taban Nitelikler", "Seviye Başına Saldırı Hızı: 0,1 → 0,2")[0], [("RekSai", "hiz", 1, 1, 2)])


class KarsilastirmaTesti(unittest.TestCase):
    def dene(self, kaynak, *zincir):
        return yama_notu.karsilastir([("Fizz", *z) for z in zincir], {"Fizz": kaynak})

    def test_son_yama_gecer(self):
        zincir = ("ad", 0, 62, 60), ("ad", 0, 60, 64), ("ad", 1, 5, 4)
        for ham in ([60, 5], [62, 5], [60, 4]):
            self.assertEqual(self.dene({"ad": ham}, *zincir), ({"Fizz": {"ad": [ham, [64, 4]]}}, []))
        self.assertEqual(self.dene({"ad": [64, 4]}, *zincir), ({}, []))

    def test_taninmayan_degere_dokunulmaz(self):
        d, bakilacak = self.dene({"hp": [600, 120]}, ("hp", 0, 630, 660), ("hp", 1, 120, 130))
        self.assertEqual(d, {"Fizz": {"hp": [[600, 120], [600, 130]]}})
        self.assertEqual(bakilacak, ["Fizz hp.0: notta 630 → 660, kaynakta 600"])

    def test_taban_saldiri_hizi_ve_yuvarlama(self):
        self.assertEqual(self.dene({"hp": [629.9999, 120]}, ("hp", 0, 600, 630)), ({}, []))
        self.assertEqual(self.dene({"hiz": [28, 1.59]}, ("hiz_taban", None, None, 0.4), ("hiz_taban", None, 0.4, 0.3), ("hiz", 1, None, 1.6)),
                         ({"Fizz": {"hiz_taban": [None, 0.3]}}, []))


class KomutTesti(unittest.TestCase):
    def test_iki_kez_calisinca_ayni(self):
        with tempfile.TemporaryDirectory() as k, mock.patch.object(oyun, "DOSYA", Path(k) / "oyun.json"), \
                mock.patch.object(yama_notu.not_esle, "DOSYA", Path(k) / "not.json"), mock.patch("builtins.print") as yazdir, \
                mock.patch.object(yama_notu, "sayilar", lambda klasor, paket, okunan: {**yama_notu.not_esle.BOS, "yama": okunan[-1][0]}):
            k = Path(k)
            (k / "hero").mkdir()
            (k / "hero" / "3.json").write_text(json.dumps({"hero": AHRI_HERO}))
            (k / "menzil.json").write_text(json.dumps({"3": {"v": 125}}))
            (k / "veri.json").write_text(json.dumps({"yama": "7.3", "herolar": [{**HEROLAR[2], "yetenek": {}}], "esyalar": [], "runler": []}))
            (k / "cin.json").write_text('{"version": "7.3"}')
            oyun.yaz({**oyun.oku(), "yama": "7.3", "yetenek": {"Fizz": {"1": {"cd": [7, 6]}}}})
            can = yama_notu.kaynak_degerleri(k, HEROLAR[2:])["Fizz"]["hp"]
            sayfalar = {"": "wild-rift-patch-notes-7-3 news/game-updates/wild-rift-patch-notes-7-3b news/game-updates/wild-rift-patch-notes-7-2a",
                        "wild-rift-patch-notes-7-3b/": f"<body><p>FIZZ</p><p>Taban Nitelikler</p><li>Taban Can: {can[0]} → 777</li>"}
            with mock.patch("ad_ara.indir", lambda adres: sayfalar[adres.split("game-updates/")[1]]):
                ciktilar = [(yama_notu.main(["--kaynak", str(k), "--paket", str(k / "veri.json")]), oyun.DOSYA.read_text(encoding="utf-8")) for _ in "ab"]
            self.assertEqual(ciktilar[0], ciktilar[1])
            self.assertEqual((ciktilar[0][0], oyun.oku()["taban"]["Fizz"]["hp"], oyun.oku()["yetenek"]["Fizz"]), (0, [can, [777, can[1]]], {"1": {"cd": [7, 6]}}))
            self.assertIn("1 not (7.3b–7.3b)", yazdir.call_args.args[0])
            # Yeni notlar taban saldırı hızını yazmıyor: eldeki kalır; oyundan okunan, kendi notundan sonra girer.
            oyun.yaz({**oyun.oku(), "taban": {"Fizz": {"hiz_taban": [None, 0.658]}}})
            with mock.patch("ad_ara.indir", lambda adres: sayfalar[adres.split("game-updates/")[1]]), \
                    mock.patch.dict(yama_notu.OYUNDAN, {"7.3b": [("Fizz", "hp", 1, can[1], 131), ("Yok", "hp", 1, 1, 2)]}):
                self.assertEqual(yama_notu.main(["--kaynak", str(k), "--paket", str(k / "veri.json")]), 0)
            self.assertEqual(oyun.oku()["taban"]["Fizz"], {"hiz_taban": [None, 0.658], "hp": [can, [777, 131]]})
            # Site biçimi değişti, iki nottan hiç değer çıkmadı: bilinen düzeltmeler silinmez.
            once = oyun.DOSYA.read_text(encoding="utf-8")
            with mock.patch.object(yama_notu, "notlar", return_value=[("7.3", "x"), ("7.3a", "y")]):
                self.assertEqual(yama_notu.main(["--kaynak", str(k), "--paket", str(k / "veri.json")]), 2)
            self.assertEqual(oyun.DOSYA.read_text(encoding="utf-8"), once)
            with mock.patch("ad_ara.indir", side_effect=OSError("ağ yok")):
                self.assertEqual(yama_notu.main(["--kaynak", str(k), "--paket", str(k / "veri.json")]), 2)



class NotlarTesti(unittest.TestCase):
    def test_kaynagin_yamasindan_bugune(self):
        """Kaynak 7.3 derken 7.4'ün notu işlenir; eski yama ve günü gelmemiş not alınmaz."""
        ad = "news/game-updates/wild-rift-patch-notes-7-"
        sayfalar = {"": " ".join(ad + x for x in ("2e", "10", "4", "3b", "3", "11"))}
        for x, gun in (("2e", "01"), ("3", "02"), ("3b", "03"), ("4", "04"), ("10", "05"), ("11", "20")):
            sayfalar[f"wild-rift-patch-notes-7-{x}/"] = f'<time dateTime="2026-12-{gun}T10:00:00.000Z"><time dateTime="2026-01-01T10:00:00.000Z">'
        with mock.patch("ad_ara.indir", lambda adres: sayfalar[adres.split("game-updates/")[1]]):
            simdi = datetime(2026, 12, 5, 10, tzinfo=timezone.utc)
            self.assertEqual([k for k, _ in yama_notu.notlar("7.3", simdi)], ["7.3", "7.3b", "7.4", "7.10"])
        self.assertTrue(yama_notu.yayinda("tarihsiz", simdi))


if __name__ == "__main__":
    unittest.main()
