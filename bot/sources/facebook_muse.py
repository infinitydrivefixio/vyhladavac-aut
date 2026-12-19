"""Autá z Facebooku, ktoré nájde Muse a pošle e-mailom.
Claude ich 3× denne prepíše z e-mailu do súboru bot/fb_auta.json a bot ich spracuje ako ostatné."""
import json
import os
import re
from datetime import datetime, timedelta, timezone

NAZOV = "Facebook (cez Muse)"
SUBOR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "fb_auta.json")
PLATNOST_DNI = 14   # inzerát z FB držíme max. 14 dní (FB nevieme overiť, či je ešte aktívny)


def _id(url, nazov, cena):
    m = re.search(r"/item/(\d+)", url or "") or re.search(r"/posts?/(\d+)", url or "") or re.search(r"(\d{8,})", url or "")
    if m:
        return f"fb-{m.group(1)}"
    return "fb-" + re.sub(r"[^a-z0-9]", "", f"{nazov}{cena}".lower())[:40]


def nacitaj():
    """Vráti (zoznam inzerátov, ok, poznámka)."""
    try:
        with open(SUBOR, encoding="utf-8") as f:
            data = json.load(f)
    except FileNotFoundError:
        return {}, True, "zatiaľ žiadny e-mail od Muse"
    except ValueError:
        return {}, False, "súbor od Muse je poškodený"
    hranica = (datetime.now(timezone.utc) - timedelta(days=PLATNOST_DNI)).isoformat()
    vysledky = {}
    for x in data.get("auta", []):
        if (x.get("prijate") or "") < hranica:
            continue
        url = x.get("url") or ""
        iid = _id(url, x.get("nazov", ""), x.get("cena"))
        vysledky[iid] = {
            "id": iid, "zdroj": NAZOV, "url": url, "nazov": (x.get("nazov") or "Auto z Facebooku").strip(),
            "cena": x.get("cena"), "miesto": x.get("miesto"), "psc": None,
            "popis": x.get("popis") or "", "popis_kratky": (x.get("popis") or "")[:300],
            "fotky": [f for f in (x.get("fotky") or []) if isinstance(f, str) and f.startswith("http")],
            "rok": x.get("rok"), "km": x.get("km"), "predajca": x.get("predajca"),
            "telefon": x.get("telefon") or "v inzeráte na Facebooku",
            "datum": x.get("datum"), "kategoria": None,
        }
    kontrola = [k for k in (data.get("kontrola") or []) if isinstance(k, str)][:10]
    poznamka = f"{len(vysledky)} áut z e-mailov od Muse (posledný: {data.get('posledny_email', '?')})"
    if kontrola:
        poznamka += " – problémy: " + "; ".join(kontrola)
    return vysledky, not kontrola, poznamka
