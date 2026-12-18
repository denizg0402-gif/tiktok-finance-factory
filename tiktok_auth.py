"""
TEK SEFERLIK TikTok OAuth yardimcisi.

Amac: ilk 'refresh_token'i almak. Bir kere calistirirsin, cikan refresh_token'i
GitHub secret olarak 'TIKTOK_REFRESH_TOKEN' kaydedersin; otomasyon artik kendi
kendine yeniler (rotasyon dahil).

KULLANIM
  1) TikTok Developer Portal'da uygulamani olustur, "Content Posting API"yi ekle,
     izinler (scope): video.upload  (ve onay sonrasi video.publish)
     Bir redirect URI ekle, ornegin:  https://example.com/callback/
  2) Bu dosyayi CLIENT bilgilerinle calistir:
        python tiktok_auth.py --client-key XXX --client-secret YYY \
               --redirect-uri https://example.com/callback/
  3) Ciktidaki baglantiyi tarayicida ac, TikTok ile giris yap, izin ver.
  4) Tarayici redirect URI'ye yonlenir (sayfa acilmasa da olur). Adres
     cubugundaki TAM adresi (icinde ?code=... olan) kopyalayip yapistir.
  5) Script refresh_token'i yazar. Onu GitHub secret yap.

Not: redirect URI, TikTok uygulamanda KAYITLI olanla birebir ayni olmali.
"""
import argparse
import sys
from urllib.parse import urlencode, urlparse, parse_qs

import requests

AUTH_URL = "https://www.tiktok.com/v2/auth/authorize/"
TOKEN_URL = "https://open.tiktokapis.com/v2/oauth/token/"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--client-key", required=True)
    ap.add_argument("--client-secret", required=True)
    ap.add_argument("--redirect-uri", required=True)
    ap.add_argument("--scopes", default="video.upload,video.publish")
    args = ap.parse_args()

    # 1) yetkilendirme baglantisi
    q = urlencode({
        "client_key": args.client_key,
        "scope": args.scopes,
        "response_type": "code",
        "redirect_uri": args.redirect_uri,
        "state": "sirketsirlari",
    })
    print("\n=== 1) Bu baglantiyi tarayicida ac ve izin ver ===\n")
    print(f"{AUTH_URL}?{q}\n")

    # 2) donen adresi al
    redirected = input("Yonlendirildigin TAM adresi yapistir (?code=... iceren): ").strip()
    code = None
    if "code=" in redirected:
        parsed = urlparse(redirected)
        code = parse_qs(parsed.query).get("code", [None])[0]
    else:
        code = redirected  # kullanici sadece code yapistirdiysa
    if not code:
        print("Kod bulunamadi. Adresi tam yapistirdigindan emin ol.")
        sys.exit(1)
    # TikTok bazen code sonuna *... ekler; temizle
    code = code.split("*")[0] if "*" in code else code

    # 3) token degisimi
    resp = requests.post(TOKEN_URL, data={
        "client_key": args.client_key,
        "client_secret": args.client_secret,
        "code": code,
        "grant_type": "authorization_code",
        "redirect_uri": args.redirect_uri,
    }, headers={"Content-Type": "application/x-www-form-urlencoded"}, timeout=30)

    if resp.status_code >= 400:
        print(f"\nHATA {resp.status_code}: {resp.text}")
        sys.exit(1)
    j = resp.json()
    rt = j.get("refresh_token")
    if not rt:
        print(f"\nBeklenmedik yanit: {j}")
        sys.exit(1)

    print("\n=== BASARILI ===")
    print("Asagidaki degerleri GitHub > Settings > Secrets > Actions'a ekle:\n")
    print(f"TIKTOK_CLIENT_KEY     = {args.client_key}")
    print(f"TIKTOK_CLIENT_SECRET  = {args.client_secret}")
    print(f"TIKTOK_REFRESH_TOKEN  = {rt}")
    print(f"\n(open_id: {j.get('open_id','-')}, scope: {j.get('scope','-')})")
    print("\nInbox (tek dokunus) modu icin baska bir sey gerekmez.")
    print("Denetim onayindan sonra tam otomatik public icin ayrica:")
    print("  TIKTOK_DIRECT_POST = true")
    print("  TIKTOK_PRIVACY     = PUBLIC_TO_EVERYONE")


if __name__ == "__main__":
    main()
