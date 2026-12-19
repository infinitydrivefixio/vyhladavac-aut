"""Autobazar.sk"""
import base64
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


def _rozmer(url):
    """img.autobazar.sk/foto/<base64 'fit-in/1024x768/...'>/<kľúč>?... -> (plocha, kľúč)"""
    m = re.search(r"/foto/([A-Za-z0-9_\-=]+)/([A-Za-z0-9_\-]+)", url)
    if not m:
        return 0, url
    try:
        nastavenie = base64.urlsafe_b64decode(m.group(1) + "==").decode("utf-8", "ignore")
    except Exception:
        nastavenie = ""
    r = re.search(r"(\d{2,4})x(\d{2,4})", nastavenie)
    plocha = int(r.group(1)) * int(r.group(2)) if r else 1
    return plocha, m.group(2)


def fotky_z_html(html):
    """Všetky fotky inzerátu (aj z galérie a skriptov), z každej najväčšia verzia, v poradí ako na stránke."""
    najlepsie, poradie = {}, []
    for url in re.findall(r"https?://img\.autobazar\.sk/foto/[^\s\"'<>\\)]+", html.replace("\\/", "/")):
        url = url.replace("&amp;", "&").rstrip(",")
        plocha, kluc = _rozmer(url)
        if kluc not in najlepsie:
            poradie.append(kluc)
            najlepsie[kluc] = (plocha, url)
        elif plocha > najlepsie[kluc][0]:
            najlepsie[kluc] = (plocha, url)
    return [najlepsie[k][1] for k in poradie]


def _pole(text, nazov):
    m = re.search(rf"{nazov}:?\s*\n\s*([^\n]+)", text)
    return m.group(1).strip() if m else None


def parsuj_detail(html, url):
    d = parsuj_detail_vseobecne(html, url)
    galeria = galeria_prehliadacom(url)
    if len(galeria) <= 1:
        # bez prehliadača máme aspoň hlavnú fotku (náhľady 110×83 sú na appku príliš malé)
        galeria = [u for u in fotky_z_html(html) if _rozmer(u)[0] >= 400 * 300] or galeria
    if galeria:
        d["fotky"] = galeria
    t = d.get("_text", "")
    rok = _pole(t, "Rok výroby")
    if rok:
        m = re.search(r"(19|20)\d{2}", rok)
        if m:
            d["rok"] = int(m.group(0))
    km = _pole(t, "Najazdené")
    if km and re.search(r"\d", km):
        d["km"] = int(re.sub(r"[^\d]", "", km.split("km")[0]) or 0) or None
    prev = _pole(t, "Prevodovka")
    if prev:
        d["prevodovka"] = prev.replace("manuálna", "manuál").replace("automatická", "automat")
    kar = _pole(t, "Karoséria")
    if kar:
        d["karoseria"] = kar
    objem, vykon = _pole(t, "Objem"), _pole(t, "Výkon")
    if objem or vykon:
        o = re.search(r"\((\d\.\d) l\)", objem or "")
        v = re.search(r"(\d+)\s*kw", vykon or "", re.I)
        d["motor"] = ", ".join(x for x in (o.group(1) if o else None, f"{v.group(1)} kW" if v else None) if x) or None
    stav = _pole(t, "Stav")
    m = re.search(r"\n([^\n]{2,40})\n\s*Lokalita predajcu", t) or re.search(r"([A-ZÁČĎÉÍĽĹŇÓÔŔŠŤÚÝŽ][^\n]{1,40}?)\s+Lokalita predajcu", t)
    if m:
        d["miesto"] = m.group(1).strip()
    m = re.search(r"\n([^\n]{2,60})\n\s*Firma registrovaná od", t)
    if m:
        d["predajca"] = m.group(1).strip()
        d["typ_predajcu"] = "autobazár / firma"
    m = re.search(r"\nPoznámka\s*\n(.+?)(?:\nNavigovať|\nKontaktujte predajcu|$)", t, re.S)
    popis = m.group(1).strip() if m else (d.get("popis") or "")
    if stav and stav.lower() not in popis.lower():
        popis = f"Stav: {stav}\n" + popis
    d["popis"] = popis
    return d


DIAGNOSTIKA = []


def galeria_prehliadacom(url_detailu):
    """Veľké fotky z galérie Autobazar.sk – načítava ich až skript, preto stránku otvoríme v prehliadači (Playwright).
    Vráti zoznam URL (najväčšia verzia každej fotky, v poradí galérie) alebo []."""
    m = re.match(r"https?://www\.autobazar\.sk/(\d+)/([^/]+)/?", url_detailu or "")
    if not m:
        return []
    url = f"https://www.autobazar.sk/foto/{m.group(2)}/{m.group(1)}/"
    try:
        from playwright.sync_api import sync_playwright
    except ImportError as e:
        DIAGNOSTIKA.append(f"galéria: chýba Playwright ({e})")
        return []
    videne = []
    try:
        with sync_playwright() as p:
            b = p.chromium.launch()
            pg = b.new_page(viewport={"width": 1280, "height": 900}, locale="sk-SK")
            pg.on("request", lambda r: videne.append(r.url) if "img.autobazar.sk/foto/" in r.url else None)
            pg.goto(url, wait_until="domcontentloaded", timeout=45000)
            pg.wait_for_timeout(3500)
            text = pg.inner_text("body")
            pocet = re.search(r"\d+\s*/\s*(\d+)", text)
            pocet = int(pocet.group(1)) if pocet else 30
            for _ in range(min(pocet, 40)):
                pg.keyboard.press("ArrowRight")
                pg.wait_for_timeout(450)
            pg.wait_for_timeout(800)
            html = pg.content()
            b.close()
    except Exception as e:
        DIAGNOSTIKA.append(f"galéria {m.group(1)}: {type(e).__name__}: {str(e)[:160]}")
        return []
    DIAGNOSTIKA.append(f"galéria {m.group(1)}: zachytených {len(videne)} adries fotiek")
    # zoradíme podľa poradia v galérii (náhľady v HTML), z každej fotky vezmeme najväčšiu verziu
    poradie = [_rozmer(u)[1] for u in fotky_z_html(html)]
    najlepsie = {}
    for u in videne + fotky_z_html(html):
        plocha, kluc = _rozmer(u)
        if kluc not in najlepsie or plocha > najlepsie[kluc][0]:
            najlepsie[kluc] = (plocha, u)
    kluce = poradie + [k for k in najlepsie if k not in poradie]
    # vynecháme drobné náhľady (menšie ako 400×300)
    return [najlepsie[k][1] for k in kluce if k in najlepsie and najlepsie[k][0] >= 400 * 300]
