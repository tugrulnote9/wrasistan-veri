"""etki.py testleri (ağsız): python3 -m unittest -q"""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import etiket
import etki
from test_uret import RUN_METNI, kaynak_yaz


class MetinTesti(unittest.TestCase):
    def test_duz_sablonlari_icten_disa_cozer(self):
        self.assertEqual(etki.duz("Gain a {{WRtip|shield|kalkan}} for {{as|120 (+ {{fd|4.5}}% '''maximum''' mana)}}."),
                         "Gain a kalkan for 120 (+ 4.5% maximum mana).")
        self.assertEqual(etki.duz("{{pp|60 to 210 for 15}} dmg, {{rd|9%|5%}} [[Dash|dash]]<br />{{sti|cd|6}} {{bilinmez|a|x=1}}"),
                         "60–210 dmg, 9%/5% dash cd 6 a")
        self.assertEqual(etki.duz("you gain {{adaptive|wr=true|4 to 40}}"), "you gain adaptive force 4 to 40")

    def test_run_metni_cok_satirli_alanlari_toplar(self):
        metin = etki.run_metni(RUN_METNI % "Electrocute")
        self.assertTrue(metin.startswith("Passive: Applying 3 stacks"))
        self.assertTrue(metin.endswith("Adaptive damage. Also grants adaptive force 4."))  # cooldown alanı girmez
        self.assertEqual(etki.sinyaller("run", metin), ["ani", "hasar"])

    def test_esya_sinyali_metin_ozellik_ve_sinir(self):
        kayit = {"ozellik": {"armpen": 30, "hsp": 0}, "sinir": ["Lifeline"]}
        self.assertEqual(etki.sinyaller("esya", "Inflicts 50% Grievous Wounds. Gain 20% Slow resist.", kayit),
                         ["can_simidi", "yara", "zirh_del"])  # yavaşlatma direnci yavaşlatma değildir
        self.assertEqual(etki.sinyaller("esya", "slows enemies by 30%", {"ozellik": {}, "sinir": []}), ["yavaslat"])
        bos = {"ozellik": {}, "sinir": []}
        self.assertEqual(etki.sinyaller("esya", "Increases Ability Power by 30%.", bos), ["buyu_guc"])
        self.assertEqual(etki.sinyaller("esya", "Gain bonus attack damage equal to 50% base AD.", bos), ["taban_sald"])
        self.assertEqual(etki.sinyaller("esya", "Increases ability power by 40 for 5 seconds.", bos), [])  # düz artış
        self.assertTrue(etki.kapsamda({"kademe": 2, "bot": True}))
        self.assertFalse(etki.kapsamda({"kademe": 2, "bot": False}))


class CozTesti(unittest.TestCase):
    SINYAL = ["yara", "zirh_del"]

    def test_gecerli_ve_hatalar(self):
        self.assertEqual(etki.coz("esya", {"yara": 3, "iz": "x"}, self.SINYAL), ({"yara": 3}, []))
        self.assertEqual(etki.coz("esya", {}, []), ({}, []))  # etkisiz kayıt da etikettir
        for ham, beklenen in (
                ({"uydurma": 2}, "bilinmeyen anahtar ['uydurma']"), ({"yara": 0}, "yara 0: 1–3"),
                ({"yara": True}, "yara True: 1–3"), ({"diken": 2}, "diken: metinde sinyali yok"),
                ({"ani": 2}, "bilinmeyen anahtar ['ani']"),  # rün anahtarı eşyada geçmez
                ({"yara": 1, "zirh_del": 1, "diken": 1, "kilic": 1, "ek": {"diken": "g", "kilic": "g"}}, "4 etki: en çok 3"),
                ({"yara": 2, "ek": {"diken": "g"}}, "yalnız etiketteki anahtarlar"),
                ({"diken": 2, "ek": {"diken": " "}}, "gerekçesi")):
            with self.subTest(ham=ham):
                self.assertIn(beklenen, " | ".join(etki.coz("esya", ham, self.SINYAL)[1]))
        self.assertEqual(etki.coz("esya", {"diken": 2, "ek": {"diken": "metin başka sözcük kullanıyor"}}, self.SINYAL),
                         ({"diken": 2}, []))
        self.assertEqual(etki.oneri("esya", self.SINYAL), {"yara": 2, "zirh_del": 2})


