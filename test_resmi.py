"""resmi.py testleri (ağsız): python3 -m unittest -q"""

import json
import tempfile
import unittest

import resmi
from test_uret import kaynak_yaz


def esya(equip_id, fiyat, aciklama, parcalar=(), **alan):
    return {"equipId": equip_id, "name": f"e{equip_id}", "type": "Attack", "price": str(fiyat),
            "description": [aciklama + "\n\n"], "from": list(parcalar), **{k: str(v) for k, v in alan.items()}}


def paket_esya(kimlik, fiyat, ozellik, tarif=()):
    return {"id": kimlik, "ad_en": kimlik, "fiyat": fiyat, "ozellik": dict(ozellik), "tarif": list(tarif)}


def run(run_id, ad, simge, tur="RUNE_PATH_PRECISION", yuva=0, etiket=""):
    return {"runeId": run_id, "name": ad, "type": tur, "primarySlotIndex": str(yuva - 1 if yuva else -1),
            "iconPath": f"https://x/{simge}.png", "attrName": etiket}


class EsyaTesti(unittest.TestCase):
    def test_ozellik_satirlari(self):
        kayit = esya("1", 0, "攻击力 +50 攻击力\n护甲穿透 +6% 护甲穿透率\n护甲穿透 +10 护甲穿透\n移动速度 +4% 移动速度\n"
                             "移动速度 +45 移动速度\n冷却 +15 技能急速\n +100% 基础生命回复\n\n死与税：+25金币")
        self.assertEqual(resmi.ozellik(kayit), {"ad": 50, "armpen": 6, "armpenflat": 10, "ms": 4, "msflat": 45,
                                                "ah": 15, "hp5": 100})

    def test_tanimadigi_ozellik_paketi_durdurur(self):
        with self.assertRaisesRegex(ValueError, "tanınmayan özellik"):
            resmi.ozellik(esya("1", 0, "暴击伤害 +20% 暴击伤害"))
        with self.assertRaisesRegex(ValueError, "beklenmeyen biçimde"):
            resmi.ozellik(esya("1", 0, "攻击速度 +20 攻击速度"))  # yüzdesiz saldırı hızı

    def test_eslesme_yanlis_kimlik_ve_donusen_esya(self):
        tablo = {"kilic": {"id": 1}, "gozyasi": {"id": 99}, "manamune": {"id": 3}, "muramana": {"id": 3}}
        paket = [paket_esya("kilic", 350, {"ad": 10}), paket_esya("gozyasi", 400, {"mana": 240}),
                 paket_esya("manamune", 2700, {"ad": 35, "mana": 500}, ["gozyasi", "kilic"]),
                 paket_esya("muramana", 2700, {"ad": 35, "mana": 1000}, ["manamune"])]
        liste = [esya("1", 350, "攻击力 +12 攻击力"), esya("2", 400, "法力值 +240 最大法力值"),
                 esya("4", 2900, "攻击力 +35 攻击力\n法力值 +1000 最大法力值", ["3"]),  # önce gelir: fiyatla kapamaz
                 esya("3", 2900, "攻击力 +35 攻击力\n法力值 +500 最大法力值", ["1", "2"])]
        e = resmi.esle(paket, tablo, liste)
        self.assertEqual({k: c["equipId"] for k, c in e.items()},
                         {"kilic": "1", "gozyasi": "2", "manamune": "3", "muramana": "4"})

    def test_dukkanda_olmayan_esya_paketi_durdurmaz(self):
        """Eğlence kipinin eşyasındaki yeni özellik günlük işi durdurdu (24.12.2026); dükkândakinde yine durdurur."""
        paket, liste = [paket_esya("kilic", 350, {"ad": 10})], [esya("1", 350, "攻击力 +12 攻击力"), esya("2902", 2000, "物理吸血 +10% 物理吸血")]
        self.assertEqual(list(resmi.esle(paket, {"kilic": {"id": 1}}, liste)), ["kilic"])
        with self.assertRaisesRegex(ValueError, "tanınmayan özellik"):
            resmi.esle(paket, {"kilic": {"id": 1}, "kasik": {"id": 2902}}, liste)

    def test_donusen_esya_asil_esyanin_kaydini_fiyatla_kapamaz(self):
        tablo = {"kilic": {"id": 1}, "manamune": {"id": 3}, "muramana": {"id": 3}}
        paket = [paket_esya("kilic", 350, {"ad": 10}),
                 paket_esya("muramana", 2900, {"ad": 35, "mana": 1000}, ["manamune"]),  # resmîde ayrı kaydı yok
                 paket_esya("manamune", 2900, {"ad": 35, "mana": 500}, ["kilic"])]
        liste = [esya("1", 350, "攻击力 +12 攻击力"), esya("3", 2900, "攻击力 +35 攻击力\n法力值 +500 最大法力值", ["1"])]
        e = resmi.esle(paket, tablo, liste)
        self.assertEqual({k: c["equipId"] for k, c in e.items()}, {"kilic": "1", "manamune": "3"})

    def test_iki_esit_aday_eslenmez(self):
        tablo = {"a": {"id": 50}}
        liste = [esya("7", 500, "护甲 +20 护甲"), esya("8", 500, "护甲 +20 护甲")]
        self.assertEqual(resmi.esle([paket_esya("a", 500, {"armor": 20})], tablo, liste), {})

    def test_kimlik_hicbir_tanikla_tutmazsa_birakilir(self):
        tablo = {"a": {"id": 7}}
        liste = [esya("7", 900, "法术强度 +40 法术强度"), esya("8", 500, "护甲 +20 护甲")]
        e = resmi.esle([paket_esya("a", 500, {"armor": 20})], tablo, liste)
        self.assertEqual(e["a"]["equipId"], "8")

    def test_uygula_resmi_deger_yazar_wiki_ozelligini_korur(self):
        tablo = {"kilic": {"id": 1}, "bicak": {"id": 2}, "yok": {"id": 5}}
        paket = [paket_esya("kilic", 350, {"ad": 10}), paket_esya("bicak", 3000, {"ad": 45, "lifesteal": 12}, ["kilic", "kilic"]),
                 paket_esya("yok", 1, {"hp": 1})]
        liste = [esya("1", 350, "攻击力 +12 攻击力", ad=120000),
                 esya("2", 3100, "攻击力 +45 攻击力\n魔法抗性 +40 魔法抗性", ["1", "1"], ad=400000),
                 esya("9", 100, "护甲 +5 护甲"), dict(esya("10", 100, ""), type="Recommend")]
        b = resmi.uygula(paket, tablo, liste)
        k = {x["id"]: x for x in paket}
        self.assertEqual(k["kilic"]["ozellik"], {"ad": 12})
        self.assertEqual((k["bicak"]["fiyat"], k["bicak"]["ozellik"], k["bicak"]["tarif"]),
                         (3100, {"lifesteal": 12, "ad": 45, "mr": 40}, ["kilic", "kilic"]))
        metin = " | ".join(i for _, i in b)
        self.assertIn("bicak: açıklama ile sayı alanı ayrışıyor ['ad']", metin)  # 40 ≠ 45: açıklama esas
        self.assertIn("bulunamayan 1 eşya (wiki değeri kaldı): yok", metin)
        self.assertIn("pakette olmayan 1 eşya: e9 (9)", metin)  # iksir (Recommend) sayılmaz
        self.assertIn("2 eşlendi, 2 değeri wiki'den farklı", metin)


