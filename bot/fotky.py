"""Všetky fotky inzerátu si bot stiahne, skontroluje a uloží priamo do appky (docs/foto/<auto>/),
aby sa v mobile vždy zobrazili – cudzie weby obrázky do iných stránok nie vždy pustia."""
import io
import os
import re
import shutil

from PIL import Image, ImageStat

KOREN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRIECINOK = os.path.join(KOREN, "docs", "foto")
SIRKA = 800
MAX_FOTIEK = 30


def priecinok_auta(auto_id):
    return re.sub(r"[^a-z0-9\-]", "-", auto_id.lower())


def je_fotka(img):
    """Odfiltruje ikonky, logá a takmer jednofarebné obrázky (prázdne placeholdery)."""
    w, h = img.size
    if w < 200 or h < 150:
        return False
    rozptyl = ImageStat.Stat(img.convert("L").resize((32, 24))).var[0]
    return rozptyl > 60


def stiahni_vsetky(web, auto):
    """Stiahne všetky fotky auta. Vráti zoznam relatívnych ciest ('foto/bazos-1/01.jpg', ...)."""
    meno = priecinok_auta(auto["id"])
    ciel = os.path.join(PRIECINOK, meno)
    hotovo = os.path.join(ciel, "hotovo.txt")
    if os.path.exists(hotovo):
        with open(hotovo, encoding="utf-8") as f:
            ulozene = [r for r in f.read().split("\n") if r]
        if len(ulozene) >= min(len(auto.get("fotky") or []), MAX_FOTIEK) or len(ulozene) > 1:
            return ulozene
        shutil.rmtree(ciel, ignore_errors=True)     # pribudli fotky (napr. celá galéria) – stiahneme nanovo
    os.makedirs(ciel, exist_ok=True)
    vysledok, videne = [], set()
    for url in (auto.get("fotky") or [])[:MAX_FOTIEK]:
        kluc = url.split("?")[0]
        if kluc in videne:
            continue
        videne.add(kluc)
        data = web.stiahni_binarne(url, referer=auto.get("url"))
        if not data:
            continue
        try:
            img = Image.open(io.BytesIO(data))
            img.load()
        except Exception:
            continue
        if not je_fotka(img):
            continue
        img = img.convert("RGB")
        if img.width > SIRKA:
            img = img.resize((SIRKA, round(img.height * SIRKA / img.width)), Image.LANCZOS)
        subor = f"{len(vysledok) + 1:02d}.jpg"
        img.save(os.path.join(ciel, subor), "JPEG", quality=68, progressive=True)
        vysledok.append(f"foto/{meno}/{subor}")
    if vysledok:
        with open(hotovo, "w", encoding="utf-8") as f:
            f.write("\n".join(vysledok))
    else:
        shutil.rmtree(ciel, ignore_errors=True)
    return vysledok


def uprac(aktualne_ids):
    """Zmaže fotky áut, ktoré už v zozname nie sú (predané / skryté pravidlami)."""
    if not os.path.isdir(PRIECINOK):
        return
    ponechat = {priecinok_auta(i) for i in aktualne_ids}
    for f in os.listdir(PRIECINOK):
        cesta = os.path.join(PRIECINOK, f)
        if not f.startswith(".") and f not in ponechat:
            if os.path.isdir(cesta):
                shutil.rmtree(cesta, ignore_errors=True)
            else:
                os.remove(cesta)


def vyber_obal(auto_id, foto_lokal):
    """Titulná fotka = prvá fotka, na ktorej model rozpozná auto (nie nálepka, logo, interiér).
    Ak auto nie je na žiadnej fotke, vráti None (appka ukáže „Fotky auta sú v inzeráte“)."""
    if not foto_lokal:
        return None
    meno = priecinok_auta(auto_id)
    zaznam = os.path.join(PRIECINOK, meno, "obal2.txt")
    if os.path.exists(zaznam):
        with open(zaznam, encoding="utf-8") as f:
            ulozene = f.read().strip()
        if ulozene in foto_lokal:
            return ulozene
        if ulozene == "":
            return None
    try:
        from .je_auto import skore_auta
    except Exception:
        return foto_lokal[0]
    najlepsia, najlepsie_skore = foto_lokal[0], -1.0
    for rel in foto_lokal[:12]:
        cesta = os.path.join(KOREN, "docs", rel)
        if not os.path.exists(cesta):
            continue
        sk = skore_auta(Image.open(cesta))
        if sk is None:
            return foto_lokal[0]
        if sk >= 0.4:
            najlepsia = rel
            break
        if sk > najlepsie_skore:
            najlepsia, najlepsie_skore = rel, sk
    else:
        if najlepsie_skore < 0.15:
            najlepsia = ""          # žiadna fotka auta
    with open(zaznam, "w", encoding="utf-8") as f:
        f.write(najlepsia)
    return najlepsia or None


def nahlad(auto_id, obal):
    """Malá verzia titulnej fotky pre zoznam (rýchle načítanie v mobile)."""
    if not obal:
        return None
    meno = priecinok_auta(auto_id)
    ciel = os.path.join(PRIECINOK, meno, "nahlad.jpg")
    zdroj_zaznam = os.path.join(PRIECINOK, meno, "nahlad_z.txt")
    aktualny = open(zdroj_zaznam, encoding="utf-8").read().strip() if os.path.exists(zdroj_zaznam) else None
    if not os.path.exists(ciel) or aktualny != obal:
        zdroj = os.path.join(KOREN, "docs", obal)
        if not os.path.exists(zdroj):
            return None
        img = Image.open(zdroj).convert("RGB")
        img.thumbnail((440, 440), Image.LANCZOS)
        img.save(ciel, "JPEG", quality=70, progressive=True)
        with open(zdroj_zaznam, "w", encoding="utf-8") as f:
            f.write(obal)
    return f"foto/{meno}/nahlad.jpg"
