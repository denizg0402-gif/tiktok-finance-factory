# TikTok Otomatik Yükleme Kurulumu

## Önce dürüst gerçek

TikTok, normal hesaplara "sunucudan tek tıkla herkese açık paylaş" imkânı
**vermez**. İki seçenek var:

1. **Taslak modu (INBOX)** — Otomasyon videoyu doğrudan TikTok uygulamanın
   bildirim/taslak kısmına atar; sen uygulamayı açıp **tek dokunuşla** paylaşırsın.
   Başlık/hashtag hazır gelir. Onay gerektirmez, hemen kullanılabilir.
2. **Doğrudan paylaşım (DIRECT POST)** — Sunucu doğrudan herkese açık paylaşır.
   Yalnızca TikTok senin geliştirici uygulamanı **denetleyip onayladığında** çalışır
   (iş hesabı, gizlilik politikası linki, uygulama incelemesi gerekir).

Bu proje ikisini de destekler; varsayılan **taslak modu**dur (en gerçekçi, güvenli).

> Not: Botla/tarayıcıyla gizli otomatik yükleme bilerek yapılmadı — TikTok
> kurallarını ihlal eder ve hesabın kalıcı kapanmasına yol açar.

## Adımlar (bir kez, ~15 dakika — bilgisayar/telefon tarayıcısı gerekir)

1. **developers.tiktok.com** adresine git, TikTok hesabınla giriş yap.
2. "Manage apps" → yeni bir uygulama oluştur.
3. **Content Posting API**'yi uygulamana ekle (ürün olarak etkinleştir).
4. Uygulamanın **Client Key** ve **Client Secret** değerlerini not al.
5. OAuth yetkilendirmesi yapıp bir **refresh_token** al. (Kapsam/scope:
   `video.upload` taslak için; `video.publish` doğrudan paylaşım için.)
   - Yetkilendirme sırasında TikTok hesabınla izin verirsin; dönen koddan
     access + refresh token üretilir. refresh_token uzun ömürlüdür.
6. Bu üç değeri GitHub repo'da **Settings → Secrets and variables → Actions →
   New repository secret** olarak ekle:
   - `TIKTOK_CLIENT_KEY`
   - `TIKTOK_CLIENT_SECRET`
   - `TIKTOK_REFRESH_TOKEN`
   - (Onaylı uygulaman varsa doğrudan paylaşım için ayrıca `TIKTOK_DIRECT_POST` = `true`)

Bu secret'lar eklendiği anda otomasyon her çalıştığında videoları otomatik
olarak TikTok'a (taslak veya doğrudan) gönderir. Secret yoksa bu adım sessizce
atlanır, video üretimi normal devam eder ve videoları yine Releases'ten
indirebilirsin.

## Telefon numarası yok, şimdi yapamıyorum dersen

Sorun değil — secret'ları eklemeden de sistem tam çalışır: videolar Releases'te
hazır, indirip elle yüklersin. Kimlik bilgilerini sonra eklediğinde otomatik
yükleme kendiliğinden devreye girer, kodda değişiklik gerekmez.
