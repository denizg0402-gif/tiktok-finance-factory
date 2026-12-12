"""
Ses + otomatik senkronize altyazi + basit degrade arka plan birlestirip
dikey (1080x1920) TikTok videosu uretir. Sadece ffmpeg kullanir (hafif,
zayif donanimda da calisir), stok video/moviepy gerektirmez.
"""
import glob
import json
import os
import subprocess

AUDIO_DIR = os.path.join(os.path.dirname(__file__), "data", "audio")
SCRIPTS_DIR = os.path.join(os.path.dirname(__file__), "data", "scripts")
VIDEOS_DIR = os.path.join(os.path.dirname(__file__), "data", "videos")
TMP_DIR = os.path.join(os.path.dirname(__file__), "data", "tmp")

WIDTH, HEIGHT = 1080, 1920


def get_duration(path: str) -> float:
    result = subprocess.run(
        [
            "ffprobe", "-v", "error", "-show_entries", "format=duration",
            "-of", "default=noprint_wrappers=1:nokey=1", path,
        ],
        capture_output=True, text=True, check=True,
    )
    return float(result.stdout.strip())


def format_srt_time(seconds: float) -> str:
    ms = int(round(seconds * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def build_srt(script_text: str, duration: float, out_path: str):
    words = script_text.replace("\n", " ").split()
    chunk_size = 6
    chunks = [" ".join(words[i:i + chunk_size]) for i in range(0, len(words), chunk_size)]
    if not chunks:
        chunks = [script_text]

    per_chunk = duration / len(chunks)
    lines = []
    for i, chunk in enumerate(chunks):
        start = i * per_chunk
        end = start + per_chunk
        lines.append(str(i + 1))
        lines.append(f"{format_srt_time(start)} --> {format_srt_time(end)}")
        lines.append(chunk)
        lines.append("")

    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines))


def render_one(script_id: str, script_text: str, audio_path: str, out_path: str):
    os.makedirs(TMP_DIR, exist_ok=True)
    duration = get_duration(audio_path)
    srt_path = os.path.join(TMP_DIR, f"{script_id}.srt")
    build_srt(script_text, duration, srt_path)

    # Subtitles filtresi dosya yolundaki ozel karakterlerden etkilenebildigi
    # icin ffmpeg calisma dizinini tmp'ye alip goreli yol veriyoruz.
    srt_rel = os.path.basename(srt_path)

    # Hafif hareketli degrade arka plan: iki renk arasinda yavasca kayan bir
    # gradyan, ffmpeg'in gradients kaynagiyla (ekstra dosya/stok video gerekmez).
    bg = (
        f"gradients=s={WIDTH}x{HEIGHT}:d={duration}:rate=30:"
        "c0=0x0b1f3a:c1=0x14325c:x0=0:y0=0:x1={}:y1={}".format(WIDTH, HEIGHT)
    )
    # FontSize=14: ASS script birimindedir (1920'ye olceklenince ~90px), uzun
    # Turkce kelimeler satira sigar ve ekrandan tasmaz. Alignment=5 = ortali.
    subtitle_style = (
        "FontName=Arial,FontSize=14,Bold=1,PrimaryColour=&H00FFFFFF,"
        "OutlineColour=&H00000000,BackColour=&H99000000,BorderStyle=3,"
        "Outline=6,Shadow=0,Alignment=5,MarginL=60,MarginR=60"
    )

    cmd = [
        "ffmpeg", "-y",
        "-f", "lavfi", "-i", bg,
        "-i", audio_path,
        "-vf", (
            f"subtitles={srt_rel}:force_style='{subtitle_style}',"
            "fade=t=in:st=0:d=0.5,format=yuv420p"
        ),
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        # yuv420p: Android galeri oynaticilari ve TikTok yalnizca bunu oynatir.
        # Olmadan 'gradients' kaynagi yuv444p uretir ve video hicbir yerde acilmaz.
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k",
        "-shortest",
        os.path.abspath(out_path),
    ]
    try:
        subprocess.run(cmd, cwd=TMP_DIR, check=True)
    except subprocess.CalledProcessError:
        # 'gradients' kaynagi her ffmpeg surumunde olmayabilir; duz renge dus.
        print("[uyari] Hareketli gradyan basarisiz, duz renge geciliyor")
        fallback_bg = f"color=c=0x0b1f3a:s={WIDTH}x{HEIGHT}:d={duration}"
        cmd[cmd.index(bg)] = fallback_bg
        subprocess.run(cmd, cwd=TMP_DIR, check=True)


def run(ids=None):
    """ids verilirse yalnizca o videolar uretilir, yoksa tum sesler islenir."""
    os.makedirs(VIDEOS_DIR, exist_ok=True)

    if ids is None:
        audio_files = sorted(glob.glob(os.path.join(AUDIO_DIR, "*.mp3")))
    else:
        audio_files = [os.path.join(AUDIO_DIR, f"{sid}.mp3") for sid in ids]

    produced = 0
    for audio_path in audio_files:
        if not os.path.exists(audio_path):
            continue
        script_id = os.path.splitext(os.path.basename(audio_path))[0]
        script_path = os.path.join(SCRIPTS_DIR, f"{script_id}.json")
        out_path = os.path.join(VIDEOS_DIR, f"{script_id}.mp4")

        if os.path.exists(out_path) or not os.path.exists(script_path):
            continue

        with open(script_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)

        try:
            render_one(script_id, data["script"], audio_path, out_path)
        except Exception as exc:  # noqa: BLE001
            print(f"[hata] {script_id} render edilemedi, atlaniyor: {exc}")
            continue
        produced += 1
        print(f"Video uretildi: {data['title']} -> {out_path}")

    print(f"{produced} yeni video uretildi -> {VIDEOS_DIR}")


if __name__ == "__main__":
    run()
