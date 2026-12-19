# =====================================================================
#  NASTAVENIA BOTA – tu môžeš meniť, čo bot hľadá
#  (po zmene ulož súbor; na GitHube stačí upraviť a dať "Commit")
# =====================================================================

# Najvyššia cena v eurách
MAX_CENA = 2000

# Najnižšia cena – lacnejšie inzeráty sú väčšinou diely alebo splátky
MIN_CENA = 300

# Odkiaľ sa počítajú kilometre (Bratislava)
DOMOV_NAZOV = "BA"
DOMOV_LAT = 48.1486
DOMOV_LON = 17.1077

# Časové pásmo pre prehľady (8:00, 17:00, 22:00)
CASOVE_PASMO = "Asia/Bangkok"   # keď budeš doma, zmeň na "Europe/Bratislava"
HODINY_PREHLADU = [8, 17, 22]

# Výrazy, ktoré bot hľadá na Bazoši (každý môže ukázať iné autá)
HLADANE_VYRAZY = [
    "lpg",
    "plyn",
    "benzín+lpg",
    "benzín+plyn",
    "hybrid",
    "elektromobil",
]

# Pri bežnej kontrole (každých 30 min) stačí pár prvých strán – tam sú nové inzeráty.
STRANY_BEZNE = 3
# Pri prehľade (3× denne) sa prejde všetko.
STRANY_PLNE = 15

# ---------------------------------------------------------------------
#  AUTÁ, KTORÉ NECHCEŠ (Filipov zoznam). Hľadá sa v názve inzerátu.
#  Každý riadok: (značka/model, motor alebo None = všetky motory)
# ---------------------------------------------------------------------
NECHCEM = [
    ("octavi[a-z]*|oktavi[a-z]*", None),            # Škoda Octavia – všetky generácie
    ("ceed|cee'd|cee d", "1.6"),  # Kia Ceed 1.6
    ("passat", None),             # VW Passat
    ("c4", "1.6"),                # Citroën C4 1.6 (vysoká spotreba)
    ("v50", None),                # Volvo V50
    ("astra", "1.6"),             # Opel Astra 1.6
    ("focus", "1.6"),             # Ford Focus 1.6
    ("leon", "1.6"),              # Seat Leon 1.6
    ("a3", "1.6"),                # Audi A3 1.6
    ("pt cruiser|pt-cruiser", None),
    ("c-max|cmax|c max", None),   # Ford C-Max
    ("a4", None),                 # Audi A4
    ("fabia combi|fabia kombi|fabia ii combi|fabia 2 combi|fabia sedan combi", None),
    ("dacia|logan|sandero|duster|lodgy|dokker", None),   # žiadne Dacie
    ("mercedes c|mercedes benz c|mercedes-benz c|mb c|c ?(160|180|200|220|230|240|250|270|280|320)( ?k| ?kompressor| ?cdi)?|c-trieda|c trieda|c-class|c class|c-klasse", None),  # Mercedes C – nechce
    ("altea", None),              # Seat Altea – nechce
    ("magentis", "2.0"),          # Kia Magentis 2.0 – nechce
    ("felici[a-z]*|felíci[a-z]*", None),    # Škoda Felicia – nechce
    ("golf", "1.6"),              # VW Golf 1.6 – nechce
    ("vaz|lada|ziguli|zhiguli|zigulik", None),  # VAZ / Lada – nechce
    ("mazda ?6|mazda6", None),     # Mazda 6 – nechce
    ("clk", None),                # Mercedes CLK – nechce
    ("renault|clio|megane|mégane|scenic|scénic|laguna|kangoo|thalia|twingo|modus|espace|fluence|captur|zoe|trafic|master", None),  # žiadne Renaulty
]

