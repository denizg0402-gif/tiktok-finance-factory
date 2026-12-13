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
CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config.json")

# Haber-spikeri tonu. Erkek (daha tok/otoriter): tr-TR-AhmetNeural,
# Kadin: tr-TR-EmelNeural. config.json 'voice' ile degistirilebilir.
VOICE = "tr-TR-AhmetNeural"


def get_voice():
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as fh:
                v = json.load(fh).get("voice")
            if v:
                return v
        except Exception:  # noqa: BLE001
            pass
    return VOICE


async def synthesize(text: str, out_path: str, words_path: str, attempts: int = 3):
    """Sesi uretir VE kelime kelime zamanlama bilgisini (karaoke altyazi icin)
    words_path'e JSON olarak kaydeder."""
    last_err = None
    for attempt in range(1, attempts + 1):
        try:
            communicate = edge_tts.Communicate(text, get_voice(), rate="+6%")
            words = []
            with open(out_path, "wb") as af:
                async for chunk in communicate.stream():
                    if chunk["type"] == "audio":
                        af.write(chunk["data"])
                    elif chunk["type"] == "WordBoundary":
                        # offset/duration 100ns biriminde -> saniye
                        words.append({
                            "w": chunk["text"],
                            "start": chunk["offset"] / 1e7,
                            "dur": chunk["duration"] / 1e7,
                        })
            with open(words_path, "w", encoding="utf-8") as wf:
                json.dump(words, wf, ensure_ascii=False)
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
        words_path = os.path.join(AUDIO_DIR, f"{data['id']}.words.json")
        if os.path.exists(out_path):
            continue

        try:
            asyncio.run(synthesize(data["script"], out_path, words_path))
        except Exception as exc:  # noqa: BLE001
            print(f"[hata] {data['id']} seslendirilemedi, atlaniyor: {exc}")
            continue
        produced += 1
        print(f"Seslendirildi: {data['title']} -> {out_path}")

    print(f"{produced} yeni ses dosyasi uretildi -> {AUDIO_DIR}")


if __name__ == "__main__":
    run()
