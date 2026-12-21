"""etiket.py testleri (ağsız): python3 -m unittest -q"""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import etiket
from test_uret import AHRI_DOSYA, AHRI_ETIKET, AHRI_YETENEK, kaynak_yaz

SINYAL = etiket.sinyaller({"spells": AHRI_YETENEK})


class SinyalTesti(unittest.TestCase):
    def test_yetenek_yetenek_sinyal(self):
        self.assertEqual(SINYAL, {"I": ["iyilesme"], "1": ["buyu", "gercek"], "3": ["buyu", "kk.buyule"],
                                  "4": ["hareket"]})  # hız artışı (2) sinyal değildir

    def test_sozcuk_tuzaklari(self):
        def s(metin):
            return etiket.sinyaller({"spells": [{"name": "x", "description": metin}]}).get("I", [])
        self.assertEqual(s("子弹会弹跳到附近敌人"), [])  # sekme atılma değildir
        self.assertEqual(s("回复30法力值"), [])  # mana geri kazanımı iyileşme değildir
        self.assertEqual(s("回复自身10%已损失生命值"), ["iyilesme"])
        self.assertEqual(s("造成目标最大生命值4%（随等级成长）的物理伤害"), ["can_yuzde", "fiz"])
        self.assertEqual(s("击晕目标1秒并将其拉近"), ["kk.havaya", "kk.sersem"])
        self.assertEqual(s("使其移速降低40%，持续2秒"), ["kk.yavas"])
        self.assertEqual(s("降低敌人35%移动速度"), ["kk.yavas"])
        self.assertEqual(s("蓄力期间自身移速降低15%"), [])  # kendi yavaşlaması kontrol değildir

    def test_fazla_kayit_arti_yuvasinda_birlesir(self):
        d = {"spells": AHRI_YETENEK + [{"name": "e2", "description": "护盾"}, {"name": "r2", "description": "沉默"}]}
        self.assertEqual(etiket.sinyaller(d)["+"], ["kalkan", "kk.sustur"])

    def test_iz_yalniz_sinyal_degisince_degisir(self):
        sayi_degisti = [dict(y, description=y["description"].replace("2秒", "3秒").replace("40", "55"))
                        for y in AHRI_YETENEK]
        self.assertEqual(etiket.iz(etiket.sinyaller({"spells": sayi_degisti})), etiket.iz(SINYAL))
        self.assertNotEqual(etiket.iz({**SINYAL, "2": ["kalkan"]}), etiket.iz(SINYAL))


