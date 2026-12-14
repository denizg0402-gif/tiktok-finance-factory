"""
Bu calistirmada islenecek senaryolari secer.

Mantik:
- data/published.json, daha once video yapilip yayinlanan senaryo ID'lerini tutar.
- Henuz yayinlanmamis senaryolar arasindan, en eskiden yeniye dogru,
  en fazla MAX_PER_RUN tanesi secilir.
- Boylece her calistirma yalnizca birkac YENI video uretir; eskiler
  tekrar tekrar uretilmez (verimlilik) ve gunluk video sayisi kontrol altinda kalir.
"""
import glob
import json
import os

SCRIPTS_DIR = os.path.join(os.path.dirname(__file__), "data", "scripts")
PUBLISHED_PATH = os.path.join(os.path.dirname(__file__), "data", "published.json")

# Her calistirmada en fazla kac yeni video uretilsin.
# Workflow gunde 1 kez calisirsa bu, gunluk video sayisidir.
MAX_PER_RUN = 15


def load_published() -> set:
    if os.path.exists(PUBLISHED_PATH):
        try:
            with open(PUBLISHED_PATH, "r", encoding="utf-8") as fh:
                return set(json.load(fh))
        except (json.JSONDecodeError, ValueError):
            return set()
    return set()


def save_published(published: set):
    os.makedirs(os.path.dirname(PUBLISHED_PATH), exist_ok=True)
    with open(PUBLISHED_PATH, "w", encoding="utf-8") as fh:
        json.dump(sorted(published), fh, ensure_ascii=False, indent=2)


def mark_published(ids):
    published = load_published()
    published.update(ids)
    save_published(published)


# Dis haber orani hedefi (geri kalan ic/Turkiye). Kullanici: cogu dis haber olsun.
FOREIGN_RATIO = 0.75


def select_batch() -> list:
    """Bu calistirmada islenecek senaryo ID'lerini dondurur.
    ~%75 dis (dunya), ~%25 ic (Turkiye) haber dengesiyle, eskiden yeniye."""
    published = load_published()
    foreign, domestic = [], []

    for path in glob.glob(os.path.join(SCRIPTS_DIR, "*.json")):
        script_id = os.path.splitext(os.path.basename(path))[0]
        if script_id in published:
            continue
        try:
            with open(path, "r", encoding="utf-8") as fh:
                data = json.load(fh)
        except (json.JSONDecodeError, ValueError):
            continue
        item = (data.get("created_at", ""), script_id)
        if data.get("region", "dis") == "ic":
            domestic.append(item)
        else:
            foreign.append(item)

    foreign.sort(key=lambda x: x[0])
    domestic.sort(key=lambda x: x[0])

    n_foreign = round(MAX_PER_RUN * FOREIGN_RATIO)
    n_domestic = MAX_PER_RUN - n_foreign
    picked = foreign[:n_foreign] + domestic[:n_domestic]
    # Eksik kalirsa diger gruptan tamamla
    if len(picked) < MAX_PER_RUN:
        remaining = foreign[n_foreign:] + domestic[n_domestic:]
        remaining.sort(key=lambda x: x[0])
        picked += remaining[:MAX_PER_RUN - len(picked)]

    selected = [sid for _, sid in picked]
    total = len(foreign) + len(domestic)
    print(f"Bu calistirmada {len(selected)} senaryo islenecek "
          f"(dis havuz: {len(foreign)}, ic havuz: {len(domestic)}, toplam: {total}).")
    return selected


if __name__ == "__main__":
    print(select_batch())