# Veľké autá, SUV, dodávky a kombi – nechceme (Filip chce malé/stredné hatchbacky a sedany)
NIE_TYP_AUTA = [
    # kombi
    r"\bkombi\b", r"\bcombi\b", r"\bvariant\b", r"\btouring\b", r"\bcaravan\b", r"\bwagon\b",
    r"\bestate\b", r"\bbreak\b", r"\bgrand ?tour", r"\bsports? ?tourer\b", r"\bsportswagon\b",
    r"\bavant\b", r"\bsw\b",
    # SUV a terénne
    r"\bsuv\b", r"\b4x4\b", r"\bkodiaq\b", r"\bkaroq\b", r"\byeti\b", r"\bsportage\b", r"\btucson\b",
    r"\bsanta ?fe\b", r"\bix35\b", r"\bqashqai\b", r"\bx-?trail\b", r"\bra[vw] ?4\b", r"\blincoln\b", r"\bnavigator\b", r"\bhummer\b", r"\bcadillac\b", r"\bcr-?v\b",
    r"\bkuga\b", r"\bxc ?\d0\b", r"\boutlander\b", r"\bpajero\b", r"\bgrand vitara\b",
    r"\btouareg\b", r"\btiguan\b", r"\bq[3578]\b", r"\bx[1356]\b", r"\bmercedes.{0,15}\b(ml|gl[ack]?) ?\d",
    r"\bcaptiva\b", r"\bfreelander\b", r"\bdiscovery\b", r"\brange rover\b", r"\bcayenne\b",
    r"\bjeep\b", r"\bforester\b", r"\bsorento\b", r"\bterrano\b", r"\bpathfinder\b", r"\bnavara\b",
    r"\bl ?200\b", r"\bhilux\b",
    # dodávky a veľké MPV
    r"\bsharan\b", r"\balhambra\b", r"\bgalaxy\b", r"\bs-?max\b", r"\bberlingo\b", r"\bpartner\b",
    r"\bcaddy\b", r"\bdoblo\b", r"\bcombo\b", r"\btransporter\b", r"\bmultivan\b", r"\bcaravelle\b",
    r"\bmovano\b", r"\bvivaro\b", r"\bducato\b", r"\bjumper\b", r"\bboxer\b", r"\bsprinter\b",
    r"\bvito\b", r"\bviano\b", r"\bvoyager\b", r"\bzafira\b", r"\btouran\b", r"\bc8\b", r"\b807\b",
    r"\bxsara picasso\b", r"\bc4 picasso\b", r"\bmaster\b", r"\btransit\b", r"\bdodávk", r"\bdodavk",
    # veľké a luxusné
    r"\bmercedes.{0,15}\b[es] ?\d{3}\b", r"\bmercedes.{0,15}\b[es][- ]?(trieda|klasse|class)",
    r"\bbmw.{0,5}\b[567]\d{2}", r"\bbmw.{0,5}\b[567] ?(series|séria|rad)", r"\baudi.{0,3}\ba[68]\b",
    r"\bphaeton\b", r"\bsuperb\b",
]

# Slová, podľa ktorých poznáme, že nejde o auto (diely, výkup, dopyt...)
NIE_JE_AUTO = [
    r"^\s*motor\b", r"^\s*prevodovk", r"^\s*(náhradné )?diely\b", r"^\s*rozpredám", r"^\s*rozpredam",
    r"^\s*pneu", r"^\s*disky\b", r"^\s*kolesá", r"^\s*riadiac", r"^\s*starter\b", r"^\s*alternátor",
    r"^\s*lpg (sada|nádrž|nadrz|redukt|systém|komplet)", r"^\s*nádrž", r"^\s*multiventil",
    r"\bkúpim\b", r"\bkupim\b", r"\bhľadám\b", r"\bhladam\b", r"\bvýkup\b", r"\bvykup\b",
    r"\bna diely\b", r"\bna náhradné diely\b", r"\bvýmena za\b",
    r"\begr\b", r"\bventil\b", r"kompresor", r"^\s*turbo\b", r"john ?deere", r"\bštartér", r"\bstarter\b",
    r"\balternátor", r"\bkatalyzátor", r"\bnádrž\b", r"\btlmiče?\b", r"\bdisky\b", r"\bpneumatik",
    r"\bsvetl[oá]\b", r"\bnárazník", r"\bnaraznik", r"\bdvere\b", r"\bsedačk", r"\briadiaca jednotka", r"\bkábel",
    r"\bbatéria\b", r"\bnabíjačk",
]

# Podvodné/splátkové ceny (napr. "stačí mať 1.899 € + splátka")
SPLATKY = [r"splátk", r"splatk", r"akontác", r"akontac", r"paušál", r"pausal", r"stačí mať", r"staci mat",
           r"mesačne", r"mesacne", r"leasing", r"lízing"]
