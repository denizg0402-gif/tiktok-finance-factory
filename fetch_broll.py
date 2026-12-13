"""
Pexels'ten (ucretsiz stok video) gercek finans/is dunyasi b-roll goruntuleri
ceker. Bir calistirmada bir havuz (pool) indirir; render her videoda bu
havuzdan birkac klip secer -> her sahnede gercek, degisen goruntu.

API anahtari GitHub Secret 'PEXELS_API_KEY' (env) veya config.json 'pexels_api_key'
altindan okunur. Anahtar yoksa modul atlanir ve render uretilmis arka plana duser.

Pexels lisansi: ucretsiz kullanim serbest (atif zorunlu degil).
"""
import glob
import json
import os
import random

import requests

BASE_DIR = os.path.dirname(__file__)
BROLL_DIR = os.path.join(BASE_DIR, "data", "broll")
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")

SEARCH_URL = "https://api.pexels.com/videos/search"

# Haber kanali/finans/sehir odakli - alakasiz yasam/parti klipleri gelmesin diye
# dar ve konuya uygun tutuldu.
QUERIES = [
    "stock market", "trading floor", "financial district", "city skyline night",
    "money cash counting", "bitcoin cryptocurrency", "stock chart screen",
    "gold bars", "bank building", "wall street", "economy data screen",
    "skyscraper business", "digital money", "newsroom", "breaking news studio",
    "government building", "istanbul city aerial", "traffic timelapse night",
    "server data center", "stock ticker board", "aerial city skyline",
    "coins stack finance",
]

POOL_SIZE = 18          # havuzdaki toplam klip (daha cok gorsel cesitlilik)
MAX_BYTES = 22_000_000  # klip basina indirme siniri (~22 MB)


def _api_key():
    key = os.environ.get("PEXELS_API_KEY")
    if not key and os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as fh:
                key = json.load(fh).get("pexels_api_key")
        except Exception:  # noqa: BLE001
            pass
    return key


def _pick_file(video):
    """Dikey (portrait), 1080x1920'ye en uygun video dosyasini secer."""
    best = None
    for vf in video.get("video_files", []):
        w, h = vf.get("width") or 0, vf.get("height") or 0
        if h < w:
            continue  # yatay klipleri atla
        # 1280-2200 yukseklik ideal
        score = -abs((h or 0) - 1920)
        if best is None or score > best[0]:
            best = (score, vf.get("link"))
    if best:
        return best[1]
    # dikey yoksa herhangi birini al
    files = video.get("video_files", [])
    return files[0]["link"] if files else None


def _download(url, path):
    with requests.get(url, stream=True, timeout=120) as r:
        r.raise_for_status()
        total = 0
        with open(path, "wb") as fh:
            for chunk in r.iter_content(chunk_size=65536):
                if not chunk:
                    continue
                fh.write(chunk)
                total += len(chunk)
                if total > MAX_BYTES:
                    break
    return os.path.getsize(path)


def run(seed=None):
    key = _api_key()
    if not key:
        print("[bilgi] PEXELS_API_KEY yok, gercek goruntu atlaniyor "
              "(uretilmis arka plan kullanilacak).")
        return

    os.makedirs(BROLL_DIR, exist_ok=True)
    # eski havuzu temizle (her calistirma taze goruntu)
    for old in glob.glob(os.path.join(BROLL_DIR, "*.mp4")):
        try:
            os.remove(old)
        except OSError:
            pass

    rnd = random.Random(seed)
    queries = QUERIES[:]
    rnd.shuffle(queries)
    headers = {"Authorization": key}

    downloaded = 0
    qi = 0
    while downloaded < POOL_SIZE and qi < len(queries):
        q = queries[qi]
        qi += 1
        try:
            resp = requests.get(SEARCH_URL, headers=headers, params={
                "query": q, "orientation": "portrait",
                "size": "medium", "per_page": 4,
            }, timeout=30)
            resp.raise_for_status()
            videos = resp.json().get("videos", [])
        except Exception as exc:  # noqa: BLE001
            print(f"[uyari] Pexels '{q}' sorgusu basarisiz: {exc}")
            continue

        for v in videos:
            if downloaded >= POOL_SIZE:
                break
            link = _pick_file(v)
            if not link:
                continue
            out = os.path.join(BROLL_DIR, f"broll_{downloaded:02d}.mp4")
            try:
                size = _download(link, out)
                if size < 50_000:  # bozuk/cok kucuk
                    os.remove(out)
                    continue
                downloaded += 1
                print(f"b-roll indirildi ({q}): {out} ~{size//1024}KB")
            except Exception as exc:  # noqa: BLE001
                print(f"[uyari] klip indirilemedi: {exc}")

    print(f"{downloaded} b-roll klip havuza indirildi -> {BROLL_DIR}")


if __name__ == "__main__":
    run()
