"""uret.py ve lua.py testleri (ağsız): python3 -m unittest -q"""

import hashlib
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import etiket
import etki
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
    ["Mortal Reminder"] = { ["id"] = 7, ["tier"] = 3, ["itemlimit"] = "Anti-armor", ["menu"] = { ["physical"] = true },
        ["stats"] = { ["ad"] = 35, ["armpen"] = 30 }, ["recipe"] = {"Long Sword"}, ["buy"] = 3000,
        ["effects"] = { ["pass"] = { ["description"] = "Inflicts 50% {{WRtip|Grievous Wounds}} for 3 seconds." } } },
    ["Serylda"] = { ["id"] = 8, ["tier"] = 3, ["itemlimit"] = "Anti-armor", ["menu"] = { ["physical"] = true },
        ["stats"] = { ["ad"] = 40 }, ["recipe"] = {"Long Sword"}, ["buy"] = 3100, ["effects"] = { ["pass"] = "=>Mortal Reminder" } },
    ["Terminus"] = { ["id"] = 9, ["tier"] = 3, ["itemlimit"] = "Anti-Armor", ["menu"] = { ["physical"] = true },
        ["stats"] = { ["ad"] = 35 }, ["recipe"] = {"Long Sword"}, ["buy"] = 3000 },
    ["Winter"] = { ["id"] = 10, ["tier"] = 3, ["type"] = {"Upgraded"}, ["menu"] = { ["defense"] = true },
        ["stats"] = { ["mana"] = 500 }, ["recipe"] = {"Tear"}, ["buy"] = 2600,
        ["effects"] = { ["pass"] = { ["description"] = "Transforms into {{WRi|Fimbul}}." } } },
    ["Fimbul"] = { ["id"] = 11, ["tier"] = 4, ["menu"] = "=>Winter", ["stats"] = { ["mana"] = 1200 }, ["recipe"] = {"Winter"},
        ["buy"] = "=>Winter", ["effects"] = { ["pass"] = { ["description"] = "When you {{WRtip|Immobilize}} an enemy,",
            ["description2"] = "gain a {{WRtip|shield}} for {{as|120 (+ {{fd|4.5}}% ''''maximum'''' mana)}}." } } },
    ["Greaves"] = { ["id"] = 12, ["tier"] = 1, ["type"] = {"Boots"}, ["menu"] = {}, ["stats"] = { ["msflat"] = 45 },
        ["recipe"] = {"Boots", "Long Sword"}, ["buy"] = 1000 },
}"""


AHRI_YETENEK = [
    {"name": "p", "description": "可回复40生命值", "detail": [], "cdtime": "0"},
    {"name": "q", "description": "造成魔法伤害，返程造成真实伤害", "detail": ["造成40真实伤害（40+60%法术强度）", "造成145真实伤害（145+60%法术强度）"], "cdtime": "7"},
    {"name": "w", "description": "提升移动速度", "detail": [], "cdtime": "8"},
    {"name": "e", "description": "造成魔法伤害并施加魅惑，持续2秒", "detail": [], "cdtime": "12"},
    {"name": "r", "description": "向前突进", "detail": [], "cdtime": "75"},
]
AHRI_ETIKET = {"hasar": [0, 8, 2], "ani": 3, "surekli": 1, "saldiri": 0, "kritik": 0, "dayanik": 0, "menzil": 1,
               "durtme": 1, "iyilesme": "1:I", "hareket": "2:24", "kk": "2 buyule:3", "yapi": {"mid": "ani_buyucu buyu"}}
AHRI_HERO = {  # resmî dosyadaki yazım: her değer ×10000, yalnız hareket hızı ×100
    "attack": "520000", "attackperlevel": "36000", "hp": "6300000", "hpperlevel": "1200000", "mp": "4350000",
    "mpperlevel": "490000", "armor": "340000", "armorperlevel": "45000", "spellblock": "360000", "spellblockperlevel": "12000",
    "hpregen": "75000", "hpregenperlevel": "6800", "mpregen": "180000", "mpregenperlevel": "11000", "attackspeed": "2000",
    "attackspeedperlevel": "200", "movespeed": "35500", "growthfix1": "0",
    **{f"growthfix{n}": str(7400 + 400 * (n - 2)) for n in range(2, 16)}}
AHRI_DOSYA = {"hero": AHRI_HERO, "spells": AHRI_YETENEK}
BOS_ETKI = {"esya": {}, "run": {}}
RUN_METNI = """{{{{{1<noinclude>|WR Rune data</noinclude>}}}|%s|{{{2|}}}
|path         = Keystone
|description  = {{sbc|Passive:}} Applying 3 stacks to a target within 3 seconds will consume them
to strike lightning that deals {{pp|60 to 210 for 15}} {{WRtip|Adaptive damage}}.
|description2 = Also grants {{adaptive|wr=true|4}}.
|cooldown     = 20
|wr           = true
}}"""


def kaynak_yaz(klasor, esya=ESYA_LUA, hero_ek=()):
    k = Path(klasor)
    herolar = [{"id": "Ahri", "name": "Ahri", "title": "Dokuz Kuyruklu Tilki", "hero_id": 10038, "is_wr": True,
                "lanes": ["mid"], "roles": ["mage"]},
               {"id": "Pcli", "name": "Pcli", "title": "x", "hero_id": 1, "is_wr": False, "lanes": [], "roles": []},
               *hero_ek]
    (k / "hero.json").write_text(json.dumps(herolar))
    (k / "cin.json").write_text(json.dumps({"version": "7.3", "heroList": {
        "10038": {"name": "阿狸", "avatar": "https://x/a.png"}, "10999": {"name": "诺拉"}}}))
    (k / "istatistik.json").write_text(json.dumps({"data": {"all": {"mid": [
        {"id": "Ahri", "win_rate_percent": "51.5", "appear_rate_percent": "3", "forbid_rate_percent": "1.25"}]}}}))
    (k / "esya.lua").write_text(esya)
    (k / "resmi-esya.json").write_text(json.dumps({"equipList": []}))  # resmî eşleme test_resmi.py'de
    (k / "resmi-run.json").write_text(json.dumps({"runeList": []}))
    (k / "hero").mkdir()
    (k / "hero" / "10038.json").write_text(json.dumps(AHRI_DOSYA))
    (k / "run").mkdir()
    for yol in uret.YOLLAR:
        satirlar = ("|slot1 = Electrocute,Aery" if yol == "Keystone" else
                    f"|name1 = a\n|slot1 = {yol} Bir\n|slot2 = {yol} İki\n|slot3 = Legend: {yol}")
        (k / f"run-{yol}.txt").write_text(satirlar)
        for ad in (["Electrocute", "Aery"] if yol == "Keystone" else [f"{yol} Bir", f"{yol} İki", f"Legend: {yol}"]):
            (k / "run" / f"{uret.kimlik(ad)}.txt").write_text(RUN_METNI % ad if ad == "Electrocute" else "|description = x\n}}")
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


@mock.patch.object(uret.not_esle, "oku", lambda: uret.not_esle.BOS)  # günlük işin not.json'una bağlı olmasın
class UretTesti(unittest.TestCase):
    def setUp(self):
        self.gecici = tempfile.TemporaryDirectory()
        self.klasor = kaynak_yaz(self.gecici.name)

    def tearDown(self):
        self.gecici.cleanup()

    def uret(self, etiketler=None, etkiler=None, onceki=None):
        return uret.uret(self.klasor, resim_bul=sahte_resim, etiketler=etiketler or {}, etkiler=etkiler or BOS_ETKI,
                         metinler={"esya": {}, "run": {}}, onceki=onceki)

    def test_hasar_turu_ozellikten(self):
        def tur(turler, *ozellik):
            e = [{"turler": turler, "ozellik": dict.fromkeys(ozellik, 1)}]
            uret.hasar_turu(e)
            return e[0]["turler"]
        self.assertEqual(tur(["physical"], "ap", "ah"), ["magical"])  # Ufukgetiren
        self.assertEqual(tur(["defense", "support"], "ap", "hp"), ["magical", "defense", "support"])  # Füzekemer
        self.assertEqual(tur(["physical", "magical"], "crit", "as"), ["physical"])
        self.assertEqual(tur([], "ad", "ap"), ["physical", "magical"])
        self.assertEqual(tur(["magical"], "mana", "hp"), ["magical"])  # hasar özelliği yok: menü

    def test_tablolar(self):
        p, _ = self.uret()
        self.assertEqual([h["id"] for h in p["herolar"]], ["Ahri"])
        self.assertEqual(p["herolar"][0]["resim"], "https://x/a.png")
        e = {x["id"]: x for x in p["esyalar"]}
        self.assertEqual(sorted(e), ["boots", "fimbul", "greaves", "long_sword", "manamune", "mortal_reminder", "muramana",
                                     "serylda", "tear", "terminus", "winter"])
        self.assertEqual(e["long_sword"]["ad"], "Uzun Kılıç")  # yeni ddragon sürümü önce gelir
        self.assertEqual(e["manamune"]["tarif"], ["tear", "long_sword"])
        self.assertEqual(e["manamune"]["donusur"], "muramana")
        self.assertEqual(e["manamune"]["sinir"], ["Tear"])
        self.assertEqual(e["muramana"]["ozellik"], {"ad": 35, "mana": 1000})  # yönlendirme çözülür
        self.assertEqual((e["muramana"]["fiyat"], e["muramana"]["turler"]), (2700, ["physical"]))
        self.assertTrue(e["boots"]["bot"])
        r = {x["id"]: x for x in p["runler"]}
        self.assertEqual((r["aery"]["ad"], r["aery"]["yuva"]), ("Aery", 0))
        self.assertEqual((r["legend_sorcery"]["yol"], r["legend_sorcery"]["yuva"]), ("sorcery", 3))
        self.assertEqual(r["legend_sorcery"]["resim"], "https://wiki/Legend-_Sorcery_WR_rune.png")
        self.assertEqual(p["istatistik"], {"mid": {"Ahri": [51.5, 3.0, 1.25]}})

    def test_denetim_sayi_ve_uyarilar(self):
        _, b = self.uret()
        hatalar = [i for s, i in b if s == "✗"]
        uyarilar = " | ".join(i for s, i in b if s == "⚠")
        self.assertTrue(any("hero sayısı 1 < 130" in h for h in hatalar))
        self.assertIn("诺拉 (10999)", uyarilar)
        self.assertIn("pakette olmayan eşya: Yeni Eşya", uyarilar)
        self.assertNotIn("Stasis Enchant", uyarilar)  # CAPRAZ_ESKI
        self.assertIn("resmi bulunamayan 1: Boots", uyarilar)
        self.assertIn("Türkçe adı bulunamayan", uyarilar)

    def test_listede_olmayan_hero_resmi_listeden_kurulur(self):
        cin = {"heroList": {"7": {"name": "诺", "roles": ["法师", "辅助"], "lane": "中路;辅助", "avatar": "a"},
                            "8": {"name": "新"}}}
        elle = {"7": {"id": "N", "ad": "N", "unvan": "U"}, "9": {"id": "Yok", "ad": "Yok", "unvan": "U"}}
        self.assertEqual(uret.herolar([], cin, elle), [{
            "id": "N", "ad": "N", "unvan": "U", "koridorlar": ["mid", "support"], "roller": ["mage", "support"],
            "resim": "a", "no": 7}])
        liste = [{"id": "N2", "name": "N2", "title": "T", "hero_id": 7, "is_wr": True, "lanes": ["mid"], "roles": ["mage"]}]
        self.assertEqual([h["id"] for h in uret.herolar(liste, cin, elle)], ["N2"])  # kaynak eklerse elle kayıt susar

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
        with mock.patch.object(uret, "resim_adresleri", sahte_resim), mock.patch("builtins.print"), \
                mock.patch.object(etiket, "oku", return_value={}), mock.patch.object(etki, "oku", return_value=BOS_ETKI):
            self.assertEqual(uret.main(["--kaynak", str(self.klasor), "--cikis", str(cikis)]), 1)
            self.assertFalse(cikis.exists())  # denetim ✗ → paket yazılmaz
        with mock.patch.object(uret, "resim_adresleri", sahte_resim), mock.patch("builtins.print") as yazdir, \
                mock.patch.object(etiket, "oku", return_value={}), mock.patch.object(etki, "oku", return_value=BOS_ETKI):
            with mock.patch.object(uret, "denetle", return_value=[("⚠", "uyarı")]):
                self.assertEqual(uret.main(["--kaynak", str(self.klasor), "--cikis", str(cikis)]), 0)
                self.assertNotIn("değişmedi", yazdir.call_args.args[0])
                (cikis / "surum.json").write_text((cikis / "surum.json").read_text().replace("T", "T "))
                elle = (cikis / "surum.json").read_text()
                self.assertEqual(uret.main(["--kaynak", str(self.klasor), "--cikis", str(cikis)]), 0)
                self.assertIn("· değişmedi", yazdir.call_args.args[0])  # içerik aynı: sürüm dosyasına dokunulmaz
                self.assertEqual((cikis / "surum.json").read_text(), elle)
                (cikis / "surum.json").write_text(elle.replace("T ", "T"))
                for bozuk in ("{bozuk", "[]", elle.replace('"sha256": "', '"sha256": "0')):
                    (cikis / "surum.json").write_text(bozuk)  # veriyle tutmayan sürüm dosyası yeniden yazılır
                    self.assertEqual(uret.main(["--kaynak", str(self.klasor), "--cikis", str(cikis)]), 0)
                    self.assertNotIn("değişmedi", yazdir.call_args.args[0])
            (self.klasor / "esya.lua").write_text("return { bozuk")
            self.assertEqual(uret.main(["--kaynak", str(self.klasor), "--cikis", str(cikis)]), 2)
        metin = (cikis / "veri.json").read_text()
        paket, surum = json.loads(metin), json.loads((cikis / "surum.json").read_text())
        self.assertEqual((paket["sema"], surum["yama"], surum["boyut"]), (uret.SEMA, "7.3", len(metin.encode())))
        kayitlar = [s for s in metin.splitlines() if s.startswith('  {"id"')]
        self.assertEqual(len(kayitlar), 1 + 11 + 14)  # kayıt başına bir satır (git farkı okunur)

    def test_yama_ilerleyince_onceki_paket_kalir(self):
        cikis = Path(self.gecici.name) / "paket"
        def kos(yama):
            cin = json.loads((self.klasor / "cin.json").read_text())
            (self.klasor / "cin.json").write_text(json.dumps({**cin, "version": yama}))
            with mock.patch.object(uret, "resim_adresleri", sahte_resim), mock.patch("builtins.print"), \
                    mock.patch.object(etiket, "oku", return_value={}), mock.patch.object(etki, "oku", return_value=BOS_ETKI), \
                    mock.patch.object(uret, "denetle", return_value=[]):
                kod = uret.main(["--kaynak", str(self.klasor), "--cikis", str(cikis)])
            return kod, json.loads((cikis / "surum.json").read_text())
        self.assertNotIn("onceki", kos("7.9")[1])
        eski = (cikis / "veri.json").read_bytes()
        beklenen = {"yama": "7.9", "sha256": hashlib.sha256(eski).hexdigest()}
        self.assertEqual(kos("7.10")[1]["onceki"], beklenen)
        self.assertEqual((cikis / "onceki.json").read_bytes(), eski)
        kod, surum = kos("7.9")  # kaynak geri sıçradı: yayımlanmaz
        self.assertEqual((kod, surum["yama"]), (1, "7.10"))
        (self.klasor / "istatistik.json").write_text('{"data":{"all":{}}}')  # aynı yamanın yeni paketi: önceki yama durur
        self.assertEqual(kos("7.10")[1]["onceki"], beklenen)
        with mock.patch.object(uret, "SEMA", uret.SEMA + 1):  # eski şemanın paketi okunamaz: duyurulmaz
            self.assertNotIn("onceki", kos("7.10")[1])

    def test_yama_adi_islenen_nottan(self):
        self.assertEqual([uret.yama_adi("7.3", n) for n in ("7.3i", "", "7.2e", "7.4")], ["7.3i", "7.3", "7.3", "7.4"])
        self.assertEqual(uret.yama_adi("7.4", "7.3i"), "7.4")  # kaynak yeni yamaya geçti

    def test_yama_sirasi(self):
        sirali = ["7.3", "7.3a", "7.3b", "7.4", "7.10", "8.1"]
        self.assertEqual(sorted(reversed(sirali), key=uret.yama_sirasi), sirali)

    def test_etiketsiz_hero_gecici_oneri_alir(self):
        p, b = self.uret()
        h = p["herolar"][0]
        self.assertTrue(h["gecici"])
        self.assertEqual(h["etiket"]["hasar"], [0, 7, 3])  # büyücü: 2 büyü, 1 gerçek yetenek
        self.assertEqual((h["etiket"]["kk"], h["etiket"]["hareket"]), ({"s": 2, "tur": {"buyule": "3"}}, {"s": 1, "k": "4"}))
        self.assertEqual(h["yapi"], {"mid": {"sinif": "ani_buyucu", "olcek": "buyu", "sapma": [], "imza": []}})
        self.assertIn("geçici etiketli 1 hero (etiketsiz, sinyalden öneri): Ahri", " | ".join(i for _, i in b))

    def test_muhurlu_etiket_kesin_degisince_gecici(self):
        sinyal = etiket.sinyaller(AHRI_DOSYA)
        elle = {"Ahri": dict(AHRI_ETIKET, hareket="1:4", iz=etiket.iz(sinyal))}
        p, b = self.uret(elle)
        self.assertFalse(p["herolar"][0]["gecici"])
        self.assertEqual(p["herolar"][0]["etiket"]["iyilesme"], {"s": 1, "k": "I"})
        self.assertNotIn("geçici etiketli", " | ".join(i for _, i in b))
        (self.klasor / "hero" / "10038.json").write_text(json.dumps(dict(AHRI_DOSYA, spells=AHRI_YETENEK[:4] + [
            dict(AHRI_YETENEK[4], description="向前突进并使其眩晕")])))
        p, b = self.uret(elle)
        self.assertTrue(p["herolar"][0]["gecici"])  # yeni sersemletme: etiket durur, işaret düşer
        self.assertIn("yetenek sinyali değişti ya da mühürsüz): Ahri", " | ".join(i for _, i in b))

    def test_ek_koridor_istatistikle(self):
        yapi = {"mid": "ani_buyucu buyu", "top": "ani_buyucu buyu"}
        elle = {"Ahri": dict(AHRI_ETIKET, hareket="1:4", yapi=yapi)}
        p, b = self.uret(elle)
        self.assertEqual(p["herolar"][0]["koridorlar"], ["mid"])  # istatistikte top yok: eklenmez
        self.assertIn("etiket Ahri: ek koridor top: seçilme payı %0 (en az %1)", " | ".join(i for s, i in b if s == "⚠"))
        self.assertEqual(set(p["herolar"][0]["yapi"]), {"mid"})
        ist = json.loads((self.klasor / "istatistik.json").read_text())
        ist["data"]["all"]["top"] = [{"id": "Ahri", "win_rate_percent": "50", "appear_rate_percent": "1.4", "forbid_rate_percent": "1"}]
        (self.klasor / "istatistik.json").write_text(json.dumps(ist))
        p, b = self.uret(elle)
        self.assertEqual(p["herolar"][0]["koridorlar"], ["mid", "top"])
        self.assertEqual(set(p["herolar"][0]["yapi"]), {"mid", "top"})
        self.assertNotIn("ek koridor", " | ".join(i for _, i in b))

    def test_hatali_ya_da_yabanci_etiket_paketi_durdurur(self):
        _, b = self.uret({"Ahri": dict(AHRI_ETIKET, hareket="1:4", kalkan="2:2"), "Yok": AHRI_ETIKET})
        hatalar = " | ".join(i for s, i in b if s == "✗")
        self.assertIn("etiket Ahri: kalkan:2: resmî metinde sinyal yok", hatalar)
        self.assertIn(("⚠", "etiket.json: pakette olmayan hero Yok"), b)
        _, b = self.uret({"Ahri": dict(AHRI_ETIKET, hareket="1:4", yapi={"mid": "nisanci buyu +tear +yok @tear"})})
        self.assertIn("✗ etiket Ahri: yapi.sinif: sınıf role uymuyor (mage)", " | ".join(f"{s} {i}" for s, i in b))
        self.assertIn("⚠ etiket Ahri: yapi mid: imza eşyası pakette yok, yok sayıldı (yok)", " | ".join(f"{s} {i}" for s, i in b))
        self.assertIn("⚠ etiket Ahri: yapi mid: anahtar rün pakette yok, yok sayıldı (tear)", " | ".join(f"{s} {i}" for s, i in b))

    def test_veri_kusurlari_kuralla_giderilir(self):
        p, _ = self.uret()
        e = {x["id"]: x for x in p["esyalar"]}
        self.assertEqual(e["terminus"]["sinir"], ["Anti-armor"])  # iki yazımdan sık olanı
        self.assertEqual((e["winter"]["donusur"], e["manamune"]["donusur"]), ("fimbul", "muramana"))  # kademe 4'ün tabanı
        self.assertEqual((e["boots"]["kademe"], e["greaves"]["kademe"]), (1, 2))  # bot kademesi tariften
        p["esyalar"].append(dict(e["fimbul"], id="yetim", ad_en="Yetim", tarif=["tear", "long_sword"]))
        e["winter"]["donusur"] = "kayip"
        metin = " | ".join(i for _, i in uret.denetle(p, {"heroList": {}}, {"items": []}, {"runes": []}, set(), set()))
        self.assertIn("eşya Yetim: kademe 4 ama tabanı yok", metin)
        self.assertIn("eşya Winter: dönüştüğü eşya yok (kayip)", metin)

    def test_sema_etki_ve_gecici(self):
        p, b = self.uret()
        e, r = {x["id"]: x for x in p["esyalar"]}, {x["id"]: x for x in p["runler"]}
        self.assertEqual((p["sema"], len(p["buyume"]), p["herolar"][0]["taban"]["hp"]), (15, 15, [630, 120]))
        self.assertEqual(p["herolar"][0]["kaynak"], "mana")  # resmî dosyada mp > 0
        (self.klasor / "hero" / "10038.json").write_text(json.dumps({**AHRI_DOSYA, "hero": {**AHRI_HERO, "mp": "0", "mpperlevel": "0"}}))
        self.assertEqual(self.uret()[0]["herolar"][0]["kaynak"], "yok")  # manasız: enerji, can, öfke
        self.assertEqual((e["mortal_reminder"]["etki"], e["mortal_reminder"]["gecici"]), ({"yara": 2, "zirh_del": 2}, True))
        self.assertEqual((e["long_sword"]["etki"], e["long_sword"]["gecici"]), ({}, False))  # ara parça etiketlenmez
        self.assertEqual(e["serylda"]["etki"], {"yara": 2})  # etkisi başka eşyadan (=>)
        self.assertEqual(e["winter"]["etki"], {"kontrol": 2, "mana_guc": 2, "saglam": 2})  # dönüştüğünün metniyle
        self.assertEqual(r["electrocute"]["etki"], {"ani": 2, "hasar": 2})
        self.assertIn("geçici etkili 9 esya (etiketsiz, sinyalden öneri)", " | ".join(i for _, i in b))
        muhurlu = {"esya": {"mortal_reminder": {"yara": 3, "iz": etiket.iz(["yara", "zirh_del"])}}, "run": {}}
        p, b = self.uret(etkiler=muhurlu)
        e = {x["id"]: x for x in p["esyalar"]}
        self.assertEqual((e["mortal_reminder"]["etki"], e["mortal_reminder"]["gecici"]), ({"yara": 3}, False))
        _, b = self.uret(etkiler={"esya": {"long_sword": {}, "terminus": {"yara": 2}}, "run": {"yok": {}}})
        hatalar = " | ".join(i for s, i in b if s == "✗")
        self.assertIn(("⚠", "etki.json esya: pakette olmayan ya da kapsam dışı long_sword"), b)
        self.assertIn("etki terminus: yara: metinde sinyali yok", hatalar)
        self.assertIn(("⚠", "etki.json run: pakette olmayan ya da kapsam dışı yok"), b)
        # Mühürden sonra kaynak değişti: sinyali kalmayan etki düşer, paket durmaz.
        p, b = self.uret(etkiler={"esya": {"mortal_reminder": {"yara": 3, "kontrol": 2, "iz": "eski"}}, "run": {}})
        e = {x["id"]: x for x in p["esyalar"]}
        self.assertEqual((e["mortal_reminder"]["etki"], e["mortal_reminder"]["gecici"]), ({"yara": 3}, True))
        self.assertIn("⚠ etki mortal_reminder: kontrol: metinde sinyali yok", " | ".join(f"{s} {i}" for s, i in b))

    def test_resmi_dosya_yoksa_paket_durur(self):
        (self.klasor / "resmi-esya.json").unlink()
        _, b = self.uret()
        self.assertIn(("✗", "resmî eşya ve rün dosyası yok (uret.py --indir)"), b)

    def test_metin_alanlari_ve_onceki_paket(self):
        onceki = {"herolar": [{"id": "Ahri", "yetenek_metin": {"I": "Eski."}}]}
        p, b = self.uret(onceki=onceki)
        self.assertEqual(p["herolar"][0]["yetenek_metin"], {"I": "Eski."})  # site okunamadı: önceki sürer
        for x in p["esyalar"] + p["runler"]:
            self.assertEqual((x["metin"], x["metin_eski"]), (None, False), x["id"])
        self.assertIn("Türkçe metni olmayan", " | ".join(i for _, i in b))

    def test_kimlik(self):
        self.assertEqual(uret.kimlik("Legend: Alacrity"), "legend_alacrity")
        self.assertEqual(uret.kimlik("Mercury's Treads"), "mercurys_treads")


if __name__ == "__main__":
    unittest.main()
