"""sayi.py testleri: miktar, tür, ölçü, formül, sağlama, elle yazım, taban ve paket kapıları. Ağsız."""

import copy
import json
import re
import tempfile
import unittest
from pathlib import Path

import kullanim
import sayi
from test_uret import AHRI_DOSYA, AHRI_HERO

STAT = {"ad": 64, "hp": 690, "zirh": 44, "direnc": 38, "mana": 0}


def kayit(*detay, **alan):
    ek = {}
    for n, (k, v) in enumerate(alan.items(), 1):
        ek |= {f"variType{n}": {"dolum": "充能时间", "mana": "MP", "hasar": "基础伤害"}.get(k, k), f"variValue{n}": v}
    return {"detail": list(detay), **ek}


def oku(*detay, hero="", kurallar=(), stat=STAT, **alan):
    s, sorun, uymayan = sayi.yetenek_sayisi(kayit(*detay, **alan), stat, hero, kurallar)
    return s, sorun, uymayan


def etki(*detay, **k):
    s, sorun, uymayan = oku(*detay, **k)
    assert not sorun and not uymayan, (sorun, uymayan)
    return s.get("etki", [])


class MiktarTesti(unittest.TestCase):
    def test_kademeler_ve_oran(self):
        self.assertEqual(etki("造成额外66物理伤害（40+40%攻击力）并沉默目标1.5秒。", "造成额外106物理伤害（80+40%攻击力）并沉默目标1.5秒。"),
                         [{"tur": "fiz", "taban": [40, 80], "oran": {"ad": 0.4}}])
        self.assertEqual(etki("造成29物理伤害（13+25%攻击力）。", "造成37物理伤害（17+30%攻击力）。"),
                         [{"tur": "fiz", "taban": [13, 17], "oran": {"ad": [0.25, 0.3]}}])

    def test_turler(self):
        for metin, beklenen in {
                "造成60魔法伤害（60+35%法术强度）": ("buyu", {"ap": 0.35}), "造成8真实伤害": ("gercek", None),
                "可吸收65伤害的护盾（65+20%额外）": ("kalkan", {"hp_ek": 0.2}), "使其免受25伤害（25+18%法术强度）": ("kalkan", {"ap": 0.18}),
                "可吸收70魔法伤害（70+50%法术强度）的护盾": ("kalkan", {"ap": 0.5}), "可回复40生命值（40+20%法术强度）": ("iyi", {"ap": 0.2}),
                "对一名我方英雄进行50生命值（50+55%法术强度）的治疗": ("iyi", {"ap": 0.55})}.items():
            with self.subTest(metin):
                (e,) = etki(metin + "。")
                self.assertEqual((e["tur"], e.get("oran")), beklenen)

    def test_miktar_olmayan_sayi(self):
        for metin in ("每5秒造成一次打击", "治疗效果提升50%", "回复效果降低至60%", "对野怪造成最多50伤害",
                      "对小兵造成800真实伤害", "可急速获得40%移动速度（40+5%法术强度）", "回复50法力值", "护盾值最大为50"):
            self.assertEqual(oku(metin)[0], {}, metin)

    def test_zincirde_tur_sondadir(self):
        self.assertEqual(etki("造成相当于150加上目标已损失生命值15%（15%+0.12%额外攻击力）的真实伤害。"),
                         [{"tur": "gercek", "taban": 150},
                          {"tur": "gercek", "taban": 15, "olcu": "eksik", "oran": {"ad_ek": 0.12}}])
        self.assertEqual(etki("造成50（50+90%额外攻击力）外加9%目标最大生命值的物理伤害。"),
                         [{"tur": "fiz", "taban": 50, "oran": {"ad_ek": 0.9}}, {"tur": "fiz", "taban": 9, "olcu": "azami"}])
        self.assertEqual(etki("造成64（100%攻击力）和13（20%攻击力）的双重物理伤害"),
                         [{"tur": "fiz", "taban": 0, "oran": {"ad": 1}}, {"tur": "fiz", "taban": 0, "oran": {"ad": 0.2}}])
        # Zincir cümleyle biter: önceki cümlenin sayısı sonraki türe bağlanmaz.
        self.assertEqual(etki("伤害提升至60（60+60%额外攻击力）外加目标。造成9魔法伤害。"), [{"tur": "buyu", "taban": 9}])

    def test_olcu(self):
        for metin, olcu in {"造成目标当前生命值5%的魔法伤害": "simdiki", "造成相当于其4%（随等级成长）最大生命值的魔法伤害": "azami",
                            "每秒回复自身1.2%已损失生命值": "oz_eksik", "造成自身最大生命值16%的魔法伤害": "oz_azami",
                            "回复相当于造成伤害20%的生命值": "verilen", "受到相当于造成伤害10%的真实伤害": "verilen"}.items():
            self.assertEqual(etki(metin)[0]["olcu"], olcu, metin)
        self.assertTrue(oku("回复所受伤害量15%的生命值")[1])  # alınan hasar rakibe bağlı: okunmaz

    def test_yuzde_puan_iki_yazim(self):
        self.assertEqual(etki("造成2%目标最大生命值（2%+0.01%法术强度）的魔法伤害")[0]["oran"], {"ap": 0.01})
        self.assertEqual(etki("造成2%目标最大生命值（2%+2%法术强度）的魔法伤害")[0]["oran"], {"ap": 0.02})
        self.assertEqual(etki("造成2%目标最大生命值（2%+0.6%*盛宴层数）的魔法伤害")[0]["oran"], {"yuk": 0.6})

    def test_seviyeyle_buyume(self):
        self.assertEqual(etki("回复18生命值（16+2*随等级成长）"), [{"tur": "iyi", "taban": 18, "artar": 28}])
        self.assertEqual(etki("造成58魔法伤害（58+2.5*随等级成长+60%法术强度）")[0]["artar"], 35)
        self.assertEqual(etki("造成84魔法伤害（80+（4~70）随等级成长+70%法术强度）"),
                         [{"tur": "buyu", "taban": 84, "oran": {"ap": 0.7}, "artar": 66}])
        self.assertEqual(etki("造成20额外魔法伤害（随等级成长）"), [{"tur": "buyu", "taban": 20, "artar": None}])
        self.assertEqual(etki("造成5%~10%（随等级成长）目标最大生命值的魔法伤害"),
                         [{"tur": "buyu", "taban": 5, "olcu": "azami", "artar": 5}])

    def test_yuklenen_yetenegin_iki_ucu(self):
        for metin in ("造成60至120物理伤害（60+60%额外攻击力至120+120%额外攻击力）", "造成60（60+60%额外攻击力）至120（120+120%额外攻击力）的物理伤害"):
            self.assertEqual(etki(metin), [{"tur": "fiz", "taban": 60, "oran": {"ad_ek": 0.6}},
                                           {"tur": "fiz", "taban": 120, "oran": {"ad_ek": 1.2}}], metin)

    def test_ayni_etki_bir_kez(self):
        self.assertEqual(len(etki("造成70魔法伤害（70+40%法术强度）。随后造成70魔法伤害（70+40%法术强度）。")), 1)


