"""uret.py ve lua.py testleri (ağsız): python3 -m unittest -q"""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import lua
import uret


class LuaTesti(unittest.TestCase):
    def test_veri_alt_kumesi(self):
        metin = """-- baş yorumu
        return {
            ["A b"] = { ["id"] = 7, tier = 3, ["menu"] = { ["physical"] = true, x = false }, z = nil },
            ["Liste"] = {"x", 'y\\'z', [[uzun
dize]], -1.5, 0x1F, 2e3},  --[[ uzun
            yorum ]]
            ["boş"] = {};
        }"""
        self.assertEqual(lua.oku(metin), {
            "A b": {"id": 7, "tier": 3, "menu": {"physical": True, "x": False}, "z": None},
            "Liste": ["x", "y'z", "uzun\ndize", -1.5, 31, 2000.0], "boş": []})

    def test_bozuk_girdi_sessiz_gecmez(self):
        for metin, neden in (("{ }", "return"), ("return { a = }", "değer"), ("return { 'x' ", "bekleniyordu"),
                             ("return { a = 1, a = 2 }", "yinelenen"), ("return { 1, a = 2 }", "hem sıralı"),
                             ("return { \"kapanmaz }", "kapanmayan dize"), ("return {} fazla", "fazla"),
                             ("return { a = f(1) }", "değer"), ("return { a = '\\q' }", "kaçış"),
                             ("--[[ return {}", "kapanmayan yorum"), ("return { [[x }", "uzun dize")):
            with self.subTest(metin=metin), self.assertRaisesRegex(lua.LuaHatasi, neden):
                lua.oku(metin)


ESYA_LUA = """return {
    ["Long Sword"] = { ["id"] = 1, ["tier"] = 1, ["menu"] = { ["physical"] = true }, ["stats"] = { ["ad"] = 10 }, ["buy"] = 350 },
    ["Tear"] = { ["id"] = 2, ["tier"] = 1, ["menu"] = { ["magical"] = true }, ["stats"] = { ["mana"] = 240 }, ["buy"] = 400 },
    ["Manamune"] = { ["id"] = 3, ["tier"] = 3, ["type"] = "=>Muramana", ["itemlimit"] = "Tear",
        ["menu"] = { ["physical"] = true }, ["stats"] = { ["ad"] = 35, ["mana"] = 500 }, ["recipe"] = {"Tear", "Long Sword"}, ["buy"] = 2700 },
    ["Muramana"] = { ["id"] = 3, ["tier"] = 4, ["type"] = {"Upgraded"}, ["menu"] = "=>Manamune",
        ["stats"] = { ["ad"] = "=>Manamune", ["mana"] = 1000 }, ["recipe"] = {"Manamune"}, ["buy"] = "=>Manamune" },
    ["Boots"] = { ["id"] = 5, ["tier"] = 1, ["type"] = {"Boots"}, ["menu"] = {}, ["stats"] = { ["msflat"] = 25 }, ["buy"] = 300 },
    ["Aram Only"] = { ["id"] = 6, ["modes"] = { ["classic_5v5"] = false }, ["buy"] = 100 },
    ["Warding Totem"] = { ["type"] = {"Trinket"}, ["buy"] = 0 },
}"""


def kaynak_yaz(klasor, esya=ESYA_LUA, hero_ek=()):
    k = Path(klasor)
    herolar = [{"id": "Ahri", "name": "Ahri", "title": "Dokuz Kuyruklu Tilki", "hero_id": 10038, "is_wr": True,
                "lanes": ["mid"], "roles": ["mage"]},
               {"id": "Pcli", "name": "Pcli", "title": "x", "hero_id": 1, "is_wr": False, "lanes": [], "roles": []},
               *hero_ek]
    (k / "hero.json").write_text(json.dumps(herolar))
    (k / "cin.json").write_text(json.dumps({"version": "7.3", "heroList": {
        "10038": {"name": "阿狸", "avatar": "https://x/a.png"}, "10166": {"name": "诺拉"}}}))
    (k / "istatistik.json").write_text(json.dumps({"data": {"all": {"mid": [
        {"id": "Ahri", "win_rate_percent": "51.5", "appear_rate_percent": "3", "forbid_rate_percent": "1.25"}]}}}))
    (k / "esya.lua").write_text(esya)
    for yol in uret.YOLLAR:
        satirlar = ("|slot1 = Electrocute,Aery" if yol == "Keystone" else
                    f"|name1 = a\n|slot1 = {yol} Bir\n|slot2 = {yol} İki\n|slot3 = Legend: {yol}")
        (k / f"run-{yol}.txt").write_text(satirlar)
    (k / "capraz-esya.json").write_text(json.dumps({"items": [{"name": "Long Sword"}, {"name": "Stasis Enchant"}, {"name": "Yeni Eşya"}]}))
    (k / "capraz-run.json").write_text(json.dumps({"runes": [{"name": "Electrocute"}]}))
    (k / "dd-surumler.txt").write_text("16.1\n14.24.1\n")
    for surum, (esya_tr, run_tr) in {"16.1": ("Uzun Kılıç", "Elektrik Ver"), "14.24.1": ("Eski Kılıç", "Aery Çağır")}.items():
        for dil, (e_ad, r_ad, r2) in {"en_US": ("Long Sword", "Electrocute", "Summon Aery"),
                                      "tr_TR": (esya_tr, run_tr, "Aery Çağır")}.items():
            (k / f"dd-{surum}-{dil}-item.json").write_text(json.dumps({"data": {"1036": {"name": e_ad}}}))
            (k / f"dd-{surum}-{dil}-runesReforged.json").write_text(json.dumps(
                [{"slots": [{"runes": [{"name": r_ad}, {"name": r2}]}]}]))
    return k


