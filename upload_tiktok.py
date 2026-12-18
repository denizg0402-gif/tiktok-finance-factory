"""
TikTok'a otomatik yukleme - RESMI Content Posting API (production).

== DURUST SINIRLAR (TikTok'un kurali, bizim degil) ==
- Onaysiz (unaudited) bir uygulama DIRECT POST ile yalnizca GIZLI (SELF_ONLY)
  paylasir ve hesabin da gizli olmasi gerekir. Public hesaba denerse hata verir.
- Onaysiz uygulama gunde en fazla 5 kullanici/15 gonderi yapabilir.
- Tek istisna INBOX yontemidir: video TikTok uygulamanin "bildirimler/taslaklar"
  kismina duser, sen tek dokunusla PUBLIC paylasirsin (onay sarti yok).
- Tam otomatik + public icin uygulamanin TikTok denetiminden gecmesi gerekir.
  Gectikten sonra TIKTOK_DIRECT_POST=true + TIKTOK_PRIVACY=PUBLIC_TO_EVERYONE
  ile bu modul %100 otomatik public paylasir. Kod hazir, tek degisiklik secret.

== MODLAR ==
- INBOX (varsayilan)         : taslaga yukler (tek dokunusla public)
- DIRECT POST (onay sonrasi) : dogrudan paylasir (TIKTOK_DIRECT_POST=true)

== KIMLIK BILGILERI (GitHub Secrets ya da config.json 'tiktok') ==
  TIKTOK_CLIENT_KEY, TIKTOK_CLIENT_SECRET, TIKTOK_REFRESH_TOKEN
  (opsiyonel) TIKTOK_DIRECT_POST, TIKTOK_PRIVACY, GH_PAT
Kurulum: SETUP_TIKTOK.md

== REFRESH TOKEN ROTASYONU (onemli) ==
TikTok (5 Kasim 2026'dan beri) her yenilemede YENI refresh token verir ve
eskisini gecersiz kilar. Bu modul yeni token'i otomatik olarak GitHub secret'a
geri yazar (GH_PAT varsa). Boylece otomasyon kendi kendine calismaya devam eder.

Kimlik bilgisi yoksa modul sessizce atlanir; pipeline'i ASLA durdurmaz.
"""
import glob
import json
import os
import time

import requests

BASE_DIR = os.path.dirname(__file__)
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")
VIDEOS_DIR = os.path.join(BASE_DIR, "data", "videos")
SCRIPTS_DIR = os.path.join(BASE_DIR, "data", "scripts")
UPLOADED_PATH = os.path.join(BASE_DIR, "data", "uploaded.json")

TOKEN_URL = "https://open.tiktokapis.com/v2/oauth/token/"
INBOX_INIT_URL = "https://open.tiktokapis.com/v2/post/publish/inbox/video/init/"
DIRECT_INIT_URL = "https://open.tiktokapis.com/v2/post/publish/video/init/"
STATUS_URL = "https://open.tiktokapis.com/v2/post/publish/status/fetch/"

MAX_PER_DAY = 5           # kullanicinin istegi: gunde 5 video
CHUNK = 60 * 1024 * 1024  # 60 MB (TikTok 64MB alti tek parca ister)
STD_TAGS = ["sondakika", "haber", "gündem", "ekonomi", "finans",
            "piyasa", "borsa", "yatırım", "dolar", "altın", "keşfet", "kesfet"]


# --------------------------------------------------------------------------- #
#  Kimlik bilgileri
# --------------------------------------------------------------------------- #
def _creds():
    ck = os.environ.get("TIKTOK_CLIENT_KEY")
    cs = os.environ.get("TIKTOK_CLIENT_SECRET")
    rt = os.environ.get("TIKTOK_REFRESH_TOKEN")
    direct = os.environ.get("TIKTOK_DIRECT_POST", "").lower() == "true"
    privacy = os.environ.get("TIKTOK_PRIVACY", "").strip()
    if not (ck and cs and rt) and os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as fh:
                cfg = json.load(fh).get("tiktok", {})
            ck = ck or cfg.get("client_key")
            cs = cs or cfg.get("client_secret")
            rt = rt or cfg.get("refresh_token")
            direct = direct or bool(cfg.get("direct_post"))
            privacy = privacy or cfg.get("privacy", "")
        except Exception:  # noqa: BLE001
            pass
    if not privacy:
        # onaysizken public denemek hata verir -> guvenli varsayilan
        privacy = "PUBLIC_TO_EVERYONE" if direct else "SELF_ONLY"
    return ck, cs, rt, direct, privacy


