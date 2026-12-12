"""
Her senaryo icin zengin, "faceless finans" tarzinda dikey (1080x1920) TikTok
videosu uretir:
  - Hareketli arka plan dongusu (assets/bg_loop.mp4): parcaciklar + yukselen
    borsa grafigi + grid + vignette
  - Kelime kelime beliren (karaoke) altyazi - konusulan kelime sari renkte
    (kelime zamanlamalari tts.py'den data/audio/<id>.words.json)
  - Ustte ilerleme cubugu
  - Altta kayan borsa/finans seridi (ticker)
  - Kose logosu (@kullanici_adi)
Sadece ffmpeg kullanir (GPU gerektirmez). Kelime zamanlamasi yoksa duz
zaman-bolmeli altyaziya duser.
"""
import glob
import json
import os
import subprocess

BASE_DIR = os.path.dirname(__file__)
AUDIO_DIR = os.path.join(BASE_DIR, "data", "audio")
SCRIPTS_DIR = os.path.join(BASE_DIR, "data", "scripts")
VIDEOS_DIR = os.path.join(BASE_DIR, "data", "videos")
TMP_DIR = os.path.join(BASE_DIR, "data", "tmp")
ASSETS_DIR = os.path.join(BASE_DIR, "assets")
BG_LOOP = os.path.join(ASSETS_DIR, "bg_loop.mp4")
FONTS_DIR = os.path.join(ASSETS_DIR, "fonts")
FONT_FILE = os.path.join(FONTS_DIR, "Poppins-Bold.ttf")
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")

WIDTH, HEIGHT = 1080, 1920
TICKER = ("FİNANS   •   EKONOMİ   •   PİYASALAR   •   YATIRIM   •   BORSA   •   "
          "DÖVİZ   •   ALTIN   •   KRİPTO   •   ") * 3


def get_handle() -> str:
    handle = "@sirketsirlari"
    if os.path.exists(CONFIG_PATH):
        try:
            with open(CONFIG_PATH, "r", encoding="utf-8") as fh:
                cfg = json.load(fh)
            if cfg.get("my_username"):
                handle = "@" + cfg["my_username"].lstrip("@")
        except Exception:  # noqa: BLE001
            pass
    return handle


def get_duration(path: str) -> float:
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", path],
        capture_output=True, text=True, check=True,
    )
    return float(result.stdout.strip())