class CozTesti(unittest.TestCase):
    def test_gecerli_kayit(self):
        e, hata = etiket.coz(AHRI_ETIKET, SINYAL)
        self.assertEqual(hata, ["hareket:2: resmî metinde sinyal yok (yanlışsa düzelt; doğruysa `ek`e gerekçesiyle yaz)"])
        e, hata = etiket.coz(dict(AHRI_ETIKET, ek={"hareket:2": "wiki: hız artışı atılma sayıldı"}), SINYAL)
        self.assertEqual(hata, [])
        self.assertEqual(e, {"hasar": [0, 8, 2], "ani": 3, "surekli": 1, "saldiri": 0, "kritik": 0, "dayanik": 0,
                             "menzil": 1, "durtme": 1, "iyilesme": {"s": 1, "k": "I"},
                             "hareket": {"s": 2, "k": "24"}, "kk": {"s": 2, "tur": {"buyule": "3"}}})

    def test_hatalar(self):
        iyi = dict(AHRI_ETIKET, hareket="1:4")
        self.assertEqual(etiket.coz(iyi, SINYAL)[1], [])
        for degisen, beklenen in (
                ({"hasar": [5, 4, 0]}, "toplamı 10"), ({"hasar": [10, 0]}, "toplamı 10"), ({"ani": 4}, "ani 4: 0–3"),
                ({"menzil": 3}, "menzil 3: 0–2"), ({"kritik": True}, "kritik True"), ({"hareket": "1:41"}, "hareket '1:41'"),
                ({"hareket": "14"}, "hareket '14'"), ({"hareket": "0:4"}, "hareket '0:4'"), ({"kk": "2"}, "kk '2'"),
                ({"kk": "2 uydurma:3"}, "türler"), ({"kk": "2 buyule:3 buyule:4"}, "kk '2 buyule:3 buyule:4'"),
                ({"kk": "2 buyule:3 sersem:4"}, "kk.sersem:4: resmî metinde sinyal yok"),
                ({"hasar": [0, 10, 0], "ek": {"gercek": "x"}}, "ek gercek: gereksiz"),
                ({"ek": {"iyilesme:I": "x"}}, "ek iyilesme:I: gereksiz"), ({"guc": 1}, "bilinmeyen alan ['guc']")):
            with self.subTest(degisen=degisen):
                self.assertIn(beklenen, " | ".join(etiket.coz({**iyi, **degisen}, SINYAL)[1]))
        eksik = {k: v for k, v in iyi.items() if k != "durtme"}
        self.assertIn("durtme None", " | ".join(etiket.coz(eksik, SINYAL)[1]))
        self.assertIn("gercek: resmî metinde sinyal yok", " | ".join(etiket.coz(iyi, {"3": ["kk.buyule"],
                                                                     "I": ["iyilesme"], "1": ["hareket"], "4": ["hareket"]})[1]))
        self.assertIn("gerekçesi", " | ".join(etiket.coz(dict(iyi, hareket="2:24", ek={"hareket:2": " "}), SINYAL)[1]))

    def test_etiketsiz_sinyal_ve_oneri(self):
        ham = dict(AHRI_ETIKET, hareket="1:4")
        self.assertEqual(etiket.etiketsiz({k: v for k, v in ham.items() if k not in ("kk", "iyilesme")}, SINYAL),
                         [("iyilesme", "I"), ("kk.buyule", "3")])
        self.assertEqual(etiket.etiketsiz(ham, SINYAL), [])
        o = etiket.oneri(["marksman"], {"1": ["fiz", "kk.yavas"], "2": ["kk.sersem", "kk.yavas"], "3": ["kk.kok"]})
        self.assertEqual((o["hasar"], o["kk"], o["saldiri"]), ([10, 0, 0], "3 sersem:2 kok:3 yavas:12", 3))
        self.assertEqual(etiket.coz(o, {"1": ["fiz", "kk.yavas"], "2": ["kk.sersem", "kk.yavas"], "3": ["kk.kok"]})[1], [])
        self.assertEqual(etiket.oneri([], {})["hasar"], [10, 0, 0])
        self.assertEqual(etiket._onda([1, 1, 1]), [4, 3, 3])


