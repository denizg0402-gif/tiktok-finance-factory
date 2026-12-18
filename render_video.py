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
RED = "&H003B30FF"      # ASS BGR: kirmizi (haber kirmizisi)
INTRO = 1.6            # saniye - haber girisi (kisa: ilk saniye hook olsun)
OUTRO = 2.6            # saniye - kapanis ekrani (CTA)


def _header() -> str:
    return (
        "[Script Info]\n"
        "ScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\nWrapStyle: 0\n\n"
        "[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, "
        "OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, "
        "ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, "
        "MarginL, MarginR, MarginV, Encoding\n"
        # Altyazi: sari yazi, siyah opak kutu - ALT UCLUKTE (Alignment 2, MarginV
        # buyuk) + daha buyuk + golge => cok daha carpici/goze batar
        f"Style: Cap,Poppins,88,{YELLOW},&H00FFFFFF,&H00000000,&H00000000,"
        "-1,0,0,0,100,100,0.5,0,3,8,2,2,100,100,470,1\n"
        # Konu basligi: ust, beyaz, kutulu
        "Style: Badge,Poppins,48,&H00FFFFFF,&H00FFFFFF,&H00000000,&HB4000000,"
        "-1,0,0,0,100,100,0,0,3,6,0,8,70,70,240,1\n"
        # Intro: buyuk kanal adi (orta)
        "Style: IntroName,Poppins,86,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,"
        "-1,0,0,0,100,100,0,0,1,4,2,5,80,80,0,1\n"
        # Intro manseti (hook) - ortada, sarili okunur, uzunsa alt satira kayar
        "Style: IntroHead,Poppins,70,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,"
        "-1,0,0,0,100,100,0,0,1,5,2,5,120,120,0,1\n"
        # Intro/Outro kirmizi etiket
        f"Style: Tag,Poppins,58,&H00FFFFFF,&H00FFFFFF,{RED},{RED},"
        "-1,0,0,0,100,100,0,0,3,16,0,5,80,80,0,1\n"
        # Outro CTA satirlari (kirmizi kutu)
        f"Style: Outro,Poppins,60,&H00FFFFFF,&H00FFFFFF,{RED},{RED},"
        "-1,0,0,0,100,100,0,0,3,14,0,5,80,80,0,1\n\n"
        "[Events]\n"
        "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, "
        "Effect, Text\n"
    )


def tr_upper(s):
    """Turkce-guvenli buyuk harf (i->İ, ı->I). Altyazi daha vurucu/haber gibi."""
    return s.replace("i", "İ").replace("ı", "I").upper()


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
                                       tr_upper(_clean_word(w["w"]))) for w in grp).strip()
        out.append((start, end, kara))
    return out


def _text_lines(script_text, duration):
    words = script_text.replace("\n", " ").split()
    groups = [words[i:i + 3] for i in range(0, len(words), 3)] or [["..."]]
    per = duration / len(groups)
    return [(k * per, (k + 1) * per, tr_upper(_clean_word(" ".join(g))))
            for k, g in enumerate(groups)]


