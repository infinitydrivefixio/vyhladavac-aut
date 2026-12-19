"""Prezerač Facebook Marketplace pre Filipovu appku na autá.

Beží na starom notebooku doma. V prehliadači, ktorý je prihlásený do Facebooku
(samostatný účet), každých ~30 minút prezrie Marketplace, nové autá stručne
predfiltruje a pošle do databázy (tabuľka muse_auta). Odtiaľ ich Claude
skontroluje podľa pravidiel a bot ich dá do appky.

Použitie:
    python fb_auta.py prihlasenie   – otvorí okno, prihlásiš sa do Facebooku (raz)
    python fb_auta.py test          – jedno kolo bez odosielania, vypíše nájdené autá
    python fb_auta.py               – beží stále (toto sa spúšťa samo po zapnutí)
"""
import json
import os
import random
import re
import sys
import time
import traceback
from datetime import datetime, timedelta, timezone
from urllib.parse import quote

import requests
from playwright.sync_api import sync_playwright

ZLOZKA = os.path.dirname(os.path.abspath(__file__))
PROFIL = os.path.join(ZLOZKA, "profil")             # tu si prehliadač pamätá prihlásenie
VIDENE = os.path.join(ZLOZKA, "videne.json")         # už spracované inzeráty
LOG = os.path.join(ZLOZKA, "log.txt")
LADENIE = os.path.join(ZLOZKA, "ladenie")

DB_URL = "https://zcrjhndywjwldvcoaqwc.supabase.co/rest/v1/muse_auta"
DB_KLUC = "sb_publishable_1UdICa-IEVWro70xmQY7nw_zAFzwKI4"   # verejný kľúč (ten istý ako vo formulári)

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36")

PREDVOLENE = {
    "hladane": ["lpg", "plyn", "hybrid", "elektromobil", "elektro auto"],
    "lokalita": "",            # prázdne = poloha nastavená v účte na Marketplace
    "min_cena": 300,
    "max_cena": 2000,
    "interval_min": 30,        # ako často prezerať (minúty)
    "max_detailov": 15,        # najviac otvorených inzerátov za jedno kolo
}

PALIVO = re.compile(r"\blpg\b|plyn|hybrid|elektr|\bev\b|\bphev\b", re.I)
ZLE = re.compile(r"k[uú]pim|v[yý]kup|na diely|\bdiely\b|rozpred|\bmotor na\b|pr[ei]nájom|na spl[aá]tky", re.I)


# ---------------------------------------------------------------- pomocné

def log(sprava):
    riadok = f"{datetime.now():%Y-%m-%d %H:%M:%S}  {sprava}"
    print(riadok, flush=True)
    try:
        if os.path.exists(LOG) and os.path.getsize(LOG) > 1_000_000:
            os.replace(LOG, LOG + ".stary")
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(riadok + "\n")
    except OSError:
        pass


def nastavenia():
    n = dict(PREDVOLENE)
    cesta = os.path.join(ZLOZKA, "nastavenia.json")
    try:
        with open(cesta, encoding="utf-8") as f:
            n.update(json.load(f))
    except FileNotFoundError:
        pass
    except ValueError as e:
        log(f"nastavenia.json je poškodený ({e}), používam predvolené")
    return n


def nacitaj_videne():
    try:
        with open(VIDENE, encoding="utf-8") as f:
            data = json.load(f)
    except (FileNotFoundError, ValueError):
        return {}
    hranica = (datetime.now(timezone.utc) - timedelta(days=45)).isoformat()
    return {k: v for k, v in data.items() if v >= hranica}


def uloz_videne(videne):
    tmp = VIDENE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(videne, f)
    os.replace(tmp, VIDENE)


def cislo(text):
    """'1 500 €' -> 1500, '185 tis. km' -> 185000"""
    if not text:
        return None
    t = text.replace("\u00a0", " ").replace("\u202f", " ")
    m = re.search(r"(\d[\d .]*)", t)
    if not m:
        return None
    try:
        hodnota = int(re.sub(r"[ .]", "", m.group(1)))
    except ValueError:
        return None
    if re.search(r"tis\.|\btis\b|\bk\b", t[m.end():m.end() + 6], re.I):
        hodnota *= 1000
    return hodnota


