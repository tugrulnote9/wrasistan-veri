"""yetenek.py testleri: site biçimi, Türkçe yazım, hero eşleme, önceki paketten kalma. Ağsız."""

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import uret
import yetenek


def sayfa(*bolumler):
    veri = {"props": {"pageProps": {"page": {"blades": list(bolumler)}}}}
    return f'<html><script id="__NEXT_DATA__" type="application/json">{json.dumps(veri)}</script></html>'


def hero_sayfasi(*adlar):
    basliklar = ["PASİF", "1", "2", "3", "ULTİ"]
    return sayfa({"type": "characterMasthead"}, {"type": "iconTab", "groups": [
        {"label": a, "thumbnail": {"url": f"https://r/{b}.jpg?accountingTag=WR"},
         "content": {"title": a, "subtitle": b, "description": {"type": "html", "body": f"{a} metni."}}}
        for a, b in zip(adlar, basliklar)]})


LISTE = sayfa({"type": "characterCardGrid", "items": [
    {"action": {"payload": {"url": f"/tr-tr/champions/{k}/"}}} for k in ("aatrox", "nunu-and-willump")]})
AATROX = ("ÖLÜMÜN ULAĞI", "DARKİN KILICI", "KIZIL ZİNCİRLER", "GÖLGE ATILIŞI", "DÜNYALARIN SONU")
BASLIK = dict(zip("I1234", ["PASİF", "1", "2", "3", "ULTİ"]))
TAM = {y: {"ad": a, "metin": f"{a} metni.", "resim": f"https://r/{BASLIK[y]}.jpg"} for y, a in zip("I1234", AATROX)}
ONCEKI = {"id": "Aatrox", "yetenek": {y: f"Ad {y}" for y in TAM}, "yetenek_metin": {y: f"Metin {y}." for y in TAM},
          "yetenek_resim": {y: f"https://e/{y}.jpg" for y in TAM}}


class YetenekTesti(unittest.TestCase):
    def test_sayfa_okunur(self):
        self.assertEqual(yetenek.adresler(LISTE), ["/tr-tr/champions/aatrox/", "/tr-tr/champions/nunu-and-willump/"])
        self.assertEqual(yetenek.yetenekler(hero_sayfasi(*AATROX)), TAM)
        self.assertEqual(yetenek.yetenekler(sayfa()), {})

    def test_bicim_degisirse_hata(self):
        for bozuk in ("<html></html>", '<script id="__NEXT_DATA__">{}</script>', '<script id="__NEXT_DATA__">{x</script>'):
            with self.assertRaises(ValueError):
                yetenek.adresler(bozuk)
        with self.assertRaises(ValueError):
            yetenek.adresler(sayfa({"type": "characterCardGrid", "items": []}))

    def test_metin_temizlenir(self):
        for ham, dogru in {"Bir.\\n": "Bir.", "Bir. \n\nİki  üç.": "Bir.\nİki üç.", "Ulti\nBir.": "Bir.", "": "",
                           "<p>Bir &amp; iki.</p><p>Üç.</p>": "Bir & iki.\nÜç.", "Ultiyi açar.": "Ultiyi açar."}.items():
            self.assertEqual(yetenek.temiz(ham), dogru)

    def test_baslik_turkce(self):
        for ham, dogru in {"ÖLÜMÜN ULAĞI": "Ölümün Ulağı", "İÇİNDEKİ ALEV": "İçindeki Alev", "ISIRIK": "Isırık",
                           "KILIÇ VE KALKAN": "Kılıç ve Kalkan", "VE SON": "Ve Son", "FRELJORD'UN ÇAĞRISI": "Freljord'un Çağrısı",
                           "BİYO-BÜYÜ": "Biyo-Büyü", "Hırçın Saldırı": "Hırçın Saldırı"}.items():
            self.assertEqual(yetenek.baslik(ham), dogru)

    def test_uygula(self):
        herolar = [{"id": "Aatrox", "ad": "Aatrox"}, {"id": "Nunu", "ad": "Nunu"}, {"id": "MonkeyKing", "ad": "Wukong"}]
        site = {"aatrox": TAM, "nunu-and-willump": TAM, "wukong": {**TAM, "1": {**TAM["1"], "ad": "ICATHIA YAYLIMI"}}}
        self.assertEqual(yetenek.uygula(herolar, site, {"monkeyking": ["Icathia Yaylımı"]}), [])
        self.assertEqual(herolar[0]["yetenek"]["I"], "Ölümün Ulağı")
        self.assertEqual(herolar[0]["yetenek_metin"]["1"], "DARKİN KILICI metni.")
        self.assertEqual(herolar[0]["yetenek_resim"]["4"], "https://r/ULTİ.jpg")
        self.assertEqual(herolar[1]["yetenek"]["4"], "Dünyaların Sonu")
        self.assertEqual(herolar[2]["yetenek"]["1"], "Icathia Yaylımı")  # PC yazımı: sondaki I noktasız kalmaz

    def test_eksikte_onceki_kalir(self):
        for site in ({}, {"aatrox": {"I": TAM["I"]}}):
            herolar = [{"id": "Aatrox", "ad": "Aatrox"}]
            bulgu = yetenek.uygula(herolar, site, onceki=[ONCEKI])
            self.assertEqual((herolar[0], bulgu[0][0]), ({**ONCEKI, "ad": "Aatrox"}, "⚠"))
        # Yalnız bir alan eksikse yalnız o alan önceki paketten gelir.
        herolar = [{"id": "Aatrox", "ad": "Aatrox"}]
        resimsiz = {**TAM, "2": {k: v for k, v in TAM["2"].items() if k != "resim"}}
        self.assertEqual(yetenek.uygula(herolar, {"aatrox": resimsiz}, onceki=[ONCEKI])[0][0], "⚠")
        self.assertEqual(herolar[0]["yetenek_resim"], ONCEKI["yetenek_resim"])
        self.assertEqual(herolar[0]["yetenek"]["2"], "Kızıl Zincirler")
        yeni = [{"id": "Yeni", "ad": "Yeni"}]
        yetenek.uygula(yeni, {"yenia": TAM, "yenib": TAM}, onceki=[{"id": "Aatrox"}])
        self.assertEqual((yeni[0]["yetenek"], yeni[0]["yetenek_metin"]), ({}, {}))  # iki aday: yanlış heronun adı yazılmaz

    def test_indirme_hatasi_paketi_durdurmaz(self):
        pc = json.dumps({"data": {"Aatrox": {"passive": {"name": "P"}, "spells": [{"name": "Q"}], "stats": {"attackspeed": 0.651}}}}).encode()

        def getir(adres, liste=LISTE):
            return pc if "championFull" in adres else (liste if adres.endswith("/champions/") else hero_sayfasi(*AATROX)).encode()
        with tempfile.TemporaryDirectory() as k, mock.patch("builtins.print") as yazdir:
            uret.yetenek_indir(Path(k), "16.1", getir)
            self.assertEqual(json.loads((Path(k) / "yetenek.json").read_text())["nunu-and-willump"], TAM)
            self.assertEqual(json.loads((Path(k) / "dd-yetenek.json").read_text()), {"aatrox": ["P", "Q"]})
            uret.yetenek_indir(Path(k), "16.1", lambda a: getir(a, "<html></html>"))
            self.assertFalse((Path(k) / "yetenek.json").exists())
            self.assertIn("⚠", yazdir.call_args.args[0])


if __name__ == "__main__":
    unittest.main()
