# wrasistan-veri

WRAsistan uygulamasının veri paketi: Wild Rift heroları (yetenek etiketleriyle), eşyaları (alt eşya ağacıyla), rünleri ve koridor istatistiği. Paketi betik üretir ve denetler; üretimde yapay zekâ kullanılmaz (etiketler oturumda elle yazılır, betik yalnız denetler). Uygulama açılışta `paket/surum.json`'a bakar, yeniyse `paket/veri.json`'u indirir; şema ya da denetim tutmazsa elindeki son sağlam paketle sürer.

WRAsistan Riot Games tarafından onaylanmamıştır ve Riot Games'in ya da League of Legends: Wild Rift'in yapımında ya da yönetiminde yer almış kişilerin görüşlerini yansıtmaz. League of Legends: Wild Rift ve Riot Games, Riot Games, Inc.'in ticari markalarıdır.

## Çalıştırma

```
python3 uret.py --indir          # kaynakları kaynak/ klasörüne indirir, paketi paket/ klasörüne yazar
python3 uret.py                  # indirilmiş kaynaktan yeniden üretir
python3 -m unittest -q           # testler (ağsız)
python3 etiket.py ozet|metin|denetle|muhurle   # etiketleme (aşağıda "Etiketler")
```

Çıkış kodu: 0 paket yazıldı · 1 denetim ✗ (paket yazılmaz) · 2 kaynak okunamadı ya da biçimi değişti. İçerik aynıysa `paket/` dosyalarına dokunulmaz (`· değişmedi`); geçici ağ hatasında indirme yeniden denenir. ⚠ satırları paketi durdurmaz; okunur ve gerekirse `ceviri.json` ya da kaynak düzeltilir.

## Kaynaklar