def json_text(html, kluc):
    """Vytiahne textovú hodnotu z JSONu vloženého do stránky Facebooku."""
    m = re.search(r'"%s":\{"text":"((?:[^"\\]|\\.)*)"' % kluc, html) or \
        re.search(r'"%s":"((?:[^"\\]|\\.)*)"' % kluc, html)
    if not m:
        return None
    try:
        return json.loads('"' + m.group(1) + '"').strip() or None
    except ValueError:
        return m.group(1)


def oriez(text, n):
    return (text or "")[: n - 1] or None


# ---------------------------------------------------------------- prehliadač

def spusti_prehliadac(p, viditelny=False):
    os.makedirs(PROFIL, exist_ok=True)
    return p.chromium.launch_persistent_context(
        PROFIL, headless=not viditelny, locale="sk-SK", user_agent=UA,
        viewport={"width": 1280, "height": 900}, timezone_id="Europe/Bratislava",
        args=["--disable-blink-features=AutomationControlled"],
    )


def je_prihlaseny(page):
    if "/login" in page.url or "checkpoint" in page.url:
        return False
    return page.locator('input[name="email"]').count() == 0


def pauza(od=1.5, do=4.0):
    time.sleep(random.uniform(od, do))


def hladaj(page, n, vyraz):
    lok = n["lokalita"].strip("/")
    zaklad = f"https://www.facebook.com/marketplace/{lok + '/' if lok else ''}search/"
    url = (f"{zaklad}?query={quote(vyraz)}&minPrice={n['min_cena']}&maxPrice={n['max_cena']}"
           f"&sortBy=creation_time_descend&exact=false")
    page.goto(url, wait_until="domcontentloaded", timeout=60000)
    pauza(4, 7)
    for _ in range(random.randint(3, 5)):
        page.mouse.wheel(0, random.randint(1800, 3000))
        pauza(1.5, 3)
    karty = page.eval_on_selector_all(
        'a[href*="/marketplace/item/"]',
        "els => els.map(e => ({href: e.href, text: e.innerText || ''}))")
    vysledky = {}
    for k in karty:
        m = re.search(r"/marketplace/item/(\d+)", k["href"])
        if not m or m.group(1) in vysledky:
            continue
        riadky = [r.strip() for r in k["text"].split("\n") if r.strip()]
        cena_riadok = next((r for r in riadky if "€" in r or r.lower() in ("zadarmo", "free")), None)
        ostatne = [r for r in riadky if r != cena_riadok]
        vysledky[m.group(1)] = {
            "id": m.group(1),
            "odkaz": f"https://www.facebook.com/marketplace/item/{m.group(1)}/",
            "cena": cislo(cena_riadok) if cena_riadok and "€" in cena_riadok else None,
            "nazov": ostatne[0] if ostatne else None,
            "mesto": ostatne[1] if len(ostatne) > 1 else None,
            "km": next((r for r in ostatne[2:] if "km" in r.lower()), None),
        }
    return vysledky, page.url