class SaglamaTesti(unittest.TestCase):
    def test_dusen_simgeyi_gorunen_sayi_belirler(self):
        self.assertEqual(etki("造成40魔法伤害（40+45%）")[0]["oran"], {"ap": 0.45})
        self.assertEqual(etki("提供132伤害的护盾（0+20%）", stat={"hp": 660})[0]["oran"], {"hp": 0.2})
        s, sorun, _ = oku("造成99魔法伤害（40+45%）")
        self.assertEqual((s, len(sorun)), ({"eksik": True}, 1))

    def test_yanlis_etiketli_saldiri_gucu(self):
        self.assertEqual(etki("造成77物理伤害（120%额外攻击力）")[0]["oran"], {"ad": 1.2})  # 1,2 × 64
        self.assertEqual(etki("造成10物理伤害（10+120%额外攻击力）")[0]["oran"], {"ad_ek": 1.2})

    def test_tutmayan_sayi_bildirilir(self):
        _, sorun, uymayan = oku("回复200生命值（100+40%法术强度）")
        self.assertEqual((sorun, len(uymayan)), ([], 1))

    def test_ryze_simgesi_mana(self):
        self.assertEqual(etki("造成70魔法伤害（70+2%额外）", hero="Ryze")[0]["oran"], {"mana_ek": 0.02})


class EksikTesti(unittest.TestCase):
    def test_okunamayan_eksik_kalir(self):
        for metin in ("造成真实伤害。", "获得一个护盾。", "造成50魔法伤害（50+3%bilinmez）。", "为自己治疗等量生命。"):
            s, sorun, _ = oku(metin)
            self.assertTrue(s["eksik"] and sorun, metin)
            self.assertNotIn("etki", s)

    def test_kademeler_farkli_yazilmissa(self):
        s, sorun, _ = oku("造成5魔法伤害。", "造成5物理伤害。")
        self.assertEqual((s, sorun), ({"eksik": True}, ["kademelerin yazımı farklı"]))


class AlanTesti(unittest.TestCase):
    def test_bekleme_dolum_mana(self):
        self.assertEqual(oku("a", "b", cd="9/8/8/7", dolum="20/18", mana="65/65")[0], {"cd": [9, 8, 8, 7], "dolum": [20, 18], "mana": 65})
        self.assertEqual(oku("a", cd="0", mana="")[0], {})

    def test_yalniz_ilk_kademesi_yazilan(self):
        self.assertEqual(oku("a", "b", cd="12", hasar="60")[0], {"cd": 12, "ilk": True})
        self.assertEqual(oku("a", "b", cd="12", hasar="60/90")[0], {"cd": 12})
        self.assertEqual(oku("a", "a", cd="12")[0], {"cd": 12})

    def test_taban_ve_buyume(self):
        t = sayi.taban(AHRI_HERO)
        self.assertEqual((t["hp"], t["ad"], t["hiz"], t["yuru"], t["mana"]), ([630, 120], [52, 3.6], [20, 2], 355, [435, 49]))
        self.assertNotIn("mana", sayi.taban({**AHRI_HERO, "mp": "0", "mpperlevel": "0"}))
        b = sayi.buyume(AHRI_HERO)
        self.assertEqual((len(b), b[0], b[1], b[14]), (15, 0, 0.74, 14))


