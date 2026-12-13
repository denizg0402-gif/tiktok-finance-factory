"""
Zengin, yuksek-tutundurma (retention) odakli dikey TikTok videosu uretir.

Her videoda:
  - Hareketli arka plan (3 varyanttan biri, videoya gore secilir -> tekrar
    icerik algisini azaltir)
  - Ustte sabit KONU BASLIGI (hook) - izleyici ilk saniyede konuyu anlar
  - Kelime kelime, 2'serli, buyuk ve POP animasyonlu karaoke altyazi
  - Sonda "TAKİP ET" cagri karti (CTA) -> abone/begeni artisi
  - Ustte ilerleme cubugu, altta kayan borsa seridi, kose logosu
  - Ses: loudnorm ile netlestirme + (varsa) dusuk sesli arka plan muzigi
Sadece ffmpeg. GPU gerektirmez.
"""
import glob
import json
import os
import random
import subprocess

BASE_DIR = os.path.dirname(__file__)
AUDIO_DIR = os.path.join(BASE_DIR, "data", "audio")
SCRIPTS_DIR = os.path.join(BASE_DIR, "data", "scripts")
VIDEOS_DIR = os.path.join(BASE_DIR, "data", "videos")
TMP_DIR = os.path.join(BASE_DIR, "data", "tmp")
ASSETS_DIR = os.path.join(BASE_DIR, "assets")
FONTS_DIR = os.path.join(ASSETS_DIR, "fonts")
FONT_FILE = os.path.join(FONTS_DIR, "Poppins-Bold.ttf")
MUSIC_DIR = os.path.join(ASSETS_DIR, "music")
CONFIG_PATH = os.path.join(BASE_DIR, "config.json")

WIDTH, HEIGHT = 1080, 1920
TICKER = ("FİNANS   •   EKONOMİ   •   PİYASALAR   •   YATIRIM   •   BORSA   •   "
          "DÖVİZ   •   ALTIN   •   KRİPTO   •   ") * 3


def _bg_variants():
    v = sorted(glob.glob(os.path.join(ASSETS_DIR, "bg_loop_*.mp4")))
    return v or [os.path.join(ASSETS_DIR, "bg_loop.mp4")]


def _music_tracks():
    return sorted(glob.glob(os.path.join(MUSIC_DIR, "*.mp3")))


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
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", path],
        capture_output=True, text=True, check=True)
    return float(r.stdout.strip())


