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
import math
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


BROLL_DIR = os.path.join(BASE_DIR, "data", "broll")


def _bg_variants():
    v = sorted(glob.glob(os.path.join(ASSETS_DIR, "bg_loop_*.mp4")))
    return v or [os.path.join(ASSETS_DIR, "bg_loop.mp4")]


def _broll_clips(script_id=None):
    if script_id:
        clips = sorted(glob.glob(os.path.join(BROLL_DIR, script_id, "*.mp4")))
        if clips:
            return clips
    # geriye donuk: duz havuz
    return sorted(glob.glob(os.path.join(BROLL_DIR, "*.mp4")))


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


YELLOW = "&H0000FFFF"   # ASS BGR: sari


def _header() -> str:
    # Cap: sari yazi + SIYAH KUTU (BorderStyle=3), konusulan kelime vurgulu.
    # Badge: ust konu basligi. CTA: bitis karti.
    return (
        "[Script Info]\n"
        "ScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nWrapStyle: 0\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
        "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, "
        "ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, "
        "MarginL, MarginR, MarginV, Encoding\n"
        # Altyazi: sari yazi, siyah opak kutu (BorderStyle=3, OutlineColour=siyah)
        f"Style: Cap,Poppins,82,{YELLOW},&H00FFFFFF,&H00000000,&H00000000,"
        "-1,0,0,0,100,100,0,0,3,6,0,5,110,110,0,1\n"
        # Konu basligi: ust, beyaz, kutulu
        "Style: Badge,Poppins,48,&H00FFFFFF,&H00FFFFFF,&H00000000,&HB4000000,"
        "-1,0,0,0,100,100,0,0,3,6,0,8,70,70,240,1\n"
        # CTA: alt-orta, sari kutulu
        f"Style: CTA,Poppins,72,{YELLOW},{YELLOW},&H00000000,&HAA000000,"
        "-1,0,0,0,100,100,0,0,3,10,2,2,80,80,330,1\n\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, "
        "Effect, Text\n"
    )


def _karaoke_lines(words, duration):
    """3'erli kelime gruplari, BOSLUKSUZ zamanlama (tam senkron): her satir bir
    sonraki satir baslayana kadar ekranda kalir, konusulan kelime vurgulanir."""
    groups = []
    i = 0
    while i < len(words):
        grp = [w for w in words[i:i + 2] if w.get("w", "").strip()]
        i += 2
        if grp:
            groups.append(grp)
    out = []
    for j, grp in enumerate(groups):
        start = grp[0]["start"]
        # bitis = bir sonraki grubun baslangici (bosluk birakma -> goz takip etsin)
        if j + 1 < len(groups):
            end = groups[j + 1][0]["start"]
        else:
            end = grp[-1]["start"] + max(0.3, grp[-1]["dur"])
        end = max(end, start + 0.2)
        kara = "".join("{\\k%d}%s " % (int(round(max(0.05, w["dur"]) * 100)),
                                       _clean_word(w["w"])) for w in grp).strip()
        out.append((start, end, kara))
    return out


def _text_lines(script_text, duration):
    words = script_text.replace("\n", " ").split()
    groups = [words[i:i + 3] for i in range(0, len(words), 3)] or [["..."]]
    per = duration / len(groups)
    return [(k * per, (k + 1) * per, _clean_word(" ".join(g)))
            for k, g in enumerate(groups)]


def build_ass(words, script_text, duration, title, handle, out_path):
    lines = _karaoke_lines(words, duration) if words else _text_lines(script_text, duration)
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


TRANSITIONS = ["fade", "slideup", "slideleft", "wipeup", "circleopen",
               "dissolve", "smoothup", "slideright"]


def _scene_bg_filter(n_scenes, scene_len, xfade_d, rnd, is_broll=False):
    """Birden fazla arka plan sahnesini gecislerle birlestirir -> [bg].
    is_broll=True ise gercek stok goruntu (kapla+karart), degilse uretilmis
    arka plan (pan hareketiyle)."""
    parts = []
    for i in range(n_scenes):
        if is_broll:
            # gercek goruntu: 1080x1920'ye kapla, kirp, metin okunsun diye karart
            parts.append(
                f"[{i}:v]trim=duration={scene_len},setpts=PTS-STARTPTS,fps=30,"
                f"scale=1080:1920:force_original_aspect_ratio=increase,"
                f"crop=1080:1920,eq=brightness=-0.06:contrast=1.05:saturation=1.08,"
                f"drawbox=x=0:y=0:w=iw:h=ih:color=black@0.34:t=fill[s{i}]"
            )
        else:
            px = rnd.uniform(0, 6.28)
            py = rnd.uniform(0, 6.28)
            parts.append(
                f"[{i}:v]trim=duration={scene_len},setpts=PTS-STARTPTS,fps=30,"
                f"scale=1188:2112,"
                f"crop=1080:1920:x='(in_w-1080)/2+42*sin(t/3+{px:.2f})':"
                f"y='(in_h-1920)/2+54*cos(t/4+{py:.2f})'[s{i}]"
            )
    # xfade zinciri
    prev = "s0"
    for i in range(1, n_scenes):
        tr = rnd.choice(TRANSITIONS)
        off = round(i * (scene_len - xfade_d), 3)
        out = "bg" if i == n_scenes - 1 else f"x{i}"
        parts.append(f"[{prev}][s{i}]xfade=transition={tr}:duration={xfade_d}:"
                     f"offset={off}[{out}]")
        prev = out
    if n_scenes == 1:
        parts.append("[s0]null[bg]")
    return ";".join(parts)


