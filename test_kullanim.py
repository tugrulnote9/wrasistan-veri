"""kullanim.py testleri (ağsız)."""

import tempfile
import unittest
from pathlib import Path

import kullanim
import sayi


def yetenek(*turler, cd=8):
    return {**({"cd": cd} if cd else {}), "etki": [{"tur": t, "taban": 1} for t in turler]}


class KullanimTesti(unittest.TestCase):
    def test_yazim(self):
        self.assertEqual(kullanim.coz("1,3.75,v.33,t1,2a,0,5y"), [{}, {"kez": 3.75}, {"kez": 0.33, "nasil": "saldiri"}, {"nasil": "tum"},
                                                               {"kez": 2, "yerine": True}, {"kez": 0}, {"kez": 5, "surer": True}])
        self.assertEqual(kullanim.coz("1+2u,2+1uy"), [{"ulti": 2}, {"kez": 2, "ulti": 1, "surer": True}])
        for bozuk in ("", "x", "1,,2", "-1", "1.", "a", "1 ,2"):
            self.assertIsNone(kullanim.coz(bozuk), bozuk)

    def test_iz_sayidan_etkilenmez(self):
        a, b, c = ("造成40魔法伤害（40+60%法术强度）", "造成55.5魔法伤害（55.5+7%法术强度）", "造成40物理伤害（40+60%法术强度）")
        self.assertEqual(kullanim.iz(a), kullanim.iz(b))
        self.assertNotEqual(kullanim.iz(a), kullanim.iz(c))

    def test_sorulacak_yer(self):
        duz = "造成40魔法伤害。"
        self.assertFalse(kullanim.belirsiz("1", yetenek("buyu", "kalkan"), duz))
        self.assertFalse(kullanim.belirsiz("I", {}, duz))
        for y, s, t in (("I", yetenek("buyu"), duz), ("1", yetenek("buyu", cd=0), duz), ("1", yetenek("buyu", "fiz"), duz),
                        ("1", yetenek("buyu"), "每0.5秒造成40魔法伤害"), ("1", yetenek("buyu"), "攻击3次，造成40魔法伤害")):
            self.assertTrue(kullanim.belirsiz(y, s, t), t)
        self.assertFalse(kullanim.belirsiz("1", yetenek("buyu"), "造成40魔法伤害，每次对小兵造成50%伤害"))

    def test_isle(self):
        t = "每秒造成40魔法伤害"
        s = yetenek("buyu", "fiz")
        self.assertIsNone(kullanim.isle("1", s, t, "2,v1@" + kullanim.iz(t)))
        self.assertEqual([(e.get("kez"), e.get("nasil")) for e in s["etki"]], [(2, None), (None, "saldiri")])
        s = yetenek("buyu", "fiz")
        self.assertEqual(kullanim.isle("1", s, t, "2,0@eski"), "metin değişti")
        self.assertEqual([e["kez"] for e in s["etki"]], [2, 0])

    def test_yargisiz_temkinli(self):
        for kayit in (None, "1@x", "bozuk"):
            s = yetenek("buyu", "fiz", "iyi", "iyi", "kalkan")
            self.assertTrue(kullanim.isle("1", s, "造成", kayit))
            self.assertEqual([e.get("kez", 1) for e in s["etki"]], [1, 0, 1, 0, 1])
        s = yetenek("buyu")
        kullanim.isle("I", s, "造成", None)
        self.assertEqual(s["etki"][0]["kez"], 0)
        self.assertTrue(kullanim.isle("1", {}, "", "1@x"))

    def test_dosya(self):
        elle = kullanim.oku()
        for hero, yuvalar in elle.items():
            self.assertTrue(yuvalar and set(yuvalar) <= set(sayi.YUVALAR), hero)
            for kayit in yuvalar.values():
                self.assertRegex(kayit, r"@[0-9a-f]{6}$", hero)
                self.assertIsNotNone(kullanim.coz(kayit.partition("@")[0]), hero)
        with tempfile.TemporaryDirectory() as g:
            kullanim.yaz(elle, Path(g) / "k.json")
            self.assertEqual((Path(g) / "k.json").read_text(), kullanim.DOSYA.read_text())


if __name__ == "__main__":
    unittest.main()