def sahte_resim(adlar):
    return {a: "https://wiki/" + a for a in adlar if "Boots" not in a}


class UretTesti(unittest.TestCase):
    def setUp(self):
        self.gecici = tempfile.TemporaryDirectory()
        self.klasor = kaynak_yaz(self.gecici.name)

    def tearDown(self):
        self.gecici.cleanup()

    def uret(self):
        return uret.uret(self.klasor, resim_bul=sahte_resim)

    def test_tablolar(self):
        p, _ = self.uret()
        self.assertEqual([h["id"] for h in p["herolar"]], ["Ahri"])
        self.assertEqual(p["herolar"][0]["resim"], "https://x/a.png")
        e = {x["id"]: x for x in p["esyalar"]}
        self.assertEqual(sorted(e), ["boots", "long_sword", "manamune", "muramana", "tear"])
        self.assertEqual(e["long_sword"]["ad"], "Uzun Kılıç")  # yeni ddragon sürümü önce gelir
        self.assertEqual(e["manamune"]["tarif"], ["tear", "long_sword"])
        self.assertEqual(e["manamune"]["donusur"], "muramana")
        self.assertEqual(e["manamune"]["sinir"], ["Tear"])
        self.assertEqual(e["muramana"]["ozellik"], {"ad": 35, "mana": 1000})  # yönlendirme çözülür
        self.assertEqual((e["muramana"]["fiyat"], e["muramana"]["turler"]), (2700, ["physical"]))
        self.assertTrue(e["boots"]["bot"])
        r = {x["id"]: x for x in p["runler"]}
        self.assertEqual((r["aery"]["ad"], r["aery"]["yuva"]), ("Aery Çağır", 0))  # pc_adi ile
        self.assertEqual((r["legend_sorcery"]["yol"], r["legend_sorcery"]["yuva"]), ("sorcery", 3))
        self.assertEqual(r["legend_sorcery"]["resim"], "https://wiki/Legend-_Sorcery_WR_rune.png")
        self.assertEqual(p["istatistik"], {"mid": {"Ahri": [51.5, 3.0, 1.25]}})

    def test_denetim_sayi_ve_uyarilar(self):
        _, b = self.uret()
        hatalar = [i for s, i in b if s == "✗"]
        uyarilar = " | ".join(i for s, i in b if s == "⚠")
        self.assertTrue(any("hero sayısı 1 < 130" in h for h in hatalar))
        self.assertIn("诺拉 (10166)", uyarilar)
        self.assertIn("pakette olmayan eşya: Yeni Eşya", uyarilar)
        self.assertNotIn("Stasis Enchant", uyarilar)  # CAPRAZ_ESKI
        self.assertIn("resmi bulunamayan 1: Boots", uyarilar)
        self.assertIn("Türkçe adı bulunamayan", uyarilar)

    def test_denetim_yapisal_hatalar(self):
        p, _ = self.uret()
        p["esyalar"].append(dict(p["esyalar"][0], id="dongu_a", ad_en="A", tarif=["dongu_b"]))
        p["esyalar"].append(dict(p["esyalar"][0], id="dongu_b", ad_en="B", tarif=["dongu_a", "yok"], fiyat=0,
                                 ozellik={"ad": "x", "uydurma": 1}))
        p["herolar"][0]["koridorlar"] = ["bot"]
        p["istatistik"]["ust"] = {"Kimse": [1, 1, 1]}
        b = uret.denetle(p, {"heroList": {}}, {"items": []}, {"runes": []}, set(), set())
        metin = " | ".join(i for _, i in b)
        for beklenen in ("tarif döngüsü", "tarifte bilinmeyen ['yok']", "fiyat 0", "tanınmayan özellik",
                         "koridor ['bot']", "bilinmeyen koridor ust", "bilinmeyen hero ['Kimse']"):
            self.assertIn(beklenen, metin)

    def test_main_paketi_yazar_ya_da_durur(self):
        cikis = Path(self.gecici.name) / "paket"
        with mock.patch.object(uret, "resim_adresleri", sahte_resim), mock.patch("builtins.print"):
            self.assertEqual(uret.main(["--kaynak", str(self.klasor), "--cikis", str(cikis)]), 1)
            self.assertFalse(cikis.exists())  # denetim ✗ → paket yazılmaz
            with mock.patch.object(uret, "denetle", return_value=[("⚠", "uyarı")]):
                self.assertEqual(uret.main(["--kaynak", str(self.klasor), "--cikis", str(cikis)]), 0)
            (self.klasor / "esya.lua").write_text("return { bozuk")
            self.assertEqual(uret.main(["--kaynak", str(self.klasor), "--cikis", str(cikis)]), 2)
        metin = (cikis / "veri.json").read_text()
        paket, surum = json.loads(metin), json.loads((cikis / "surum.json").read_text())
        self.assertEqual((paket["sema"], surum["yama"], surum["boyut"]), (1, "7.3", len(metin.encode())))
        kayitlar = [s for s in metin.splitlines() if s.startswith('  {"id"')]
        self.assertEqual(len(kayitlar), 1 + 5 + 14)  # kayıt başına bir satır (git farkı okunur)

    def test_kimlik(self):
        self.assertEqual(uret.kimlik("Legend: Alacrity"), "legend_alacrity")
        self.assertEqual(uret.kimlik("Mercury's Treads"), "mercurys_treads")


if __name__ == "__main__":
    unittest.main()
