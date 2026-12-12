"""
Tum boru hattini sirayla calistirir: haber cek -> senaryo yaz -> seslendir
-> video uret -> Telegram'dan haber ver.
"""
import fetch_news
import write_script
import tts
import render_video
import notify
import analyze_tiktok


def main():
    print("== 1/6 Haber fikirleri cekiliyor ==")
    fetch_news.fetch_all()

    print("== 2/6 Senaryolar yaziliyor ==")
    write_script.run()

    print("== 3/6 Seslendirme yapiliyor ==")
    tts.run()

    print("== 4/6 Videolar renderlaniyor ==")
    render_video.run()

    print("== 5/6 Baslik/hashtag listesi hazirlaniyor ==")
    notify.run()

    print("== 6/6 Kanal/rakip analizi (opsiyonel, hata olursa pipeline durmaz) ==")
    try:
        analyze_tiktok.run()
    except Exception as exc:  # noqa: BLE001
        print(f"[uyari] Analiz adimi basarisiz oldu, video uretimini etkilemiyor: {exc}")

    print("Pipeline tamamlandi.")


if __name__ == "__main__":
    main()
