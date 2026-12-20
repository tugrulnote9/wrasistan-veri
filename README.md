# wrasistan-veri

WRAsistan uygulamasının veri paketi: Wild Rift heroları, eşyaları (alt eşya ağacıyla), rünleri ve koridor istatistiği. Paketi betik üretir ve denetler; yapay zekâ kullanılmaz. Uygulama açılışta `paket/surum.json`'a bakar, yeniyse `paket/veri.json`'u indirir; şema ya da denetim tutmazsa elindeki son sağlam paketle sürer.

WRAsistan Riot Games tarafından onaylanmamıştır ve Riot Games'in ya da League of Legends: Wild Rift'in yapımında ya da yönetiminde yer almış kişilerin görüşlerini yansıtmaz. League of Legends: Wild Rift ve Riot Games, Riot Games, Inc.'in ticari markalarıdır.

## Çalıştırma

```
python3 uret.py --indir          # kaynakları kaynak/ klasörüne indirir, paketi paket/ klasörüne yazar
python3 uret.py                  # indirilmiş kaynaktan yeniden üretir
python3 -m unittest -q           # testler (ağsız)
```

Çıkış kodu: 0 paket yazıldı · 1 denetim ✗ (paket yazılmaz) · 2 kaynak okunamadı ya da biçimi değişti. ⚠ satırları paketi durdurmaz; okunur ve gerekirse `ceviri.json` ya da kaynak düzeltilir.

## Kaynaklar

| Veri | Kaynak |
|---|---|
| Hero adı, Türkçe unvanı, koridorları, rolleri | ry2x/WildRift-Merged-Champion-Data (`data_tr_TR.json`, `is_wr`) |
| Koridor istatistiği (bütün rütbeler) | ry2x/WildRift-Merged-Stats-Data (`heroStats.json`) |
| Hero resmi, yama sürümü, yeni hero yoklaması | Çin resmî sitesi (`hero_list.js`) |
| Eşya: fiyat, kademe, özellikler, alt eşyalar, sınır grupları | League of Legends Wiki, `Module:WRItemData/data` |
| Rün listesi, yol ve yuva | League of Legends Wiki, `Template:WR rune path infobox/<yol>` |
| Eşya ve rün resimleri | League of Legends Wiki (dosya adresi API'den doğrulanır) |
| Türkçe eşya ve rün adları | Data Dragon `tr_TR` (son sürüm ve 14.24.1); bulunmayanlar `ceviri.json` |
| Çapraz denetim (yalnız karşılaştırma, pakete girmez) | Nahilor/WRCalculator- (`items.json`, `runes.json`) |

## Şema (sürüm 1)

`veri.json` (kayıt başına bir satır):

| Alan | Anlam |
|---|---|
| `sema` | şema sürümü; uygulama tanımadığı sürümü yüklemez |
| `yama` | oyun yaması (Çin resmî listesi) |
| `herolar[]` | `id` (İngilizce, kalıcı), `ad`, `unvan` (Türkçe), `koridorlar` (`top` `jungle` `mid` `ad` `support`), `roller` (`assassin` `fighter` `mage` `marksman` `support` `tank`), `resim` (adres ya da null), `no` (oyun içi sayı) |
| `esyalar[]` | `id` (İngilizce addan), `ad` (Türkçe, yoksa İngilizce), `ad_en`, `fiyat` (toplam altın), `kademe` (1–4), `turler` (`physical` `magical` `defense` `support`), `bot`, `ozellik` (wiki kısaltması → sayı: `ad` `ah` `ap` `armor` `armpen` `armpenflat` `as` `crit` `hp` `hp5` `hsp` `lifesteal` `mana` `mp5` `mpen` `mpenflat` `mr` `ms` `msflat` `omnivamp` `tenacity`), `tarif` (alt eşya id'leri), `sinir` (aynı gruptan tek eşya), `donusur` (dönüştüğü eşyanın id'si ya da null), `resim` |
| `runler[]` | `id`, `ad`, `ad_en`, `yol` (`keystone` `domination` `precision` `resolve` `sorcery`), `yuva` (anahtar rün 0, öteki 1–3), `resim` |
| `istatistik` | koridor → hero id → `[kazanma %, seçilme %, yasak %]` |

`surum.json`: `sema`, `yama`, `uretim` (UTC), `sha256` ve `boyut` (`veri.json`'un baytları).

Şema değişirse `sema` artar; uygulama yeni şemayı tanıyan sürüme geçene dek eski paketle sürer.

## Denetim

✗ (paketi durdurur): hero < 130, eşya < 100, rün < 45; yinelenen id ya da eşya adı; tanınmayan koridor ya da rol; unvanı olmayan hero; fiyatı olmayan eşya; tarifte bilinmeyen alt eşya; tarif döngüsü; tanınmayan ya da sayı olmayan özellik; 5'ten az bot; boş rün yuvası; 10'dan az anahtar rün.

⚠ (okunur; çapraz kaynağın bilinen eskimiş kayıtları `CAPRAZ_ESKI`'de susturulur): Çin listesinde olup pakette olmayan hero (yeni hero); resmi olmayan hero, eşya ya da rün; Türkçe adı bulunamayan eşya ya da rün; çapraz kaynakla ad farkı; istatistikte pakette olmayan hero.