class RunTesti(unittest.TestCase):
    def setUp(self):
        self.liste = [run("1", "电击", "Keystone_Electrocute", "RUNE_PATH_KEY_STONE"),
                      run("2", "恶意中伤", "Domination_CheapSho", "RUNE_PATH_DOMINATION", 1),
                      run("3", "传说：攻速", "Precision_LegendAlacrity", yuva=3, etiket="增加额外攻速"),
                      run("4", "黑暗收割", "Keystone_hasg", "RUNE_PATH_KEY_STONE", etiket="爆发伤害、机动性"),
                      run("5", "强攻", "Keystone_x1", "RUNE_PATH_KEY_STONE"),
                      run("6", "战意", "Precision_572225001", yuva=1),
                      run("7", "适应性外壳", "Defense_Backbone", "RUNE_PATH_RESOLVE"),  # yuvasız: oyundan kalkmış
                      run("8", "新符文", "Sorcery_new", "RUNE_PATH_SORCERY", 2)]
        self.paket = [{"id": i, "ad_en": a, "yol": y, "yuva": s} for i, a, y, s in (
            ("electrocute", "Electrocute", "keystone", 0), ("cheap_shot", "Cheap Shot", "domination", 1),
            ("legend_alacrity", "Legend: Alacrity", "precision", 2), ("dark_harvest", "Dark Harvest", "keystone", 0),
            ("empowerment", "Empowerment", "keystone", 0), ("battle_zeal", "Battle Zeal", "precision", 1),
            ("backbone", "Backbone", "resolve", 1))]

    def test_esleme_yollari(self):
        e = resmi.run_esle(self.paket, self.liste, {"黑暗收割": "Dark Harvest"})
        self.assertEqual({k: c["runeId"] for k, c in e.items()}, {
            "electrocute": "1", "cheap_shot": "2", "legend_alacrity": "3", "dark_harvest": "4",
            "empowerment": "5", "battle_zeal": "6"})

    def test_uygula_yeri_duzeltir_ve_sinar(self):
        b, e = resmi.run_uygula(self.paket, self.liste, {"黑暗收割": "Dark Harvest"})
        self.assertEqual(next(x for x in self.paket if x["id"] == "legend_alacrity")["yuva"], 3)
        metin = " | ".join(i for _, i in b)
        self.assertIn("Legend: Alacrity precision 2 → precision 3", metin)
        self.assertIn("bulunamayan 1 rün: Backbone", metin)
        self.assertIn("pakette olmayan 1 rün (resmi.py RUN_ADI): 新符文 (8)", metin)
        for x in self.paket:
            x["etki"] = {"saldiri": 2} if x["id"] == "legend_alacrity" else {"ani": 3}
        self.assertEqual(resmi.run_sina(self.paket, e), [("⚠", "resmî rün etiketi etkide yok 1: dark_harvest 机动性→hareket")])



class FarkTesti(unittest.TestCase):
    def test_fark_yalniz_degisen_alani_gosterir(self):
        with tempfile.TemporaryDirectory() as d:
            k = kaynak_yaz(d)
            (k / "resmi-esya.json").write_text(json.dumps({"equipList": [esya("1", 350, "攻击力 +12 攻击力")]}))
            self.assertEqual(resmi.fark(k), [("Long Sword", "ozellik", {"ad": 10}, {"ad": 12})])


if __name__ == "__main__":
    unittest.main()