def _overlay_filter(duration, ass_abspath, handle, red_tag):
    return (
        f"[bg]drawbox=x=0:y=0:w='iw*t/{duration}':h=12:color=0xFF3B30@0.95:t=fill[pb];"
        f"[pb]drawbox=x=0:y=ih-150:w=iw:h=76:color=black@0.45:t=fill[tk];"
        f"[tk]drawtext=fontfile={FONT_FILE}:text='{TICKER}':fontsize=34:"
        f"fontcolor=white:y=h-128:x='w-mod(t*170\\,36000)'[tk2];"
        # kose logosu
        f"[tk2]drawtext=fontfile={FONT_FILE}:text='{handle}':fontsize=36:"
        f"fontcolor=white@0.85:x=44:y=66:box=1:boxcolor=black@0.30:boxborderw=12[wm];"
        # kirmizi haber kategori etiketi (haber kanali gorunumu)
        f"[wm]drawtext=fontfile={FONT_FILE}:text='{red_tag}':fontsize=42:"
        f"fontcolor=white:x=44:y=130:box=1:boxcolor=0xFF3B30:boxborderw=16[rt];"
        f"[rt]fade=t=in:st=0:d=0.4,fade=t=out:st={duration-0.4}:d=0.4,"
        f"format=yuv420p[fx];"
        f"[fx]subtitles={ass_abspath}:fontsdir={FONTS_DIR}[v]"
    )


def _audio_filter(duration, has_music):
    # Sesi dolgunlastir: dusuk-orta sicaklik (180Hz) + varlik/presence (3kHz)
    # + kompresyon (tokluk/puls) + daha yuksek loudnorm.
    voice_fx = (
        "loudnorm=I=-13:TP=-1.0:LRA=10,"
        "equalizer=f=180:t=q:w=1:g=3,equalizer=f=3000:t=q:w=2:g=3,"
        "acompressor=threshold=-18dB:ratio=3:attack=5:release=120,"
        "aresample=44100"
    )
    if has_music:
        return (
            f"[1:a]{voice_fx}[voice];"
            f"[2:a]highpass=f=160,volume=0.06,afade=t=in:st=0:d=1.5,"
            f"afade=t=out:st={duration-1.8}:d=1.8[bed];"
            "[voice][bed]amix=inputs=2:duration=first:dropout_transition=0:weights=1 0.5,"
            "aresample=44100[a]"
        )
    return f"[1:a]{voice_fx}[a]"


def render_one(script_id, script_text, audio_path, words, title, out_path,
               red_tag="GÜNDEM"):
    os.makedirs(TMP_DIR, exist_ok=True)
    duration = get_duration(audio_path)
    handle = get_handle()
    rnd = random.Random(script_id)  # her videoya ozgu ama sabit cesitlilik

    ass_path = os.path.join(TMP_DIR, f"{script_id}.ass")
    build_ass(words, script_text, duration, title, handle, ass_path)

    # Kaynak: bu videoya ozel (konuya eslesen) b-roll varsa onu, yoksa uretilmis
    broll = _broll_clips(script_id)
    use_broll = len(broll) >= 1
    sources = broll if use_broll else _bg_variants()

    xfade_d = 0.7
    # Daha cok sahne = daha cok gorsel degisim (her ~6 sn'de yeni sahne)
    n_scenes = max(1, min(6, round(duration / 6)))
    n_scenes = min(n_scenes, max(1, len(sources)))
    scene_len = round((duration + xfade_d * (n_scenes - 1)) / n_scenes, 3)

    # Sahneler icin kaynaklari karistir (her video farkli sira/gorsel)
    order = sources[:]
    rnd.shuffle(order)
    scenes = [order[i % len(order)] for i in range(n_scenes)]

    tracks = _music_tracks()
    music = rnd.choice(tracks) if tracks else None

    bg_filter = _scene_bg_filter(n_scenes, scene_len, xfade_d, rnd, is_broll=use_broll)
    overlay = _overlay_filter(duration, os.path.abspath(ass_path), handle, red_tag)
    af = _audio_filter(duration, music is not None)
    filter_complex = bg_filter + ";" + overlay + ";" + af

    cmd = ["ffmpeg", "-y"]
    for sc in scenes:
        cmd += ["-stream_loop", "-1", "-i", sc]
    cmd += ["-i", audio_path]           # ses = index n_scenes
    if music:
        cmd += ["-stream_loop", "-1", "-i", music]  # muzik = index n_scenes+1
    # ses/muzik filtre indekslerini ayarla
    af2 = af.replace("[1:a]", f"[{n_scenes}:a]").replace("[2:a]", f"[{n_scenes+1}:a]")
    filter_complex = bg_filter + ";" + overlay + ";" + af2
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
                       data.get("title", ""), out_path,
                       red_tag=data.get("red_tag", "GÜNDEM"))
        except Exception as exc:  # noqa: BLE001
            print(f"[hata] {script_id} render edilemedi, atlaniyor: {exc}")
            continue
        produced += 1
        print(f"Video uretildi: {data.get('title','')[:50]} -> {out_path}")

    print(f"{produced} yeni video uretildi -> {VIDEOS_DIR}")


if __name__ == "__main__":
    run()