# --------------------------------------------------------------------------- #
#  Token yenileme + rotasyon kaliciligi
# --------------------------------------------------------------------------- #
def refresh_tokens(ck, cs, rt):
    """Donus: (access_token, yeni_refresh_token). Hata olursa exception."""
    resp = requests.post(TOKEN_URL, data={
        "client_key": ck, "client_secret": cs,
        "grant_type": "refresh_token", "refresh_token": rt,
    }, headers={"Content-Type": "application/x-www-form-urlencoded"}, timeout=30)
    resp.raise_for_status()
    j = resp.json()
    if "access_token" not in j:
        raise RuntimeError(f"token yaniti beklenmedik: {j}")
    return j["access_token"], j.get("refresh_token", rt)


def _persist_refresh_token(new_rt):
    """Rotasyonla gelen yeni refresh token'i GitHub secret'a geri yazar.
    Yalnizca Actions icinde ve GH_PAT varsa calisir. Basarisizlik pipeline'i
    bozmaz; sadece uyari basar."""
    pat = os.environ.get("GH_PAT")
    repo = os.environ.get("GITHUB_REPOSITORY")  # "kullanici/repo"
    if not pat or not repo:
        print("[bilgi] GH_PAT yok; yeni refresh token secret'a yazilamadi. "
              "Rotasyon kaliciligi icin SETUP_TIKTOK.md'ye bak.")
        return False
    try:
        from base64 import b64encode
        from nacl import encoding, public  # PyNaCl
    except Exception:  # noqa: BLE001
        print("[uyari] pynacl yok; refresh token secret'a yazilamadi.")
        return False
    try:
        api = f"https://api.github.com/repos/{repo}/actions/secrets"
        h = {"Authorization": f"Bearer {pat}",
             "Accept": "application/vnd.github+json"}
        pk = requests.get(f"{api}/public-key", headers=h, timeout=30)
        pk.raise_for_status()
        pkj = pk.json()
        pub = public.PublicKey(pkj["key"].encode(), encoding.Base64Encoder())
        sealed = public.SealedBox(pub).encrypt(new_rt.encode())
        enc = b64encode(sealed).decode()
        put = requests.put(
            f"{api}/TIKTOK_REFRESH_TOKEN", headers=h, timeout=30,
            json={"encrypted_value": enc, "key_id": pkj["key_id"]})
        put.raise_for_status()
        print("[ok] Yeni refresh token secret'a yazildi (otomasyon surekli calisir).")
        return True
    except Exception as exc:  # noqa: BLE001
        print(f"[uyari] refresh token secret'a yazilamadi: {exc}")
        return False


# --------------------------------------------------------------------------- #
#  Aciklama + hashtag
# --------------------------------------------------------------------------- #
def build_description(script):
    """Script'ten TikTok aciklamasi + hashtag uretir (2200 karakter siniri)."""
    import random
    base = (script.get("caption") or script.get("title") or "").strip()
    tag = (script.get("red_tag") or "").strip().lower()
    rnd = random.Random(script.get("id", base))
    tags = []
    if tag:
        tags.append(tag.replace(" ", ""))
    pool = STD_TAGS[:]
    rnd.shuffle(pool)
    for t in pool:
        if t not in tags:
            tags.append(t)
        if len(tags) >= 8:
            break
    hashline = " ".join("#" + t for t in tags)
    desc = f"{base}\n\n{hashline}".strip()
    return desc[:2200]


