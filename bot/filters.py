"""Filtre podľa Filipových požiadaviek. Každý filter vráti dôvod vyradenia alebo None."""
import re

from . import config
from .extract import bez_diakritiky, je_lpg_hybrid_elektro

_NIE_TYP = [re.compile(bez_diakritiky(v)) for v in config.NIE_TYP_AUTA]
_NIE_AUTO = [re.compile(bez_diakritiky(v)) for v in config.NIE_JE_AUTO]
_SPLATKY = [re.compile(bez_diakritiky(v)) for v in config.SPLATKY]


def _motor_zhoda(text, motor):
    # "1.6" musí sedieť ako objem (1.6, 1,6, 1.6i, 1.6 16V...), nie "11.6" ani "1.65"
    m = re.escape(motor).replace(r"\.", r"[\.,]")
    return re.search(rf"(?<![\d\.,]){m}(?![\d])", text) is not None


ZNACKY = ("skoda|vw|volkswagen|opel|ford|hyundai|kia|toyota|honda|mazda|nissan|suzuki|mitsubishi|fiat|peugeot|"
          "citroen|seat|chevrolet|daewoo|mercedes|bmw|audi|volvo|alfa|lada|vaz|smart|mini|subaru|lancia|rover|saab|"
          "dacia|renault|chrysler|dodge|jeep|tesla|fabia|octavia|felicia|golf|polo|astra|corsa|focus|fiesta|micra|yaris")


def nechcem(nazov, popis=""):
    t = bez_diakritiky(nazov)
    plny = bez_diakritiky(f"{nazov} {popis}")
    # keď v názve nie je žiadna značka („PREDÁM BENZÍN PLYN“), model hľadáme aj na začiatku popisu
    if not re.search(rf"(?<![a-z0-9])({ZNACKY})", t) or len(re.findall(r"[a-z0-9]+", t)) <= 3:
        t = t + " " + bez_diakritiky((popis or "")[:160])
    for model, motor in config.NECHCEM:
        vzor = rf"(?<![a-z0-9])({bez_diakritiky(model)})(?![a-z0-9])"
        if re.search(vzor, t):
            meno = model.split('|')[0].replace("[a-z]*", "a").replace(" ?", " ")
            if motor is None:
                return f"nechcený model ({meno})"
            # motor hľadáme v názve, a keď v názve nie je žiadny objem, tak aj v popise
            ma_objem = re.search(r"(?<![\d\.,])[0-4][\.,]\d(?!\d)", t)
            if _motor_zhoda(t, motor) or (not ma_objem and _motor_zhoda(plny, motor)):
                return f"nechcený model ({meno} {motor})"
    return None


def nie_je_auto(nazov):
    t = bez_diakritiky(nazov)
    for v in _NIE_AUTO:
        if v.search(t):
            return "nie je auto (diely/dopyt)"
    return None


def zly_typ(nazov, karoseria=None):
    t = bez_diakritiky(nazov)
    for v in _NIE_TYP:
        if v.search(t):
            return "veľké auto / SUV / kombi / dodávka"
    if karoseria and re.search(r"suv|combi|kombi|van|dodav|pick|minibus|off-road", bez_diakritiky(karoseria)):
        return f"karoséria {karoseria}"
    return None


_KOMBI_POPIS = re.compile(r"(?<![a-z])(kombi|combi|comby|kombik|kombiku|caravan|touring|variant)(?![a-z])")


def kombi_v_popise(zaciatok):
    """Kombi spomenuté hneď na začiatku popisu („Ford focus mk2 comby“), aj keď v názve nie je."""
    t = bez_diakritiky(zaciatok or "")
    if _KOMBI_POPIS.search(t) and not re.search(r"(nie je|nie|ani) (kombi|combi)", t):
        return "veľké auto / SUV / kombi / dodávka"
    return None


def splatkova_cena(text, rok):
    t = bez_diakritiky(text)
    if any(v.search(t) for v in _SPLATKY):
        if rok is None or rok >= 2013:
            return "cena je len záloha/splátka"
    if rok and rok >= 2019:
        return "podozrivo nová na túto cenu (asi splátka)"
    return None


def zla_cena(cena):
    if cena is None:
        return "bez ceny / dohodou"
    if cena > config.MAX_CENA:
        return f"drahé ({cena} €)"
    if cena < config.MIN_CENA:
        return f"podozrivo lacné ({cena} €) – asi diely"
    return None


def zahranicie(miesto):
    t = bez_diakritiky(miesto or "")
    if re.search(r"ceska republika|cesko|\bcz\b|madarsko|rakusko|polsko|nemecko", t):
        return "mimo Slovenska"
    return None


def nie_lpg(text):
    return None if je_lpg_hybrid_elektro(text) else "nie je LPG / hybrid / elektro"