def build_ass(words, script_text, narr_dur, title, handle, out_path, red_tag="GÜNDEM"):
    """Yapi: [INTRO] + [anlatim] + [OUTRO]. Altyazi/baslik INTRO kadar otelenir."""
    lines = _karaoke_lines(words, narr_dur) if words else _text_lines(script_text, narr_dur)
    badge = _ass_escape(title)
    if len(badge) > 70:
        badge = badge[:70].rsplit(" ", 1)[0] + "…"
    total = INTRO + narr_dur + OUTRO
    narr_start = INTRO
    narr_end = INTRO + narr_dur

    with open(out_path, "w", encoding="utf-8") as fh:
        fh.write(_header())

        # --- GIRIS (intro): ilk saniye MANSETI (hook) gosterir -> izleyici
        #     daha ilk anda konuyu gorur, kaydirmaz ---
        fh.write("Dialogue: 3,%s,%s,Tag,,0,0,0,,{\\fad(120,100)\\pos(540,560)}SON DAKİKA\n"
                 % (_at(0.08), _at(INTRO - 0.05)))
        fh.write("Dialogue: 3,%s,%s,IntroHead,,0,0,0,,{\\fad(160,100)\\pos(540,920)}%s\n"
                 % (_at(0.12), _at(INTRO), badge))
        fh.write("Dialogue: 3,%s,%s,IntroName,,0,0,0,,{\\fad(220,100)\\fscx70\\fscy70\\pos(540,1230)}%s\n"
                 % (_at(0.25), _at(INTRO), handle))

        # --- konu basligi (anlatim boyunca) ---
        fh.write("Dialogue: 0,%s,%s,Badge,,0,0,0,,%s\n"
                 % (_at(narr_start), _at(narr_end), badge))
        # --- altyazilar (INTRO kadar otelenmis) + her satirda POP animasyonu ---
        pop = "{\\fad(60,0)\\t(0,110,\\fscx107\\fscy107)\\t(110,210,\\fscx100\\fscy100)}"
        for st, en, tx in lines:
            fh.write("Dialogue: 1,%s,%s,Cap,,0,0,0,,%s%s\n"
                     % (_at(st + narr_start), _at(en + narr_start), pop, tx))

        # --- KAPANIS (outro ekrani) ---
        oc = narr_end
        fh.write("Dialogue: 3,%s,%s,IntroName,,0,0,0,,{\\fad(250,0)\\pos(540,780)}%s\n"
                 % (_at(oc), _at(total), handle))
        fh.write("Dialogue: 3,%s,%s,Outro,,0,0,0,,{\\fad(300,0)\\pos(540,980)}TAKİP ET\n"
                 % (_at(oc + 0.15), _at(total)))
        fh.write("Dialogue: 3,%s,%s,Outro,,0,0,0,,{\\fad(400,0)\\pos(540,1120)}BEĞEN  •  YORUM YAP\n"
                 % (_at(oc + 0.3), _at(total)))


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


def _overlay_filter(total, intro, narr_end, ass_abspath, handle, red_tag):
    # Intro ve outro sirasinda ekrani karart (kartlar one ciksin, haber girisi/kapanisi)
    return (
        f"[bg]drawbox=x=0:y=0:w=iw:h=ih:color=black@0.62:t=fill:"
        f"enable='lt(t,{intro})'[d1];"
        f"[d1]drawbox=x=0:y=0:w=iw:h=ih:color=black@0.62:t=fill:"
        f"enable='gt(t,{narr_end})'[d2];"
        # ilerleme cubugu (tum video)
        f"[d2]drawbox=x=0:y=0:w='iw*t/{total}':h=12:color=0xFF3B30@0.95:t=fill[pb];"
        # alt ticker seridi (anlatim boyunca)
        f"[pb]drawbox=x=0:y=ih-150:w=iw:h=76:color=black@0.45:t=fill:"
        f"enable='between(t,{intro},{narr_end})'[tk];"
        f"[tk]drawtext=fontfile={FONT_FILE}:text='{TICKER}':fontsize=34:"
        f"fontcolor=white:y=h-128:x='w-mod(t*170\\,36000)':"
        f"enable='between(t,{intro},{narr_end})'[tk2];"
        # kose logosu (tum video)
        f"[tk2]drawtext=fontfile={FONT_FILE}:text='{handle}':fontsize=36:"
        f"fontcolor=white@0.85:x=44:y=66:box=1:boxcolor=black@0.30:boxborderw=12:"
        f"enable='between(t,{intro},{narr_end})'[wm];"
        # kirmizi kategori etiketi (anlatim boyunca)
        f"[wm]drawtext=fontfile={FONT_FILE}:text='{red_tag}':fontsize=42:"
        f"fontcolor=white:x=44:y=130:box=1:boxcolor=0xFF3B30:boxborderw=16:"
        f"enable='between(t,{intro},{narr_end})'[rt];"
        # hafif keskinlestirme + vignette (kenarlar kararir -> yazi one cikar)
        f"[rt]unsharp=3:3:0.5:3:3:0.0,vignette=PI/4.6,format=yuv420p[fx];"
        f"[fx]subtitles={ass_abspath}:fontsdir={FONTS_DIR}[v]"
    )


