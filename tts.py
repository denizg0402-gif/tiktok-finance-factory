"""
edge-tts ile (ucretsiz, anahtar gerektirmeyen Microsoft TTS motoru)
senaryolari Turkce seslendirir.
"""
import asyncio
import glob
import json
import os

import edge_tts

SCRIPTS_DIR = os.path.join(os.path.dirname(__file__), "data", "scripts")
AUDIO_DIR = os.path.join(os.path.dirname(__file__), "data", "audio")

VOICE = "tr-TR-AhmetNeural"  # erkek ses. Kadin icin: tr-TR-EmelNeural


async def synthesize(text: str, out_path: str):
    communicate = edge_tts.Communicate(text, VOICE, rate="+5%")
    await communicate.save(out_path)


def run():
    os.makedirs(AUDIO_DIR, exist_ok=True)
    script_files = sorted(glob.glob(os.path.join(SCRIPTS_DIR, "*.json")))

    produced = 0
    for path in script_files:
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)

        out_path = os.path.join(AUDIO_DIR, f"{data['id']}.mp3")
        if os.path.exists(out_path):
            continue

        asyncio.run(synthesize(data["script"], out_path))
        produced += 1
        print(f"Seslendirildi: {data['title']} -> {out_path}")

    print(f"{produced} yeni ses dosyasi uretildi -> {AUDIO_DIR}")


if __name__ == "__main__":
    run()