| Veri | Kaynak |
|---|---|
| Hero adı, Türkçe unvanı, koridorları, rolleri | ry2x/WildRift-Merged-Champion-Data (`data_tr_TR.json`, `is_wr`) |
| Koridor istatistiği (bütün rütbeler) | ry2x/WildRift-Merged-Stats-Data (`heroStats.json`) |
| Hero resmi, yama sürümü, yeni hero yoklaması | Çin resmî sitesi (`hero_list.js`) |
| Yetenek metinleri (etiket sinyali; metin pakete girmez) | Çin resmî sitesi (`hero/<no>.js`) |
| Eşya: fiyat, kademe, özellikler, alt eşyalar, sınır grupları | League of Legends Wiki, `Module:WRItemData/data` |
| Rün listesi, yol ve yuva | League of Legends Wiki, `Template:WR rune path infobox/<yol>` |
| Eşya ve rün resimleri | League of Legends Wiki (dosya adresi API'den doğrulanır) |
| Türkçe eşya ve rün adları | Data Dragon `tr_TR` (son sürüm ve 14.24.1); bulunmayanlar `ceviri.json` |
| Çapraz denetim (yalnız karşılaştırma, pakete girmez) | Nahilor/WRCalculator- (`items.json`, `runes.json`) |

## Şema (sürüm 2)

`veri.json` (kayıt başına bir satır):

| Alan | Anlam |
|---|---|
| `sema` | şema sürümü; uygulama tanımadığı sürümü yüklemez |
| `yama` | oyun yaması (Çin resmî listesi) |
| `herolar[]` | `id` (İngilizce, kalıcı), `ad`, `unvan` (Türkçe), `koridorlar` (`top` `jungle` `mid` `ad` `support`), `roller` (`assassin` `fighter` `mage` `marksman` `support` `tank`), `resim` (adres ya da null), `no` (oyun içi sayı), `etiket` (aşağıda), `gecici` (etiket sinyalden önerildi ya da mühründen sonra yetenek değişti) |
| `esyalar[]` | `id` (İngilizce addan), `ad` (Türkçe, yoksa İngilizce), `ad_en`, `fiyat` (toplam altın), `kademe` (1–4), `turler` (`physical` `magical` `defense` `support`), `bot`, `ozellik` (wiki kısaltması → sayı: `ad` `ah` `ap` `armor` `armpen` `armpenflat` `as` `crit` `hp` `hp5` `hsp` `lifesteal` `mana` `mp5` `mpen` `mpenflat` `mr` `ms` `msflat` `omnivamp` `tenacity`), `tarif` (alt eşya id'leri), `sinir` (aynı gruptan tek eşya), `donusur` (dönüştüğü eşyanın id'si ya da null), `resim` |
| `runler[]` | `id`, `ad`, `ad_en`, `yol` (`keystone` `domination` `precision` `resolve` `sorcery`), `yuva` (anahtar rün 0, öteki 1–3), `resim` |
| `istatistik` | koridor → hero id → `[kazanma %, seçilme %, yasak %]` |

`surum.json`: `sema`, `yama`, `uretim` (UTC), `sha256` ve `boyut` (`veri.json`'un baytları).

Şema değişirse `sema` artar; uygulama yeni şemayı tanıyan sürüme geçene dek eski paketle sürer.

## Etiketler

Sinyal olgudur: betik resmî yetenek metninde sözcük arar (kitle kontrolü türleri, iyileşme, kalkan, görünmezlik, atılma, can yüzdesi hasarı, hasar türü). Etiket yargıdır: oturumda elle `etiket.json`'a yazılır, hero başına bir satır. Betik yargıyı sinyalle sınar: kaynak gösterilen yetenekte sinyal yoksa ✗ (metin yanlış okunmuşsa düzeltilir; sözcük tablosunun kaçırdığı gerçek bir etkiyse `ek`e gerekçesiyle yazılır).

Sıra: `etiket.py ozet` (etiketsiz heroların sinyali) → satır yazılır → `etiket.py denetle` (✗ ve etiketsiz kalan sinyaller; gerekirse `etiket.py metin <hero>`) → `etiket.py muhurle` (sinyalin izini `iz`e yazar). İz yalnız sinyal kümesi değişince değişir (sayı değişikliği bozmaz); iz tutmayan ya da etiketsiz hero pakette `gecici` olur ve ⚠ ile listelenir. Etiketsiz heronun etiketi sinyalden ve rolden önerilir (K-4).

Şiddet: 0 yok · 1 az · 2 belirgin · 3 heroyu tanımlar. Elle yazım → pakette:

| Alan | Elle | Pakette | Ölçüt |
|---|---|---|---|
| `hasar` | `[7,3,0]` | aynı | olağan build'le verdiği hasarın fiziksel, büyü, gerçek payı; toplam 10 |
| `ani` | 0–3 | aynı | tek kombo ile öldürme: 3 kırılgan hedefi tek komboda indirir, 2 güçlü ama devamı gerekir |
| `surekli` | 0–3 | aynı | uzayan dövüşte hasar: 3 kimliği sürekli hasar, 2 uzun dövüşte güçlü |
| `saldiri` | 0–3 | aynı | hasarın temel saldırıya bağımlılığı: 3 neredeyse tamamı, 2 önemli kısmı |
| `kritik` | 0–3 | aynı | kritik build'i: 3 çekirdek, 2 sık, 1 seçenek |
| `dayanik` | 0–3 | aynı | rakip olarak dayanıklılığı: 3 tank, 2 dövüşçü, 1 kısmen |
| `menzil` | 0–2 | aynı | 0 yakın dövüş, 1 menzilli, 2 uzun menzil (olağan ulaşma mesafesinin dışından vurur) |
| `durtme` | 0–3 | aynı | uzaktan yıpratma (poke) |
| `can_yuzde` `iyilesme` `kalkan` `gorunmez` `hareket` | `"2:I3"` | `{"s":2,"k":"I3"}` | şiddet ve kaynak yetenekler; yoksa yazılmaz. `iyilesme` kendine ya da takıma can kazandırma, `hareket` atılma ve ışınlanma |
| `kk` | `"2 havaya:12 yavas:2"` | `{"s":2,"tur":{"havaya":"12","yavas":"2"}}` | kitle kontrolü: 3 birden çok güvenilir sert kontrol, 2 bir güvenilir sert kontrol, 1 yalnız yavaşlatma ya da zor tutan; türler `sersem` `havaya` (havaya kaldırma, itme, çekme) `kok` `yavas` `sustur` `baski` `korku` `alay` `buyule` `uyut` `kor` `donustur` `yer` |
| `ek` | `{"hareket:2":"gerekçe"}` | — | sinyali olmayan ama doğru olan kaynak; her kayıt gerekçeli |
| `iz` | yalnız `muhurle` yazar | — | etiketlendiği andaki sinyalin izi |

Yetenekler: `I` pasif, `1`–`4` yetenekler, `+` resmî listedeki fazladan kayıt (ikinci kullanım). Etiket yalnız kitten gelir; eşya ve rün etkisi sayılmaz.

## Denetim

✗ (paketi durdurur): hero < 130, eşya < 100, rün < 45; yinelenen id ya da eşya adı; tanınmayan koridor ya da rol; unvanı olmayan hero; fiyatı olmayan eşya; tarifte bilinmeyen alt eşya; tarif döngüsü; tanınmayan ya da sayı olmayan özellik; 5'ten az bot; boş rün yuvası; 10'dan az anahtar rün; `etiket.json`'da biçim hatası, sinyalsiz kaynak ya da pakette olmayan hero.

⚠ (okunur; çapraz kaynağın bilinen eskimiş kayıtları `CAPRAZ_ESKI`'de susturulur): Çin listesinde olup pakette olmayan hero (yeni hero); resmi olmayan hero, eşya ya da rün; Türkçe adı bulunamayan eşya ya da rün; çapraz kaynakla ad farkı; istatistikte pakette olmayan hero; geçici etiketli herolar.