def _audio_filter(total, intro, has_music):
    """Profesyonel ses zinciri:
    - Ses INTRO kadar geciktirilir (giris muzikle acilsin).
    - Voice: gurultu temizligi (highpass) + sicaklik (180Hz) + netlik/presence
      (2700Hz) + 'hava' (10kHz high-shelf) + de-ess (6800Hz dip) + kompresyon.
    - Muzik: SIDECHAIN DUCKING -> konusurken otomatik kisilir, sessizde yukselir
      (profesyonel haber altyapisi hissi).
    - Final miks TikTok hedefi -14 LUFS'a normalize edilir.
    """
    ims = int(intro * 1000)
    voice_fx = (
        f"adelay={ims}:all=1,"
        "highpass=f=85,"
        "equalizer=f=180:t=q:w=1:g=2,"       # sicaklik
        "equalizer=f=2700:t=q:w=2:g=3,"      # presence (netlik/anlasilirlik)
        "equalizer=f=6800:t=q:w=3:g=-3,"     # de-ess (tiz 's' yumusat)
        "treble=g=2:f=10000,"                # 'hava'/parlaklik
        "acompressor=threshold=-18dB:ratio=3:attack=5:release=120,"
        "apad,aresample=44100"
    )
    if has_music:
        return (
            f"[1:a]{voice_fx},asplit=2[vmix][vkey];"
            f"[2:a]highpass=f=150,lowpass=f=12000,volume=0.20,"
            f"afade=t=in:st=0:d={min(1.2, intro)},afade=t=out:st={total-2.0}:d=2.0[bed];"
            # muzigi sesin anahtariyla duck et (konusurken dus, sessizde yuksel)
            f"[bed][vkey]sidechaincompress=threshold=0.03:ratio=8:attack=15:"
            f"release=320:makeup=2[bedduck];"
            "[vmix][bedduck]amix=inputs=2:duration=longest:dropout_transition=0:weights=1 1,"
            "loudnorm=I=-14:TP=-1.5:LRA=11,aresample=44100[a]"
        )
    return f"[1:a]{voice_fx},loudnorm=I=-14:TP=-1.5:LRA=11,aresample=44100[a]"


def render_one(script_id, script_text, audio_path, words, title, out_path,
               red_tag="GÜNDEM"):
    os.makedirs(TMP_DIR, exist_ok=True)
    narr = get_duration(audio_path)          # anlatim suresi
    total = INTRO + narr + OUTRO             # intro + anlatim + outro
    narr_end = INTRO + narr
    handle = get_handle()
    rnd = random.Random(script_id)  # her videoya ozgu ama sabit cesitlilik

    ass_path = os.path.join(TMP_DIR, f"{script_id}.ass")
    build_ass(words, script_text, narr, title, handle, ass_path, red_tag)

    # Kaynak: bu videoya ozel (konuya eslesen) b-roll varsa onu, yoksa uretilmis
    broll = _broll_clips(script_id)
    use_broll = len(broll) >= 1
    sources = broll if use_broll else _bg_variants()

    xfade_d = 0.6
    # Daha cok sahne = daha cok gorsel degisim (her ~4 sn'de yeni sahne). Arastirma:
    # sik sahne degisimi izlenme/tamamlanma oranini artirir.
    n_scenes = max(1, min(8, round(total / 4)))
    # kaynak az ise en fazla 2 kat tekrar kullan (karistirilmis sira -> ard arda ayni gelmez)
    n_scenes = min(n_scenes, max(1, 2 * len(sources)))
    scene_len = round((total + xfade_d * (n_scenes - 1)) / n_scenes, 3)

    # Sahneler icin kaynaklari karistir; yetmezse yeniden karistirip ekle
    # (ard arda ayni klip gelmesin diye her dongude yeni sira)
    order = sources[:]
    rnd.shuffle(order)
    while len(order) < n_scenes:
        extra = sources[:]
        rnd.shuffle(extra)
        if extra and order and extra[0] == order[-1] and len(extra) > 1:
            extra[0], extra[1] = extra[1], extra[0]
        order += extra
    scenes = order[:n_scenes]

    tracks = _music_tracks()
    music = rnd.choice(tracks) if tracks else None

    bg_filter = _scene_bg_filter(n_scenes, scene_len, xfade_d, rnd, is_broll=use_broll)
    overlay = _overlay_filter(total, INTRO, narr_end, os.path.abspath(ass_path),
                              handle, red_tag)
    af = _audio_filter(total, INTRO, music is not None)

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
        "-t", str(total), os.path.abspath(out_path),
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