def _at(t: float) -> str:
    h = int(t // 3600); m = int((t % 3600) // 60); s = t % 60
    return "%d:%02d:%05.2f" % (h, m, s)


def _ass_header() -> str:
    # Fontsize 90 (PlayRes video ile ayni oldugu icin gercek piksel).
    # PrimaryColour = sari (konusulan/vurgulu), SecondaryColour = beyaz.
    return (
        "[Script Info]\n"
        "ScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nWrapStyle: 2\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
        "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, "
        "ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, "
        "MarginL, MarginR, MarginV, Encoding\n"
        "Style: Cap,Poppins,90,&H0000FFFF,&H00FFFFFF,&H00000000,&H64000000,"
        "-1,0,0,0,100,100,0,0,1,7,3,5,90,90,0,1\n\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, "
        "Effect, Text\n"
    )


def _clean_word(w: str) -> str:
    # ASS kontrol karakterlerini etkisizlestir
    return w.replace("{", "(").replace("}", ")").replace("\\", "/").strip()


def build_ass_karaoke(words: list, out_path: str):
    """Kelime zamanlamalarindan karaoke altyazi (3'erli satir) uretir."""
    lines = []
    i = 0
    while i < len(words):
        grp = [w for w in words[i:i + 3] if w.get("w", "").strip()]
        i += 3
        if not grp:
            continue
        start = grp[0]["start"]
        end = grp[-1]["start"] + max(0.2, grp[-1]["dur"])
        text = "".join("{\\k%d}%s " % (int(round(w["dur"] * 100)),
                                       _clean_word(w["w"])) for w in grp).strip()
        lines.append((start, end, text))

    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(_ass_header())
        for st, en, tx in lines:
            fh.write("Dialogue: 0,%s,%s,Cap,,0,0,0,,%s\n" % (_at(st), _at(en), tx))


def build_ass_from_text(script_text: str, duration: float, out_path: str):
    """Kelime zamanlamasi yoksa: metni 3'erli kelime gruplarina bolup zamana
    esit dagitir (vurgu yok, hepsi beyaz)."""
    words = script_text.replace("\n", " ").split()
    groups = [words[i:i + 3] for i in range(0, len(words), 3)] or [["..."]]
    per = duration / len(groups)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(_ass_header())
        for idx, g in enumerate(groups):
            st = idx * per
            en = st + per
            tx = _clean_word(" ".join(g))
            fh.write("Dialogue: 0,%s,%s,Cap,,0,0,0,,%s\n" % (_at(st), _at(en), tx))


def _build_filter(duration: float, ass_abspath: str, handle: str) -> str:
    return (
        f"[0:v]trim=duration={duration},setpts=PTS-STARTPTS[bg];"
        # ilerleme cubugu (ust)
        f"[bg]drawbox=x=0:y=0:w='iw*t/{duration}':h=12:color=0x33E0FF@0.95:"
        f"t=fill[pb];"
        # alt ticker seridi
        f"[pb]drawbox=x=0:y=ih-150:w=iw:h=76:color=black@0.42:t=fill[tk];"
        f"[tk]drawtext=fontfile={FONT_FILE}:text='{TICKER}':fontsize=34:"
        f"fontcolor=0xBFE8FF:y=h-128:x='w-mod(t*170\\,36000)'[tk2];"
        # kose logosu
        f"[tk2]drawtext=fontfile={FONT_FILE}:text='{handle}':fontsize=38:"
        f"fontcolor=white@0.82:x=44:y=70:box=1:boxcolor=black@0.25:"
        f"boxborderw=12[wm];"
        # giris/cikis fade
        f"[wm]fade=t=in:st=0:d=0.4:alpha=0,format=yuv420p[preass];"
        # altyazi (karaoke)
        f"[preass]subtitles={ass_abspath}:fontsdir={FONTS_DIR}[v]"
    )


def render_one(script_id, script_text, audio_path, words, out_path):
    os.makedirs(TMP_DIR, exist_ok=True)
    duration = get_duration(audio_path)
    ass_path = os.path.join(TMP_DIR, f"{script_id}.ass")

    if words:
        build_ass_karaoke(words, ass_path)
    else:
        build_ass_from_text(script_text, duration, ass_path)

    vf = _build_filter(duration, os.path.abspath(ass_path), get_handle())
    cmd = [
        "ffmpeg", "-y",
        "-stream_loop", "-1", "-i", BG_LOOP,
        "-i", audio_path,
        "-filter_complex", vf,
        "-map", "[v]", "-map", "1:a",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
        "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k",
        "-t", str(duration),
        os.path.abspath(out_path),
    ]
    subprocess.run(cmd, check=True)


def run(ids=None):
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
        words_path = os.path.join(AUDIO_DIR, f"{script_id}.words.json")
        out_path = os.path.join(VIDEOS_DIR, f"{script_id}.mp4")

        if os.path.exists(out_path) or not os.path.exists(script_path):
            continue

        with open(script_path, "r", encoding="utf-8") as fh:
            data = json.load(fh)

        words = []
        if os.path.exists(words_path):
            try:
                with open(words_path, "r", encoding="utf-8") as fh:
                    words = json.load(fh)
            except Exception:  # noqa: BLE001
                words = []

        try:
            render_one(script_id, data["script"], audio_path, words, out_path)
        except Exception as exc:  # noqa: BLE001
            print(f"[hata] {script_id} render edilemedi, atlaniyor: {exc}")
            continue
        produced += 1
        print(f"Video uretildi: {data['title']} -> {out_path}")

    print(f"{produced} yeni video uretildi -> {VIDEOS_DIR}")


if __name__ == "__main__":
    run()
