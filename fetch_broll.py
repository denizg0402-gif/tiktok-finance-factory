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
import random
import shutil

import requests

BASE_DIR = os.path.dirname(__file__)
BROLL_DIR = os.path.join(BASE_DIR, "data", "broll")
SCRIPTS_DIR = os.path.join(BASE_DIR, "data", "scripts")
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")

PEXELS_URL = "https://api.pexels.com/videos/search"
PIXABAY_URL = "https://pixabay.com/api/videos/"
MAX_BYTES = 22_000_000
CLIPS_PER_VIDEO = 5          # video ici cesitlilik icin daha cok klip

# Turkce anahtar kelime -> Ingilizce stok video sorgulari. Her konu icin COK
# secenek: videoya gore rastgele secilir, boylece ayni konuda bile farkli gorsel.
TOPIC_MAP = [
    (("altın", "gram altın", "çeyrek", "ons"),
     ["gold bars", "gold jewelry shop", "gold coins", "gold ingot close up", "jewelry store gold"]),
    (("dolar", "euro", "döviz", "kur ", "sterlin", "parite"),
     ["cash money dollars", "currency exchange", "euro banknotes", "counting cash", "money counter machine", "exchange office board"]),
    (("borsa", "hisse", "bist", "endeks"),
     ["stock market screen", "trading floor", "stock ticker board", "trader screens", "financial charts screen", "new york stock exchange"]),
    (("bitcoin", "kripto", "coin", "ethereum", "blockchain"),
     ["bitcoin cryptocurrency", "crypto trading screen", "blockchain animation", "crypto mining", "digital coins"]),
    (("faiz", "merkez banka", "enflasyon", "zam", "fiyat", "ekonomi"),
     ["bank building", "economy data screen", "central bank", "inflation graph", "shopping prices supermarket", "federal reserve"]),
    (("petrol", "akaryakıt", "benzin", "motorin", "varil", "doğalgaz", "enerji"),
     ["oil refinery", "gas station night", "oil pump jack", "pipeline", "power plant", "fuel pump"]),
    (("s-400", "s400", "füze", "savunma", "ordu", "asker", "savaş", "jet", "uçak", "tank", "silah", "bomba", "nato", "drone", "insansız"),
     ["fighter jet flying", "military vehicles convoy", "soldiers marching", "warship navy", "military drone", "army tanks", "air force jets"]),
    (("seçim", "siyaset", "meclis", "bakan", "cumhurbaşkan", "hükümet", "parti", "istifa", "başkan", "diplomasi", "zirve"),
     ["government building", "parliament flags", "press conference podium", "politicians meeting", "capitol building", "flags waving"]),
    (("konut", "kira", "emlak", "ev fiyat", "daire", "inşaat", "yapı"),
     ["city apartment buildings", "construction site", "real estate house", "crane construction", "housing aerial", "modern buildings"]),
    (("maaş", "asgari ücret", "emekli", "ücret", "işsiz", "istihdam"),
     ["counting money cash", "wallet money", "office workers", "factory workers", "job interview", "people commuting"]),
    (("otomobil", "araç", "araba", "otomotiv", "elektrikli"),
     ["car traffic highway", "automobile factory", "electric car charging", "car production line", "cars dealership", "highway night timelapse"]),
    (("yapay zeka", "teknoloji", "yazılım", "veri", "robot", "çip", "telefon", "internet"),
     ["data center servers", "technology ai screen", "robot arm factory", "circuit board macro", "coding screen", "smartphone technology"]),
    (("tarım", "gıda", "market", "buğday", "sebze", "meyve", "hasat", "çiftçi",
      "turşu", "zeytin", "peynir", "süt", "tavuk", "yumurta", "ekmek", "çay",
      "kahve", "fındık", "şeker", "soğan", "patates", "domates", "balık", "et ",
      "kırmızı et", "gıda fiyat", "manav", "bakliyat", "zeytinyağı"),
     ["supermarket shopping", "farm field harvest", "grocery store shelves", "fresh produce market", "agriculture tractor", "food market vegetables", "wheat field", "greenhouse vegetables"]),
    (("okul", "öğrenci", "eğitim", "üniversite", "sınav", "öğretmen", "yks", "lgs"),
     ["school classroom", "students studying", "university campus", "exam hall", "library books", "graduation ceremony"]),
    (("hava durumu", "sıcaklık", "kar yağış", "soğuk hava", "meteoroloji", "kış", "yaz sıcak"),
     ["weather clouds sky", "snow falling city", "rain street", "sunny sky timelapse", "winter snow", "storm weather"]),
    (("turizm", "tatil", "havaliman", "uçuş", "otel", "seyahat"),
     ["airport airplane", "tourists city travel", "hotel resort", "airplane takeoff", "beach resort aerial", "airport terminal"]),
    (("deprem", "afet", "sel baskın", "su baskın", "yangın", "fırtına"),
     ["city aerial buildings", "emergency response", "firefighters", "storm clouds", "rescue team", "flood aftermath"]),
    (("sağlık", "hastane", "ilaç", "doktor", "hasta", "aşı"),
     ["hospital corridor", "doctors working", "medical laboratory", "pharmacy", "medical research", "ambulance"]),
]

