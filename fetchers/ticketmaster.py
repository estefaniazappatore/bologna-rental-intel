import requests
from datetime import datetime, date


TM_BASE = "https://app.ticketmaster.com/discovery/v2"


def fetch_ticketmaster_events(apikey: str, start_date: date, end_date: date) -> list[dict]:
    if not apikey:
        return []

    events = []

    for page in range(5):  # Max 5 pages (200 events each)
        params = {
            "apikey": apikey,
            "city": "Bologna",
            "countryCode": "IT",
            "startDateTime": _fmt_dt(datetime.combine(start_date, datetime.min.time())),
            "endDateTime": _fmt_dt(datetime.combine(end_date, datetime.max.time())),
            "size": 200,
            "page": page,
            "sort": "date,asc",
        }
        try:
            r = requests.get(f"{TM_BASE}/events.json", params=params, timeout=15)
            r.raise_for_status()
            data = r.json()
        except Exception:
            break

        embedded = data.get("_embedded", {})
        raw_events = embedded.get("events", [])
        for ev in raw_events:
            parsed = _parse(ev)
            if parsed:
                events.append(parsed)

        page_info = data.get("page", {})
        if page + 1 >= page_info.get("totalPages", 1):
            break

    return events


def _parse(ev: dict) -> dict | None:
    try:
        dates = ev.get("dates", {})
        start = dates.get("start", {})
        end = dates.get("end", {})

        start_date_str = start.get("localDate", "")
        start_time_str = start.get("localTime", "20:00:00")
        end_date_str = end.get("localDate") or start_date_str

        start_dt = _parse_dt(start_date_str, start_time_str)
        end_dt = _parse_dt(end_date_str, "23:59:59")

        venues = ev.get("_embedded", {}).get("venues", [])
        venue_name = venues[0].get("name", "N/D") if venues else "N/D"

        cls_list = ev.get("classifications", [{}])
        cls = cls_list[0] if cls_list else {}
        segment = cls.get("segment", {}).get("name", "")
        genre = cls.get("genre", {}).get("name", "")
        category = f"{segment} - {genre}".strip(" -") if genre and genre != "Undefined" else segment

        return {
            "name": ev.get("name", "N/D"),
            "start_date": start_dt,
            "end_date": end_dt,
            "venue": venue_name,
            "category": category or "Spettacolo",
            "expected_attendance": None,
            "source": "Ticketmaster",
            "url": ev.get("url", ""),
            "description": "",
        }
    except Exception:
        return None


def _fmt_dt(dt: datetime) -> str:
    return dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def _parse_dt(date_str: str, time_str: str) -> datetime:
    try:
        return datetime.strptime(f"{date_str} {time_str}", "%Y-%m-%d %H:%M:%S")
    except Exception:
        return datetime.now()
