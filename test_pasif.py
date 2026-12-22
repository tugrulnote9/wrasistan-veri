"""pasif.py testleri: yazım, satır kapsamı, mühür, önceki paketten kalma. Ağsız."""

import unittest

import metin
import pasif

KAYNAK = "造成80（+9%法术强度）魔法伤害，冷却9秒。\n范围650。"
S = metin.SAYI.findall(KAYNAK)
METIN = {"esya": {"luden": {"tr": "Vurur.\nGörür.", "iz": metin.iz(KAYNAK)}}, "run": {}}
KAYNAKLAR = {"esya": {"luden": (KAYNAK, "")}, "run": {}}


def kayit(*satir, iz=None):
    return {"satir": list(satir), "iz": iz or metin.iz(KAYNAK)}


def uygula(ham, onceki=None, **alan):
    x = {"id": "luden", "kademe": 3, "bot": False, **alan}
    bulgu = pasif.uygula([x], "esya", KAYNAKLAR, {"esya": {"luden": ham} if ham else {}, "run": {}}, METIN, onceki)
    return x["pasif"], bulgu


class PasifTesti(unittest.TestCase):
    def test_yazim(self):
        for yazim, beklenen in {
                "buyu {1}+{2}ap @yetenek/{3}": {"tur": "buyu", "taban": 80, "oran": {"ap": 0.09}, "tetik": "yetenek", "cd": 9},
                "y:fiz 6.5%simdiki *2 @saldiri:3": {"tur": "fiz", "kim": "yakin", "taban": 6.5, "olcu": "simdiki", "kat": 2,
                                                   "tetik": "saldiri", "n": 3},
                "kalkan 20-140 @az/55-25": {"tur": "kalkan", "taban": [20, 140], "tetik": "az", "cd": [55, 25]},
                "b:ap 40 birikim": {"tur": "ap", "kim": "buyu", "taban": 40, "birikim": True},
                "buyu 125 @esik:25:2.5/25": {"tur": "buyu", "taban": 125, "tetik": "esik", "n": 25, "pencere": 2.5, "cd": 25},
                "as 30 @destek ~6": {"tur": "as", "taban": 30, "tetik": "destek", "sure": 6},
                "fiz 5 *3 *{1}%": {"tur": "fiz", "taban": 5, "kat": 2.4}, "fiz 5 *-60%": {"tur": "fiz", "taban": 5, "kat": 0.4},
                "yinele 1 @vurus_tam:4": {"tur": "yinele", "taban": 1, "tetik": "vurus_tam", "n": 4}}.items():
            self.assertEqual(pasif.coz(yazim, S), beklenen, yazim)

    def test_bozuk_yazim(self):
        for yazim in ("yok 5", "buyu", "buyu 5ap2", "buyu 5+6", "buyu 5 @hic", "buyu 5 ap", "buyu 5 *%", "buyu 5+6%azami", "buyu 5-6ap", "x:buyu 5"):
            with self.assertRaises(pasif.Bozuk, msg=yazim):
                pasif.coz(yazim, S)

    def test_her_satir_ya_sayilir_ya_nedeniyle_disarida(self):
        m = METIN["esya"]["luden"]
        self.assertIsNone(pasif.sorun(kayit("buyu {1}", "-gorus"), m, KAYNAK))
        for ham, neden in ((kayit("buyu {1}"), "1 satır"), (kayit("buyu {1}", "-keyfi"), "bilinmeyen neden"), (kayit("buyu {9}", "-gorus"), "index"),
                           (kayit("buyu {1}", "-gorus", iz="0"), "anlatım")):
            self.assertIn(neden, pasif.sorun(ham, m, KAYNAK))

    def test_paket(self):
        dogru = [{"tur": "buyu", "taban": 80}]
        self.assertEqual(uygula(kayit("buyu {1}", "-gorus")), (dogru, []))
        onceki = [{"id": "luden", "pasif": dogru}]
        for ham in (None, kayit("buyu {1}", "-gorus", iz="0")):
            p, bulgu = uygula(ham, onceki)
            self.assertEqual((p, bulgu[0][0]), (dogru, "⚠"))
        self.assertEqual(uygula(None, kademe=2), ([], []))
        self.assertEqual(uygula(kayit("buyu {1}", "-gorus"), kademe=1, bot=True)[0], dogru)


if __name__ == "__main__":
    unittest.main()
