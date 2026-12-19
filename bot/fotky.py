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
            return [r for r in f.read().split("\n") if r]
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


def nahlad(auto_id, prva):
    """Malá verzia prvej fotky pre zoznam (rýchle načítanie v mobile). Vráti relatívnu cestu alebo None."""
    if not prva:
        return None
    meno = priecinok_auta(auto_id)
    ciel = os.path.join(PRIECINOK, meno, "nahlad.jpg")
    if not os.path.exists(ciel):
        zdroj = os.path.join(KOREN, "docs", prva)
        if not os.path.exists(zdroj):
            return None
        img = Image.open(zdroj).convert("RGB")
        img.thumbnail((440, 440), Image.LANCZOS)
        img.save(ciel, "JPEG", quality=70, progressive=True)
    return f"foto/{meno}/nahlad.jpg"
