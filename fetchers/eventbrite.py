"""
Eventbrite ha rimosso l'API di ricerca pubblica eventi nel 2023.
La chiave API è valida solo per accedere agli eventi di cui sei organizzatore.

Per ora questo fetcher fa scraping del sito Eventbrite Bologna come fallback,
e restituisce lista vuota senza errori se non trova nulla.
"""

import re
import requests
from datetime import datetime, date
from bs4 import BeautifulSoup


def fetch_eventbrite_events(token: str, start_date: date, end_date: date) -> list[dict]:
    """Tenta scraping Eventbrite Bologna — API pubblica non più disponibile."""
    events = []
    try:
        # Eventbrite search page (public, no API needed)
        url = (
            "https://www.eventbrite.it/d/italy--bologna/events/"
            f"?start_date={start_date.isoformat()}&end_date={end_date.isoformat()}"
        )
        r = requests.get(
            url,
            timeout=12,
            headers={
                "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                              "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0 Safari/537.36"
            },
        )
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "lxml")

        # Eventbrite renders via React — cerca i dati JSON embeddati
        scripts = soup.find_all("script", type="application/ld+json")
        for script in scripts:
            try:
                import json
                data = json.loads(script.string or "")
                items = data if isinstance(data, list) else [data]
                for item in items:
                    if item.get("@type") not in ("Event", "MusicEvent"):
                        continue
                    ev = _parse_jsonld(item)
                    if ev:
                        events.append(ev)
            except Exception:
                continue

        # Fallback: cerca card evento nel markup
        if not events:
            cards = soup.find_all("div", attrs={"data-event-id": True})
            for card in cards[:30]:
                name_tag = card.find(["h2", "h3", "p"], class_=lambda c: c and "title" in (c or "").lower())
                if name_tag:
                    events.append({
                        "name": name_tag.get_text(strip=True),
                        "start_date": datetime.combine(start_date, datetime.min.time()),
                        "end_date": datetime.combine(start_date, datetime.min.time()),
                        "venue": "Bologna",
                        "category": "Evento",
                        "expected_attendance": None,
                        "source": "Eventbrite",
                        "url": "",
                        "description": "",
                    })
    except Exception:
        pass

    return events


def _parse_jsonld(item: dict) -> dict | None:
    try:
        name = item.get("name", "")
        if not name:
            return None

        location = item.get("location") or {}
        venue_name = location.get("name", "") if isinstance(location, dict) else ""

        start_dt = _parse_dt(item.get("startDate", ""))
        end_dt = _parse_dt(item.get("endDate", item.get("startDate", "")))

        return {
            "name": name,
            "start_date": start_dt,
            "end_date": end_dt,
            "venue": venue_name or "Bologna",
            "category": "Evento",
            "expected_attendance": None,
            "source": "Eventbrite",
            "url": item.get("url", ""),
            "description": str(item.get("description", ""))[:200],
        }
    except Exception:
        return None


def _parse_dt(s: str) -> datetime:
    if not s:
        return datetime.now()
    for fmt in ("%Y-%m-%dT%H:%M:%S%z", "%Y-%m-%dT%H:%M:%S", "%Y-%m-%d"):
        try:
            dt = datetime.strptime(s[:19], fmt[:len(fmt.replace("%z",""))])
            return dt
        except Exception:
            continue
    return datetime.now()
