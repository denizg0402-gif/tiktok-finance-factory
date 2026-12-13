"""
TikTok'a otomatik yukleme - RESMI Content Posting API ile.

ONEMLI (dürüst sinirlar):
- TikTok normal hesaplara "tek tikla public paylas" API'si vermez. Resmi API
  iki mod sunar:
    1) INBOX (taslak): Video dogrudan TikTok uygulamanin "taslaklar/bildirimler"
       kismina yuklenir; sen uygulamada acip tek dokunusla paylasirsin.
       Onaysiz (unaudited) uygulamalar icin calisan yol budur.
    2) DIRECT POST (dogrudan public): Yalnizca TikTok'un uygulamani denetleyip
       onayladigi durumda calisir (is hesabi, gizlilik politikasi vb. gerekir).
- Bu modul varsayilan olarak INBOX modunda calisir (en gercekci, en guvenli).
  Denetim onayin olursa config'te direct_post=true yapabilirsin.
- Tarayici otomasyonuyla (botla) gizlice yukleme YAPILMAZ: TikTok kurallarina
  aykiridir ve hesabin kalici olarak kapatilabilir.

Gerekli kimlik bilgileri (GitHub Secrets veya config.json 'tiktok' altinda):
  client_key, client_secret, refresh_token
(Kurulum icin bkz. SETUP_TIKTOK.md)

Kimlik bilgisi yoksa modul sessizce atlanir, pipeline'i durdurmaz.
"""
import json
import os

import requests

BASE_DIR = os.path.dirname(__file__)
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")
VIDEOS_DIR = os.path.join(BASE_DIR, "data", "videos")
SCRIPTS_DIR = os.path.join(BASE_DIR, "data", "scripts")
UPLOADED_PATH = os.path.join(BASE_DIR, "data", "uploaded.json")

TOKEN_URL = "https://open.tiktokapis.com/v2/oauth/token/"
INBOX_INIT_URL = "https://open.tiktokapis.com/v2/post/publish/inbox/video/init/"
DIRECT_INIT_URL = "https://open.tiktokapis.com/v2/post/publish/video/init/"


def _creds():
    """Once GitHub Secrets (env), sonra config.json."""
    ck = os.environ.get("TIKTOK_CLIENT_KEY")
    cs = os.environ.get("TIKTOK_CLIENT_SECRET")
    rt = os.environ.get("TIKTOK_REFRESH_TOKEN")
    direct = os.environ.get("TIKTOK_DIRECT_POST", "").lower() == "true"
    if not (ck and cs and rt) and os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as fh:
                cfg = json.load(fh).get("tiktok", {})
            ck = ck or cfg.get("client_key")
            cs = cs or cfg.get("client_secret")
            rt = rt or cfg.get("refresh_token")
            direct = direct or bool(cfg.get("direct_post"))
        except Exception:  # noqa: BLE001
            pass
    return ck, cs, rt, direct


def get_access_token(ck, cs, rt):
    resp = requests.post(TOKEN_URL, data={
        "client_key": ck, "client_secret": cs,
        "grant_type": "refresh_token", "refresh_token": rt,
    }, headers={"Content-Type": "application/x-www-form-urlencoded"}, timeout=30)
    resp.raise_for_status()
    return resp.json()["access_token"]


def upload_one(access_token, video_path, caption, direct_post):
    size = os.path.getsize(video_path)
    headers = {"Authorization": f"Bearer {access_token}",
               "Content-Type": "application/json; charset=UTF-8"}
    source_info = {
        "source": "FILE_UPLOAD",
        "video_size": size,
        "chunk_size": size,       # tek parca
        "total_chunk_count": 1,
    }
    if direct_post:
        body = {
            "post_info": {
                "title": caption[:2200],
                "privacy_level": "SELF_ONLY",  # ilk testte gizli; sonra PUBLIC_TO_EVERYONE
                "disable_comment": False,
            },
            "source_info": source_info,
        }
        init_url = DIRECT_INIT_URL
    else:
        body = {"source_info": source_info}
        init_url = INBOX_INIT_URL

    r = requests.post(init_url, headers=headers, json=body, timeout=30)
    r.raise_for_status()
    data = r.json()
    upload_url = data["data"]["upload_url"]

    with open(video_path, "rb") as fh:
        content = fh.read()
    put_headers = {
        "Content-Type": "video/mp4",
        "Content-Length": str(size),
        "Content-Range": f"bytes 0-{size - 1}/{size}",
    }
    pr = requests.put(upload_url, headers=put_headers, data=content, timeout=300)
    pr.raise_for_status()
    return True


def _load_uploaded():
    if os.path.exists(UPLOADED_PATH):
        try:
            with open(UPLOADED_PATH, "r", encoding="utf-8") as fh:
                return set(json.load(fh))
        except Exception:  # noqa: BLE001
            return set()
    return set()


def _save_uploaded(s):
    with open(UPLOADED_PATH, "w", encoding="utf-8") as fh:
        json.dump(sorted(s), fh, ensure_ascii=False, indent=2)


def run(ids=None):
    ck, cs, rt, direct = _creds()
    if not (ck and cs and rt):
        print("[bilgi] TikTok kimlik bilgileri yok, otomatik yukleme atlaniyor. "
              "Kurulum icin SETUP_TIKTOK.md'ye bak.")
        return

    try:
        token = get_access_token(ck, cs, rt)
    except Exception as exc:  # noqa: BLE001
        print(f"[hata] TikTok erisim anahtari alinamadi: {exc}")
        return

    uploaded = _load_uploaded()
    if ids is None:
        import glob
        vids = [os.path.splitext(os.path.basename(p))[0]
                for p in glob.glob(os.path.join(VIDEOS_DIR, "*.mp4"))]
    else:
        vids = list(ids)

    sent = 0
    for vid in vids:
        if vid in uploaded:
            continue
        vp = os.path.join(VIDEOS_DIR, f"{vid}.mp4")
        if not os.path.exists(vp):
            continue
        caption = ""
        sp = os.path.join(SCRIPTS_DIR, f"{vid}.json")
        if os.path.exists(sp):
            with open(sp, "r", encoding="utf-8") as fh:
                caption = json.load(fh).get("caption", "")
        try:
            upload_one(token, vp, caption, direct)
            uploaded.add(vid)
            sent += 1
            mod = "dogrudan paylasildi" if direct else "taslaga yuklendi"
            print(f"TikTok: {vid} {mod}.")
        except Exception as exc:  # noqa: BLE001
            print(f"[hata] {vid} TikTok'a yuklenemedi: {exc}")

    _save_uploaded(uploaded)
    print(f"{sent} video TikTok'a gonderildi.")


if __name__ == "__main__":
    run()
