"""Zverejní aktuálne pravidlá hľadania ako text – číta ich aj Muse, aby obaja hľadali rovnako."""
import os

from . import config

CIEL = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "pravidla.txt")


def text_pravidiel(app_url=""):
    nechcem = []
    for model, motor in config.NECHCEM:
        meno = model.split("|")[0].replace("[a-z]*", "a").replace(" ?", " ").strip().title()
        nechcem.append(f"- {meno}" + (f" {motor}" if motor else " (všetky motory)"))
    riadky = [
        "PRAVIDLÁ HĽADANIA ÁUT – Filip (aktuálna verzia, vždy platí táto)",
        "",
        f"Cena: od {config.MIN_CENA} do {config.MAX_CENA} €.",
        "Palivo: IBA LPG (benzín + LPG / plyn), hybrid alebo elektro. Pozri aj popis – LPG nemusí byť v názve.",
        "Hľadaj rôznymi výrazmi: „lpg“, „plyn“, „benzín+lpg“, „benzín+plyn“, „hybrid“.",
        "Kde: celé Slovensko, bez obmedzenia vzdialenosti. Nie Česko ani zahraničie.",
        "Aké auto: malé alebo stredné, hatchback alebo sedan. NIE kombi, SUV, dodávky, veľké MPV, luxusné autá.",
        "Nie diely, motory, výkup ani „kúpim“. Nie ceny na splátky/akontáciu.",
        "",
        "NECHCEM tieto autá:",
        *nechcem,
        "",
        "Ku každému autu uveď: odkaz na inzerát, cenu, mesto, km od Bratislavy, rok, km, motor, prevodovku,",
        "STK/EK, stav a závady, meno predajcu a či predáva žena alebo muž. Čo v inzeráte nie je, označ „neuvedené“.",
        "Fotky musia patriť k tomu istému inzerátu.",
    ]
    if app_url:
        riadky += ["", f"Appka s autami: {app_url}"]
    return "\n".join(riadky) + "\n"


def uloz(app_url=""):
    with open(CIEL, "w", encoding="utf-8") as f:
        f.write(text_pravidiel(app_url))
