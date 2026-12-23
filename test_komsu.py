"""komsu.py testleri: uzaklık ölçüsü ve sıra. Ağsız."""

import unittest

import komsu


class KomsuTesti(unittest.TestCase):
    def test_birim_farki_sirayi_bozmaz(self):
        v = {"yeni": {"hp": 500, "zirh": 50}, "can": {"hp": 500}, "zirh": {"zirh": 50, "hp": 400}, "bos": {}}
        self.assertEqual([ad for _, ad in komsu.en_yakin("yeni", v, set(v))], ["zirh", "can", "bos"])
        self.assertEqual(komsu.en_yakin("yeni", v, {"yeni"}), [])  # kendisi komşusu değildir

    def test_esitlikte_ada_gore(self):
        v = {ad: {"x": 1} for ad in "cab"}
        self.assertEqual(komsu.en_yakin("c", v, set(v)), [(0.0, "a"), (0.0, "b")])

    def test_hero_vektoru(self):
        olcu = {"ad": 0, "ap": 300, "mana": True, "vurus": False}
        v = komsu.hero_ozellikleri(["mage"], {"1": ["kk.kok"], "4": ["kk.kok", "kalkan"]}, olcu)
        self.assertEqual(v, {"rol.mage": 1, "buyu_payi": 1, "olcu.mana": 1, "kk.kok": 2, "kalkan": 1})
        self.assertEqual(komsu.hero_ozellikleri([], {}, {"ad": 0, "ap": 0})["buyu_payi"], .5)

    def test_esya_ve_run_vektoru(self):
        e = {"ozellik": {"ap": 80}, "turler": ["magical"], "bot": False}
        self.assertEqual(komsu.esya_ozellikleri("esya", e, ["ani"]), {"sinyal.ani": 1, "ozellik.ap": 80, "tur.magical": 1})
        self.assertEqual(komsu.esya_ozellikleri("run", {"yuva": 0, "yol": "keystone"}, []), {"anahtar": 1})


if __name__ == "__main__":
    unittest.main()
