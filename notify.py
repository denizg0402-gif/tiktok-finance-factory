"""
Telegram YERINE: uretilen her video icin hazir baslik/hashtag metnini
tek bir captions.txt dosyasinda toplar. Bu dosya, videolarla birlikte
GitHub Actions'in "artifact" paketine eklenir - telefon numarasi,
yeni hesap, hicbir sey gerekmez. Tablette GitHub Actions sekmesinden
zip'i indirip acman yeterli.
"""
import glob
import json
import os

VIDEOS_DIR = os.path.join(os.path.dirname(__file__), "data", "videos")
SCRIPTS_DIR = os.path.join(os.path.dirname(__file__), "data", "scripts")
CAPTIONS_PATH = os.path.join(VIDEOS_DIR, "captions.txt")


def run():
    os.makedirs(VIDEOS_DIR, exist_ok=True)
    videos = sorted(glob.glob(os.path.join(VIDEOS_DIR, "*.mp4")))

    lines = []
    for video_path in videos:
        vid = os.path.splitext(os.path.basename(video_path))[0]
        script_path = os.path.join(SCRIPTS_DIR, f"{vid}.json")
        caption = "(başlık bulunamadı, haberin orijinal adını kullan)"
        if os.path.exists(script_path):
            with open(script_path, "r", encoding="utf-8") as fh:
                script_data = json.load(fh)
            caption = script_data.get("caption", caption)

        lines.append(f"=== {vid}.mp4 ===")
        lines.append(caption)
        lines.append("")

    with open(CAPTIONS_PATH, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))

    print(f"{len(videos)} video icin captions.txt hazirlandi -> {CAPTIONS_PATH}")


if __name__ == "__main__":
    run()