class ElleYazimTesti(unittest.TestCase):
    def test_sayi_kaynaktan_gelir(self):
        kural = [["造成N%物理伤害", "造成0物理伤害（\\1%攻击力）"]]
        self.assertEqual(etki("对目标造成115%物理伤害", "对目标造成120%物理伤害", kurallar=kural),
                         [{"tur": "fiz", "taban": 0, "oran": {"ad": [1.15, 1.2]}}])

    def test_metin_degisince_eksik(self):
        s, sorun, _ = oku("造成5魔法伤害", kurallar=[["yok N", ""]])
        self.assertTrue(s["eksik"])
        self.assertTrue(sorun[0].startswith(sayi.KALIP_YOK))

    def test_dosya(self):
        elle = sayi.oku()
        self.assertEqual(list(elle), sorted(elle))
        for hero, yuvalar in elle.items():
            self.assertTrue(yuvalar and set(yuvalar) <= set(sayi.YUVALAR), hero)
            for kalip, yerine in (k for kurallar in yuvalar.values() for k in kurallar):
                re.compile(kalip)
                self.assertFalse(set(re.findall(r"\d+", re.sub(r"\\\d", "", yerine))) - {"0", "100"}, f"{hero}: elle sayı")


class PaketTesti(unittest.TestCase):
    def setUp(self):
        self.gecici = tempfile.TemporaryDirectory()
        self.addCleanup(self.gecici.cleanup)
        self.k = Path(self.gecici.name)
        (self.k / "hero").mkdir()

    def uygula(self, *dosyalar):
        herolar = [{"id": f"H{n}", "no": n} for n in range(len(dosyalar))]
        for h, d in zip(herolar, dosyalar):
            if d:
                (self.k / "hero" / f"{h['no']}.json").write_text(json.dumps(d))
        egri, bulgular = sayi.paket_sayilari(herolar, self.k, {}, {})
        return herolar, egri, ["".join(b) for b in bulgular if b[0] != "·" and "kullanım" not in b[1]]

    def test_alanlar(self):
        (h,), egri, bulgu = self.uygula(AHRI_DOSYA)
        self.assertEqual((h["taban"]["hiz"], egri[14], bulgu), ([20, 2], 14, []))
        self.assertEqual(h["sayi"]["1"], {"etki": [{"tur": "gercek", "taban": [40, 145], "oran": {"ap": 0.6}}]})
        self.assertEqual(set(h["sayi"]), set("I1234"))

    def test_dosyasi_olmayan(self):
        (a, b), _, bulgu = self.uygula(AHRI_DOSYA, None)
        self.assertEqual((b["taban"], b["sayi"]), (None, {}))
        self.assertNotIn("hiz_taban", a["taban"])
        self.assertEqual([x[0] for x in bulgu], ["⚠"])

    def test_kullanim_sayisi_yazilir(self):
        (self.k / "hero" / "0.json").write_text(json.dumps(AHRI_DOSYA))
        ham = AHRI_DOSYA["spells"][1]["detail"][0]
        for yargi, kez, bekleyen in (({}, None, True), ({"H0": {"1": "2.5@" + kullanim.iz(ham)}}, 2.5, False)):
            herolar = [{"id": "H0", "no": 0}]
            _, bulgular = sayi.paket_sayilari(herolar, self.k, {}, yargi)
            self.assertEqual(herolar[0]["sayi"]["1"]["etki"][0].get("kez"), kez)
            self.assertEqual(any(b[0] == "⚠" and "H0 1" in b[1] for b in bulgular), bekleyen)

    def test_atlanan_formul_gorunur(self):
        self.assertEqual(sayi.atlanan("获得40%移动速度（40+5%法术强度）。造成60魔法伤害（60+35%法术强度）。"), ["获得40%移动速度（40+5%法术强度）"])

    def test_kapilar(self):
        birim, egri, yazim = (copy.deepcopy(AHRI_DOSYA) for _ in range(3))
        birim["hero"]["hp"] = "630"
        egri["hero"]["growthfix9"] = "1"
        yazim["spells"][1]["detail"] = ["造成真实伤害"]
        for dosyalar, neden in (((birim,), "olağan dışı"), ((AHRI_DOSYA, egri), "eğrisi"), ((yazim,), "okunamadı")):
            _, _, bulgu = self.uygula(*dosyalar)
            self.assertEqual([x[0] for x in bulgu], ["✗"], neden)
            self.assertIn(neden, bulgu[0])

    def test_okunur_yazim(self):
        self.assertEqual(sayi.yaz({"cd": [9, 8], "etki": [{"tur": "fiz", "taban": 5, "olcu": "azami", "oran": {"ad": 0.4}, "artar": None}]}),
                         "cd 9/8 · fiz%azami 5 +0.4ad ↑?")
        self.assertEqual(sayi.yaz({}), "sayı yok")


if __name__ == "__main__":
    unittest.main()
