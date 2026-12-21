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
        {"label": a, "content": {"title": a, "subtitle": b}} for a, b in zip(adlar, basliklar)]})


LISTE = sayfa({"type": "characterCardGrid", "items": [
    {"action": {"payload": {"url": f"/tr-tr/champions/{k}/"}}} for k in ("aatrox", "nunu-and-willump")]})
AATROX = ("ÖLÜMÜN ULAĞI", "DARKİN KILICI", "KIZIL ZİNCİRLER", "GÖLGE ATILIŞI", "DÜNYALARIN SONU")
TAM = {y: a for y, a in zip("I1234", AATROX)}


class YetenekTesti(unittest.TestCase):
    def test_sayfa_okunur(self):
        self.assertEqual(yetenek.adresler(LISTE), ["/tr-tr/champions/aatrox/", "/tr-tr/champions/nunu-and-willump/"])
        self.assertEqual(yetenek.adlar(hero_sayfasi(*AATROX)), TAM)
        self.assertEqual(yetenek.adlar(sayfa()), {})

    def test_bicim_degisirse_hata(self):
        for bozuk in ("<html></html>", '<script id="__NEXT_DATA__">{}</script>', '<script id="__NEXT_DATA__">{x</script>'):
            with self.assertRaises(ValueError):
                yetenek.adresler(bozuk)
        with self.assertRaises(ValueError):
            yetenek.adresler(sayfa({"type": "characterCardGrid", "items": []}))

    def test_baslik_turkce(self):
        for ham, dogru in {"ÖLÜMÜN ULAĞI": "Ölümün Ulağı", "İÇİNDEKİ ALEV": "İçindeki Alev", "ISIRIK": "Isırık",
                           "KILIÇ VE KALKAN": "Kılıç ve Kalkan", "VE SON": "Ve Son", "FRELJORD'UN ÇAĞRISI": "Freljord'un Çağrısı",
                           "BİYO-BÜYÜ": "Biyo-Büyü", "Hırçın Saldırı": "Hırçın Saldırı"}.items():
            self.assertEqual(yetenek.baslik(ham), dogru)

    def test_uygula(self):
        herolar = [{"id": "Aatrox", "ad": "Aatrox"}, {"id": "Nunu", "ad": "Nunu"}, {"id": "MonkeyKing", "ad": "Wukong"}]
        site = {"aatrox": TAM, "nunu-and-willump": TAM, "wukong": {**TAM, "1": "ICATHIA YAYLIMI"}}
        self.assertEqual(yetenek.uygula(herolar, site, {"monkeyking": ["Icathia Yaylımı"]}), [])
        self.assertEqual(herolar[0]["yetenek"]["I"], "Ölümün Ulağı")
        self.assertEqual(herolar[1]["yetenek"]["4"], "Dünyaların Sonu")
        self.assertEqual(herolar[2]["yetenek"]["1"], "Icathia Yaylımı")  # PC yazımı: sondaki I noktasız kalmaz

    def test_eksikte_onceki_kalir(self):
        for site in ({}, {"aatrox": {"I": "YARIM"}}):
            herolar = [{"id": "Aatrox", "ad": "Aatrox"}]
            bulgu = yetenek.uygula(herolar, site, onceki=[{"id": "Aatrox", "yetenek": TAM}])
            self.assertEqual((herolar[0]["yetenek"], bulgu[0][0]), (TAM, "⚠"))
        yeni = [{"id": "Yeni", "ad": "Yeni"}]
        yetenek.uygula(yeni, {"yenia": TAM, "yenib": TAM}, onceki=[{"id": "Aatrox"}])
        self.assertEqual(yeni[0]["yetenek"], {})  # iki aday: yanlış heronun adı yazılmaz

    def test_indirme_hatasi_paketi_durdurmaz(self):
        pc = json.dumps({"data": {"Aatrox": {"passive": {"name": "P"}, "spells": [{"name": "Q"}]}}}).encode()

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