class YapiTesti(unittest.TestCase):
    OLCU = etiket.yapi_olcusu(AHRI_DOSYA)

    def coz(self, yapi, roller=("mage",), ek=None, esyalar=None, koridorlar=("mid",), runler=None):
        return etiket.yapi_coz({"yapi": yapi, "ek": ek or {}}, list(koridorlar), list(roller), self.OLCU, esyalar, runler)

    def test_olcu(self):
        self.assertEqual(self.OLCU, {"ad": 0, "ap": 60, "mana": True, "vurus": False, "can": False,
                                     "iyilesme": True, "kalkan": False})
        d = {"hero": {"mp": "200", "mpperlevel": "0"}, "spells": [
            {"name": "q", "description": "普攻造成（+75%额外攻击力）（+3%额外生命值）物理伤害，回复12.5%总攻击力生命值"}]}
        self.assertEqual(etiket.yapi_olcusu(d), {"ad": 88, "ap": 0, "mana": False, "vurus": True, "can": True,
                                                 "iyilesme": True, "kalkan": False})  # enerji mana değildir

    def test_gecerli_yapi(self):
        e, hata, uyari = self.coz({"mid": "ani_buyucu buyu mana calma +tear +yok", "support": "buyuleyici buyu takim"},
                                  roller=("mage", "support"), esyalar={"tear"}, koridorlar=("mid", "support"))
        self.assertEqual(hata, [])
        self.assertEqual(uyari, ["yapi mid: imza eşyası pakette yok, yok sayıldı (yok)"])
        self.assertEqual(e, {"mid": {"sinif": "ani_buyucu", "olcek": "buyu", "sapma": ["mana", "calma"], "imza": ["tear"]},
                             "support": {"sinif": "buyuleyici", "olcek": "buyu", "sapma": ["takim"], "imza": []}})

    def test_anahtar_istege_bagli(self):
        yapi = {"mid": "ani_buyucu buyu mana @electrocute +tear", "support": "ani_buyucu buyu @yok"}
        e, hata, uyari = self.coz(yapi, koridorlar=("mid", "support"), runler={"electrocute"})
        self.assertEqual(hata, [])
        self.assertEqual(e["mid"], {"sinif": "ani_buyucu", "olcek": "buyu", "sapma": ["mana"], "imza": ["tear"],
                                    "anahtar": "electrocute"})
        self.assertNotIn("anahtar", e["support"])  # pakette olmayan rün: motor türetir
        self.assertEqual(uyari, ["yapi support: anahtar rün pakette yok, yok sayıldı (yok)"])
        self.assertIn("[@anahtar]", " | ".join(self.coz({"mid": "ani_buyucu buyu @a @b"})[1]))

    def test_hatalar(self):
        for yapi, beklenen in (
                (None, "heronun koridorları yazılmalı (mid)"), ({"top": "ani_buyucu buyu"}, "heronun koridorları"),
                ({"mid": "buyucu buyu"}, "'<sınıf> <ölçek>"), ({"mid": "ani_buyucu"}, "'<sınıf> <ölçek>"),
                ({"mid": "ani_buyucu ap"}, "ölçekler fiz buyu karma"), ({"mid": "ani_buyucu buyu guc"}, "sapmalar"),
                ({"mid": "ani_buyucu buyu mana mana"}, "en çok 3 sapma"),
                ({"mid": "ani_buyucu buyu mana hiz calma takim"}, "en çok 3 sapma"),
                ({"mid": "ani_buyucu buyu +a +b +c"}, "+imza +imza"),
                ({"mid": "nisanci buyu"}, "yapi.sinif: sınıf role uymuyor (mage)"),
                ({"mid": "ani_buyucu fiz"}, "yapi.olcek: ölçek oran yönüne uymuyor (fiziksel 0, büyü 60)"),
                ({"mid": "ani_buyucu buyu kilic can"}, "yapi.can: sapmanın metinde dayanağı yok"),
                ({"mid": "ani_buyucu buyu kilic"}, "yapi.kilic: sapmanın metinde dayanağı yok")):
            with self.subTest(yapi=yapi):
                self.assertIn(beklenen, " | ".join(self.coz(yapi)[1]))
        self.assertEqual(self.coz({"mid": "ani_buyucu karma hiz"})[1], [])  # karma ve hız ölçüsüz
        self.assertEqual(self.coz({"mid": "ani_buyucu fiz"}, ek={"yapi.olcek": "build fiziksel"})[1], [])
        self.assertIn("ek yapi.olcek: gereksiz", " | ".join(self.coz({"mid": "ani_buyucu buyu"}, ek={"yapi.olcek": "x"})[1]))
        self.assertEqual(etiket.coz(dict(AHRI_ETIKET, hareket="1:4", ek={"yapi.olcek": "x"}), SINYAL)[1], [])  # yapı gerekçesi

    def test_oneri(self):
        self.assertEqual(etiket.yapi_oneri(["mid", "support"], ["mage"], self.OLCU),
                         {"mid": "ani_buyucu buyu", "support": "ani_buyucu buyu"})
        o = etiket.yapi_oneri(["top"], [], dict(self.OLCU, ad=90))
        self.assertEqual(o, {"top": "dalici fiz"})
        self.assertEqual(etiket.yapi_coz({"yapi": o}, ["top"], ["fighter"], dict(self.OLCU, ad=90))[1], [])


