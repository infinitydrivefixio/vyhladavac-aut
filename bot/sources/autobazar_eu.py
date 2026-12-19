"""Autobazar.eu"""
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .. import config
from ..extract import cislo, najdi_km, najdi_rok
from .spolocne import parsuj_detail_vseobecne

NAZOV = "Autobazar.eu"
ZAKLAD = "https://www.autobazar.eu"

# fuel: 31255 = LPG + benzín, 31257 = hybrid (elektrina-benzín), 31259 = elektromotor
HLADANIA = [
    ("LPG / hybrid / elektro", f"{ZAKLAD}/vysledky/osobne-vozidla/",
     {"priceTo": str(config.MAX_CENA), "fuel": "31255,31257,31259"}),
]

# Len jazdené autá (/detail/...), nie nové autá (/detail-nove-auto/, /detail-hedin/)
VZOR_DETAILU = re.compile(r"^(?:https?://www\.autobazar\.eu)?/detail/[^/]+/([A-Za-z0-9_\-]+)/?$")


def parsuj_zoznam(html):
    soup = BeautifulSoup(html, "html.parser")
    vysledky, videne = [], set()
    for a in soup.find_all("a", href=VZOR_DETAILU):
        url = urljoin(ZAKLAD, a["href"])
        iid = VZOR_DETAILU.match(a["href"]).group(1)
        if iid in videne:
            continue
        nadpis = a.find(["h2", "h3"])
        if not nadpis:
            continue
        videne.add(iid)
        blok = a
        for _ in range(8):
            if blok.parent is None:
                break
            blok = blok.parent
            if re.search(r"(€|Dohodou)", blok.get_text()) and re.search(r"\b(19|20)\d{2}\b", blok.get_text()):
                break
        text = blok.get_text(" ", strip=True)
        cena = None
        m = re.search(r"(\d{1,3}(?:[\s\u00a0]\d{3})*)\s*€", text)
        if m:
            cena = cislo(m.group(1))
        kraj = re.search(r"\b(BA|TT|NR|TN|ZA|BB|PO|KE)\s*kraj\b", text)
        img = blok.find("img")
        foto = None
        if img:
            foto = img.get("src") or img.get("data-src")
            foto = urljoin(url, foto) if foto and not foto.startswith("data:") else None
        vysledky.append({
            "id": f"autobazareu-{iid}", "zdroj": NAZOV, "url": url, "nazov": nadpis.get_text(" ", strip=True),
            "cena": cena, "miesto": kraj.group(0) if kraj else None, "psc": None,
            "popis_kratky": text, "fotky": [foto] if foto else [],
            "rok": najdi_rok(text), "km": najdi_km(text),
            "zahranicie": bool(re.search(r"\b(JHM|PHA|STČ|ZLK|MSK|OLK|VYS|PAK|HKK|LBK|ULK|KVK|PLK|JHC)\s*kraj\b", text)),
        })
    return vysledky


def dalsia_strana(html, aktualna_url):
    soup = BeautifulSoup(html, "html.parser")
    a = soup.find("a", attrs={"aria-label": re.compile("ďalš|next", re.I)}) or \
        soup.find("a", string=re.compile(r"^\s*(Ďalšia|Ďalej|›|»)\s*$", re.I))
    if a and a.get("href"):
        return urljoin(aktualna_url, a["href"])
    return None


def parsuj_detail(html, url):
    return parsuj_detail_vseobecne(html, url, foto_vzor=r"(img|cdn|static)[^\"' ]*autobazar[^\"' ]*\.(jpe?g|webp)")
