"""
Tum boru hatti:
  1. Haber cek
  2. Senaryolari yaz (ucuz, hepsi)
  3. Bu calistirma icin islenecek senaryolari sec (en fazla MAX_PER_RUN, eskiden yeniye)
  4. Sadece secilenleri seslendir
  5. Sadece secilenleri renderla
  6. Baslik/hashtag listesi hazirla
  7. Yayinlanan ID'leri isaretle (bir daha uretilmesin)
  8. Kanal/rakip analizi (opsiyonel)
"""
import os

import fetch_news
import write_script
import tts
import render_video
import notify
import analyze_tiktok
import batch
import upload_tiktok
import fetch_broll


def main():
    print("== 1/8 Haber fikirleri cekiliyor ==")
    try:
        fetch_news.fetch_all()
    except Exception as exc:  # noqa: BLE001
        print(f"[uyari] Haber cekme basarisiz, var olan fikirlerle devam: {exc}")

    print("== 2/8 Senaryolar yaziliyor ==")
    write_script.run()

    print("== 3/8 Bu calistirmanin video grubu seciliyor ==")
    selected = batch.select_batch()
    if not selected:
        print("Islenecek yeni senaryo yok. Pipeline bitti.")
        return

    print("== Konuya ozel gercek goruntu (b-roll) indiriliyor (anahtar varsa) ==")
    try:
        fetch_broll.run(selected)
    except Exception as exc:  # noqa: BLE001
        print(f"[uyari] b-roll indirme basarisiz, uretilmis arka plana dusulecek: {exc}")

    print("== 4/8 Seslendirme yapiliyor ==")
    tts.run(selected)

    print("== 5/8 Videolar renderlaniyor ==")
    render_video.run(selected)

    print("== 6/8 Baslik/hashtag listesi hazirlaniyor ==")
    notify.run()

    print("== 7/8 Yayinlanan videolar isaretleniyor ==")
    # Yalnizca gercekten video dosyasi olusanlari published say.
    published_now = []
    for sid in selected:
        if os.path.exists(os.path.join(render_video.VIDEOS_DIR, f"{sid}.mp4")):
            published_now.append(sid)
    batch.mark_published(published_now)
    print(f"{len(published_now)} video published olarak isaretlendi.")

    print("== TikTok otomatik yukleme (kimlik bilgisi varsa) ==")
    try:
        upload_tiktok.run(published_now)
    except Exception as exc:  # noqa: BLE001
        print(f"[uyari] TikTok yukleme adimi basarisiz, pipeline etkilenmedi: {exc}")

    print("== 8/8 Kanal/rakip analizi (opsiyonel) ==")
    try:
        analyze_tiktok.run()
    except Exception as exc:  # noqa: BLE001
        print(f"[uyari] Analiz adimi basarisiz, video uretimini etkilemiyor: {exc}")

    print("Pipeline tamamlandi.")


if __name__ == "__main__":
    main()
