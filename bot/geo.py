"""Vzdialenosť od Bratislavy."""
import json
import math
import os
import re
import time

import requests

from . import config
from .extract import bez_diakritiky

CACHE_SUBOR = os.path.join(os.path.dirname(__file__), "geo_cache.json")

# Stredy krajov – keď inzerát uvádza len kraj
KRAJE = {
    "ba": (48.1486, 17.1077), "bratislav": (48.1486, 17.1077),
    "tt": (48.3774, 17.5872), "trnav": (48.3774, 17.5872),
    "nr": (48.3069, 18.0864), "nitr": (48.3069, 18.0864),
    "tn": (48.8945, 18.0444), "trencian": (48.8945, 18.0444),
    "za": (49.2231, 18.7394), "zilin": (49.2231, 18.7394),
    "bb": (48.7363, 19.1462), "banskobystric": (48.7363, 19.1462),
    "po": (48.9984, 21.2339), "presov": (48.9984, 21.2339),
    "ke": (48.7164, 21.2611), "kosic": (48.7164, 21.2611),
}

# Cesty nie sú rovné – priama vzdialenosť × 1,28 ≈ km po ceste
FAKTOR_CESTY = 1.28


def priama_km(lat1, lon1, lat2, lon2):
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def km_od_domova(lat, lon):
    if lat is None or lon is None:
        return None
    d = priama_km(config.DOMOV_LAT, config.DOMOV_LON, lat, lon) * FAKTOR_CESTY
    return int(round(d / 5.0) * 5)


def farba(km):
    """zelená = blízko, žltá, oranžová, červená = ďaleko"""
    if km is None:
        return "seda"
    if km <= 150:
        return "zelena"
    if km <= 300:
        return "zlta"
    if km <= 420:
        return "oranzova"
    return "cervena"


class Geokoder:
    """Mesto -> súradnice (OpenStreetMap), výsledky si pamätá v geo_cache.json."""

    def __init__(self):
        try:
            with open(CACHE_SUBOR, encoding="utf-8") as f:
                self.cache = json.load(f)
        except (OSError, ValueError):
            self.cache = {}
        self.zmenene = False
        self.posledny = 0.0

    def uloz(self):
        if self.zmenene:
            with open(CACHE_SUBOR, "w", encoding="utf-8") as f:
                json.dump(self.cache, f, ensure_ascii=False, indent=0, sort_keys=True)

    def najdi(self, miesto, psc=None):
        if not miesto and not psc:
            return None, None
        kluc = bez_diakritiky(f"{psc or ''} {miesto or ''}").strip()
        if kluc in self.cache:
            v = self.cache[kluc]
            return (v[0], v[1]) if v else (None, None)
        lat = lon = None
        try:
            # OpenStreetMap povoľuje 1 dotaz za sekundu
            pauza = 1.1 - (time.time() - self.posledny)
            if pauza > 0:
                time.sleep(pauza)
            params = {"format": "json", "limit": 1, "countrycodes": "sk"}
            if psc:
                params["postalcode"] = psc.replace(" ", "")
                if miesto:
                    params["city"] = miesto
            else:
                params["q"] = miesto
            r = requests.get("https://nominatim.openstreetmap.org/search", params=params, timeout=15,
                             headers={"User-Agent": "vyhladavac-aut-filip/1.0 (sukromny bot)"})
            self.posledny = time.time()
            data = r.json() if r.ok else []
            if not data and psc and miesto:
                r = requests.get("https://nominatim.openstreetmap.org/search",
                                 params={"format": "json", "limit": 1, "countrycodes": "sk", "q": miesto},
                                 timeout=15, headers={"User-Agent": "vyhladavac-aut-filip/1.0"})
                self.posledny = time.time()
                data = r.json() if r.ok else []
            if data:
                lat, lon = float(data[0]["lat"]), float(data[0]["lon"])
        except Exception:
            lat = lon = None
        if lat is None:
            lat, lon = self.kraj(miesto)
        self.cache[kluc] = [lat, lon] if lat is not None else None
        self.zmenene = True
        return lat, lon

    @staticmethod
    def kraj(text):
        t = bez_diakritiky(text or "")
        m = re.search(r"\b(ba|tt|nr|tn|za|bb|po|ke)\s*kraj", t)
        if m:
            return KRAJE[m.group(1)]
        for k, v in KRAJE.items():
            if len(k) > 2 and k in t:
                return v
        return None, None
