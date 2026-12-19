# Vyhľadávač áut – návod

Bot každých 30 minút prehľadá **Bazoš.sk, Autobazar.sk a Autobazar.eu**, vyberie autá podľa tvojich pravidiel
(do 2 000 €, LPG / hybrid / elektro, bez nechcených modelov), uloží ich do appky a pošle notifikáciu na každé nové auto.
O 8:00, 17:00 a 22:00 pošle súhrnný prehľad.

## 1. Appka na mobile
- **iPhone:** otvor odkaz na appku v **Safari** → tlačidlo Zdieľať → **Pridať na plochu**.
- **Android:** otvor odkaz v **Chrome** → menu ⋮ → **Pridať na plochu / Inštalovať aplikáciu**.

## 2. Notifikácie (appka ntfy, zadarmo)
1. Nainštaluj appku **ntfy** (App Store / Google Play).
2. Ťukni **+** a zadaj názov kanála (dostaneš ho od Clauda). Server nechaj predvolený `ntfy.sh`.
3. Hotovo – nové autá ti budú chodiť ako notifikácie. Ťuknutím sa otvorí detail auta v appke.

## 3. Ladenie
- V detaile auta: **Nechcem** → skryť auto alebo celý model.
- V záložke **Ladenie** → „Skopírovať všetko pre Clauda“ → vlož do chatu s Claudom, on upraví bota.
- Pravidlá sú v súbore `bot/config.py` a zverejnené na `…/pravidla.txt` (číta ich aj Muse).

## 4. Ručné spustenie
GitHub → repozitár → **Actions** → „Hľadaj autá“ → **Run workflow** (zaškrtni „plný prehľad“, ak chceš všetky strany).

## 5. Keď niečo nejde
V appke záložka **Report** ukáže, ktoré weby sa podarilo prehľadať a čo zlyhalo.
Ak niektorý web zmení vzhľad, napíš Claudovi – upraví bota.

## Súbory
- `bot/` – program bota (Python)
- `bot/config.py` – tvoje pravidlá (cena, nechcené modely…)
- `bot/model_notes.json` – výhody, nevýhody, spoločné diely a skúsenosti z fór k modelom
- `docs/` – appka (stránka) a dáta `docs/data/cars.json`
- `.github/workflows/hladaj-auta.yml` – automatické spúšťanie každých 30 minút
