"""Bazoš.sk – auto.bazos.sk"""
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from .. import config
from ..extract import cislo, najdi_cenu

ZAKLAD = "https://auto.bazos.sk"
NAZOV = "Bazoš.sk"

# Kategórie, ktoré sú autá (značky). Ostatné (diely, pneu, dodávky...) preskočíme.
KATEGORIE_AUT = {
    "alfa", "audi", "bmw", "citroen", "dacia", "fiat", "ford", "honda", "hyundai", "chevrolet", "kia",
    "mazda", "mercedes", "mitsubishi", "nissan", "opel", "peugeot", "renault", "seat", "suzuki", "skoda",
    "toyota", "volkswagen", "volvo", "ostatni", "havarovana",
}


def url_hladania(vyraz, offset=0):
    cesta = f"{ZAKLAD}/{offset}/" if offset else f"{ZAKLAD}/"
    return cesta, {"hledat": vyraz, "rubriky": "auto", "hlokalita": "", "humkreis": "25",
                   "cenaod": str(config.MIN_CENA), "cenado": str(config.MAX_CENA), "order": "", "kitx": "ano"}


def _id_z_url(url):
    m = re.search(r"/inzerat/(\d+)/", url)
    return m.group(1) if m else None


def parsuj_zoznam(html):
    """Vráti zoznam inzerátov z výsledkov hľadania."""
    soup = BeautifulSoup(html, "html.parser")
    vysledky = []
    videne = set()
    for h2 in soup.find_all(["h2"]):
        a = h2.find("a", href=re.compile(r"/inzerat/\d+/"))
        if not a:
            continue
        url = urljoin(ZAKLAD, a["href"])
        iid = _id_z_url(url)
        if not iid or iid in videne:
            continue
        videne.add(iid)
        # nájdi celý blok inzerátu
        blok = h2
        for _ in range(6):
            if blok.parent is None:
                break
            blok = blok.parent
            trieda = " ".join(blok.get("class", []))
            if "inzeraty" in trieda and "inzeratynadpis" not in trieda:
                break
        nazov = a.get_text(" ", strip=True)
        cena_el = blok.find(class_=re.compile("inzeratycena"))
        cena = cislo(cena_el.get_text(" ", strip=True)) if cena_el else najdi_cenu(blok.get_text(" ", strip=True))
        lok_el = blok.find(class_=re.compile("inzeratylok"))
        miesto, psc = None, None
        if lok_el:
            casti = [c.strip() for c in lok_el.get_text("\n", strip=True).split("\n") if c.strip()]
            for c in casti:
                if re.fullmatch(r"\d{3}\s?\d{2}", c):
                    psc = c
                elif not miesto:
                    miesto = c
        popis_el = blok.find(class_=re.compile(r"^popis$"))
        popis = popis_el.get_text(" ", strip=True) if popis_el else ""
        img = blok.find("img")
        foto = None
        if img:
            foto = img.get("src") or img.get("data-src")
            if foto:
                foto = urljoin(ZAKLAD, foto)
        datum = None
        m = re.search(r"\[(\d{1,2}\.\d{1,2}\.\s?\d{4})\]", blok.get_text(" ", strip=True))
        if m:
            datum = m.group(1).replace(" ", "")
        top = bool(re.search(r"-\s*TOP\s*-", blok.get_text(" ", strip=True)))
        vysledky.append({
            "id": f"bazos-{iid}", "zdroj": NAZOV, "url": url, "nazov": nazov, "cena": cena,
            "miesto": miesto, "psc": psc, "popis_kratky": popis, "fotky": [foto] if foto else [],
            "datum": datum, "top": top,
        })
    return vysledky


def ma_dalsiu_stranu(html):
    return bool(re.search(r">\s*Ďalšia\s*<", html))


def _velka_fotka(src):
    # /img/1t/386/198354386.jpg -> /img/1/386/198354386.jpg
    return re.sub(r"/img/(\d+)t/", r"/img/\1/", src)


def parsuj_detail(html, url):
    soup = BeautifulSoup(html, "html.parser")
    iid = _id_z_url(url)
    d = {}
    h1 = soup.find("h1")
    if h1:
        d["nazov"] = h1.get_text(" ", strip=True)
    # kategória z navigácie (absolútne odkazy https://auto.bazos.sk/opel/)
    kat = None
    for a in soup.find_all("a", href=re.compile(r"^https?://auto\.bazos\.sk/([a-z]+)/?$")):
        m = re.search(r"auto\.bazos\.sk/([a-z]+)/?$", a["href"])
        if m:
            kat = m.group(1)
            break
    d["kategoria"] = kat
    # popis
    popis_el = soup.find(class_=re.compile(r"popisdetail"))
    if popis_el:
        d["popis"] = popis_el.get_text("\n", strip=True)
    else:
        bloky = sorted((div.get_text("\n", strip=True) for div in soup.find_all("div")
                        if not div.find("div")), key=len, reverse=True)
        d["popis"] = bloky[0] if bloky else ""
    # fotky
    fotky = []
    for img in soup.find_all("img"):
        for attr in ("data-flickity-lazyload", "data-src", "src"):
            src = img.get(attr)
            if src and "/img/" in src and iid and iid in src:
                velka = _velka_fotka(urljoin(ZAKLAD, src))
                if velka.split("?")[0] not in [f.split("?")[0] for f in fotky]:
                    fotky.append(velka)
                break
    d["fotky"] = fotky
    # meno, lokalita, súradnice, cena
    text = soup.get_text("\n", strip=True)
    m = re.search(r"Meno:\s*\n?\s*([^\n]+)", text)
    if m:
        d["predajca"] = m.group(1).strip()
    mapa = soup.find("a", href=re.compile(r"google\.[a-z.]+/maps/place/(-?\d+\.\d+),(-?\d+\.\d+)"))
    if mapa:
        m = re.search(r"place/(-?\d+\.\d+),(-?\d+\.\d+)", mapa["href"])
        d["lat"], d["lon"] = float(m.group(1)), float(m.group(2))
    m = re.search(r"Lokalita:\s*\n?(?:Mapa\s*\n)?\s*(\d{3}\s?\d{2})\s*\n?\s*([^\n]+)", text)
    if m:
        d["psc"], d["miesto"] = m.group(1), m.group(2).strip()
    m = re.search(r"Cena:\s*\n?\s*([^\n]+)", text)
    if m and cislo(m.group(1)):
        d["cena"] = cislo(m.group(1))
    m = re.search(r"Videlo:\s*\n?\s*(\d[\d ]*)", text)
    if m:
        d["videlo"] = cislo(m.group(1))
    d["telefon"] = "skrytý – zobrazí sa v inzeráte po kliknutí na „zobraz číslo“"
    return d
