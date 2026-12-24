"""yetenek_metin.py ve not_esle'nin yetenek metni testleri: formül, bağlama, doldurma, anlatım değişince özet. Ağsız."""

import json
import tempfile
import unittest
from pathlib import Path

import kullanim
import not_esle
import yetenek_metin as ym
from not_sayfa import Satir

GAREN = """#Garen
1|Metanet|Pasif||Her saniye eksik canının %1,2 kadarına eşdeğer ([sv]) can yeniler.|I
2|Amansız Hücum|Fiziksel|9|2 saniyeliğine %35 Hareket Hızı kazanır.//Fazladan 66 Fiziksel Hasar (40 + %40 [SG]) verir.|1
=3;1;Bekleme Süresi: 9 8,5 8 7,5;Taban Hasar: 40 80 120 160;Süre: 2 2,5 3 3,5
4|Cesaret|Önleme|18|1.200 Hasar soğurur (1.200 + %20 İlave [can]).|2
5|Yargı|Fiziksel|9|%30 yavaşlatır.|3
=6;3;Yavaşlatma: 30 40 50 60
7|Adalet|Gerçek|70|150 artı hedefin eksik canının %15 (%15 + %0,12 İlave [SG]) kadarına eşdeğer miktarda gerçek hasar verir.|4
!video2
#Rell
1|A|Pasif||A.|I
"""
SAYI = {"I": {"etki": [{"tur": "iyi", "taban": 1.2, "olcu": "oz_eksik", "artar": 2.4}]},
        "1": {"cd": [9, 8.5, 8, 7.5], "etki": [{"tur": "fiz", "taban": [40, 80, 120, 160], "oran": {"ad": 0.4}}]},
        "2": {"etki": [{"tur": "kalkan", "taban": 1200, "oran": {"hp_ek": 0.2}}]}, "3": {},
        "4": {"etki": [{"tur": "gercek", "taban": [150, 250, 350]}, {"tur": "gercek", "taban": [15, 20, 25], "olcu": "eksik", "oran": {"ad_ek": 0.12}}]}}


def garen(sayi=None):
    return ym.bicimlere(ym.coz(GAREN)["Garen"], sayi or SAYI)[0]


class MetinTesti(unittest.TestCase):
    def test_toplam_duser_formul_kalir(self):
        for ham, dogru in {
            "ona 66 Fiziksel Hasar (40 + %40 [SG]) verir": "ona Fiziksel Hasar (40 + %40 [SG]) verir",
            "70 Canını yeniler (70 + %15 [YG]).": "(70 + %15 [YG]) Canını yeniler.",
            "%30 Hareket Hızı (30 + %3 [YG]) sağlar": "Hareket Hızı (%30 + %3 [YG]) sağlar",
            "35 ila 175 Büyü Hasarı (35 + %30 [YG] ila 175 + %150 [YG]) verir": "Büyü Hasarı (35 + %30 [YG] ila 175 + %150 [YG]) verir",
            "28 Gerçek Hasar (20 + 48 ([sv]) + %45 [YG]) alır": "Gerçek Hasar (20 + 48 ([sv]) + %45 [YG]) alır",
            "90 (%30 [mana]) Hasar soğuran": "(%30 [mana]) Hasar soğuran",
            "60 artı azami canının %2,5 kadarına eşdeğer hasar (60 + %50 [YG]) verir": "(60 + %50 [YG]) artı azami canının %2,5 kadarına eşdeğer hasar verir",
        }.items():
            self.assertEqual(ym.formulle(ham), dogru)
        for ayni in ("30 kez yavaşlatır (en fazla 3 yük)", "1 Hiddet (1/5/10. seviyelerde artar)", "%10 Hasar (100 [YG] başına %10)", "27 Can ([sv]) verir",
                     "Hasar (15 + %50 [SG]) × (%60 + %5 [KV])"):
            self.assertEqual(ym.formulle(ayni), ayni)

    def test_sayilar_paketten_ve_tablodan(self):
        k = garen()
        self.assertEqual(k["1"]["sayi"], [[2, 2.5, 3, 3.5], 35, "etki.0.taban", "etki.0.oran.ad*100"])
        self.assertEqual(ym.doldur(k["1"], SAYI["1"]), "2/2,5/3/3,5 saniyeliğine %35 Hareket Hızı kazanır.\nFazladan Fiziksel Hasar (40/80/120/160 + %40 Saldırı Gücü) verir.")
        self.assertEqual(ym.doldur(k["I"], SAYI["I"]), "Her saniye eksik canının %1,2 ila %3,6 kadarına eşdeğer (seviyeye göre) can yeniler.")
        self.assertEqual(ym.doldur(k["2"], SAYI["2"]), "(1200 + %20 İlave Can) Hasar soğurur.")
        self.assertEqual(ym.doldur(k["3"], {}), "%30/40/50/60 yavaşlatır.")  # tablo yüzdeyi yazmamış
        self.assertEqual(k["4"]["sayi"], ["etki.0.taban", "etki.1.taban", "etki.1.oran.ad_ek"])

    def test_yama_degeri_metne_de_gecer(self):
        k, yeni = garen()["1"], json.loads(json.dumps(SAYI["1"]))
        yeni["etki"][0].update(taban=[50, 90, 130, 170], oran={"ad": [0.4, 0.5, 0.6, 0.7]})
        self.assertIn("(50/90/130/170 + %40/50/60/70 Saldırı Gücü)", ym.doldur(k, yeni))
        self.assertIsNone(ym.doldur(k, {"cd": 9}))  # yetenek baştan yazılmış: eski anlatım doldurulmaz

    def test_ikinci_bicim_ardina_eklenir(self):
        k = ym.bicimlere({y: ("Ad", "3 yük.", []) for y in ym.YUVALAR} | {"2b": ("Atıl", "5 saniye.", []), "3b": ("Pençele", "Pençele: 7.", [])}, {})[0]
        self.assertEqual((ym.doldur(k["2"], {}), ym.doldur(k["3"], {})), ("3 yük.\nAtıl:\n5 saniye.", "3 yük.\nPençele: 7."))

    def test_anlatim_degisince_sitenin_ozeti_kalir(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "hero").mkdir()
            (Path(d) / "hero" / "86.json").write_text(json.dumps({"spells": [{"detail": [f"造成{n}伤害"]} for n in range(5)]}), encoding="utf-8")
            iz = kullanim.iz("造成9伤害")
            elle = {"Garen": {"yama": "7.3h", "yetenek": {y: {"iz": "eski" if y == "2" else iz, **k} for y, k in garen().items()}}}
            h = {"id": "Garen", "no": 86, "sayi": SAYI, "yetenek_metin": dict.fromkeys(ym.YUVALAR, "Özet.")}
            yeni = {"id": "Yeni", "no": 1, "sayi": {}, "yetenek_metin": {"1": "Özet."}}
            b = ym.uygula([h, yeni], Path(d), elle=elle)
        self.assertEqual((h["yetenek_metin"]["2"], yeni["yetenek_metin"]["1"]), ("Özet.", "Özet."))
        self.assertTrue(h["yetenek_metin"]["1"].startswith("2/2,5"))
        self.assertEqual([s for s, _ in b], ["⚠", "⚠", "·"])
        self.assertIn("Garen 2", b[0][1])
        self.assertIn("Yeni", b[1][1])

    def test_dosya_yazilir_okunur(self):
        elle = {"Garen": {"yama": "7.3h", "yetenek": {y: {"iz": "a", **k} for y, k in garen().items()}}}
        with tempfile.TemporaryDirectory() as d:
            ym.yaz(elle, Path(d) / "x.json")
            self.assertEqual(ym.oku(Path(d) / "x.json"), elle)
            self.assertEqual(ym.oku(Path(d) / "yok.json"), {})


