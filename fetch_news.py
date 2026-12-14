"""
Ucretsiz RSS akislarindan guncel finans/sirket haberlerini ceker.
API anahtari gerektirmez, gunluk kota siniri yoktur.
"""
import json
import os
import re
import hashlib
from datetime import datetime, timezone

import feedparser

# Turkce RSS akislari. Hem ic (ekonomi) hem dis (dunya) haber kaynaklari.
# Her haber ayrica ICERIGINE gore 'ic'/'dis' olarak etiketlenir (asagida).
FEEDS = [
    # Ekonomi (cogunlukla ic/finans)
    "https://www.ekonomim.com/rss",
    "https://www.bloomberght.com/rss",
    "https://www.dunya.com/rss",
    # Dunya haberleri (cogunlukla dis) - Turkce
    "https://feeds.bbci.co.uk/turkce/rss.xml",
    "https://tr.euronews.com/rss",
    "https://rss.dw.com/rdf/rss-tur-all",
]

OUT_DIR = os.path.join(os.path.dirname(__file__), "data", "ideas")

# Haberin "ic" (Turkiye) mi "dis" (dunya) mi oldugunu iceriginden anlamak icin.
DOMESTIC_MARKERS = [
    "türkiye", "turkiye", "ankara", "istanbul", "izmir", "bursa", "antalya",
    "erdoğan", "erdogan", "meclis", "akp", "chp", "mhp", "iyi parti", "dem parti",
    "tcmb", "merkez bankası", "bist", "borsa istanbul", "asgari ücret",
    "cumhurbaşkan", "bakanlık", "bakanı", "valilik", "belediye", "türk lirası",
    " tl ", "lira", "diyanet", "yök", "tbmm", "kabine",
]


def detect_region(title: str, summary: str) -> str:
    # Turkce "I/İ" kucultmesini normalize et (İstanbul -> istanbul)
    text = f" {title} {summary} ".replace("İ", "i").replace("I", "ı").lower()
    text = text.replace("̇", "")  # birlesmis nokta kaldir
    return "ic" if any(m in text for m in DOMESTIC_MARKERS) else "dis"

# Nis disi (finans olmayan) haberleri elemek icin. Basligi bu kelimelerden
# birini icerirse haber atlanir - boylece futbol/dizi/magazin icerigi girmez.
BLOCKLIST = [
    "futbol", "maç", "gol", "galatasaray", "fenerbahçe", "beşiktaş",
    "trabzonspor", "süper lig", "şampiyonlar ligi", "transfer", "teknik direktör",
    "boks", "ringde", "dizi", "film", "oyuncu", "şarkı", "albüm", "konser",
    "magazin", "aşk", "sevgili", "evlilik", "boşan", "oyun", "atomic heart",
    "cinayet", "tutukla", "gözaltı", "kaza", "deprem", "hava durumu",
]


_EN_STOPWORDS = [" the ", " with ", " and ", " is ", " of ", " a ", " to ",
                 " for ", " has ", " who ", " will ", " from ", " says "]


def is_english(title: str) -> bool:
    x = f" {title.lower()} "
    return sum(1 for w in _EN_STOPWORDS if w in x) >= 2


def is_relevant(title: str, summary: str) -> bool:
    if is_english(title):
        return False  # Turkce kanal: Ingilizce basligi atla
    text = f"{title} {summary}".lower()
    return not any(bad in text for bad in BLOCKLIST)


def slugify(text: str) -> str:
    text = re.sub(r"[^\w\s-]", "", text.lower())
    return re.sub(r"[\s_-]+", "-", text).strip("-")[:60]


def fetch_all():
    os.makedirs(OUT_DIR, exist_ok=True)
    seen = set()
    for existing in os.listdir(OUT_DIR):
        seen.add(existing)

    collected = []
    for url in FEEDS:
        try:
            parsed = feedparser.parse(url)
        except Exception as exc:  # noqa: BLE001
            print(f"[uyari] {url} okunamadi: {exc}")
            continue

        for entry in parsed.entries[:15]:
            title = getattr(entry, "title", "").strip()
            summary = getattr(entry, "summary", "").strip()
            link = getattr(entry, "link", "")
            if not title:
                continue

            if not is_relevant(title, summary):
                continue  # nis disi (futbol, dizi, magazin vb.) haberi atla

            slug = slugify(title)
            fname = f"{slug}.json"
            if fname in seen:
                continue  # ayni haberi iki kez islemeyelim

            idea = {
                "id": hashlib.sha1(title.encode("utf-8")).hexdigest()[:10],
                "title": title,
                "summary": summary,
                "region": detect_region(title, summary),
                "source_url": link,
                "source_feed": url,
                "fetched_at": datetime.now(timezone.utc).isoformat(),
                "used": False,
            }
            out_path = os.path.join(OUT_DIR, fname)
            with open(out_path, "w", encoding="utf-8") as fh:
                json.dump(idea, fh, ensure_ascii=False, indent=2)
            seen.add(fname)
            collected.append(idea)

    print(f"{len(collected)} yeni haber fikri kaydedildi -> {OUT_DIR}")
    return collected


if __name__ == "__main__":
    fetch_all()
