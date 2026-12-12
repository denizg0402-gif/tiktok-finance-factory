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


async def synthesize(text: str, out_path: str, attempts: int = 3):
    last_err = None
    for attempt in range(1, attempts + 1):
        try:
            communicate = edge_tts.Communicate(text, VOICE, rate="+5%")
            await communicate.save(out_path)
            return
        except Exception as exc:  # noqa: BLE001
            last_err = exc
            print(f"[uyari] TTS denemesi {attempt}/{attempts} basarisiz: {exc}")
            await asyncio.sleep(3 * attempt)
    raise last_err


def run(ids=None):
    """ids verilirse yalnizca o senaryolar seslendirilir, yoksa tumu."""
    os.makedirs(AUDIO_DIR, exist_ok=True)

    if ids is None:
        script_files = sorted(glob.glob(os.path.join(SCRIPTS_DIR, "*.json")))
    else:
        script_files = [
            os.path.join(SCRIPTS_DIR, f"{sid}.json") for sid in ids
        ]

    produced = 0
    for path in script_files:
        if not os.path.exists(path):
            continue
        with open(path, "r", encoding="utf-8") as fh:
            data = json.load(fh)

        out_path = os.path.join(AUDIO_DIR, f"{data['id']}.mp3")
        if os.path.exists(out_path):
            continue

        try:
            asyncio.run(synthesize(data["script"], out_path))
        except Exception as exc:  # noqa: BLE001
            print(f"[hata] {data['id']} seslendirilemedi, atlaniyor: {exc}")
            continue
        produced += 1
        print(f"Seslendirildi: {data['title']} -> {out_path}")

    print(f"{produced} yeni ses dosyasi uretildi -> {AUDIO_DIR}")


if __name__ == "__main__":
    run()
