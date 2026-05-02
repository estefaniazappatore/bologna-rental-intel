"""
Dati Inside Airbnb per Bologna.
Dataset pubblico e gratuito — aggiornato periodicamente.
"""

import io
import gzip
import requests
import pandas as pd
import streamlit as st

# URL del dataset più recente disponibile (aggiornare se esce una versione nuova)
AIRBNB_DATA_URL = (
    "http://data.insideairbnb.com/italy/emilia-romagna/bologna/"
    "2024-09-19/data/listings.csv.gz"
)

ROOM_TYPE_LABELS: dict[str, str] = {
    "Entire home/apt": "Intera abitazione",
    "Private room": "Camera privata",
    "Shared room": "Camera condivisa",
    "Hotel room": "Camera d'albergo",
}


@st.cache_data(ttl=86_400, show_spinner=False)
def load_airbnb_data() -> pd.DataFrame | None:
    try:
        r = requests.get(AIRBNB_DATA_URL, timeout=30)
        r.raise_for_status()
        with gzip.open(io.BytesIO(r.content), "rb") as f:
            df = pd.read_csv(f, low_memory=False)

        df["price"] = (
            df["price"].astype(str)
            .str.replace(r"[$,€]", "", regex=True)
            .str.strip()
        )
        df["price"] = pd.to_numeric(df["price"], errors="coerce")
        df = df[(df["price"] > 15) & (df["price"] < 1500)]
        df["room_type_it"] = df["room_type"].map(ROOM_TYPE_LABELS).fillna(df["room_type"])
        return df
    except Exception:
        return None


def get_price_stats(df: pd.DataFrame) -> pd.DataFrame:
    if df is None or df.empty:
        return pd.DataFrame()

    stats = (
        df.groupby("room_type_it")["price"]
        .agg(
            prezzo_mediano="median",
            p25=lambda x: x.quantile(0.25),
            p75=lambda x: x.quantile(0.75),
            n_annunci="count",
        )
        .reset_index()
        .sort_values("prezzo_mediano", ascending=False)
    )
    return stats
