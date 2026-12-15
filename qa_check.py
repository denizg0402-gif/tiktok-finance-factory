"""
Kalite denetim (QA) katmani - otomasyonun "inceleyen" katmani.

Iki asamada calisir:
  1. b-roll sonrasi  : her video konuya eslesti mi, yeterli klip indi mi?
  2. render sonrasi  : uretilen mp4 saglam mi? (oynatilabilir pix_fmt,
     ses var mi, sure beklenenle tutuyor mu, boyut makul mu)

Testi gecemeyen video SILINIR -> o calistirmada yayinlanmaz, published
isaretlenmez, bir sonraki calistirmada yeniden denenir. Boylece kanala
sadece saglam ve konuya uygun videolar cikar (tamamlanma orani yuksek kalir).

Sadece ffprobe kullanir; ekstra bagimlilik yok.
"""
import glob
import json
import os
import subprocess

import render_video

BASE_DIR = os.path.dirname(__file__)
AUDIO_DIR = os.path.join(BASE_DIR, "data", "audio")
SCRIPTS_DIR = os.path.join(BASE_DIR, "data", "scripts")
VIDEOS_DIR = os.path.join(BASE_DIR, "data", "videos")
BROLL_DIR = os.path.join(BASE_DIR, "data", "broll")
REPORT_PATH = os.path.join(BASE_DIR, "data", "qa_report.json")

MIN_BYTES = 200_000       # 200 KB alti bozuk say
DUR_TOLERANCE = 2.0       # beklenen sureden +-2 sn sapma kabul


def _probe(path):
    """mp4 akis bilgisini json dondurur (yoksa None)."""
    try:
        r = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries",
             "format=duration:stream=codec_type,pix_fmt",
             "-of", "json", path],
            capture_output=True, text=True, check=True)
        return json.loads(r.stdout)
    except Exception:  # noqa: BLE001
        return None


def _expected_total(script_id):
    """Ses suresine gore beklenen toplam video suresi (intro+anlatim+outro)."""
    ap = os.path.join(AUDIO_DIR, f"{script_id}.mp3")
    if not os.path.exists(ap):
        return None
    try:
        narr = render_video.get_duration(ap)
    except Exception:  # noqa: BLE001
        return None
    return render_video.INTRO + narr + render_video.OUTRO


def validate_video(path, expected_total=None):
    """Tek videoyu denetler. Donus: (ok: bool, sorunlar: list[str])."""
    problems = []
    if not os.path.exists(path):
        return False, ["dosya yok"]
    if os.path.getsize(path) < MIN_BYTES:
        problems.append("dosya cok kucuk (bozuk olabilir)")
    info = _probe(path)
    if not info:
        return False, problems + ["ffprobe okuyamadi (bozuk)"]

    streams = info.get("streams", [])
    vids = [s for s in streams if s.get("codec_type") == "video"]
    auds = [s for s in streams if s.get("codec_type") == "audio"]
    if not vids:
        problems.append("video akisi yok")
    else:
        pf = vids[0].get("pix_fmt")
        if pf != "yuv420p":
            problems.append(f"pix_fmt={pf} (yuv420p degil -> bazi cihazlarda oynamaz)")
    if not auds:
        problems.append("ses akisi yok")

    try:
        dur = float(info.get("format", {}).get("duration", 0))
    except (TypeError, ValueError):
        dur = 0
    if dur <= 1:
        problems.append("sure ~0 (bozuk)")
    elif expected_total and abs(dur - expected_total) > DUR_TOLERANCE:
        problems.append(f"sure {dur:.1f}s, beklenen ~{expected_total:.1f}s "
                        "(ses/video uyumsuz, CTA kesilmis olabilir)")

    return (len(problems) == 0), problems


def check_broll(ids):
    """Render ONCESI: hangi videolar konuya esledi, kac klip indi? Rapor dondurur."""
    rows = []
    for vid in ids:
        clips = glob.glob(os.path.join(BROLL_DIR, vid, "*.mp4"))
        rows.append({"id": vid, "klip": len(clips)})
    az = [r for r in rows if r["klip"] < 2]
    if az:
        print(f"[QA] b-roll az olan {len(az)} video (render yine de uretilmis "
              "arka planla devam eder).")
    return rows


def run(ids):
    """Render SONRASI denetim. Testi gecemeyen mp4'leri siler.
    Donus: saglam (yayinlanabilir) id listesi."""
    good, bad = [], []
    for sid in ids:
        out_path = os.path.join(VIDEOS_DIR, f"{sid}.mp4")
        if not os.path.exists(out_path):
            continue  # zaten uretilememis; published sayilmaz
        ok, problems = validate_video(out_path, _expected_total(sid))
        if ok:
            good.append(sid)
        else:
            bad.append({"id": sid, "sorunlar": problems})
            try:
                os.remove(out_path)   # bozuk video kanala CIKMASIN
            except OSError:
                pass
            print(f"[QA] ELENDI {sid}: {'; '.join(problems)}")

    report = {"saglam": len(good), "elenen": len(bad), "detay": bad}
    try:
        os.makedirs(os.path.dirname(REPORT_PATH), exist_ok=True)
        with open(REPORT_PATH, "w", encoding="utf-8") as fh:
            json.dump(report, fh, ensure_ascii=False, indent=2)
    except OSError:
        pass
    print(f"[QA] Denetim bitti: {len(good)} saglam, {len(bad)} elendi.")
    return good


if __name__ == "__main__":
    import sys
    run(sys.argv[1:])
