"""
Habere GORE eslesen, telifsiz stok video (b-roll) ceker.
Iki ucretsiz kaynak: Pexels ve Pixabay (hangi anahtar varsa onu kullanir;
ikisi de varsa ikisinden de ceker -> daha fazla cesitlilik).

Her video icin basligindan anahtar kelimeler cikarilip konuya uygun gorseller
(ornegin S-400 -> savas ucagi/asker, altin -> altin kulce) data/broll/<id>/
altina indirilir. Eslesme yoksa genel finans/haber havuzu kullanilir.

Anahtarlar: GitHub Secrets PEXELS_API_KEY / PIXABAY_API_KEY (veya config.json).
Anahtar yoksa modul atlanir, render uretilmis arka plana duser.

Lisans: Pexels ve Pixabay icerikleri ucretsiz, ticari kullanim serbest,
atif zorunlu degil (TikTok'a uygun).
"""
import glob
import json
import os
import shutil

import requests

BASE_DIR = os.path.dirname(__file__)
BROLL_DIR = os.path.join(BASE_DIR, "data", "broll")
SCRIPTS_DIR = os.path.join(BASE_DIR, "data", "scripts")
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")

PEXELS_URL = "https://api.pexels.com/videos/search"
PIXABAY_URL = "https://pixabay.com/api/videos/"
MAX_BYTES = 22_000_000
CLIPS_PER_VIDEO = 3

# Turkce anahtar kelime -> Ingilizce stok video sorgulari (konuya uygun gorsel)
TOPIC_MAP = [
    (("altın", "gram altın", "çeyrek", "ons"), ["gold bars", "gold jewelry shop"]),
    (("dolar", "euro", "döviz", "kur ", "sterlin", "parite"), ["cash money dollars", "currency exchange"]),
    (("borsa", "hisse", "bist", "endeks"), ["stock market screen", "trading floor"]),
    (("bitcoin", "kripto", "coin", "ethereum", "blockchain"), ["bitcoin cryptocurrency", "crypto trading screen"]),
    (("faiz", "merkez banka", "enflasyon", "zam", "fiyat"), ["bank building", "economy data screen"]),
    (("petrol", "akaryakıt", "benzin", "motorin", "varil"), ["oil refinery", "gas station night"]),
    (("s-400", "s400", "füze", "savunma", "ordu", "asker", "savaş", "jet", "uçak", "tank", "silah", "bomba", "nato"),
     ["fighter jet flying", "military vehicles convoy", "soldiers marching"]),
    (("seçim", "siyaset", "meclis", "bakan", "cumhurbaşkan", "hükümet", "parti", "istifa"),
     ["government building", "parliament flags"]),
    (("konut", "kira", "emlak", "ev fiyat", "daire", "inşaat"), ["city apartment buildings", "construction site"]),
    (("maaş", "asgari ücret", "emekli", "ücret"), ["counting money cash", "wallet money"]),
    (("otomobil", "araç", "araba", "otomotiv"), ["car traffic highway", "automobile factory"]),
    (("yapay zeka", "teknoloji", "yazılım", "veri", "robot", "çip"), ["data center servers", "technology ai screen"]),
    (("tarım", "gıda", "market", "buğday", "sebze", "meyve"), ["supermarket shopping", "farm field harvest"]),
    (("turizm", "tatil", "havaliman", "uçuş", "otel"), ["airport airplane", "tourists city travel"]),
    (("deprem", "afet", "sel baskın", "su baskın"), ["city aerial buildings", "emergency response"]),
]

GENERIC = ["stock market screen", "city skyline night", "financial district",
           "money cash counting", "bank building", "newsroom", "aerial city skyline",
           "economy data screen"]


def _keys():
    px = os.environ.get("PEXELS_API_KEY")
    pb = os.environ.get("PIXABAY_API_KEY")
    if (not px or not pb) and os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as fh:
                cfg = json.load(fh)
            px = px or cfg.get("pexels_api_key")
            pb = pb or cfg.get("pixabay_api_key")
        except Exception:  # noqa: BLE001
            pass
    return px, pb


