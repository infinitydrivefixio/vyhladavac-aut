"""Autobazar.sk"""
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .. import config
from ..extract import cislo, najdi_km, najdi_rok
from .spolocne import parsuj_detail_vseobecne

NAZOV = "Autobazar.sk"
ZAKLAD = "https://osobne-auta.autobazar.sk/"

# param7 = palivo: 138 = LPG + benzín. location c1 = Slovensko
HLADANIA = [
    ("LPG + benzín", {"p[param7]": "138", "p[param1][to]": str(config.MAX_CENA),
                      "p[param1][from]": str(config.MIN_CENA), "p[location]": "c1", "p[order]": "23"}),
    ("text: lpg", {"p[keyword]": "lpg", "p[param1][to]": str(config.MAX_CENA),
                   "p[param1][from]": str(config.MIN_CENA), "p[location]": "c1", "p[order]": "23"}),
    ("text: hybrid", {"p[keyword]": "hybrid", "p[param1][to]": str(config.MAX_CENA),
                      "p[param1][from]": str(config.MIN_CENA), "p[location]": "c1", "p[order]": "23"}),
]

VZOR_DETAILU = re.compile(r"^https?://www\.autobazar\.sk/(\d+)/[^/?#]+/?$")


def parsuj_zoznam(html):
    soup = BeautifulSoup(html, "html.parser")
    vysledky, videne = [], set()
    for a in soup.find_all("a", href=VZOR_DETAILU):
        if not a.find_parent(["h2", "h3"]):
            continue
        url = a["href"]
        iid = VZOR_DETAILU.match(url).group(1)
        if iid in videne:
            continue
        videne.add(iid)
        blok = a
        for _ in range(8):
            if blok.parent is None:
                break
            blok = blok.parent
            if blok.find("strong") and re.search(r"€", blok.get_text()) and len(blok.find_all("a", href=VZOR_DETAILU)) <= 3:
                if blok.find("img") or blok.parent is None:
                    break
        text = blok.get_text(" ", strip=True)
        cena_el = blok.find("strong", string=re.compile("€"))
        cena = cislo(cena_el.get_text()) if cena_el else None
        kraj = re.search(r"\b(BA|TT|NR|TN|ZA|BB|PO|KE)\s*kraj\b", text)
        img = blok.find("img")
        foto = None
        if img:
            foto = img.get("data-src") or img.get("src")
            foto = urljoin(url, foto) if foto and not foto.startswith("data:") else None
        vysledky.append({
            "id": f"autobazarsk-{iid}", "zdroj": NAZOV, "url": url, "nazov": a.get_text(" ", strip=True),
            "cena": cena, "miesto": kraj.group(0) if kraj else None, "psc": None,
            "popis_kratky": text, "fotky": [foto] if foto else [],
            "rok": najdi_rok(text), "km": najdi_km(text),
            "typ_predajcu": "súkromná osoba" if "súkromný" in text else ("autobazár" if "autobazár" in text else None),
            "karoseria": next((k for k in ("SUV", "Combi", "Van", "MPV", "Hatchback", "Sedan", "Liftback")
                               if re.search(rf"\b{k}\b", text)), None),
        })
    return vysledky


def dalsia_strana(html, aktualna_url):
    soup = BeautifulSoup(html, "html.parser")
    a = soup.find("a", string=re.compile(r"ďalšia|Ďalšia|›|»|následujúca", re.I))
    if a and a.get("href"):
        return urljoin(aktualna_url, a["href"])
    return None


def parsuj_detail(html, url):
    return parsuj_detail_vseobecne(html, url, foto_vzor=r"aimg\.sk/.*\.(jpe?g|webp)")