class NotTesti(unittest.TestCase):
    """Hesabın saymadığı sayı (süre, yavaşlatma) yama notundan metne geçer."""

    def isle(self, *satirlar, oyunda=("7.3", set()), okundu="7.3h", yama="7.3i"):
        h = {"id": "Garen", "ad": "Garen", "yetenek": {"1": "Amansız Hücum", "3": "Yargı"}, "sayi": SAYI}
        elle = {"Garen": {"yama": okundu, "yetenek": garen()}}
        notlar = [(yama, [Satir("hero", "Garen", alt, False, m) for alt, m in satirlar])]
        d, durum = not_esle.isle(notlar, {"herolar": [h], "esyalar": [], "runler": []}, {"esya": {}, "run": {}, "hero": elle}, oyunda)
        sonuc = ym.notla(elle, not_esle.kayda((d, durum), yama))
        self.assertEqual(elle["Garen"]["yetenek"], garen())  # asıl kayıt değişmez
        return d, durum, sonuc["Garen"]["yetenek"]

    def test_yavaslatma_ve_sure(self):
        d, durum, k = self.isle(("YARGI", "Yavaşlatma: %30/40/50/60 → %35/45/55/65"), ("AMANSIZ HÜCUM", "Hareket Hızı: %35 → %40"))
        self.assertEqual(d[("hero", "Garen")], {"3.metin.1": [[30, 40, 50, 60], [35, 45, 55, 65]], "1.metin.2": [35, 40]})
        self.assertEqual({x for *_, x in durum}, {not_esle.DISARIDA})  # liste satırı notun yazısıyla göstermeyi sürdürür
        self.assertEqual(ym.doldur(k["3"], {}), "%35/45/55/65 yavaşlatır.")

    def test_kuskulu_satir_yazilmaz(self):
        for ad, satir, ek in (("sözü tutmuyor", "Menzil: 35 → 40", {}), ("yüzdesi yok", "Hareket Hızı: 35 → 40", {}),
                              ("anlatımı değişmiş", "Hareket Hızı: %35 → %40 × Kritik Vuruş Hasarı", {}), ("eski değeri başka", "Hareket Hızı: %30 → %40", {}),
                              ("metin nottan sonra okunmuş", "Hareket Hızı: %35 → %40", {"yama": "7.3h"})):
            self.assertEqual(self.isle(("AMANSIZ HÜCUM", satir), **ek)[0], {}, ad)
        self.assertEqual(self.isle(("AMANSIZ HÜCUM", "Hareket Hızı: %20 → %35"))[0], {})  # zaten güncel


if __name__ == "__main__":
    unittest.main()