def queries_for(title: str):
    t = title.lower()
    out = []
    for keys, qs in TOPIC_MAP:
        if any(k in t for k in keys):
            out.extend(qs)
    if not out:
        out = GENERIC[:]
    return out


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


def _pexels_links(query, px_key, want):
    try:
        r = requests.get(PEXELS_URL, headers={"Authorization": px_key},
                         params={"query": query, "orientation": "portrait",
                                 "size": "medium", "per_page": want + 2}, timeout=30)
        r.raise_for_status()
        links = []
        for v in r.json().get("videos", []):
            best = None
            for vf in v.get("video_files", []):
                h = vf.get("height") or 0
                w = vf.get("width") or 0
                if h < w:
                    continue
                score = -abs(h - 1920)
                if best is None or score > best[0]:
                    best = (score, vf.get("link"))
            if best:
                links.append(best[1])
        return links
    except Exception as exc:  # noqa: BLE001
        print(f"[uyari] Pexels '{query}': {exc}")
        return []


def _pixabay_links(query, pb_key, want):
    try:
        r = requests.get(PIXABAY_URL, params={
            "key": pb_key, "q": query, "per_page": max(3, want + 2),
            "video_type": "film"}, timeout=30)
        r.raise_for_status()
        links = []
        for hit in r.json().get("hits", []):
            vids = hit.get("videos", {})
            # dikeye yakin olani sec, yoksa large/medium
            pick = vids.get("large") or vids.get("medium") or vids.get("small")
            if pick and pick.get("url"):
                links.append(pick["url"])
        return links
    except Exception as exc:  # noqa: BLE001
        print(f"[uyari] Pixabay '{query}': {exc}")
        return []


def fetch_for_video(vid, title, px_key, pb_key):
    out_dir = os.path.join(BROLL_DIR, vid)
    os.makedirs(out_dir, exist_ok=True)
    qs = queries_for(title)
    got = 0
    qi = 0
    while got < CLIPS_PER_VIDEO and qi < len(qs) * 2:
        q = qs[qi % len(qs)]
        qi += 1
        links = []
        if px_key:
            links += _pexels_links(q, px_key, 2)
        if pb_key:
            links += _pixabay_links(q, pb_key, 2)
        for link in links:
            if got >= CLIPS_PER_VIDEO:
                break
            path = os.path.join(out_dir, f"{got:02d}.mp4")
            try:
                if _download(link, path) > 50_000:
                    got += 1
            except Exception as exc:  # noqa: BLE001
                print(f"[uyari] indirilemedi: {exc}")
    print(f"  {vid}: {got} klip ({', '.join(qs[:2])})")
    return got


def run(ids=None):
    px_key, pb_key = _keys()
    if not (px_key or pb_key):
        print("[bilgi] PEXELS/PIXABAY anahtari yok, gercek goruntu atlaniyor.")
        return

    # eski havuzu temizle
    if os.path.isdir(BROLL_DIR):
        shutil.rmtree(BROLL_DIR, ignore_errors=True)
    os.makedirs(BROLL_DIR, exist_ok=True)

    if ids is None:
        ids = [os.path.splitext(os.path.basename(p))[0]
               for p in glob.glob(os.path.join(SCRIPTS_DIR, "*.json"))]

    print(f"{len(ids)} video icin konuya ozel gorsel indiriliyor...")
    for vid in ids:
        sp = os.path.join(SCRIPTS_DIR, f"{vid}.json")
        if not os.path.exists(sp):
            continue
        with open(sp, "r", encoding="utf-8") as fh:
            title = json.load(fh).get("title", "")
        fetch_for_video(vid, title, px_key, pb_key)
    print("b-roll indirme tamam.")


if __name__ == "__main__":
    run()
