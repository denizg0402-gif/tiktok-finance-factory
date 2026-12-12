"""
Yeni video hazir oldugunda Telegram'dan haber verir (ucretsiz, Telegram Bot API).
config.json icinde telegram_bot_token ve telegram_chat_id olmali.
"""
import glob
import json
import os

import requests

VIDEOS_DIR = os.path.join(os.path.dirname(__file__), "data", "videos")
SCRIPTS_DIR = os.path.join(os.path.dirname(__file__), "data", "scripts")
STATE_PATH = os.path.join(os.path.dirname(__file__), "data", "notified.json")
CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.json")


def load_config():
    if not os.path.exists(CONFIG_PATH):
        print("[uyari] config.json yok, bildirim atlaniyor. config.example.json'a bak.")
        return None
    with open(CONFIG_PATH, "r", encoding="utf-8") as fh:
        return json.load(fh)


def load_notified():
    if os.path.exists(STATE_PATH):
        with open(STATE_PATH, "r", encoding="utf-8") as fh:
            return set(json.load(fh))
    return set()


def save_notified(notified):
    with open(STATE_PATH, "w", encoding="utf-8") as fh:
        json.dump(sorted(notified), fh)


def send_video(token: str, chat_id: str, path: str, caption: str):
    url = f"https://api.telegram.org/bot{token}/sendVideo"
    with open(path, "rb") as fh:
        resp = requests.post(
            url,
            data={"chat_id": chat_id, "caption": caption},
            files={"video": fh},
            timeout=120,
        )
    if not resp.ok:
        print(f"[hata] Telegram gonderimi basarisiz: {resp.status_code} {resp.text}")


def run():
    config = load_config()
    if not config:
        return

    notified = load_notified()
    videos = sorted(glob.glob(os.path.join(VIDEOS_DIR, "*.mp4")))

    sent = 0
    for video_path in videos:
        vid = os.path.splitext(os.path.basename(video_path))[0]
        if vid in notified:
            continue

        script_path = os.path.join(SCRIPTS_DIR, f"{vid}.json")
        caption = "Yeni TikTok videosu hazır."
        if os.path.exists(script_path):
            with open(script_path, "r", encoding="utf-8") as fh:
                script_data = json.load(fh)
            ready_caption = script_data.get("caption", "")
            caption = (
                "🎬 Yeni video hazır, yüklemeye hazırsın.\n\n"
                "Aşağıdaki başlığı kopyalayıp TikTok'a yapıştır:\n\n"
                f"{ready_caption}"
            )

        send_video(
            config["telegram_bot_token"],
            config["telegram_chat_id"],
            video_path,
            caption=caption,
        )
        notified.add(vid)
        sent += 1

    save_notified(notified)
    print(f"{sent} video icin bildirim gonderildi.")


if __name__ == "__main__":
    run()
