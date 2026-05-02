"""
Calcolo impatto evento sulla domanda di affitti brevi a Bologna.

Score composito 0-100 (pesi separati per evitare overflow):
  Fonte      max 12 pt
  Categoria  max 25 pt  (scalato su 25, non il valore raw)
  Presenze   max 30 pt
  Venue      max 20 pt
  Durata     max 13 pt
  TOTALE max = 100

Soglie:
  CRITICO  ≥ 88  → fiere giganti (Cosmoprof, Eima, Cersaie)
  ALTO     ≥ 60  → fiere medie, grandi concerti, conferenze importanti
  MEDIO    ≥ 35  → concerti medi, eventi locali significativi
  BASSO    <  35 → piccoli eventi

Moltiplicatore prezzo: continuo, interpolato dal raw score.
  score 100 → ×2.00   score 88 → ×1.80   score 60 → ×1.50
  score 35  → ×1.20   score  0 → ×1.05
"""

VENUE_CAPACITIES: dict[str, int] = {
    "bolognafiere": 500_000,
    "unipol arena": 10_000,
    "stadio renato dall'ara": 36_000,
    "palazzo dello sport": 6_000,
    "parco nord": 50_000,
    "piazza maggiore": 30_000,
    "estragon club": 1_500,
    "locomotiv club": 600,
    "teatro comunale": 1_050,
    "teatro europauditorium": 2_700,
}

# Peso relativo per categoria (0-100, verrà scalato a max 25 pt)
CATEGORY_WEIGHT: dict[str, int] = {
    "cosmesi/bellezza": 100,
    "macchine agricole": 100,
    "ceramica/edilizia": 92,
    "moda/pelletteria": 80,
    "business/b2b": 80,
    "alimentare/salute": 75,
    "fiera": 72,
    "arte/cultura": 68,
    "editoria/cultura": 62,
    "business & professional": 62,
    "conference": 58,
    "music - pop": 55,
    "music - rock": 52,
    "music - hip-hop/rap": 52,
    "sports - football": 60,
    "sports": 50,
    "music": 45,
    "arts & theatre": 40,
    "spettacolo": 35,
    "altro": 22,
}

# Soglie: (score_min, label, demand_label)
IMPACT_THRESHOLDS: list[tuple[int, str, str]] = [
    (88, "CRITICO", "+60-90% domanda stimata"),
    (60, "ALTO",    "+30-55% domanda stimata"),
    (35, "MEDIO",   "+15-25% domanda stimata"),
    (0,  "BASSO",   "+5-10% domanda stimata"),
]

# Moltiplicatore prezzo — punti di controllo per interpolazione lineare
# (score, multiplier)
_MULT_CURVE: list[tuple[int, float]] = [
    (100, 2.00),
    (88,  1.80),
    (60,  1.45),
    (35,  1.20),
    (0,   1.05),
]


def _interpolate_multiplier(score: int) -> float:
    for i, (s_hi, m_hi) in enumerate(_MULT_CURVE[:-1]):
        s_lo, m_lo = _MULT_CURVE[i + 1]
        if score >= s_lo:
            t = (score - s_lo) / (s_hi - s_lo)
            return round(m_lo + t * (m_hi - m_lo), 2)
    return 1.05


def score_event(row) -> tuple[str, int, str, float]:
    """Restituisce (label, score, demand_increase, price_multiplier)."""
    score = 0.0

    # 1. Fonte — BolognaFiere parte avvantaggiata (max 12 pt)
    source = str(row.get("source", "")).lower()
    if "bolognafiere" in source:
        score += 12

    # 2. Categoria (max 25 pt, scalato dal peso relativo)
    category = str(row.get("category", "")).lower()
    cat_weight = 22  # default
    for key, val in CATEGORY_WEIGHT.items():
        if key in category:
            cat_weight = max(cat_weight, val)
    score += (cat_weight / 100) * 25

    # 3. Presenze attese (max 30 pt)
    attendance = row.get("expected_attendance") or 0
    if attendance >= 200_000:
        score += 30
    elif attendance >= 100_000:
        score += 25
    elif attendance >= 50_000:
        score += 19
    elif attendance >= 20_000:
        score += 13
    elif attendance >= 5_000:
        score += 8
    elif attendance >= 1_000:
        score += 4
    elif attendance >= 200:
        score += 2

    # 4. Venue / capienza (max 20 pt)
    venue = str(row.get("venue", "")).lower()
    for venue_key, capacity in VENUE_CAPACITIES.items():
        if venue_key in venue:
            if capacity >= 100_000:
                score += 20
            elif capacity >= 20_000:
                score += 14
            elif capacity >= 5_000:
                score += 9
            elif capacity >= 1_000:
                score += 5
            break

    # 5. Durata (max 13 pt)
    try:
        duration = max(1, (row["end_date"] - row["start_date"]).days + 1)
        score += min(duration * 2.6, 13)
    except Exception:
        pass

    score = int(min(score, 100))

    for threshold, label, demand in IMPACT_THRESHOLDS:
        if score >= threshold:
            return label, score, demand, _interpolate_multiplier(score)

    return "BASSO", score, "+5-10% domanda stimata", _interpolate_multiplier(score)


def get_impact_emoji(impact: str) -> str:
    return {"CRITICO": "🔴", "ALTO": "🟠", "MEDIO": "🟡", "BASSO": "🟢"}.get(impact, "⚪")


IMPACT_COLORS: dict[str, str] = {
    "CRITICO": "#e74c3c",
    "ALTO":    "#e67e22",
    "MEDIO":   "#f1c40f",
    "BASSO":   "#2ecc71",
}
