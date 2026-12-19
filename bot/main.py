"""Hlavný program bota: prehľadá weby, vyfiltruje autá, uloží ich pre appku a pošle upozornenia.

Spustenie:  python -m bot.main            (bežná kontrola / prehľad podľa času)
            python -m bot.main --plne     (vždy prejde všetky strany)
            python -m bot.main --bez-upozorneni
"""
import argparse
import json
import os
import re
import sys
import traceback
from collections import Counter
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from . import config, filters, fotky, geo, notify, pravidla
from .extract import bez_diakritiky
from .sources import autobazar_eu, autobazar_sk, bazos, facebook_muse
from .spracuj import obohat
from .web import Web

TU = os.path.dirname(os.path.abspath(__file__))
KOREN = os.path.dirname(TU)
CARS_JSON = os.path.join(KOREN, "docs", "data", "cars.json")
STAV_JSON = os.path.join(TU, "stav.json")
MAX_NOVYCH_DETAILOV = 70       # koľko nových inzerátov max. otvoríme za jedno spustenie
MAX_UPOZORNENI = 8             # viac naraz pošleme ako jeden súhrn


def teraz_utc():
    return datetime.now(timezone.utc)


def nacitaj(cesta, predvolene):
    try:
        with open(cesta, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return predvolene


def uloz(cesta, data):
    os.makedirs(os.path.dirname(cesta), exist_ok=True)
    tmp = cesta + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    os.replace(tmp, cesta)


class Beh:
    def __init__(self, plne, upozornenia=True):
        self.web = Web()
        self.geo = geo.Geokoder()
        self.stav = nacitaj(STAV_JSON, {})
        self.stav.setdefault("videne", {})       # id -> kedy sme ho prvýkrát videli (prešlo filtrom)
        self.stav.setdefault("detaily", {})      # id -> stiahnutý detail
        self.stav.setdefault("vyradene", {})     # id -> [dôvod, kedy]
        self.stav.setdefault("prehlady", [])     # už poslané prehľady "2026-12-19 8"
        self.prvy_beh = not self.stav["videne"]
        self.upozornenia = upozornenia
        self.lokalne = datetime.now(ZoneInfo(config.CASOVE_PASMO))
        slot = f"{self.lokalne:%Y-%m-%d} {self.lokalne.hour}"
        self.cas_prehladu = self.lokalne.hour in config.HODINY_PREHLADU and slot not in self.stav["prehlady"]
        self.slot = slot
        self.plne = plne or self.cas_prehladu or self.prvy_beh
        self.vyradene = Counter()
        self.vyradene_zoznam = []
        self.zdroje = []
        self.chyby = []

    # ---------- zbieranie ----------
    def zbieraj_bazos(self):
        strany = config.STRANY_PLNE if self.plne else config.STRANY_BEZNE
        najdene, uspesne = {}, 0
        for vyraz in config.HLADANE_VYRAZY:
            for i in range(strany):
                url, params = bazos.url_hladania(vyraz, i * 40)
                html = self.web.stiahni(url, params)
                if html is None:
                    break
                uspesne += 1
                zoznam = bazos.parsuj_zoznam(html)
                for a in zoznam:
                    najdene.setdefault(a["id"], a)
                if not zoznam or not bazos.ma_dalsiu_stranu(html):
                    break
        ok = uspesne > 0
        self.zdroje.append({"nazov": bazos.NAZOV, "ok": ok, "inzeraty": len(najdene),
                            "poznamka": f"{len(config.HLADANE_VYRAZY)} hľadaných výrazov, {uspesne} strán"})
        if not ok:
            self.chyby.append("Bazoš.sk sa nepodarilo načítať (web nás mohol zablokovať).")
        return najdene, ok

    def zbieraj_autobazar(self, modul, hladania):
        najdene, uspesne = {}, 0
        strany = 5 if self.plne else 1
        for nazov, *rest in hladania:
            if modul is autobazar_sk:
                url, params = autobazar_sk.ZAKLAD, rest[0]
            else:
                url, params = rest[0], rest[1]
            for _ in range(strany):
                html = self.web.stiahni(url, params)
                if html is None:
                    break
                uspesne += 1
                zoznam = modul.parsuj_zoznam(html)
                for a in zoznam:
                    najdene.setdefault(a["id"], a)
                dalsia = modul.dalsia_strana(html, url) if zoznam else None
                if not dalsia or dalsia == url:
                    break
                url, params = dalsia, None
        ok = uspesne > 0
        self.zdroje.append({"nazov": modul.NAZOV, "ok": ok, "inzeraty": len(najdene),
                            "poznamka": ", ".join(h[0] for h in hladania)})
        if not ok:
            self.chyby.append(f"{modul.NAZOV} sa nepodarilo načítať.")
        elif uspesne and not najdene:
            self.chyby.append(f"{modul.NAZOV}: stránka sa načítala, ale bot v nej nenašiel žiadne inzeráty "
                              f"(web mohol zmeniť vzhľad – treba skontrolovať).")
        return najdene, ok

    def zbieraj_facebook(self):
        najdene, ok, poznamka = facebook_muse.nacitaj()
        self.zdroje.append({"nazov": facebook_muse.NAZOV, "ok": ok, "inzeraty": len(najdene), "poznamka": poznamka})
        if not ok:
            self.chyby.append("Facebook (Muse): " + poznamka)
        return najdene, ok

    # ---------- filtrovanie ----------
    def zapis_vyradene(self, a, dovod):
        if len(self.vyradene_zoznam) < 400:
            self.vyradene_zoznam.append({"nazov": a.get("nazov"), "cena": a.get("cena"), "miesto": a.get("miesto"),
                                         "zdroj": a.get("zdroj"), "url": a.get("url"), "dovod": dovod})

    def predfilter(self, a):
        text = f"{a['nazov']} {a.get('popis_kratky', '')}"
        for dovod in (filters.zla_cena(a.get("cena")), filters.zahranicie(a.get("miesto")),
                      "mimo Slovenska" if a.get("zahranicie") else None,
                      filters.nie_je_auto(a["nazov"]), filters.nechcem(a["nazov"], a.get("popis_kratky", "")),
                      filters.zly_typ(a["nazov"], a.get("karoseria")),
                      filters.splatkova_cena(text, a.get("rok"))):
            if dovod:
                return dovod
        return None

    def plny_filter(self, a):
        text = f"{a['nazov']}\n{a.get('popis', '')}"
        zaciatok = (a.get("popis") or "")[:150]
        if a.get("kategoria") and a["zdroj"] == bazos.NAZOV and a["kategoria"] not in bazos.KATEGORIE_AUT:
            return "nie je auto (kategória " + a["kategoria"] + ")"
        genericky = not re.search(r"[a-z]{3,}", bez_diakritiky(re.sub(r"predam|predaj|auto|lpg|plyn", "", bez_diakritiky(a["nazov"]))))
        for dovod in (filters.zla_cena(a.get("cena")), filters.zahranicie(a.get("miesto")),
                      filters.nechcem(a["nazov"], a.get("popis", "")),
                      filters.nechcem(zaciatok) if genericky else None,
                      filters.zly_typ(a["nazov"] + (" " + zaciatok if genericky else ""), a.get("karoseria")),
                      filters.kombi_v_popise(zaciatok),
                      filters.splatkova_cena(text, a.get("rok")),
                      filters.nie_lpg(text)):
            if dovod:
                return dovod
        return None

    def detail(self, a):
        cache = self.stav["detaily"].get(a["id"])
        if cache:
            return cache
        if a["zdroj"] == facebook_muse.NAZOV:
            return {"stiahnute": teraz_utc().isoformat(timespec="seconds")}
        html = self.web.stiahni(a["url"])
        if html is None:
            return None
        if a["zdroj"] == bazos.NAZOV:
            d = bazos.parsuj_detail(html, a["url"])
        elif a["zdroj"] == autobazar_sk.NAZOV:
            d = autobazar_sk.parsuj_detail(html, a["url"])
        else:
            d = autobazar_eu.parsuj_detail(html, a["url"])
        d.pop("_text", None)
        d["stiahnute"] = teraz_utc().isoformat(timespec="seconds")
        self.stav["detaily"][a["id"]] = d
        return d

    # ---------- hlavný beh ----------
    def spusti(self):
        start = teraz_utc()
        kandidati, ok_zdroje = {}, {}
        for meno, fn in ((bazos.NAZOV, self.zbieraj_bazos),
                         (autobazar_sk.NAZOV, lambda: self.zbieraj_autobazar(autobazar_sk, autobazar_sk.HLADANIA)),
                         (autobazar_eu.NAZOV, lambda: self.zbieraj_autobazar(autobazar_eu, autobazar_eu.HLADANIA)),
                         (facebook_muse.NAZOV, self.zbieraj_facebook)):
            try:
                najdene, ok = fn()
            except Exception as e:  # jeden pokazený web nesmie zastaviť ostatné
                najdene, ok = {}, False
                self.chyby.append(f"{meno}: chyba v bote ({type(e).__name__}: {e})")
                traceback.print_exc()
            ok_zdroje[meno] = ok
            kandidati.update(najdene)

        stare = nacitaj(CARS_JSON, {})
        stare_auta = {a["id"]: a for a in stare.get("auta", [])} if not stare.get("ukazka") else {}

        vysledok, novych_detailov = {}, 0
        for iid, a in kandidati.items():
            dovod = self.predfilter(a)
            if dovod:
                self.vyradene[dovod] += 1
                self.zapis_vyradene(a, dovod)
                continue
            if iid in self.stav["vyradene"] and iid not in self.stav["detaily"]:
                self.vyradene[self.stav["vyradene"][iid][0]] += 1
                self.zapis_vyradene(a, self.stav["vyradene"][iid][0])
                continue
            if iid not in self.stav["detaily"]:
                if novych_detailov >= MAX_NOVYCH_DETAILOV:
                    continue      # dostaneme sa k nemu nabudúce
                novych_detailov += 1
            d = self.detail(a)
            if d is None:
                continue
            spolu = {**a, **{k: v for k, v in d.items() if v not in (None, "", [])}}
            if a.get("fotky") and not d.get("fotky"):
                spolu["fotky"] = a["fotky"]
            dovod = self.plny_filter(spolu)
            if dovod:
                self.vyradene[dovod] += 1
                self.zapis_vyradene(spolu, dovod)
                self.stav["vyradene"][iid] = [dovod, teraz_utc().isoformat(timespec="seconds")]
                continue
            vysledok[iid] = spolu

        # pri bežnej kontrole necháme aj autá z minula (nevideli sme všetky strany)
        for iid, a in stare_auta.items():
            if iid in vysledok:
                continue
            zdroj_ok = ok_zdroje.get(a.get("zdroj"), False)
            if self.plne and zdroj_ok:
                continue      # pri plnom prehľade zmizlo z webu = predané / zmazané
            if self.predfilter(a) or self.plny_filter(a):
                continue      # pravidlá sa medzitým zmenili
            vysledok[iid] = a

        # zlúč rovnaké autá z viacerých webov (rovnaký názov + cena)
        unikatne, kluce = {}, {}
        for iid, a in vysledok.items():
            k = (re.sub(r"[^a-z0-9]", "", bez_diakritiky(a["nazov"]))[:30], a.get("cena"))
            if k in kluce:
                povodne = unikatne[kluce[k]]
                povodne.setdefault("aj_na", [])
                if a["zdroj"] not in povodne["aj_na"] and a["zdroj"] != povodne["zdroj"]:
                    povodne["aj_na"].append(a["zdroj"])
                continue
            kluce[k] = iid
            unikatne[iid] = a

        auta = []
        nove = []
        for iid, a in unikatne.items():
            a = obohat(a, self.geo)
            if iid not in self.stav["videne"]:
                self.stav["videne"][iid] = teraz_utc().isoformat(timespec="seconds")
                nove.append(a)
            a["prvy_krat"] = self.stav["videne"][iid]
            a["nove"] = a["prvy_krat"] >= (teraz_utc() - timedelta(hours=12)).isoformat()
            auta.append(a)
        auta.sort(key=lambda x: x["prvy_krat"], reverse=True)

        # ---------- fotky: stiahnuť do appky (nové autá najprv) ----------
        novych_fotiek = 0
        for a in auta:
            hotove = os.path.exists(os.path.join(fotky.PRIECINOK, fotky.priecinok_auta(a["id"]), "hotovo.txt"))
            if not hotove:
                if novych_fotiek >= 60:
                    a["foto_lokal"] = []
                    continue
                novych_fotiek += 1
            try:
                a["foto_lokal"] = fotky.stiahni_vsetky(self.web, a)
                obal = fotky.vyber_obal(a["id"], a["foto_lokal"])
                if obal and a["foto_lokal"] and a["foto_lokal"][0] != obal:
                    # titulná fotka (auto) ide na začiatok galérie, ostatné ostávajú v pôvodnom poradí
                    a["foto_lokal"] = [obal] + [f for f in a["foto_lokal"] if f != obal]
                a["nahlad"] = fotky.nahlad(a["id"], obal) if obal else None
                a["foto_auta_v_inzerate"] = bool(a["foto_lokal"]) and not obal
            except Exception as e:
                a["foto_lokal"] = []
                self.chyby.append(f"Fotky pre {a['nazov'][:40]}: {type(e).__name__}")
        bez_fotiek = sum(1 for a in auta if not a.get("foto_lokal"))
        if bez_fotiek:
            self.chyby.append(f"{bez_fotiek} áut zatiaľ bez stiahnutých fotiek (dotiahnu sa pri ďalšom behu).")

        # ---------- upozornenia ----------
        if self.upozornenia and notify.NTFY_TOPIC and not self.stav.get("ntfy_ok"):
            self.stav["ntfy_ok"] = bool(notify.uvitanie(len(auta)))
        if self.upozornenia:
            if self.prvy_beh:
                notify.prehlad(auta, 0)
            else:
                for a in nove:
                    if a.get("foto_lokal") and notify.APP_URL:
                        a["foto_notifikacia"] = f"{notify.APP_URL}/{a['foto_lokal'][0]}"
                if len(nove) <= MAX_UPOZORNENI:
                    for a in nove:
                        notify.nove_auto(a)
                else:
                    notify.prehlad(nove, len(nove))
                if self.cas_prehladu:
                    posledny = self.stav.get("posledny_prehlad")
                    od_posledneho = [a for a in auta if not posledny or a["prvy_krat"] > posledny]
                    notify.prehlad(auta, len(od_posledneho))
            if not any(ok_zdroje.values()):
                notify.chyba("Nepodarilo sa načítať žiadnu stránku. " + "; ".join(self.chyby[:3]))
        if self.cas_prehladu or self.prvy_beh:
            self.stav["prehlady"] = (self.stav["prehlady"] + [self.slot])[-20:]
            self.stav["posledny_prehlad"] = teraz_utc().isoformat(timespec="seconds")

        # ---------- uloženie ----------
        for z in self.zdroje:
            z["najdene"] = sum(1 for a in auta if a["zdroj"] == z["nazov"])
        self.chyby.extend(self.web.chyby[:10])
        data = {
            "aktualizovane": teraz_utc().isoformat(timespec="seconds"),
            "auta": auta,
            "report": {
                "rezim": "plný prehľad (všetky strany)" if self.plne else "rýchla kontrola (prvé strany)",
                "trvanie_s": int((teraz_utc() - start).total_seconds()),
                "stiahnute_stranky": self.web.pocet,
                "zdroje": self.zdroje,
                "vyradene": dict(self.vyradene.most_common()),
                "vyradene_inzeraty": self.vyradene_zoznam,
                "chyby": self.chyby,
                "nove_teraz": len(nove),
                # autá, ku ktorým ešte nemáme poznámky o modeli – doplní ich úloha „Informácie o modeloch“
                "modely_bez_info": sorted({a["nazov"] for a in auta if not a.get("model")})[:60],
            },
        }
        uloz(CARS_JSON, data)
        fotky.uprac([a["id"] for a in auta])
        try:
            pravidla.uloz(notify.APP_URL)
        except OSError:
            pass
        self.uprac()
        uloz(STAV_JSON, self.stav)
        self.geo.uloz()
        print(f"Hotovo: {len(auta)} áut, {len(nove)} nových, {self.web.pocet} stránok, režim "
              f"{'plný' if self.plne else 'rýchly'}, chyby: {len(self.chyby)}")
        for c in self.chyby:
            print("  !", c)
        return data

    def uprac(self):
        hranica = (teraz_utc() - timedelta(days=21)).isoformat()
        aktualne = {a["id"] for a in nacitaj(CARS_JSON, {}).get("auta", [])}
        self.stav["detaily"] = {k: v for k, v in self.stav["detaily"].items()
                                if k in aktualne or v.get("stiahnute", "") > hranica}
        self.stav["vyradene"] = {k: v for k, v in self.stav["vyradene"].items() if v[1] > hranica}
        self.stav["videne"] = {k: v for k, v in self.stav["videne"].items()
                               if k in aktualne or v > (teraz_utc() - timedelta(days=60)).isoformat()}


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--plne", action="store_true", help="prejsť všetky strany")
    p.add_argument("--bez-upozorneni", action="store_true")
    args = p.parse_args(argv)
    Beh(plne=args.plne, upozornenia=not args.bez_upozorneni).spusti()


if __name__ == "__main__":
    sys.exit(main())
