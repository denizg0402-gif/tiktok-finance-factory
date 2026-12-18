# TikTok Otomatik Yükleme — Kurulum

Bu otomasyon videoları üretip TikTok'a **kendisi** yükleyebilir. Ama bir
gerçeği baştan bilmen gerekiyor (TikTok'un kuralı, bizim değil):

## Önemli gerçek: public otomatik paylaşım "onay" ister
TikTok'un resmi API'sinde bir uygulama, **TikTok tarafından denetlenip
onaylanana kadar** videoları zorla **gizli (SELF_ONLY)** paylaşır. Yani onay
olmadan "tam otomatik + herkese açık" paylaşım TikTok tarafından engellenir.

Bu yüzden iki yol var:

| Yol | Ne yapar | Senin işin | Public mi? |
|-----|----------|-----------|-----------|
| **INBOX (varsayılan)** | Video TikTok "bildirimler/taslaklar"a düşer | Uygulamada **tek dokunuş** "Paylaş" | ✅ Evet |
| **DIRECT POST** | Doğrudan paylaşır, sıfır dokunuş | Hiçbir şey | ✅ ama **önce onay** şart |

- **Şimdi:** INBOX modu. Artık video indirip yüklemiyorsun; sadece TikTok
  bildiriminden tek dokunuşla paylaşıyorsun. Açıklama + hashtag hazır geliyor.
- **Onaydan sonra:** `TIKTOK_DIRECT_POST=true` yaparsın, sıfır dokunuş, %100 otomatik.

> Not: Tarayıcı/çerez botuyla gizlice yükleme yapmıyoruz — TikTok kurallarına
> aykırı ve hesabı kalıcı kapattırır. Kalıcı bir kanal için doğru yol bu.

---

## Adım 1 — TikTok Developer uygulaması
1. https://developers.tiktok.com → giriş yap → **Manage apps** → uygulama oluştur.
2. Uygulamaya **Content Posting API**'yi ekle.
3. **Scopes (izinler):** `video.upload` (onaydan sonra ayrıca `video.publish`).
4. Bir **Redirect URI** ekle, örn: `https://example.com/callback/`
5. **Client key** ve **Client secret**'i not al.

## Adım 2 — İlk refresh token'ı al (tek sefer)
Bilgisayarda/tablette Python ile:
```
pip install requests
python tiktok_auth.py --client-key XXX --client-secret YYY --redirect-uri https://example.com/callback/
```
Çıkan bağlantıyı aç, izin ver, yönlendirilen adresi yapıştır. Script sana
`TIKTOK_REFRESH_TOKEN` verir.

## Adım 3 — GitHub Secrets
Repo → **Settings → Secrets and variables → Actions → New repository secret**:
- `TIKTOK_CLIENT_KEY`
- `TIKTOK_CLIENT_SECRET`
- `TIKTOK_REFRESH_TOKEN`

Bu kadar. Her sabah otomasyon 5 videoyu TikTok inbox'ına atar; sen tek
dokunuşla paylaşırsın.

## Adım 4 — Otomasyonun kendi kendine çalışması (rotasyon)
TikTok her yenilemede **yeni** bir refresh token verir ve eskisini geçersiz
kılar. Otomasyonun aylarca kendi kendine çalışması için yeni token'ı secret'a
geri yazması gerekir. Bunun için bir **GitHub Personal Access Token** ekle:
1. GitHub → Settings → Developer settings → **Fine-grained tokens** → yeni token.
2. Sadece bu repoya, **Secrets: Read and write** izni ver.
3. Repo secret olarak **`GH_PAT`** = o token.

`GH_PAT` yoksa: ilk gün çalışır, ama yenilenen token kaydedilemezse bir sonraki
gün tekrar OAuth gerekebilir. O yüzden `GH_PAT` önerilir.

## Adım 5 (onaydan sonra) — Tam otomatik public
TikTok uygulamanı denetleyip onayladığında iki secret daha ekle:
- `TIKTOK_DIRECT_POST` = `true`
- `TIKTOK_PRIVACY` = `PUBLIC_TO_EVERYONE`

Artık sıfır dokunuş: her gün 5 video otomatik, herkese açık paylaşılır.

---

### Sık hatalar
- `unaudited_client_can_only_post_to_private_accounts`: uygulama henüz onaysız.
  INBOX modunda kal ya da onay başvurusu yap.
- Token yenilenemiyor: refresh token süresi dolmuş (365 gün) veya iptal olmuş →
  Adım 2'yi tekrar yap.
