import requests
from datetime import datetime, date
from bs4 import BeautifulSoup


# Fiere ricorrenti BolognaFiere — aggiornate al 2026/2027
# I dati di presenze sono medie storiche ufficiali
KNOWN_FAIRS = [
    # ── 2026 ──────────────────────────────────────────────────────────────────
    {
        "name": "SANA - Salone del Naturale",
        "start_date": "2026-09-10",
        "end_date": "2026-09-13",
        "category": "Alimentare/Salute",
        "expected_attendance": 45000,
        "description": "Salone internazionale del biologico e del naturale",
    },
    {
        "name": "Cersaie",
        "start_date": "2026-09-28",
        "end_date": "2026-10-02",
        "category": "Ceramica/Edilizia",
        "expected_attendance": 110000,
        "description": "Salone internazionale della ceramica per l'architettura",
    },
    {
        "name": "Lineapelle",
        "start_date": "2026-09-23",
        "end_date": "2026-09-25",
        "category": "Moda/Pelletteria",
        "expected_attendance": 35000,
        "description": "Fiera internazionale pelletteria, accessori e tessuti",
    },
    {
        "name": "Eima International",
        "start_date": "2026-11-11",
        "end_date": "2026-11-15",
        "category": "Macchine Agricole",
        "expected_attendance": 300000,
        "description": "Esposizione internazionale macchine per l'agricoltura (biennale)",
    },
    # ── 2027 ──────────────────────────────────────────────────────────────────
    {
        "name": "Artefiera",
        "start_date": "2027-01-29",
        "end_date": "2027-02-01",
        "category": "Arte/Cultura",
        "expected_attendance": 50000,
        "description": "Arte moderna e contemporanea",
    },
    {
        "name": "Marca",
        "start_date": "2027-01-20",
        "end_date": "2027-01-21",
        "category": "Business/B2B",
        "expected_attendance": 25000,
        "description": "Fiera della marca del distributore e del private label",
    },
    {
        "name": "Lineapelle",
        "start_date": "2027-02-17",
        "end_date": "2027-02-19",
        "category": "Moda/Pelletteria",
        "expected_attendance": 35000,
        "description": "Fiera internazionale pelletteria, accessori e tessuti",
    },
    {
        "name": "Cosmoprof Worldwide Bologna",
        "start_date": "2027-03-25",
        "end_date": "2027-03-28",
        "category": "Cosmesi/Bellezza",
        "expected_attendance": 260000,
        "description": "La più grande fiera mondiale della cosmetica professionale",
    },
    {
        "name": "Bologna Children's Book Fair",
        "start_date": "2027-03-29",
        "end_date": "2027-04-01",
        "category": "Editoria/Cultura",
        "expected_attendance": 32000,
        "description": "Fiera internazionale del libro per ragazzi",
    },
    {
        "name": "SANA - Salone del Naturale",
        "start_date": "2027-09-09",
        "end_date": "2027-09-12",
        "category": "Alimentare/Salute",
        "expected_attendance": 45000,
        "description": "Salone internazionale del biologico e del naturale",
    },
    {
        "name": "Cersaie",
        "start_date": "2027-09-27",
        "end_date": "2027-10-01",
        "category": "Ceramica/Edilizia",
        "expected_attendance": 110000,
        "description": "Salone internazionale della ceramica per l'architettura",
    },
]


def fetch_bolognafiere_events(start_date: date, end_date: date) -> list[dict]:
    events = []

    # Prova prima il live scraping
    scraped = _scrape_bolognafiere()
    scraped_keys = set()
    for ev in scraped:
        events.append(ev)
        scraped_keys.add(ev["name"].lower()[:30])

    # Integra con le fiere note (evita duplicati)
    for fair in KNOWN_FAIRS:
        if fair["name"].lower()[:30] in scraped_keys:
            continue
        try:
            start_dt = datetime.strptime(fair["start_date"], "%Y-%m-%d")
            end_dt = datetime.strptime(fair["end_date"], "%Y-%m-%d").replace(hour=23, minute=59)
            events.append({
                "name": fair["name"],
                "start_date": start_dt,
                "end_date": end_dt,
                "venue": "BolognaFiere",
                "category": fair["category"],
                "expected_attendance": fair["expected_attendance"],
                "source": "BolognaFiere",
                "url": "https://www.bolognafiere.it",
                "description": fair["description"],
            })
        except Exception:
            continue

    # Filtra per range di date
    return [
        e for e in events
        if e["start_date"].date() <= end_date and e["end_date"].date() >= start_date
    ]


def _scrape_bolognafiere() -> list[dict]:
    """Scraping live del sito BolognaFiere — fallback silenzioso se fallisce."""
    events = []
    try:
        r = requests.get(
            "https://www.bolognafiere.it/en/fairs-and-events/",
            timeout=10,
            headers={"User-Agent": "Mozilla/5.0 (compatible; RentalIntelBot/1.0)"},
        )
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "lxml")

        # Cerca blocchi evento — la struttura può variare nel tempo
        containers = (
            soup.find_all("article", class_=lambda c: c and "event" in c.lower())
            or soup.find_all("li", class_=lambda c: c and ("fair" in c.lower() or "event" in c.lower()))
        )

        for item in containers[:40]:
            name_tag = item.find(["h2", "h3", "h4", "strong"])
            if not name_tag:
                continue
            name = name_tag.get_text(strip=True)
            if len(name) < 3:
                continue

            # Prova a trovare le date nel testo
            text = item.get_text(" ", strip=True)
            start_dt, end_dt = _extract_dates_from_text(text)

            events.append({
                "name": name,
                "start_date": start_dt,
                "end_date": end_dt,
                "venue": "BolognaFiere",
                "category": "Fiera",
                "expected_attendance": None,
                "source": "BolognaFiere (live)",
                "url": "https://www.bolognafiere.it",
                "description": text[:200],
            })
    except Exception:
        pass
    return events


def _extract_dates_from_text(text: str):
    """Estrae date dal testo grezzo — best effort."""
    import re
    now = datetime.now()
    patterns = [
        r"(\d{1,2})[/\-\.](\d{1,2})[/\-\.](\d{4})",
        r"(\d{4})[/\-\.](\d{1,2})[/\-\.](\d{1,2})",
    ]
    found = []
    for pattern in patterns:
        for m in re.finditer(pattern, text):
            try:
                groups = m.groups()
                if len(groups[0]) == 4:
                    dt = datetime(int(groups[0]), int(groups[1]), int(groups[2]))
                else:
                    dt = datetime(int(groups[2]), int(groups[1]), int(groups[0]))
                found.append(dt)
            except Exception:
                continue
    if len(found) >= 2:
        return min(found), max(found)
    if len(found) == 1:
        return found[0], found[0].replace(hour=23, minute=59)
    return now, now.replace(hour=23, minute=59)