# Konu eslesmezse: cok genis ve cesitli genel haber/finans/sehir havuzu.
GENERIC = [
    "stock market screen", "city skyline night", "financial district",
    "money cash counting", "bank building", "newsroom", "aerial city skyline",
    "economy data screen", "business people walking", "new york city aerial",
    "london city", "istanbul aerial", "world map digital", "globe earth rotating",
    "data charts dashboard", "office skyscrapers", "trading screens", "crowd city street",
    "stock exchange building", "breaking news studio", "server room", "highway traffic night",
    "european city", "financial graphs", "corporate meeting", "digital network globe",
]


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


def _norm(s: str) -> str:
    """Turkce guvenli kucultme: İ->i, I->ı, birlesik nokta temizligi."""
    return (s.replace("İ", "i").replace("I", "ı").lower()
            .replace("̇", ""))


def queries_for(title: str, body: str = "", rnd=None):
    """Baslik(agirlikli) + metni tarar, HER konuyu eslesme sayisina gore PUANLAR
    ve en iyi eslesen konunun gorsellerini dondurur. Boylece konu disina cikmaz
    (ornegin tursu haberine gokdelen gelmez). Donus: (sorgular, konu_etiketi)."""
    t = _norm(title)
    b = _norm(body)
    best = None  # (skor, index)
    for idx, (keys, _qs) in enumerate(TOPIC_MAP):
        score = 0
        for k in keys:
            k = k.strip()
            if not k:
                continue
            if k in t:
                score += 2          # baslikta gecmesi daha degerli
            elif k in b:
                score += 1
        if score > 0 and (best is None or score > best[0]):
            best = (score, idx)
    if best is not None:
        out = list(TOPIC_MAP[best[1]][1])
        label = "+".join(k for k in TOPIC_MAP[best[1]][0][:1])
    else:
        out = GENERIC[:]
        label = "GENERIC"
    if rnd is not None:
        rnd.shuffle(out)
    return out, label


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


def _pexels_links(query, px_key, rnd):
    # Rastgele sayfa + genis per_page + karistir => ayni sorgu bile farkli klip
    page = rnd.randint(1, 4) if rnd else 1
    try:
        r = requests.get(PEXELS_URL, headers={"Authorization": px_key},
                         params={"query": query, "orientation": "portrait",
                                 "size": "medium", "per_page": 15, "page": page}, timeout=30)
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
        if rnd:
            rnd.shuffle(links)
        return links
    except Exception as exc:  # noqa: BLE001
        print(f"[uyari] Pexels '{query}': {exc}")
        return []


def _pixabay_links(query, pb_key, rnd):
    page = rnd.randint(1, 3) if rnd else 1
    try:
        r = requests.get(PIXABAY_URL, params={
            "key": pb_key, "q": query, "per_page": 20, "page": page,
            "video_type": "film"}, timeout=30)
        r.raise_for_status()
        links = []
        for hit in r.json().get("hits", []):
            vids = hit.get("videos", {})
            pick = vids.get("large") or vids.get("medium") or vids.get("small")
            if pick and pick.get("url"):
                links.append(pick["url"])
        if rnd:
            rnd.shuffle(links)
        return links
    except Exception as exc:  # noqa: BLE001
        print(f"[uyari] Pixabay '{query}': {exc}")
        return []


def fetch_for_video(vid, title, px_key, pb_key, body=""):
    out_dir = os.path.join(BROLL_DIR, vid)
    os.makedirs(out_dir, exist_ok=True)
    rnd = random.Random(vid + "v2")  # videoya ozgu rastgelelik
    qs, label = queries_for(title, body, rnd)
    got = 0
    qi = 0
    while got < CLIPS_PER_VIDEO and qi < len(qs) * 2:
        q = qs[qi % len(qs)]
        qi += 1
        links = []
        if px_key:
            links += _pexels_links(q, px_key, rnd)
        if pb_key:
            links += _pixabay_links(q, pb_key, rnd)
        if rnd:
            rnd.shuffle(links)
        for link in links:
            if got >= CLIPS_PER_VIDEO:
                break
            path = os.path.join(out_dir, f"{got:02d}.mp4")
            try:
                if _download(link, path) > 50_000:
                    got += 1
            except Exception as exc:  # noqa: BLE001
                print(f"[uyari] indirilemedi: {exc}")
    flag = "  [!! KONU ESLESMEDI -> genel gorsel]" if label == "GENERIC" else ""
    print(f"  {vid}: {got} klip | konu={label} ({', '.join(qs[:2])}){flag}")
    return got, label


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
    generic_count = 0
    for vid in ids:
        sp = os.path.join(SCRIPTS_DIR, f"{vid}.json")
        if not os.path.exists(sp):
            continue
        with open(sp, "r", encoding="utf-8") as fh:
            data = json.load(fh)
        title = data.get("title", "")
        body = data.get("script", "")
        _, label = fetch_for_video(vid, title, px_key, pb_key, body)
        if label == "GENERIC":
            generic_count += 1
    print(f"b-roll indirme tamam. (konu eslesmeyen: {generic_count}/{len(ids)})")


if __name__ == "__main__":
    run()
