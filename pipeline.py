"""
Tum boru hattini sirayla calistirir: haber cek -> senaryo yaz -> seslendir
-> video uret -> Telegram'dan haber ver.
"""
import fetch_news
import write_script
import tts
import render_video
import notify


def main():
    print("== 1/5 Haber fikirleri cekiliyor ==")
    fetch_news.fetch_all()

    print("== 2/5 Senaryolar yaziliyor ==")
    write_script.run()

    print("== 3/5 Seslendirme yapiliyor ==")
    tts.run()

    print("== 4/5 Videolar renderlaniyor ==")
    render_video.run()

    print("== 5/5 Bildirim gonderiliyor ==")
    notify.run()

    print("Pipeline tamamlandi.")


if __name__ == "__main__":
    main()