# --------------------------------------------------------------------------- #
#  Yukleme
# --------------------------------------------------------------------------- #
def _init(access_token, body, url):
    r = requests.post(url, timeout=30, json=body, headers={
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json; charset=UTF-8"})
    # init hatalarinda mesaji gormek faydali
    if r.status_code >= 400:
        raise RuntimeError(f"init {r.status_code}: {r.text[:300]}")
    return r.json()["data"]


def _put_file(upload_url, path, size):
    """Tek ya da coklu parca PUT (64MB alti tek parca)."""
    with open(path, "rb") as fh:
        if size <= CHUNK:
            data = fh.read()
            hdr = {"Content-Type": "video/mp4",
                   "Content-Length": str(size),
                   "Content-Range": f"bytes 0-{size - 1}/{size}"}
            pr = requests.put(upload_url, headers=hdr, data=data, timeout=600)
            pr.raise_for_status()
            return
        start = 0
        while start < size:
            chunk = fh.read(CHUNK)
            end = start + len(chunk) - 1
            hdr = {"Content-Type": "video/mp4",
                   "Content-Length": str(len(chunk)),
                   "Content-Range": f"bytes {start}-{end}/{size}"}
            pr = requests.put(upload_url, headers=hdr, data=chunk, timeout=600)
            pr.raise_for_status()
            start = end + 1


def upload_one(access_token, video_path, desc, direct_post, privacy):
    size = os.path.getsize(video_path)
    n_chunks = 1 if size <= CHUNK else (size + CHUNK - 1) // CHUNK
    source_info = {
        "source": "FILE_UPLOAD",
        "video_size": size,
        "chunk_size": size if n_chunks == 1 else CHUNK,
        "total_chunk_count": n_chunks,
    }
    if direct_post:
        body = {"post_info": {"title": desc[:2200],
                              "privacy_level": privacy,
                              "disable_comment": False,
                              "disable_duet": False,
                              "disable_stitch": False},
                "source_info": source_info}
        data = _init(access_token, body, DIRECT_INIT_URL)
    else:
        body = {"source_info": source_info}
        data = _init(access_token, body, INBOX_INIT_URL)
    _put_file(data["upload_url"], video_path, size)
    return data.get("publish_id")


def check_status(access_token, publish_id, tries=6, wait=5):
    """Direct-post sonrasi isleme durumunu sorgular (bilgi amacli)."""
    h = {"Authorization": f"Bearer {access_token}",
         "Content-Type": "application/json; charset=UTF-8"}
    for _ in range(tries):
        try:
            r = requests.post(STATUS_URL, headers=h, timeout=30,
                              json={"publish_id": publish_id})
            st = r.json().get("data", {}).get("status")
            if st in ("PUBLISH_COMPLETE", "SEND_TO_USER_INBOX"):
                return st
            if st == "FAILED":
                return "FAILED"
        except Exception:  # noqa: BLE001
            pass
        time.sleep(wait)
    return "PENDING"


# --------------------------------------------------------------------------- #
#  Durum dosyasi
# --------------------------------------------------------------------------- #
def _load_uploaded():
    if os.path.exists(UPLOADED_PATH):
        try:
            with open(UPLOADED_PATH, "r", encoding="utf-8") as fh:
                return set(json.load(fh))
        except Exception:  # noqa: BLE001
            return set()
    return set()


def _save_uploaded(s):
    try:
        with open(UPLOADED_PATH, "w", encoding="utf-8") as fh:
            json.dump(sorted(s), fh, ensure_ascii=False, indent=2)
    except OSError:
        pass


def _read_script(vid):
    sp = os.path.join(SCRIPTS_DIR, f"{vid}.json")
    if os.path.exists(sp):
        try:
            with open(sp, "r", encoding="utf-8") as fh:
                return json.load(fh)
        except Exception:  # noqa: BLE001
            return {}
    return {}


# --------------------------------------------------------------------------- #
#  Ana akis
# --------------------------------------------------------------------------- #
def run(ids=None):
    ck, cs, rt, direct, privacy = _creds()
    if not (ck and cs and rt):
        print("[bilgi] TikTok kimlik bilgileri yok, otomatik yukleme atlaniyor. "
              "Kurulum: SETUP_TIKTOK.md")
        return

    try:
        token, new_rt = refresh_tokens(ck, cs, rt)
    except Exception as exc:  # noqa: BLE001
        print(f"[hata] TikTok token yenilenemedi (muhtemelen tekrar OAuth gerekli): {exc}")
        return
    if new_rt and new_rt != rt:
        _persist_refresh_token(new_rt)

    uploaded = _load_uploaded()
    if ids is None:
        ids = sorted(
            (os.path.splitext(os.path.basename(p))[0]
             for p in glob.glob(os.path.join(VIDEOS_DIR, "*.mp4"))))
    todo = [v for v in ids
            if v not in uploaded
            and os.path.exists(os.path.join(VIDEOS_DIR, f"{v}.mp4"))][:MAX_PER_DAY]

    if not todo:
        print("[bilgi] Yuklenecek yeni video yok.")
        return

    mode = "DOGRUDAN PUBLIC" if direct else "taslaga (inbox)"
    print(f"TikTok'a {len(todo)} video {mode} yukleniyor "
          f"(gizlilik={privacy if direct else '-'})...")

    sent = 0
    for i, vid in enumerate(todo):
        vp = os.path.join(VIDEOS_DIR, f"{vid}.mp4")
        desc = build_description({**_read_script(vid), "id": vid})
        ok = False
        for attempt in range(3):  # retry + backoff
            try:
                pid = upload_one(token, vp, desc, direct, privacy)
                if direct and pid:
                    check_status(token, pid, tries=4, wait=4)
                ok = True
                break
            except Exception as exc:  # noqa: BLE001
                wait = 5 * (attempt + 1)
                print(f"[deneme {attempt + 1}/3] {vid} yuklenemedi: {exc}")
                if attempt < 2:
                    time.sleep(wait)
        if ok:
            uploaded.add(vid)
            sent += 1
            print(f"  ✓ {vid} gonderildi ({mode}).")
            _save_uploaded(uploaded)   # her videodan sonra kaydet (guvenli)
        # rate limit: init 6/dakika -> aralarda nefes
        if i < len(todo) - 1:
            time.sleep(8)

    print(f"TikTok: {sent}/{len(todo)} video gonderildi.")


if __name__ == "__main__":
    run()