class KomutTesti(unittest.TestCase):
    def setUp(self):
        self.gecici = tempfile.TemporaryDirectory()
        self.klasor = kaynak_yaz(self.gecici.name)
        self.dosya = Path(self.gecici.name) / "etiket.json"
        self.yama = mock.patch.object(etiket, "DOSYA", self.dosya)
        self.yama.start()
        self.dosya.write_text(json.dumps({"_not": "n", "Ahri": dict(AHRI_ETIKET, hareket="1:4")}))

    def tearDown(self):
        self.yama.stop()
        self.gecici.cleanup()

    def kos(self, *arg):
        with mock.patch("builtins.print") as yazdir:
            kod = etiket.main(["--kaynak", str(self.klasor), *arg])
        return kod, "\n".join(str(c.args[0]) for c in yazdir.call_args_list)

    def test_denetle_muhurle_dongusu(self):
        kod, cikti = self.kos("denetle")
        self.assertEqual(kod, 0)
        self.assertIn("· Ahri: mühürsüz", cikti)
        self.assertIn("1/1 hero etiketli · hatalı 0 · mühür bekleyen 1", cikti)
        kod, cikti = self.kos("muhurle")
        self.assertIn("mühür bekleyen 0 · mühürlenen 1", cikti)
        yazilan = self.dosya.read_text()
        self.assertEqual(json.loads(yazilan)["Ahri"]["iz"], etiket.iz(SINYAL))
        self.assertEqual(len(yazilan.splitlines()), 4)  # { · _not · hero başına bir satır · }
        self.assertIn('"_not": "n"', yazilan)
        self.assertEqual(self.kos("denetle"), (0, "SONUÇ: denetle ✓ 1/1 hero etiketli · hatalı 0 · mühür bekleyen 0"))

    def test_hatali_etiket_muhurlenmez(self):
        self.dosya.write_text(json.dumps({"Ahri": dict(AHRI_ETIKET, hareket="1:4", kalkan="1:12"), "Yok": AHRI_ETIKET}))
        kod, cikti = self.kos("muhurle")
        self.assertEqual(kod, 1)
        self.assertIn("✗ Ahri: kalkan:1", cikti)
        self.assertIn("✗ Yok: kaynakta böyle hero yok", cikti)
        self.dosya.write_text(json.dumps({"Ahri": dict(AHRI_ETIKET, hareket="1:4", yapi={"mid": "nisanci buyu"})}))
        self.assertIn("✗ Ahri: yapi.sinif", self.kos("muhurle")[1])  # yapı hatası da mühürü durdurur
        self.assertNotIn("iz", json.loads(self.dosya.read_text())["Ahri"])

    def test_ozet_metin_ve_kullanim_hatasi(self):
        self.dosya.write_text("{}")
        kod, cikti = self.kos("ozet")
        self.assertIn(" 3  12 kk.buyule(2) buyu", cikti)
        self.assertIn(" yapı ölçüsü: fiziksel 0 · büyü 60 · mana iyilesme", cikti)
        self.assertIn("SONUÇ: ozet ✓ 1 hero · etiketsiz kalan 1", cikti)
        self.assertIn("1 q: 造成145真实伤害", self.kos("metin", "Ahri")[1])
        self.assertEqual(self.kos("ozet", "Kimse"), (2, "SONUÇ: ozet ✗ bilinmeyen ya da etiketsiz hero: Kimse"))
        (self.klasor / "hero" / "10038.json").unlink()
        self.assertEqual(self.kos("denetle")[0], 0)  # etiket yok: okunacak hero dosyası da yok
        self.dosya.write_text(json.dumps({"Ahri": AHRI_ETIKET}))
        self.assertEqual(self.kos("denetle")[0], 2)  # kaynak okunamadı


if __name__ == "__main__":
    unittest.main()
