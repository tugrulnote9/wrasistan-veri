"""oyun.py testleri: simge, bağlama, kaynağın düzeltilmesi, okumadan sonra değişen kaynak, denetim. Ağsız."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import metin
import oyun

KAYNAK = "叠加5层，减少5%，持续5秒。"


def esya(fiyat=900, **ozellik):
    return {"id": "ashes", "fiyat": fiyat, "ozellik": ozellik}


class OyunTesti(unittest.TestCase):
    def test_simge_sozcuge_doner(self):
        for ham, beklenen in {
                "Azami [mana] mananın %2 kadarı.": "Azami mananın %2 kadarı.",
                "(%75 Taban [SG] + %10 [YG]) Hasar.": "(%75 Taban Saldırı Gücü + %10 Yetenek Gücü) Hasar.",
                "Canını düşüren hasarda 5 saniyede kaybolacak şekilde ilave [can] değerinin %75 kadarı kalkan.": "Canını düşüren hasarda 5 saniyede kaybolacak şekilde ilave can değerinin %75 kadarı kalkan.",
                "%3 İlave [can] değerine eşdeğer.": "%3 İlave Can değerine eşdeğer.",
                "Canını %35 [can] değerinin altına.": "Canını %35 değerinin altına.",
                "(+ %15 [can]) Can yenilersin.": "(+ %15 Can) Can yenilersin.",
                "%10 kadarı [SG]) azaltır; saldırı gücü.": "%10 kadarı Saldırı Gücü) azaltır; saldırı gücü.",
                "20 ila 60 ([sv]) Hasar, 1.200 birim.\n(Kırmızı not) Tek.": "20 ila 60 (seviyeye göre) Hasar, 1200 birim.\nTek.",
                "0 Hız kazanırsın. , rakip alt et.": "0 Hız kazanırsın. Rakip alt et."}.items():
            self.assertEqual(oyun.sade(ham), beklenen)

    def test_ayni_deger_birimine_baglanir(self):
        kayit, bos = oyun.bagla("5 saniyeliğine %5 azaltır, 5 kez.", KAYNAK)
        self.assertEqual((kayit, bos), ({"tr": "{3} saniyeliğine %{2} azaltır, {1} kez."}, []))
        # Birim ayırmazsa eldeki açıklamanın sırası; yer kalmazsa değer yinelenir; kullanılmayan `atla`da.
        self.assertEqual(oyun.bagla("%5 ve %5.", "5%甲5%乙", "{2} {1}")[0]["tr"], "%{2} ve %{1}.")
        self.assertEqual(oyun.bagla("%5 ve %5.", "5%，9秒")[0], {"tr": "%{1} ve %{1}.", "atla": [2]})
        self.assertEqual(oyun.bagla("%7,5 ve 4.", "7.5%")[1], ["4"])

    def test_kaynagin_yanlis_alani_oyundakiyle_yazilir(self):
        okunan = {"esya": {"ashes": {"fiyat": 800, "ozellik": {"ap": 30, "hp": 10}, "kaynak": {"fiyat": 900, "ap": 40, "ad": 5, "hp": None}}}}
        x = esya(ap=40, ad=5)
        self.assertEqual([s for s, _ in oyun.uygula([x], okunan)], ["·"])
        self.assertEqual(x, esya(800, ap=30, hp=10))
        # Yeni yama kaynağı değiştirdi: eski okuma sessizce sürmez.
        x = esya(850, ap=40, ad=5)
        bulgu = oyun.uygula([x], okunan)
        self.assertEqual((x["fiyat"], x["ozellik"]["ap"], bulgu[0][0]), (850, 30, "⚠"))
        self.assertIn("fiyat 900 → 850", bulgu[0][1])

    def test_sayi_duzeltmesi(self):
        ham, ikili = {"duzelt": {"2": [5, 4]}, "ek": [12]}, (KAYNAK, "")
        self.assertEqual(metin.sec(ham, ikili), "叠加5层，减少4%，持续5秒。\n12")
        self.assertEqual(metin.dusen(ham, ikili), [])
        yeni = (KAYNAK.replace("5%", "6%"), "")
        self.assertEqual(metin.sec(ham, yeni), yeni[0] + "\n12")
        self.assertEqual(metin.dusen(ham, yeni), ["2. 5 → 6"])
        self.assertEqual(metin.sec({}, ikili), KAYNAK)
        kayit = {**ham, "oyun": True, "tr": "{1} kez %{2}, {3} sn; {4}.", "iz": metin.iz(metin.sec(ham, ikili))}
        x = {"id": "ashes"}
        bulgu = metin.uygula([x], "esya", {"esya": {"ashes": yeni}}, {"esya": {"ashes": kayit}, "run": {}})
        self.assertEqual((x["metin"], [s for s, _ in bulgu]), ("5 kez %6, 5 sn; 12.", ["⚠"]))

    def test_al_ve_denetle(self):
        ham = {"esyalar": [{"id": "ashes", "fiyat": 800, "ozellik": {"ap": 30}, "metin": "5 saniyeliğine %5, 5 kez."}],
               "runler": [{"id": "aery", "metin": "%7 [YG] verir."}, {"id": "yok", "metin": "1."}]}
        kaynak = {"esya": {"ashes": (KAYNAK, "")}, "run": {"aery": ("8%", "")}}
        elle = {"esya": {}, "run": {}}
        with tempfile.TemporaryDirectory() as k, mock.patch.object(oyun, "DOSYA", Path(k) / "oyun.json"), mock.patch("builtins.print") as yazdir:
            (dosya := Path(k) / "okunan.json").write_text(json.dumps(ham), encoding="utf-8")
            veri, bulgu = oyun.al(dosya, "7.3", [esya(ap=40)], kaynak, elle)
            self.assertEqual(veri["esya"]["ashes"]["kaynak"], {"fiyat": 900, "ap": 40})
            self.assertEqual(len(bulgu), 2)  # kaynakta 7 yok; açıklaması olmayan rün
            self.assertEqual((list(elle["esya"]), elle["run"]), (["ashes"], {}))
            elle["run"]["aery"] = {"duzelt": {"1": [8, 7]}}
            veri, bulgu = oyun.al(dosya, "7.3", [esya(ap=40)], kaynak, elle)
            self.assertEqual((len(bulgu), elle["run"]["aery"]["tr"]), (1, "%{1} Yetenek Gücü verir."))
            oyun.yaz(veri)
            self.assertEqual(oyun.oku(), veri)
            paket = {"yama": "7.3", "herolar": [], "esyalar": [{**esya(800, ap=30), "metin": "5 saniyeliğine %5, 5 kez."}],
                     "runler": [{"id": "aery", "metin": "%7 Yetenek Gücü verir."}, {"id": "yok", "metin": "1."}]}
            self.assertEqual(oyun.denetle(paket, veri), 0)
            paket["esyalar"][0]["ozellik"]["ap"] = 40
            paket["runler"].pop()
            self.assertEqual(oyun.denetle(paket, veri), 1)
            self.assertIn("fark 2", yazdir.call_args.args[0])
            self.assertEqual(oyun.denetle({**paket, "yama": "7.4"}, veri), 0)  # yeni yama: yeniden okunacaklar

    def test_depodaki_okuma_paketle_ayni(self):
        paket = json.loads((Path(__file__).parent / "paket" / "veri.json").read_text(encoding="utf-8"))
        okunan = oyun.oku()
        self.assertGreater(len(okunan["esya"]) + len(okunan["run"]), 220)
        if paket["yama"] == okunan["yama"]:
            self.assertEqual(list(oyun.farklar(paket, okunan)), [])


class YetenekTesti(unittest.TestCase):
    def dene(self, sayi, alanlar, ad="Eski"):
        h = {"id": "Vex", "sayi": {"1": sayi}, "yetenek": {"1": ad}}
        bulgu = oyun.yetenekler_uygula([h], {"yetenek": {"Vex": {"1": alanlar}}})
        return h, bulgu

    def test_kaynak_ayniyken_oyundaki_yazilir(self):
        h, bulgu = self.dene({"cd": 7, "ilk": True, "etki": [{"taban": 1, "oran": {"ap": 0.3}}]},
                             {"cd": [7, [7, 6.5]], "ilk": [True, None], "etki.0.oran.ap": [0.3, 0.5], "dolum": [None, 6], "ad": ["Eski", "Yeni"]})
        self.assertEqual(h["sayi"]["1"], {"cd": [7, 6.5], "dolum": 6, "etki": [{"taban": 1, "oran": {"ap": 0.5}}]})
        self.assertEqual(h["yetenek"]["1"], "Yeni")
        self.assertEqual([s for s, _ in bulgu], ["·"])

    def test_kaynak_degisince_kaynaginki_kalir(self):
        h, bulgu = self.dene({"cd": 9, "etki": []}, {"cd": [7, 6.5], "etki.0.taban": [1, 2]}, "Yepyeni")
        self.assertEqual(h["sayi"]["1"], {"cd": 9, "etki": []})
        self.assertEqual(bulgu[0][0], "⚠")
        self.assertIn("Vex 1 cd 7 → 9", bulgu[0][1])
        self.assertIn("etki.0.taban 1 → None", bulgu[0][1])

    def test_kaynak_ondaligi_atinca_oyundaki_kalir(self):
        """Kaynak 25.12.2026'da ondalığı atmaya başladı (Lulu 3: 9,5 → 9): yamada değişen değer değildir."""
        for simdi, beklenen, yazdi in (([10, 9, 9, 8], [10, 9.5, 9, 8.5], True), ([10, 9, 8, 8], [10, 9, 8, 8], None), (10, [10, 9.5, 9, 8.5], None)):
            kap = {"cd": simdi}
            self.assertEqual((oyun._duzelt(kap, "cd", 11, [10, 9.5, 9, 8.5]), kap["cd"]), (yazdi, beklenen if yazdi else simdi))

    def test_kaynak_yetismisse_uyari_yok(self):
        h, bulgu = self.dene({"cd": 6.5}, {"cd": [7, 6.5]})
        self.assertEqual((h["sayi"]["1"], bulgu), ({"cd": 6.5}, []))

    def test_denetle_farki_bulur(self):
        paket = {"esyalar": [], "runler": [], "herolar": [{"id": "Vex", "sayi": {"1": {"cd": 7}}, "yetenek": {"1": "Eski"}}]}
        okunan = {"esya": {}, "run": {}, "yetenek": {"Vex": {"1": {"cd": [7, 6.5], "ad": ["Eski", "Eski"]}}, "Yok": {"2": {"cd": [1, 2]}}}}
        self.assertEqual(list(oyun.farklar(paket, {**okunan, "taban": {}})), ["Vex 1 cd: oyunda 6.5, pakette 7", "Yok 2 cd: oyunda 2, pakette None"])