class BirikimTesti(unittest.TestCase):
    METIN = "Gains 20 bonus health every 15 seconds, stacking up to 150 bonus health and 2.5 mana."

    def test_sinyal_yalniz_kalici_yukte(self):
        bos = {"ozellik": {}, "sinir": []}
        self.assertIn("birikir", etki.sinyaller("esya", self.METIN, bos))
        self.assertIn("birikir", etki.sinyaller("esya", "grant you permanent bonus health", bos))
        for metin in ("Generates a charge every 3.3 seconds, up to 3 charges.", "stacking up to 5 times for 6 seconds"):
            self.assertNotIn("birikir", etki.sinyaller("esya", metin, bos))
        self.assertNotIn("birikir", etki.sinyaller("run", self.METIN))

    def test_cozum_ve_hatalar(self):
        def coz(deger, sinyal=("birikir",)):
            return etki.birikim({} if deger is None else {"birikir": deger}, sinyal, self.METIN)
        self.assertEqual(coz({"tur": "zaman", "hp": 150, "mana": 2.5}),
                         ({"tur": "zaman", "ozellik": {"hp": 150, "mana": 2.5}}, []))
        self.assertEqual(coz({"tur": "olay"}), ({"tur": "olay", "ozellik": {}}, []))
        self.assertEqual(coz("yok"), (None, []))
        self.assertEqual(coz(None, ()), (None, []))
        for deger, sinyal, beklenen in ((None, ["birikir"], "alan yazılmamış"), ("yok", [], "sinyali yok"),
                                        ({"tur": "hep"}, ["birikir"], "tur zaman"), ("zaman", ["birikir"], "tur zaman"),
                                        ({"tur": "olay", "hp": 0}, ["birikir"], "pozitif"),
                                        ({"tur": "olay", "hp": 50}, ["birikir"], "sayı metinde yok"),  # 150'nin parçası
                                        ({"tur": "olay", "mana": 2}, ["birikir"], "sayı metinde yok")):
            with self.subTest(deger=deger):
                self.assertIn(beklenen, " | ".join(coz(deger, sinyal)[1]))

    def test_gunluk_uretim_durmaz_gecici_olur(self):
        def uret(ham):
            x = {"id": "asa", "kademe": 3, "bot": False, "ozellik": {}, "sinir": []}
            ham = ham | {"iz": etiket.iz(etki.sinyaller("esya", self.METIN, x))}
            bulgu = etki.paket_etkileri([x], [], {"esya": {"asa": self.METIN}, "run": {}}, {"esya": {"asa": ham}, "run": {}})
            return x["birikir"], x["gecici"], [s for s, _ in bulgu]
        self.assertEqual(uret({"birikir": {"tur": "zaman", "hp": 150}}), ({"tur": "zaman", "ozellik": {"hp": 150}}, False, []))
        self.assertEqual(uret({}), (None, True, ["⚠"]))
        self.assertEqual(uret({"birikir": {"tur": "zaman", "hp": 160}}),
                         ({"tur": "zaman", "ozellik": {"hp": 160}}, True, ["⚠"]))


class KomutTesti(unittest.TestCase):
    def setUp(self):
        self.gecici = tempfile.TemporaryDirectory()
        self.klasor = kaynak_yaz(self.gecici.name)
        self.dosya = Path(self.gecici.name) / "etki.json"
        self.yama = mock.patch.object(etki, "DOSYA", self.dosya)
        self.yama.start()
        self.yaz({"mortal_reminder": {"yara": 3}}, {"electrocute": {"ani": 3}})

    def tearDown(self):
        self.yama.stop()
        self.gecici.cleanup()

    def yaz(self, esya, run):
        self.dosya.write_text(json.dumps({"_not": "n", "esya": esya, "run": run}))

    def kos(self, *arg):
        with mock.patch("builtins.print") as yazdir:
            kod = etki.main(["--kaynak", str(self.klasor), *arg])
        return kod, "\n".join(str(c.args[0]) for c in yazdir.call_args_list)

    def test_denetle_muhurle_dongusu(self):
        kod, cikti = self.kos("denetle")
        self.assertEqual(kod, 0)
        self.assertIn("· mortal_reminder: mühürsüz · etiketsiz sinyal zirh_del", cikti)
        self.assertIn("2/23 kayıt etiketli · hatalı 0 · mühür bekleyen 2", cikti)
        self.assertIn("mühür bekleyen 1 · mühürlenen 1", self.kos("muhurle", "electrocute")[1])
        self.assertIn("mühür bekleyen 0 · mühürlenen 1", self.kos("muhurle")[1])
        yazilan = self.dosya.read_text()
        self.assertEqual(json.loads(yazilan)["esya"]["mortal_reminder"], {"yara": 3, "iz": etiket.iz(["yara", "zirh_del"])})
        self.assertEqual(len(yazilan.splitlines()), 9)  # { · _not · iki bölüm (aç, kayıt, kapa) · }
        self.assertIn('"_not": "n"', yazilan)
        self.assertEqual(self.kos("denetle"), (0, "SONUÇ: denetle ✓ 2/23 kayıt etiketli · hatalı 0 · mühür bekleyen 0"))

    def test_hatali_etiket_muhurlenmez(self):
        self.yaz({"mortal_reminder": {"diken": 3}, "long_sword": {}}, {"yok": {}})
        kod, cikti = self.kos("muhurle")
        self.assertEqual(kod, 1)
        self.assertIn("✗ mortal_reminder: diken: metinde sinyali yok", cikti)
        self.assertIn("✗ long_sword: kaynakta böyle esya yok ya da kapsam dışı", cikti)
        self.assertIn("✗ yok: kaynakta böyle run yok ya da kapsam dışı", cikti)
        self.assertNotIn("iz", json.loads(self.dosya.read_text())["esya"]["mortal_reminder"])

    def test_ozet_metin_ve_kullanim_hatasi(self):
        kod, cikti = self.kos("ozet", "-n", "3")
        self.assertIn("boots · k1 bot 300 msflat25 · sinyal: —", cikti)
        self.assertIn("SONUÇ: ozet ✓ 3 kayıt · etiketsiz kalan 21", cikti)
        self.assertIn("winter · k3 2600 mana500 · sinyal: kontrol mana_guc saglam", self.kos("ozet", "winter")[1])
        self.assertEqual(self.kos("metin", "serylda"), (0, "Inflicts 50% Grievous Wounds for 3 seconds."))
        self.assertEqual(self.kos("ozet", "kimse"), (2, "SONUÇ: ozet ✗ kaynakta böyle eşya ya da rün yok: kimse"))
        (self.klasor / "run" / "electrocute.txt").unlink()
        self.assertEqual(self.kos("denetle")[0], 2)  # kaynak okunamadı


if __name__ == "__main__":
    unittest.main()