def _at(t: float) -> str:
    h = int(t // 3600); m = int((t % 3600) // 60); s = t % 60
    return "%d:%02d:%05.2f" % (h, m, s)


def _ass_escape(s: str) -> str:
    return (s.replace("\\", "/").replace("{", "(").replace("}", ")")
            .replace("\n", " ").strip())


def _clean_word(w: str) -> str:
    return w.replace("{", "(").replace("}", ")").replace("\\", "/").strip()


def _header() -> str:
    # 3 stil: Cap (altyazi), Badge (ust konu basligi), CTA (bitis karti)
    return (
        "[Script Info]\n"
        "ScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nWrapStyle: 2\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
        "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, "
        "ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, "
        "MarginL, MarginR, MarginV, Encoding\n"
        # Altyazi: buyuk, sari-vurgulu karaoke
        "Style: Cap,Poppins,104,&H0000FFFF,&H00FFFFFF,&H00000000,&H64000000,"
        "-1,0,0,0,100,100,0,0,1,8,3,5,80,80,0,1\n"
        # Konu basligi: ust, beyaz, kutulu
        "Style: Badge,Poppins,50,&H00FFFFFF,&H00FFFFFF,&H00000000,&HB4000000,"
        "-1,0,0,0,100,100,0,0,3,6,0,8,70,70,150,1\n"
        # CTA: alt-orta, parlak
        "Style: CTA,Poppins,72,&H0000F0FF,&H0000F0FF,&H00000000,&HAA000000,"
        "-1,0,0,0,100,100,0,0,3,8,2,2,80,80,330,1\n\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, "
        "Effect, Text\n"
    )


def _karaoke_lines(words):
    """2'serli kelime gruplari + pop-in animasyonu."""
    out = []
    i = 0
    pop = r"{\fad(90,50)\fscx72\fscy72\t(0,130,\fscx106\fscy106)\t(130,230,\fscx100\fscy100)}"
    while i < len(words):
        grp = [w for w in words[i:i + 2] if w.get("w", "").strip()]
        i += 2
        if not grp:
            continue
        start = grp[0]["start"]
        end = grp[-1]["start"] + max(0.25, grp[-1]["dur"])
        kara = "".join("{\\k%d}%s " % (int(round(w["dur"] * 100)),
                                       _clean_word(w["w"])) for w in grp).strip()
        out.append((start, end, pop + kara))
    return out


def _text_lines(script_text, duration):
    words = script_text.replace("\n", " ").split()
    groups = [words[i:i + 2] for i in range(0, len(words), 2)] or [["..."]]
    per = duration / len(groups)
    pop = r"{\fad(90,50)\fscx72\fscy72\t(0,130,\fscx106\fscy106)\t(130,230,\fscx100\fscy100)}"
    return [(k * per, k * per + per, pop + _clean_word(" ".join(g)))
            for k, g in enumerate(groups)]


def build_ass(words, script_text, duration, title, handle, out_path):
    lines = _karaoke_lines(words) if words else _text_lines(script_text, duration)
    badge = _ass_escape(title)
    if len(badge) > 70:
        badge = badge[:70].rsplit(" ", 1)[0] + "…"
    cta_text = "TAKİP ET\\N" + handle
    cta_start = max(0.0, duration - 2.3)
    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(_header())
        # ust konu basligi tum video boyunca
        fh.write("Dialogue: 0,%s,%s,Badge,,0,0,0,,%s\n" % (_at(0), _at(duration), badge))
        # altyazilar
        for st, en, tx in lines:
            fh.write("Dialogue: 1,%s,%s,Cap,,0,0,0,,%s\n" % (_at(st), _at(en), tx))
        # bitis CTA
        fh.write("Dialogue: 2,%s,%s,CTA,,0,0,0,,{\\fad(200,0)}%s\n"
                 % (_at(cta_start), _at(duration), cta_text))


def _video_filter(duration, ass_abspath, handle):
    return (
        f"[0:v]trim=duration={duration},setpts=PTS-STARTPTS,fps=30[bg];"
        f"[bg]drawbox=x=0:y=0:w='iw*t/{duration}':h=12:color=0x33E0FF@0.95:t=fill[pb];"
        f"[pb]drawbox=x=0:y=ih-150:w=iw:h=76:color=black@0.42:t=fill[tk];"
        f"[tk]drawtext=fontfile={FONT_FILE}:text='{TICKER}':fontsize=34:"
        f"fontcolor=0xBFE8FF:y=h-128:x='w-mod(t*170\\,36000)'[tk2];"
        f"[tk2]drawtext=fontfile={FONT_FILE}:text='{handle}':fontsize=36:"
        f"fontcolor=white@0.82:x=44:y=70:box=1:boxcolor=black@0.25:boxborderw=12[wm];"
        f"[wm]fade=t=in:st=0:d=0.4,fade=t=out:st={duration-0.4}:d=0.4,"
        f"format=yuv420p[fx];"
        f"[fx]subtitles={ass_abspath}:fontsdir={FONTS_DIR}[v]"
    )


def _audio_filter(duration, has_music):
    if has_music:
        return (
            "[1:a]loudnorm=I=-14:TP=-1.5:LRA=11,aresample=44100[voice];"
            f"[2:a]volume=0.10,afade=t=in:st=0:d=1,afade=t=out:st={duration-1.5}:d=1.5[bed];"
            "[voice][bed]amix=inputs=2:duration=first:dropout_transition=0,"
            "aresample=44100[a]"
        )
    return "[1:a]loudnorm=I=-14:TP=-1.5:LRA=11,aresample=44100[a]"


def render_one(script_id, script_text, audio_path, words, title, out_path):
    os.makedirs(TMP_DIR, exist_ok=True)
    duration = get_duration(audio_path)
    handle = get_handle()
    ass_path = os.path.join(TMP_DIR, f"{script_id}.ass")
    build_ass(words, script_text, duration, title, handle, ass_path)

    variants = _bg_variants()
    bg = variants[hash(script_id) % len(variants)]
    tracks = _music_tracks()
    music = random.choice(tracks) if tracks else None

    vf = _video_filter(duration, os.path.abspath(ass_path), handle)
    af = _audio_filter(duration, music is not None)
    filter_complex = vf + ";" + af

    cmd = ["ffmpeg", "-y", "-stream_loop", "-1", "-i", bg, "-i", audio_path]
    if music:
        cmd += ["-stream_loop", "-1", "-i", music]
    cmd += [
        "-filter_complex", filter_complex,
        "-map", "[v]", "-map", "[a]",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k",
        "-t", str(duration), os.path.abspath(out_path),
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
            render_one(script_id, data["script"], audio_path, words,
                       data.get("title", ""), out_path)
        except Exception as exc:  # noqa: BLE001
            print(f"[hata] {script_id} render edilemedi, atlaniyor: {exc}")
            continue
        produced += 1
        print(f"Video uretildi: {data.get('title','')[:50]} -> {out_path}")

    print(f"{produced} yeni video uretildi -> {VIDEOS_DIR}")


if __name__ == "__main__":
    run()
