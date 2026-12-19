"""Spoločný parser detailu pre weby, ktorých presnú štruktúru nepoznáme naisto
(Autobazar.sk, Autobazar.eu). Skúša viac spôsobov: JSON-LD, og: značky, text."""
import json
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from ..extract import cislo, najdi_cenu


def _jsonld(soup):
    out = []
    for s in soup.find_all("script", type="application/ld+json"):
        try:
            data = json.loads(s.string or "")
        except (ValueError, TypeError):
            continue
        stack = data if isinstance(data, list) else [data]
        while stack:
            x = stack.pop()
            if isinstance(x, dict):
                out.append(x)
                for k in ("@graph", "itemListElement", "item", "offers"):
                    v = x.get(k)
                    if isinstance(v, list):
                        stack.extend(v)
                    elif isinstance(v, dict):
                        stack.append(v)
    return out


def _meta(soup, name):
    el = soup.find("meta", attrs={"property": name}) or soup.find("meta", attrs={"name": name})
    return el.get("content") if el and el.get("content") else None


def parsuj_detail_vseobecne(html, url, foto_vzor=None):
    soup = BeautifulSoup(html, "html.parser")
    d = {}
    for x in _jsonld(soup):
        typ = str(x.get("@type", "")).lower()
        if any(t in typ for t in ("car", "vehicle", "product", "offer")):
            if x.get("name") and "nazov" not in d:
                d["nazov"] = str(x["name"]).strip()
            if x.get("description") and "popis" not in d:
                d["popis"] = str(x["description"]).strip()
            img = x.get("image")
            if img:
                imgs = img if isinstance(img, list) else [img]
                d.setdefault("fotky", [])
                for i in imgs:
                    i = i.get("url") if isinstance(i, dict) else i
                    if isinstance(i, str) and i not in d["fotky"]:
                        d["fotky"].append(i)
            if x.get("price") and "cena" not in d:
                d["cena"] = cislo(x["price"])
            if x.get("vehicleModelDate") or x.get("productionDate"):
                d["rok"] = cislo(x.get("vehicleModelDate") or x.get("productionDate"))
            km = x.get("mileageFromOdometer")
            if isinstance(km, dict):
                km = km.get("value")
            if km:
                d["km"] = cislo(km)
            if x.get("fuelType"):
                d["palivo_web"] = str(x["fuelType"])
            if x.get("bodyType"):
                d["karoseria"] = str(x["bodyType"])
            if x.get("vehicleTransmission"):
                d["prevodovka_web"] = str(x["vehicleTransmission"])
    if "nazov" not in d:
        h1 = soup.find("h1")
        d["nazov"] = h1.get_text(" ", strip=True) if h1 else (_meta(soup, "og:title") or "")
    og_img = _meta(soup, "og:image")
    d.setdefault("fotky", [])
    if og_img and og_img not in d["fotky"]:
        d["fotky"].insert(0, og_img)
    if foto_vzor:
        for img in soup.find_all(["img", "source"]):
            for attr in ("data-src", "src", "data-lazy", "srcset"):
                v = img.get(attr)
                if not v:
                    continue
                v = v.split(",")[-1].strip().split(" ")[0]
                v = urljoin(url, v)
                if re.search(foto_vzor, v) and v not in d["fotky"]:
                    d["fotky"].append(v)
    d["fotky"] = d["fotky"][:20]
    text = soup.get_text("\n", strip=True)
    if "popis" not in d or len(d.get("popis", "")) < 40:
        kandidat = None
        for el in soup.find_all(["div", "section", "p"]):
            trieda = " ".join(el.get("class", [])) + " " + (el.get("id") or "")
            if re.search(r"descr|popis|text", trieda, re.I):
                t = el.get_text("\n", strip=True)
                if len(t) > len(kandidat or ""):
                    kandidat = t
        d["popis"] = kandidat or _meta(soup, "og:description") or _meta(soup, "description") or ""
    if "cena" not in d:
        d["cena"] = najdi_cenu(text)
    d["_text"] = text
    m = re.search(r"\b(BA|TT|NR|TN|ZA|BB|PO|KE)\s*kraj\b", text)
    if m:
        d["kraj"] = m.group(0)
    m = re.search(r"(?:Lokalita|Mesto|Miesto|Okres)\s*:?\s*\n?\s*([A-ZÁČĎÉÍĽĹŇÓÔŔŠŤÚÝŽ][^\n]{1,40})", text)
    if m:
        d["miesto"] = m.group(1).strip()
    m = re.search(r"(?:Meno|Kontaktná osoba|Kontakt|Predajca)\s*:?\s*\n\s*([^\n]{2,40})", text)
    if m:
        d["predajca"] = m.group(1).strip()
    tel = re.search(r"(?:\+421|0)\s?9\d{2}\s?\d{3}\s?\d{3}", text)
    if tel:
        d["telefon"] = tel.group(0)
    return d
