"""
Herkese acik TikTok profil sayfalarindan (giris gerektirmez) temel istatistikleri
(takipci, begeni, son videolarin izlenme sayisi) ceker. Kendi hesabin ve
rakip hesaplar icin calisir. Resmi API degildir, TikTok sayfa yapisini
degistirirse bu script de guncellenmesi gerekir - bu yuzden her adim
try/except ile korunur ve hata pipeline'in geri kalanini durdurmaz.

Kullanim: config.json icine "my_username" ve "competitors": ["kullanici1", ...]
ekle, veya hicbir seyi olmadan calistirilirsa sadece uyari basar.
"""
import json
import os
import re
from datetime import datetime, timezone

import requests

REPORTS_DIR = os.path.join(os.path.dirname(__file__), "data", "reports")
HISTORY_PATH = os.path.join(REPORTS_DIR, "history.json")
CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.json")

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "tr-TR,tr;q=0.9,en;q=0.8",
}


def load_config():
    if not os.path.exists(CONFIG_PATH):
        return {}
    with open(CONFIG_PATH, "r", encoding="utf-8") as fh:
        return json.load(fh)


def fetch_profile_stats(username: str) -> dict | None:
    """Herkese acik profil sayfasindan takipci/begeni/son video izlenmelerini cikarir."""
    url = f"https://www.tiktok.com/@{username}"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=20)
    except Exception as exc:  # noqa: BLE001
        print(f"[uyari] {username} icin istek basarisiz: {exc}")
        return None

    if resp.status_code != 200:
        print(f"[uyari] {username} sayfasi {resp.status_code} dondu, atlaniyor")
        return None

    html = resp.text

    # TikTok, sayfa icine JSON veri gomuyor. Script etiketinin ID'si zaman
    # zaman degisiyor, bu yuzden birden fazla olasi pattern deniyoruz.
    patterns = [
        r'<script id="__UNIVERSAL_DATA_FOR_REHYDRATION__"[^>]*>(.*?)</script>',
        r'<script id="SIGI_STATE"[^>]*>(.*?)</script>',
    ]

    data = None
    for pattern in patterns:
        match = re.search(pattern, html, re.DOTALL)
        if match:
            try:
                data = json.loads(match.group(1))
                break
            except json.JSONDecodeError:
                continue

    if data is None:
        print(f"[uyari] {username} icin sayfa verisi cozulemedi (TikTok yapisi degismis olabilir)")
        return None

    # Veri yapisi TikTok'un surumune gore degisebilir - esnek arama yapiyoruz.
    stats = _find_user_stats(data)
    if stats is None:
        print(f"[uyari] {username} icin istatistik alani bulunamadi")
        return None

    stats["username"] = username
    stats["fetched_at"] = datetime.now(timezone.utc).isoformat()
    return stats


def _find_user_stats(node, depth: int = 0):
    """JSON agacinda 'followerCount' gibi alanlari tasiyan sozlugu arar."""
    if depth > 12 or not isinstance(node, (dict, list)):
        return None

    if isinstance(node, dict):
        if "followerCount" in node and "heartCount" in node:
            return {
                "followers": node.get("followerCount"),
                "following": node.get("followingCount"),
                "likes": node.get("heartCount"),
                "videos": node.get("videoCount"),
            }
        for value in node.values():
            result = _find_user_stats(value, depth + 1)
            if result:
                return result
    elif isinstance(node, list):
        for item in node:
            result = _find_user_stats(item, depth + 1)
            if result:
                return result
    return None


def load_history():
    if os.path.exists(HISTORY_PATH):
        with open(HISTORY_PATH, "r", encoding="utf-8") as fh:
            return json.load(fh)
    return {}


def save_history(history):
    os.makedirs(REPORTS_DIR, exist_ok=True)
    with open(HISTORY_PATH, "w", encoding="utf-8") as fh:
        json.dump(history, fh, ensure_ascii=False, indent=2)


def build_report(current: dict, history: dict) -> str:
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    lines = [f"# TikTok Performans Raporu - {today}", ""]

    for username, stats in current.items():
        if not stats:
            lines.append(f"## @{username}")
            lines.append("Veri çekilemedi (hesap henüz yok ya da TikTok sayfa yapısını değiştirmiş olabilir).")
            lines.append("")
            continue

        prev = history.get(username, {}).get("stats")
        lines.append(f"## @{username}")
        lines.append(f"- Takipçi: **{stats.get('followers', '?')}**" + _delta(prev, stats, "followers"))
        lines.append(f"- Toplam beğeni: **{stats.get('likes', '?')}**" + _delta(prev, stats, "likes"))
        lines.append(f"- Video sayısı: **{stats.get('videos', '?')}**" + _delta(prev, stats, "videos"))
        lines.append("")

    return "\n".join(lines)


def _delta(prev: dict | None, current: dict, key: str) -> str:
    if not prev or prev.get(key) is None or current.get(key) is None:
        return ""
    diff = current[key] - prev[key]
    if diff > 0:
        return f" (↑ +{diff})"
    if diff < 0:
        return f" (↓ {diff})"
    return " (değişim yok)"


def run():
    config = load_config()
    usernames = []
    if config.get("my_username"):
        usernames.append(config["my_username"])
    usernames.extend(config.get("competitors", []))

    if not usernames:
        print("[bilgi] config.json içinde my_username/competitors yok, analiz atlanıyor.")
        return

    history = load_history()
    current = {}
    for username in usernames:
        stats = fetch_profile_stats(username)
        current[username] = stats

    report_text = build_report(current, history)

    os.makedirs(REPORTS_DIR, exist_ok=True)
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    report_path = os.path.join(REPORTS_DIR, f"rapor-{today}.md")
    with open(report_path, "w", encoding="utf-8") as fh:
        fh.write(report_text)

    for username, stats in current.items():
        if stats:
            history[username] = {"stats": stats}
    save_history(history)

    print(f"Rapor yazıldı -> {report_path}")


if __name__ == "__main__":
    run()
