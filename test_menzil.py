"""menzil.py testleri: wiki tablosu, şablon okuma, kaynak sırası. Ağsız."""

import unittest

import menzil

MODUL = '''  ["Annie"] = {
    ["id"]           = 10036,
    ["stats"] = {
      ["range"]      = 550,
    },
  },
  ["Yeni"] = {
    ["id"]           = 10999,
    ["stats"] = {
    },
  },
  ["Vel'Koz"] = {
    ["id"]           = 10129,
    ["stats"] = {
      ["range"]      = 0,
'''


def uygula(wiki, pc, onceki=None):
    h = {"id": "Annie", "no": 1}
    bulgu = menzil.uygula([h], wiki, pc, onceki)
    return h["menzil"], bulgu


class MenzilTesti(unittest.TestCase):
    def test_tablo_eksik_menzil_sonraki_heroya_tasmaz(self):
        self.assertEqual(menzil.saldiri(MODUL), {10036: ("Annie", 550), 10129: ("Vel'Koz", 0)})

    def test_sablon(self):
        for alan, beklenen in {
                "|range        = {{WRtip|centered range|icononly = true}} {{tt|1500|son}}": (1500, True),
                "|target range = 800<!--": (800, True),
                "|range        = Global": (menzil.DUNYA, True),
                "|target range = {{ap|350 to 450 3}}": (350, True),
                "|range  = {{tt|-95|geri}}\n|effect radius = 90 / 225": (225, False),
                "|width = 120": (None, False)}.items():
            self.assertEqual(menzil.yetenek(alan), beklenen, alan)

    def test_kaynak_sirasi(self):
        wiki = {"1": {"v": 550, "1": "|range = 700", "2": "|effect radius = 300", "3": "|effect radius = 300"}}
        self.assertEqual(uygula(wiki, {"annie": [625, 600, 0, 800, 25000]}),
                         ({"v": 550, "1": 700, "2": 300, "3": 800, "4": 25000}, []))
        self.assertEqual(uygula({"1": {"v": 175}}, {"annie": [125, 25000, 0, 0, 25000]})[0],
                         {"v": 175, "1": 175, "2": 175, "3": 175, "4": 175})
        self.assertEqual(uygula({"1": {"v": 0}}, {"annie": [525, 500, 0, 4294967295, 4294967295]})[0],
                         {"v": 525, "1": 500, "2": 525, "3": 525, "4": menzil.DUNYA})

    def test_uzaktan_vuran_yetenek(self):
        """Orianna'nın topu: sayı yarıçaptan değil topun vardığı yerden; kaynakta büyüğü varsa o kalır."""
        h = {"id": "Orianna", "no": 1}
        menzil.uygula([h], {"1": {"v": 550, "1": "|range = 825", "2": "|effect radius = 225"}}, {"orianna": [550, 825, 0, 1120, 2000]})
        self.assertEqual(h["menzil"], {"v": 550, "1": 825, "2": 1050, "3": 1120, "4": 2000})

    def test_kaynak_yoksa_onceki_paket(self):
        eski = {"v": 550}
        self.assertEqual(uygula({}, {}, [{"id": "Annie", "menzil": eski}]), (eski, []))
        m, bulgu = uygula({}, {})
        self.assertEqual((m, bulgu[0][0]), ({}, "⚠"))


if __name__ == "__main__":
    unittest.main()