class TabanTesti(unittest.TestCase):
    KAYIT = {"taban": {"Vex": {"hp": [[600, 120], [630, 120]], "hiz_taban": [None, 0.658], "menzil": [545, 575]}}}

    def dene(self, hp, menziller=None, kayit=None):
        h = {"id": "Vex", "no": 7, "taban": {"hp": hp}}
        menziller = {"7": {"v": 545}} if menziller is None else menziller
        return h["taban"], menziller, oyun.taban_uygula([h], menziller, kayit or self.KAYIT)

    def test_nottaki_yazilir(self):
        t, m, bulgu = self.dene([600, 120])
        self.assertEqual((t, m), ({"hp": [630, 120], "hiz_taban": 0.658}, {"7": {"v": 575}}))
        self.assertEqual([s for s, _ in bulgu], ["·"])

    def test_kaynak_degisince_nottaki_duser_yetisince_susar(self):
        t, _, bulgu = self.dene([610, 120])
        self.assertEqual((t["hp"], bulgu[0][0]), ([610, 120], "⚠"))
        self.assertIn("Vex hp [600, 120] → [610, 120]", bulgu[0][1])
        self.assertEqual([s for s, _ in self.dene([630, 120])[2]], ["·"])

    def test_menzili_okunamayan_ve_hizi_bilinmeyen(self):
        self.assertEqual([s for s, _ in self.dene([600, 120], {})[2]], ["·"])
        t, _, bulgu = self.dene([600, 120], kayit={"taban": {}})
        self.assertEqual((t["hiz_taban"], [s for s, _ in bulgu]), (0.625, ["⚠"]))
        self.assertIn("Vex", bulgu[0][1])

    def test_denetle_farki_bulur(self):
        paket = {"esyalar": [], "runler": [], "herolar": [{"id": "Vex", "taban": {"hp": [630, 120], "hiz_taban": 0.625}, "menzil": {"v": 575}}]}
        self.assertEqual(list(oyun.farklar(paket, {"esya": {}, "run": {}, "yetenek": {}, **self.KAYIT})), ["Vex hiz_taban: notta 0.658, pakette 0.625"])


if __name__ == "__main__":
    unittest.main()