def detail(page, auto):
    page.goto(auto["odkaz"], wait_until="domcontentloaded", timeout=60000)
    pauza(4, 7)
    # rozbaliť celý popis („Zobraziť viac“)
    for t in ("Zobraziť viac", "See more"):
        try:
            loc = page.get_by_text(t, exact=True)
            if loc.count():
                loc.first.click(timeout=2000)
                pauza(0.5, 1.2)
        except Exception:
            pass
    html = page.content()
    try:
        text = page.inner_text('div[role="main"]', timeout=5000)
    except Exception:
        text = page.inner_text("body")
    riadky = [r.strip() for r in text.split("\n") if r.strip()]

    nazov = json_text(html, "marketplace_listing_title") or auto.get("nazov")
    popis = json_text(html, "redacted_description")
    if not popis:
        # záloha: text stránky okolo „Popis predajcu“
        for i, r in enumerate(riadky):
            if r.lower() in ("popis predajcu", "seller's description", "popis"):
                popis = "\n".join(riadky[i + 1:i + 25])
                break
    mesto = json_text(html, "location_text") or auto.get("mesto")
    predajca = None
    m = re.search(r'"marketplace_listing_seller":\{[^{}]*?"name":"((?:[^"\\]|\\.)*)"', html)
    if m:
        predajca = json.loads('"' + m.group(1) + '"')
    km = auto.get("km")
    m = re.search(r'"vehicle_odometer_data":\{[^{}]*?"value":(\d+)', html)
    if m:
        km = m.group(1)
    else:
        km = next((r for r in riadky if re.search(r"najazden|driven", r, re.I)), km)
    prevodovka = next((r for r in riadky if re.search(r"prevodovk|transmission", r, re.I)), None)
    palivo = next((r for r in riadky if re.search(r"typ paliva|fuel type|palivo", r, re.I)), None)
    stk = next((r for r in riadky if re.search(r"\bstk\b|\bek\b|technick", r, re.I)), None)
    rok = None
    m = re.search(r"\b(19[89]\d|20[0-2]\d)\b", nazov or "")
    if m:
        rok = m.group(1)
    fotky = page.eval_on_selector_all(
        "img", "els => els.filter(i => i.naturalWidth >= 300 && /scontent|fbcdn/.test(i.src)).map(i => i.src)")
    fotky = list(dict.fromkeys(fotky))[:12]
    cena = auto.get("cena")
    if cena is None:
        cena = cislo(json_text(html, "formatted_price"))

    return {
        **auto, "nazov": nazov, "popis": popis, "mesto": mesto, "predajca": predajca,
        "km": km, "rok": rok, "prevodovka": prevodovka, "motor": palivo, "stk_ek": stk,
        "cena": cena, "fotky": fotky,
    }


def prejde_predfiltrom(auto, n):
    cena = auto.get("cena")
    if cena is None or not (n["min_cena"] <= cena <= n["max_cena"]):
        return False, "cena mimo rozsahu"
    if ZLE.search(auto.get("nazov") or ""):
        return False, "diely/kúpim/výkup"
    text = " ".join(str(auto.get(k) or "") for k in ("nazov", "popis", "motor"))
    if not PALIVO.search(text):
        return False, "nie je LPG/hybrid/elektro"
    return True, ""


def posli(auto):
    d = {
        "odkaz": auto["odkaz"],
        "nazov": oriez(auto.get("nazov"), 300),
        "cena": oriez(str(auto["cena"]), 60) if auto.get("cena") is not None else None,
        "mesto": oriez(auto.get("mesto"), 150),
        "rok": oriez(auto.get("rok"), 30),
        "km": oriez(str(auto.get("km") or ""), 60),
        "motor": oriez(auto.get("motor"), 150),
        "prevodovka": oriez(auto.get("prevodovka"), 80),
        "stk_ek": oriez(auto.get("stk_ek"), 100),
        "stav": "neuvedené (nájdené automaticky z notebooku)",
        "predajca": oriez(auto.get("predajca"), 150),
        "fotky": oriez("\n".join(auto.get("fotky") or []), 6000),
        "popis": oriez(auto.get("popis"), 6000),
    }
    d = {k: v for k, v in d.items() if v}
    r = requests.post(DB_URL, json=d, timeout=30, headers={
        "apikey": DB_KLUC, "Authorization": "Bearer " + DB_KLUC,
        "Content-Type": "application/json", "Prefer": "return=minimal"})
    if r.status_code >= 300:
        raise RuntimeError(f"databáza: {r.status_code} {r.text[:200]}")


# ---------------------------------------------------------------- hlavné

