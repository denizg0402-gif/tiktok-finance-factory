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

HOOKS = [
    "Bu hikayeyi duyunca gözlerine inanamayacaksın:",
    "Kimse bunun olacağını tahmin etmemişti:",
    "Bu şirkete ne olduğunu biliyor musun?",
    "3 dakikada anlatıyorum, finans dünyasının konuştuğu olay:",
]


def pick_hook(index: int) -> str:
    return HOOKS[index % len(HOOKS)]


BASE_HASHTAGS = "#finans #ekonomi #para #yatirim #sirket #keşfet"


def build_caption(title: str) -> str:
    """TikTok'a yapıştırmaya hazır başlık + hashtag metni üretir."""
    short_title = clean_text(title)
    if len(short_title) > 100:
        short_title = short_title[:100].rsplit(" ", 1)[0] + "..."
    return f"{short_title} 👀\n\n{BASE_HASHTAGS}"


def clean_text(s: str) -> str:
    """Tum HTML etiketlerini, varliklari ve artiklari temizler."""
    s = re.sub(r"<[^>]+>", " ", s)          # tum HTML etiketleri
    s = html.unescape(s)                      # &amp; &quot; vb.
    s = re.sub(r"https?://\S+", "", s)        # URL'ler
    s = s.replace("/>", " ").replace("<", " ").replace(">", " ")
    s = re.sub(r"\s+", " ", s)                # fazla bosluk
    return s.strip()


def build_script(idea: dict, index: int) -> str:
    hook = pick_hook(index)
    title = clean_text(idea["title"])
    summary = clean_text(idea.get("summary", ""))

    body = summary if summary else title
    if len(body) > 500:
        body = body[:500].rsplit(" ", 1)[0] + "..."

    script = (
        f"{hook}\n\n"
        f"{title}.\n\n"
        f"{body}\n\n"
        f"Sen olsan bu durumda ne yapardın? Yorumlarda konuşalım. "
        f"Böyle içerikler için takip etmeyi unutma."
    )
    return script


def run():
    os.makedirs(SCRIPTS_DIR, exist_ok=True)
    idea_files = sorted(glob.glob(os.path.join(IDEAS_DIR, "*.json")))

    produced = 0
    for index, path in enumerate(idea_files):
        with open(path, "r", encoding="utf-8") as fh:
            idea = json.load(fh)

        if idea.get("used"):
            continue

        script_text = build_script(idea, index)
        caption_text = build_caption(idea["title"])
        out_path = os.path.join(SCRIPTS_DIR, f"{idea['id']}.json")
        with open(out_path, "w", encoding="utf-8") as fh:
            json.dump(
                {
                    "id": idea["id"],
                    "title": idea["title"],
                    "script": script_text,
                    "caption": caption_text,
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
