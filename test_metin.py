"""metin.py testleri: kaynak metin, yer tutucu, terim denetimi, mühür ve önceki paketten kalma. Ağsız."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import metin

BUZ = "凛冬之抚：自身650范围内的敌方英雄减少25%攻击速度。"
BUZ_TR = "frozen_heart | {650} birim içindeki rakiplerin saldırı hızını %{25} azaltır."


def kayit(satir, kaynak, wiki=False):
    return {**({"wiki": True} if wiki else {}), **metin.yerlestir(satir.partition("|")[2], kaynak), "iz": metin.iz(kaynak)}


def ele(satir, kaynak, wiki=False):
    return metin.hatalar(kayit(satir, kaynak, wiki), kaynak)


class MetinTesti(unittest.TestCase):
    def test_resmi_metin_ozellik_blogu_olmadan(self):
        c = {"description": ["护甲 +75 护甲\n冷却 +20 技能急速\n\n凛冬：减少25%。\n再来。\n\n第二。\n\n\n"]}
        self.assertEqual(metin.resmi_esya(c), "凛冬：减少25%。\n再来。\n第二。")
        self.assertEqual(metin.resmi_esya({"description": ["护甲 +75 护甲\n\n"]}), "")
        self.assertEqual(metin.resmi_esya({"description": []}), "")
        self.assertEqual(metin.resmi_run({"description": "kısa", "detailInfo": " uzun "}), "uzun")
        self.assertEqual(metin.resmi_run({"description": "kısa", "detailInfo": ""}), "kısa")

    def test_sayi_kaynaktan_dolar(self):
        k = kayit(BUZ_TR, BUZ)
        self.assertEqual(k["tr"], "{1} birim içindeki rakiplerin saldırı hızını %{2} azaltır.")
        self.assertEqual(metin.doldur(k["tr"], BUZ.replace("25", "7.5")),
                         "650 birim içindeki rakiplerin saldırı hızını %7,5 azaltır.")

    def test_yinelenen_deger_kacinciyla(self):
        kaynak = "持续5秒的5%"
        with self.assertRaises(metin.Kullanim):
            metin.yerlestir("{5} sn.", kaynak)
        with self.assertRaises(metin.Kullanim):
            metin.yerlestir("{5#3} sn.", kaynak)
        with self.assertRaises(metin.Kullanim):
            metin.yerlestir("{9} sn.", kaynak)
        self.assertEqual(metin.yerlestir("%{5#2}, {5#1} sn. | ", kaynak), {"tr": "%{2}, {1} sn."})
        self.assertEqual(metin.yerlestir("%{5#2}. / Bitti. | 5#1", kaynak), {"tr": "%{2}.\nBitti.", "atla": [1]})

    def test_denetim(self):
        self.assertEqual(ele(BUZ_TR, BUZ), [])
        for bozuk, neden in {
                "x | {650} birimde saldırı hızını azaltır.": "ne metinde",
                "x | {650} birimde %{25} yavaşlatır.": "terim eksik",
                "x | {650} birimde 2 kez saldırı hızını %{25} azaltır.": "elle yazılmış",
                "x | {650} birimde saldırı hızını %{25} azaltır": "noktayla",
                "x | {650} birimde  saldırı hızını %{25} azaltır.": "noktayla",
                "x | {650} birimde saldırı hızını %{25} azaltır (nihai).": "sözlük dışı",
                "x | {650} birimde saldırı hızını %{25} azaltır. | 25": "hem metinde"}.items():
            self.assertIn(neden, " ".join(ele(bozuk, BUZ)), bozuk)
        self.assertIn("olmayan yer", " ".join(metin.hatalar({"tr": "{1} {2} {3} {x} saldırı hızı."}, BUZ)))

    def test_uzun_terim_kisayi_istemez(self):
        # Delme zırh sayılmaz; "hareket hızını düşürür" yavaşlatmadır; ulti hızı yetenek hızı değildir.
        self.assertEqual(ele("x | %{10} zırh delme.", "10%护甲穿透"), [])
        self.assertEqual(ele("x | %{30} yavaşlatır.", "降低敌人30%的移动速度"), [])
        self.assertEqual(ele("x | {20} ulti hızı.", "获得20终极技能急速"), [])
        self.assertTrue(ele("x | %{10} zırh delme.", "10%护甲穿透和护甲和魔抗"))

    def test_bos_yerli_kaynak_reddedilir(self):
        self.assertIn("wiki", ele("x | x.", "获得{0}%")[0])
        self.assertEqual(ele("x | {12} saldırı gücü.", "+12 attack damage", wiki=True), [])

    def uygula(self, elle, kaynak=BUZ, onceki=None):
        x = [{"id": "frozen_heart"}, {"id": "ruby_crystal"}]
        b = metin.uygula(x, "esya", {"esya": {"frozen_heart": (kaynak, "wiki")}}, {"esya": elle, "run": {}}, onceki)
        self.assertEqual(x[1], {"id": "ruby_crystal", "metin": None, "metin_eski": False})  # açıklaması yok: uyarı da yok
        return x[0]["metin"], x[0]["metin_eski"], [s for s, _ in b]

    def test_muhur(self):
        elle = {"frozen_heart": kayit(BUZ_TR, BUZ)}
        dolu = "650 birim içindeki rakiplerin saldırı hızını %25 azaltır."
        self.assertEqual(self.uygula(elle), (dolu, False, []))
        # Yamada yalnız sayı değişti: metin yeni sayıyla sürer.
        self.assertEqual(self.uygula(elle, BUZ.replace("25", "20"))[:2], (dolu.replace("25", "20"), False))
        # Anlatım değişti: önceki paketin metni "eski" işaretiyle kalır; önceki yoksa metin yok.
        yeni = "全新：" + BUZ
        self.assertEqual(self.uygula(elle, yeni, [{"id": "frozen_heart", "metin": dolu}]), (dolu, True, ["⚠"]))
        self.assertEqual(self.uygula(elle, yeni), (None, False, ["⚠"]))
        self.assertEqual(self.uygula({}), (None, False, ["⚠"]))
        # Mühürlü ama kaynakla tutmayan metin paketi durdurur.
        self.assertEqual(self.uygula({"frozen_heart": {**elle["frozen_heart"], "tr": "Yavaşlatır."}}), (None, False, ["✗"]))

    def test_ekle_hatali_satiri_yazmaz(self):
        kaynak = {"esya": {"frozen_heart": (BUZ, "")}, "run": {"brutal": ("造成5伤害", "")}}
        with tempfile.TemporaryDirectory() as k, mock.patch.object(metin, "DOSYA", Path(k) / "metin.json"), \
                mock.patch("builtins.print") as yazdir:
            satirlar = ["# not", "", BUZ_TR, "brutal | {6} hasar.", "yok | x."]
            self.assertEqual(metin.ekle(kaynak, metin.oku(), satirlar), 1)
            self.assertIn("yazılan 1 · hatalı 2", yazdir.call_args.args[0])
            elle = metin.oku()
            self.assertEqual((list(elle["esya"]), elle["run"]), (["frozen_heart"], {}))
            self.assertEqual(metin.denetle(kaynak, elle), 0)
            self.assertEqual(metin.denetle({**kaynak, "esya": {}}, elle), 1)  # oyundan kalkan kayıt
            metin.ozet(kaynak, elle, [], 20)
            self.assertIn("çeviri bekleyen 1", yazdir.call_args.args[0])

    def test_depodaki_metinler(self):
        """Kaynaksız sınanabilen kurallar: elle sayı yok, yasak sözcük yok, satır sonu, mühür var."""
        elle = metin.oku()
        self.assertGreater(len(elle["esya"]), 100)
        for tur in metin.TURLER:
            for ad, ham in elle[tur].items():
                self.assertRegex(ham["iz"], r"^[0-9a-f]{8}$", ad)
                self.assertNotRegex(metin.YER.sub("", ham["tr"]), r"[\d{}]", ad)
                self.assertIsNone(metin.YASAK.search(metin.kucult(ham["tr"])), ad)
        self.assertEqual(json.loads(metin.DOSYA.read_text(encoding="utf-8")), elle)


if __name__ == "__main__":
    unittest.main()