def jedno_kolo(n, odosielat=True):
    videne = nacitaj_videne()
    odoslane = 0
    if not odosielat:
        os.makedirs(LADENIE, exist_ok=True)
    with sync_playwright() as p:
        ctx = spusti_prehliadac(p)
        page = ctx.new_page()
        try:
            page.goto("https://www.facebook.com/marketplace/", wait_until="domcontentloaded", timeout=60000)
            pauza(3, 5)
            if not je_prihlaseny(page):
                log("❗ Facebook nie je prihlásený – spusti prihlasenie (prihlasenie.bat).")
                return
            nove = {}
            for vyraz in n["hladane"]:
                try:
                    karty, url = hladaj(page, n, vyraz)
                except Exception as e:
                    log(f"hľadanie „{vyraz}“ zlyhalo: {e}")
                    continue
                log(f"„{vyraz}“: {len(karty)} inzerátov na stránke")
                if not odosielat:
                    meno = "hladanie_" + re.sub(r"\W", "_", vyraz) + ".html"
                    with open(os.path.join(LADENIE, meno), "w", encoding="utf-8") as f:
                        f.write(page.content())
                for iid, a in karty.items():
                    if iid in videne or iid in nove:
                        continue
                    if a["cena"] is not None and not (n["min_cena"] <= a["cena"] <= n["max_cena"]):
                        videne[iid] = datetime.now(timezone.utc).isoformat()
                        continue
                    nove[iid] = a
                pauza(5, 12)

            log(f"nových na kontrolu: {len(nove)}")
            for i, (iid, a) in enumerate(list(nove.items())[: n["max_detailov"]]):
                try:
                    auto = detail(page, a)
                except Exception as e:
                    log(f"inzerát {iid} sa nepodarilo otvoriť: {e}")
                    continue
                if not odosielat and i == 0:
                    with open(os.path.join(LADENIE, "inzerat.html"), "w", encoding="utf-8") as f:
                        f.write(page.content())
                ok, dovod = prejde_predfiltrom(auto, n)
                if not odosielat:
                    log(f"{'✅' if ok else '✖'} {auto.get('cena')} € | {auto.get('nazov')} | {auto.get('mesto')} | "
                        f"{len(auto.get('fotky') or [])} fotiek {dovod}")
                elif ok:
                    try:
                        posli(auto)
                        odoslane += 1
                        log(f"odoslané: {auto.get('nazov')} – {auto.get('cena')} € – {auto.get('mesto')}")
                    except Exception as e:
                        log(f"odoslanie zlyhalo: {e}")
                        continue   # skúsi sa znova v ďalšom kole
                if odosielat:
                    videne[iid] = datetime.now(timezone.utc).isoformat()
                pauza(6, 15)
        finally:
            ctx.close()
            if odosielat:
                uloz_videne(videne)
    log(f"kolo hotové, odoslaných áut: {odoslane}")


def prihlasenie():
    with sync_playwright() as p:
        ctx = spusti_prehliadac(p, viditelny=True)
        page = ctx.pages[0] if ctx.pages else ctx.new_page()
        page.goto("https://www.facebook.com/login", wait_until="domcontentloaded")
        print("\n>>> V otvorenom okne sa prihlás do Facebooku (samostatný účet).")
        print(">>> Potom otvor Marketplace, nastav polohu (napr. Banská Bystrica, okruh čo najväčší).")
        input(">>> Keď je hotovo, vráť sa sem a stlač Enter... ")
        ctx.close()
    print("Prihlásenie uložené.")


def main():
    prikaz = sys.argv[1] if len(sys.argv) > 1 else ""
    if prikaz == "prihlasenie":
        return prihlasenie()
    n = nastavenia()
    if prikaz == "test":
        return jedno_kolo(n, odosielat=False)
    log("Prezerač Facebooku spustený.")
    while True:
        try:
            jedno_kolo(n)
        except Exception:
            log("chyba v kole:\n" + traceback.format_exc())
        n = nastavenia()
        cakanie = n["interval_min"] * 60 * random.uniform(0.8, 1.25)
        # v noci (1:00–6:00) prezerá zriedkavejšie, aby to vyzeralo prirodzene
        if 1 <= datetime.now().hour < 6:
            cakanie *= 3
        time.sleep(cakanie)


if __name__ == "__main__":
    main()
