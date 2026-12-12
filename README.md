# TikTok Finance Factory

Tamamen otomatik, Türkçe finans/şirket-hikayesi nişinde TikTok içerik üretim hattı.
Hiçbir ücretli API kullanmaz; tüm bileşenler ücretsiz kaynaklarla çalışır.

## Boru hattı (pipeline)

```
fetch_news.py  -->  write_script.py  -->  tts.py  -->  render_video.py  -->  (manuel/yarı-otomatik) TikTok'a yükleme
```

1. **fetch_news.py** — Ücretsiz RSS akışlarından (Reuters Business, Bloomberg HT, Investing.com)
   güncel finans/şirket haberlerini çeker, `data/ideas/` altına JSON olarak kaydeder.
   RSS'nin günlük/API limiti yoktur, bu yüzden YouTube tarafındaki gibi kota sorunu yaşanmaz.

2. **write_script.py** — Her haberi, TikTok'a uygun 150-200 kelimelik, çarpıcı bir açılış
   cümlesiyle başlayan kısa anlatıma çevirir (şablon + haber verisi birleşimi, ücretsiz,
   API gerektirmez). Çıktı `data/scripts/` altına düşer.

3. **tts.py** — `edge-tts` (Microsoft'un ücretsiz, anahtar gerektirmeyen seslendirme motoru)
   ile senaryoyu Türkçe seslendirir. Çıktı `data/audio/` altına `.mp3` olarak düşer.

4. **render_video.py** — Sesi, otomatik üretilen altyazıyı ve basit bir arka plan animasyonunu
   (ffmpeg ile, stok video gerekmez) birleştirip dikey (9:16) TikTok videosu üretir.
   Çıktı `data/videos/` altına düşer.

5. **TikTok'a yükleme** — TikTok'un normal kullanıcı hesapları için açık bir "video yükle" API'si
   yoktur (YouTube'un aksine). Resmi "Content Posting API" sadece onaylı uygulamalarda doğrudan
   yayınlayabiliyor; onaysız uygulamalarda video sadece taslak olarak düşüyor. Bu yüzden bu aşama
   şimdilik **yarı-otomatik**: her çalıştırma sonunda repo'nun **Releases** sayfasında yeni bir
   "sürüm" oluşur, her video kendi indirme linkiyle ayrı ayrı listelenir, başlık/hashtag metni de
   o sürümün açıklamasında (release notes) yazılı olur. Telefon numarası veya ekstra hesap gerekmez.
   Eski sürümler (son 3'ten fazlası) otomatik silinir, GitHub'da yer birikmez.

### Videoları nereden indiririm?

`github.com/<kullanıcı-adın>/tiktok-finance-factory/releases` adresine git. En üstteki
(en yeni) sürümü aç, altında her video ayrı bir satır olarak listelenir — her birine
tek tek dokunup indirebilirsin, zip açmana gerek yok. Başlık/hashtag metni de aynı
sayfada, kopyala-yapıştır yapmaya hazır halde duruyor.

## Kurulum

```bash
pip install -r requirements.txt
```

Yerelde çalıştırmak istersen başka bir ayara gerek yok. GitHub Actions üzerinde zaten
otomatik çalışıyor, hiçbir secret/token eklemen gerekmiyor.

## Çalıştırma

```bash
python pipeline.py
```

Bu tek komut 1-5 arası adımları sırayla çalıştırır ve bir video üretir.
GitHub Actions üzerinde günlük/periyodik otomatik çalışacak şekilde ayarlanmıştır
(`.github/workflows/pipeline.yml`).

## Neden tek niş?

Veri: Türkiye'de finans içerik üreticileri %9-11 aralığında etkileşim oranına ulaşıyor,
bu kalabalık nişlere (moda, genel eğlence) göre belirgin şekilde yüksek. Tek, tutarlı
niş + YouTube kanalıyla aynı marka = çapraz büyüme.
