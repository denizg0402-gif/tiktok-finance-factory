"""
Islenmemis haber fikirlerini (data/ideas/*.json, used=false) kisa, carpici
bir TikTok senaryosuna cevirir. Ucretsiz, API gerektirmez - sablon tabanli.
"""
import json
import os
import glob
import re
import html
from datetime import datetime, timezone

IDEAS_DIR = os.path.join(os.path.dirname(__file__), "data", "ideas")
SCRIPTS_DIR = os.path.join(os.path.dirname(__file__), "data", "scripts")

import random

# Haber kanali tarzi, carpici acilislar (spiker tonu).
HOOKS = [
    "Gündeme bomba gibi düşen gelişme şu:",
    "Az önce gelen haber her şeyi değiştirdi:",
    "Türkiye bu haberi konuşuyor:",
    "Dikkat, bu gelişme cebinizi doğrudan ilgilendiriyor:",
    "Ekonomi gündeminde flaş bir gelişme yaşandı:",
    "Herkesin merak ettiği o haber nihayet geldi:",
    "Piyasaları hareketlendiren gelişme şu:",
    "İşte günün en çok konuşulan haberi:",
    "Bu haberi kaçıranlar sonradan pişman oluyor:",
    "Son dakikada gelen bilgiye göre:",
    "Uzmanları bile şaşırtan gelişme açıklandı:",
    "Milyonları ilgilendiren karar belli oldu:",
]

# Kirmizi kategori etiketi (haber kanali gorunumu). Sahte "son dakika"
# izlenimi vermemek icin notr kategoriler kullaniyoruz.
TAGS_RED = ["GÜNDEM", "EKONOMİ", "PİYASA", "FİNANS", "HABER"]

# Senaryo iskeletleri - ayni haberi farkli sekilde anlatir.
STRUCTURES = ["shock", "question", "story", "contrast", "direct"]

# Haber kanali kapanislari.
CTAS = [
    "Gelişmeleri ilk siz öğrenin, takip edin.",
    "Gündemi kaçırmamak için takipte kalın.",
    "Siz ne düşünüyorsunuz? Yorumlarda buluşalım.",
    "Daha fazla haber için takip edin, paylaşın.",
    "Bu haberi yakınlarınızla paylaşın, takipte kalın.",
    "Günün gelişmeleri için bizi takip edin.",
]

BASE_TAGS = ["#finans", "#ekonomi", "#para", "#yatirim", "#borsa", "#dolar",
             "#altın", "#gündem", "#haber", "#keşfet", "#keşfetteyiz", "#bilgi"]


def clean_text(s: str) -> str:
    """Tum HTML etiketlerini, varliklari ve artiklari temizler."""
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    s = re.sub(r"https?://\S+", "", s)
    s = s.replace("/>", " ").replace("<", " ").replace(">", " ")
    s = re.sub(r"\s+", " ", s)
    return s.strip()


def build_caption(title: str, rnd: random.Random) -> str:
    """TikTok'a yapıştırmaya hazır, her videoda farklı hashtag seti."""
    short_title = clean_text(title)
    if len(short_title) > 100:
        short_title = short_title[:100].rsplit(" ", 1)[0] + "..."
    tags = ["#finans", "#ekonomi"] + rnd.sample(
        [t for t in BASE_TAGS if t not in ("#finans", "#ekonomi")], 4)
    emoji = rnd.choice(["👀", "📈", "💸", "🚨", "💰", "🔥"])
    return f"{short_title} {emoji}\n\n{' '.join(tags)}"


def build_script(idea: dict, rnd: random.Random) -> str:
    """Secilen iskelete gore, ayni haberi farkli bir anlatimla kurar."""
    hook = rnd.choice(HOOKS)
    structure = rnd.choice(STRUCTURES)
    cta = rnd.choice(CTAS)
    title = clean_text(idea["title"])
    summary = clean_text(idea.get("summary", ""))
    body = summary if summary else title
    if len(body) > 480:
        body = body[:480].rsplit(" ", 1)[0] + "..."

    if structure == "shock":
        core = f"{hook}\n\n{title}.\n\nPeki detaylar ne? İşte tüm bilinenler: {body}"
    elif structure == "question":
        core = (f"{title}?\n\n{hook}\n\n{body}")
    elif structure == "story":
        core = (f"{hook}\n\n{title}.\n\n{body}\n\n"
                f"Ve gözler şimdi bundan sonra ne olacağına çevrildi.")
    elif structure == "contrast":
        core = (f"{hook}\n\n{title}.\n\nAslında tablo göründüğünden farklı. {body}")
    else:  # direct
        core = f"{hook}\n\n{title}.\n\n{body}"

    return f"{core}\n\n{cta}"


def run():
    os.makedirs(SCRIPTS_DIR, exist_ok=True)
    idea_files = sorted(glob.glob(os.path.join(IDEAS_DIR, "*.json")))

    produced = 0
    for index, path in enumerate(idea_files):
        with open(path, "r", encoding="utf-8") as fh:
            idea = json.load(fh)

        if idea.get("used"):
            continue

        # Her habere ozgu, sabit ama cesitli rastgelelik (id'den tohum)
        rnd = random.Random(idea["id"])
        script_text = build_script(idea, rnd)
        caption_text = build_caption(idea["title"], rnd)
        red_tag = rnd.choice(TAGS_RED)
        out_path = os.path.join(SCRIPTS_DIR, f"{idea['id']}.json")
        with open(out_path, "w", encoding="utf-8") as fh:
            json.dump(
                {
                    "id": idea["id"],
                    "title": idea["title"],
                    "script": script_text,
                    "caption": caption_text,
                    "red_tag": red_tag,
                    "region": idea.get("region", "dis"),
                    "source_url": idea.get("source_url"),
                    "created_at": idea.get("fetched_at")
                    or datetime.now(timezone.utc).isoformat(),
                },
                fh,
                ensure_ascii=False,
                indent=2,
            )

        idea["used"] = True
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(idea, fh, ensure_ascii=False, indent=2)

        produced += 1

    print(f"{produced} yeni senaryo uretildi -> {SCRIPTS_DIR}")


if __name__ == "__main__":
    run()
