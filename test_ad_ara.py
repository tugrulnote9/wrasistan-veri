"""ad_ara.py testleri (ağsız)."""

import unittest

import ad_ara


class AdAraTesti(unittest.TestCase):
    def test_yama_adlari(self):
        y = ad_ara.yamalar("news/game-updates/wild-rift-4-3a-yama-notlari news/game-updates/wild-rift-patch-notes-53b "
                           "news/game-updates/wild-rift-patch-notes-7-3 news/game-updates/wild-rift-patch-notes-7-10 news/game-updates/patch-7-2-ranked-changes")
        self.assertEqual(sorted(y), ["4.3a", "5.3b", "7.10", "7.3"])

    def test_satir_ve_esleme(self):
        en = ad_ara.satirlar("<script>x</script><h4>Brutal</h4><li>Damage: 5 → 7</li><h4>Tyrant</h4><li>9</li>")
        tr = ad_ara.satirlar("<h4>Gaddar</h4><li>Hasar: 5 → 7</li><p>Ek satır 3</p><h4>Zalim</h4><li>9</li>")
        self.assertEqual(en, ["Brutal", "Damage: 5 → 7", "Tyrant", "9"])
        e = ad_ara.esle(en, tr)
        self.assertEqual((e["Brutal"], e["Tyrant"]), ("Gaddar", "Zalim"))


if __name__ == "__main__":
    unittest.main()
