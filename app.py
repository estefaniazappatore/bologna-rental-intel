import calendar
from datetime import date, datetime, timedelta

import pandas as pd
import plotly.express as px
import streamlit as st
from dateutil.relativedelta import relativedelta

from fetchers.bolognafiere import fetch_bolognafiere_events
from fetchers.eventbrite import fetch_eventbrite_events
from fetchers.ticketmaster import fetch_ticketmaster_events
from utils.airbnb import get_price_stats, load_airbnb_data
from utils.impact import IMPACT_COLORS, get_impact_emoji, score_event

# ── Utility functions ──────────────────────────────────────────────────────

def _fmt_attendance(n) -> str:
    if not n or pd.isna(n):
        return "N/D"
    n = int(n)
    if n >= 1_000_000:
        return f"{n/1_000_000:.1f}M"
    if n >= 1_000:
        return f"{n/1_000:.0f}k"
    return str(n)


def _fmt_month(m: str) -> str:
    months_it = {
        "01": "Gennaio", "02": "Febbraio", "03": "Marzo", "04": "Aprile",
        "05": "Maggio",  "06": "Giugno",   "07": "Luglio", "08": "Agosto",
        "09": "Settembre", "10": "Ottobre", "11": "Novembre", "12": "Dicembre",
    }
    try:
        year, month = m.split("-")
        return f"{months_it.get(month, month)} {year}"
    except Exception:
        return m


# ── Config ─────────────────────────────────────────────────────────────────

st.set_page_config(
    page_title="Bologna Rental Intelligence",
    page_icon="🏠",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    div[data-testid="metric-container"] { background:#f8f9fa; padding:12px; border-radius:8px; }
    .impact-badge { display:inline-block; padding:2px 10px; border-radius:12px;
                    font-size:0.8rem; font-weight:600; color:#fff; }
    .critico-bg { background:#e74c3c; }
    .alto-bg    { background:#e67e22; }
    .medio-bg   { background:#d4ac0d; }
    .basso-bg   { background:#27ae60; }
    </style>
    """,
    unsafe_allow_html=True,
)

# ── Helpers ────────────────────────────────────────────────────────────────

IMPACT_ORDER = {"CRITICO": 4, "ALTO": 3, "MEDIO": 2, "BASSO": 1}


def impact_badge(impact: str) -> str:
    css = {"CRITICO": "critico-bg", "ALTO": "alto-bg", "MEDIO": "medio-bg", "BASSO": "basso-bg"}
    return f'<span class="impact-badge {css.get(impact,"basso-bg")}">{get_impact_emoji(impact)} {impact}</span>'


# ── Event loading ──────────────────────────────────────────────────────────

@st.cache_data(ttl=3600, show_spinner=False)
def load_events(start: date, end: date) -> pd.DataFrame:
    eb_token = st.secrets.get("EVENTBRITE_TOKEN", "")
    tm_key = st.secrets.get("TICKETMASTER_KEY", "")

    raw: list[dict] = []

    with st.spinner("Caricamento eventi Eventbrite…"):
        raw.extend(fetch_eventbrite_events(eb_token, start, end))

    with st.spinner("Caricamento eventi Ticketmaster…"):
        raw.extend(fetch_ticketmaster_events(tm_key, start, end))

    with st.spinner("Caricamento fiere BolognaFiere…"):
        raw.extend(fetch_bolognafiere_events(start, end))

    if not raw:
        return pd.DataFrame()

    df = pd.DataFrame(raw)
    df["start_date"] = pd.to_datetime(df["start_date"]).dt.tz_localize(None)
    df["end_date"] = pd.to_datetime(df["end_date"]).dt.tz_localize(None)

    # Deduplica per nome + data inizio (stesso evento da più fonti)
    df["_dedup_key"] = df["name"].str.lower().str[:40] + df["start_date"].dt.strftime("%Y%m%d")
    df = df.drop_duplicates(subset="_dedup_key").drop(columns="_dedup_key")

    # Scoring impatto
    scored = df.apply(lambda row: pd.Series(score_event(row)), axis=1)
    scored.columns = ["impact", "impact_score", "demand_increase", "price_multiplier"]
    df = pd.concat([df.reset_index(drop=True), scored], axis=1)

    df["impact_rank"] = df["impact"].map(IMPACT_ORDER)
    df = df.sort_values(["start_date", "impact_rank"], ascending=[True, False])

    return df


# ── Sidebar ────────────────────────────────────────────────────────────────

with st.sidebar:
    st.image("https://upload.wikimedia.org/wikipedia/commons/thumb/0/0c/Bologna_coat_of_arms.svg/120px-Bologna_coat_of_arms.svg.png", width=60)
    st.title("🏠 Rental Intel")
    st.caption("Bologna · Affitti brevi")
    st.divider()

    st.subheader("📅 Periodo")
    col_s, col_e = st.columns(2)
    with col_s:
        start_date = st.date_input("Da", value=date.today(), min_value=date.today() - timedelta(days=30))
    with col_e:
        end_date = st.date_input("A", value=date.today() + relativedelta(months=12))

    if end_date <= start_date:
        st.error("La data di fine deve essere successiva a quella di inizio.")
        st.stop()

    st.divider()
    st.subheader("🎚️ Filtro impatto")
    show_critico = st.checkbox("🔴 CRITICO", value=True)
    show_alto    = st.checkbox("🟠 ALTO",    value=True)
    show_medio   = st.checkbox("🟡 MEDIO",   value=True)
    show_basso   = st.checkbox("🟢 BASSO",   value=False)

    selected_impacts = (
        (["CRITICO"] if show_critico else [])
        + (["ALTO"]    if show_alto    else [])
        + (["MEDIO"]   if show_medio   else [])
        + (["BASSO"]   if show_basso   else [])
    )

    st.divider()
    if st.button("🔄 Aggiorna dati", type="primary", use_container_width=True):
        st.cache_data.clear()
        st.rerun()

    st.caption("Dati: Eventbrite · Ticketmaster · BolognaFiere · Inside Airbnb")

# ── Main ───────────────────────────────────────────────────────────────────

st.title("🏠 Bologna Rental Intelligence")
st.caption(f"Monitoraggio eventi e ottimizzazione prezzi — {start_date.strftime('%d/%m/%Y')} → {end_date.strftime('%d/%m/%Y')}")

with st.spinner("Caricamento eventi in corso…"):
    df_all = load_events(start_date, end_date)

if df_all.empty:
    st.warning("Nessun evento trovato nel periodo. Prova ad allargare il range di date.")
    st.stop()

df = df_all[df_all["impact"].isin(selected_impacts)] if selected_impacts else df_all

tab_dash, tab_cal, tab_list, tab_price = st.tabs(
    ["📊 Dashboard", "📅 Calendario", "📋 Lista eventi", "💰 Prezzi & Raccomandazioni"]
)

# ═══════════════════════════════════════════════════════════════════════════
# TAB 1 — DASHBOARD
# ═══════════════════════════════════════════════════════════════════════════

with tab_dash:
    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Totale eventi", len(df_all))
    c2.metric("🔴 Critici",    len(df_all[df_all["impact"] == "CRITICO"]))
    c3.metric("🟠 Alto",       len(df_all[df_all["impact"] == "ALTO"]))
    c4.metric("🟡 Medio",      len(df_all[df_all["impact"] == "MEDIO"]))
    c5.metric("🟢 Basso",      len(df_all[df_all["impact"] == "BASSO"]))

    st.divider()

    # Prossimi eventi ad alto impatto
    high = df_all[df_all["impact"].isin(["CRITICO", "ALTO"])].copy()
    high = high[high["start_date"] >= pd.Timestamp(date.today())].head(8)

    col_left, col_right = st.columns([1.6, 1])

    with col_left:
        st.subheader("🚨 Prossimi eventi ad alto impatto")
        if high.empty:
            st.info("Nessun evento critico/alto nel periodo selezionato.")
        else:
            for _, ev in high.iterrows():
                with st.expander(
                    f"{get_impact_emoji(ev['impact'])} **{ev['name']}** — "
                    f"{ev['start_date'].strftime('%d %b %Y')}"
                ):
                    a, b, c_ = st.columns(3)
                    a.markdown(f"📍 **Venue:** {ev.get('venue', 'N/D')}")
                    a.markdown(f"🗓️ {ev['start_date'].strftime('%d/%m/%Y')} → {ev['end_date'].strftime('%d/%m/%Y')}")
                    b.markdown(f"🏷️ **Categoria:** {ev.get('category', 'N/D')}")
                    b.markdown(f"👥 **Presenze:** {_fmt_attendance(ev.get('expected_attendance'))}")
                    b.markdown(f"📈 **Domanda:** {ev['demand_increase']}")
                    c_.metric("Moltiplicatore prezzo", f"×{ev['price_multiplier']:.2f}")
                    c_.markdown(f"🔗 [Dettagli]({ev.get('url', '#')})" if ev.get("url") else "")

    with col_right:
        st.subheader("📊 Distribuzione per fonte")
        src_counts = df_all["source"].value_counts().reset_index()
        src_counts.columns = ["Fonte", "N° eventi"]
        fig_src = px.pie(src_counts, names="Fonte", values="N° eventi", hole=0.4,
                         color_discrete_sequence=["#e74c3c", "#e67e22", "#3498db"])
        fig_src.update_layout(margin=dict(t=10, b=10, l=10, r=10), height=220)
        st.plotly_chart(fig_src, use_container_width=True)

        st.subheader("📊 Impatto per mese")
        df_all["mese"] = df_all["start_date"].dt.to_period("M").astype(str)
        monthly = df_all.groupby(["mese", "impact"]).size().reset_index(name="n")
        fig_bar = px.bar(
            monthly, x="mese", y="n", color="impact",
            color_discrete_map=IMPACT_COLORS,
            labels={"mese": "", "n": "", "impact": "Impatto"},
        )
        fig_bar.update_layout(margin=dict(t=10, b=10), height=220,
                               legend=dict(orientation="h", y=-0.3))
        st.plotly_chart(fig_bar, use_container_width=True)

# ═══════════════════════════════════════════════════════════════════════════
# TAB 2 — CALENDARIO
# ═══════════════════════════════════════════════════════════════════════════

with tab_cal:
    st.subheader("📅 Calendario eventi")

    df_cal = df_all.copy()
    df_cal["mese_periodo"] = df_cal["start_date"].dt.to_period("M")
    available_months = sorted(df_cal["mese_periodo"].unique().astype(str))

    if not available_months:
        st.info("Nessun evento nel periodo.")
    else:
        sel_month_str = st.selectbox(
            "Mese",
            available_months,
            index=0,
            format_func=lambda m: _fmt_month(m),
        )
        sel_year, sel_month = map(int, sel_month_str.split("-"))
        month_events = df_cal[df_cal["mese_periodo"].astype(str) == sel_month_str]

        # Griglia calendario
        day_names = ["Lun", "Mar", "Mer", "Gio", "Ven", "Sab", "Dom"]
        header_cols = st.columns(7)
        for i, dn in enumerate(day_names):
            header_cols[i].markdown(f"<center><b>{dn}</b></center>", unsafe_allow_html=True)

        cal_grid = calendar.monthcalendar(sel_year, sel_month)
        for week in cal_grid:
            week_cols = st.columns(7)
            for i, day in enumerate(week):
                if day == 0:
                    week_cols[i].write("")
                    continue
                current = date(sel_year, sel_month, day)
                day_evs = df_all[
                    (df_all["start_date"].dt.date <= current)
                    & (df_all["end_date"].dt.date >= current)
                ]
                if day_evs.empty:
                    week_cols[i].markdown(f"<center>{day}</center>", unsafe_allow_html=True)
                else:
                    top_impact = day_evs["impact_rank"].max()
                    emoji = {4: "🔴", 3: "🟠", 2: "🟡", 1: "🟢"}.get(top_impact, "")
                    week_cols[i].markdown(f"<center><b>{day}</b> {emoji}</center>", unsafe_allow_html=True)
                    for _, ev in day_evs.iterrows():
                        week_cols[i].caption(f"↳ {ev['name'][:18]}")

        # Dettaglio eventi del mese
        if not month_events.empty:
            st.divider()
            st.subheader(f"Eventi — {_fmt_month(sel_month_str)}")
            for _, ev in month_events.sort_values("start_date").iterrows():
                dur = (ev["end_date"].date() - ev["start_date"].date()).days + 1
                st.markdown(
                    f"{get_impact_emoji(ev['impact'])} **{ev['name']}** &nbsp;·&nbsp; "
                    f"{ev['start_date'].strftime('%d/%m')}–{ev['end_date'].strftime('%d/%m')} "
                    f"({dur}g) &nbsp;·&nbsp; _{ev.get('category', '')}_ &nbsp;·&nbsp; "
                    f"📈 {ev['demand_increase']}",
                    unsafe_allow_html=True,
                )

# ═══════════════════════════════════════════════════════════════════════════
# TAB 3 — LISTA EVENTI
# ═══════════════════════════════════════════════════════════════════════════

with tab_list:
    st.subheader("📋 Tutti gli eventi")

    search = st.text_input("🔍 Cerca evento", placeholder="es. Cosmoprof, concerto, fiera…")
    if search:
        mask = (
            df["name"].str.contains(search, case=False, na=False)
            | df["category"].str.contains(search, case=False, na=False)
            | df["venue"].str.contains(search, case=False, na=False)
        )
        df_show = df[mask]
    else:
        df_show = df

    display = df_show[[
        "name", "start_date", "end_date", "category", "venue",
        "impact", "demand_increase", "price_multiplier", "source"
    ]].copy()

    display["start_date"] = display["start_date"].dt.strftime("%d/%m/%Y")
    display["end_date"]   = display["end_date"].dt.strftime("%d/%m/%Y")
    display["impact_label"] = display["impact"].map(
        {"CRITICO": "🔴 CRITICO", "ALTO": "🟠 ALTO", "MEDIO": "🟡 MEDIO", "BASSO": "🟢 BASSO"}
    )

    st.dataframe(
        display[[
            "name", "start_date", "end_date", "category", "venue",
            "impact_label", "demand_increase", "price_multiplier", "source"
        ]],
        column_config={
            "name":           st.column_config.TextColumn("Evento", width="large"),
            "start_date":     st.column_config.TextColumn("Inizio"),
            "end_date":       st.column_config.TextColumn("Fine"),
            "category":       st.column_config.TextColumn("Categoria"),
            "venue":          st.column_config.TextColumn("Venue"),
            "impact_label":   st.column_config.TextColumn("Impatto"),
            "demand_increase":st.column_config.TextColumn("Δ Domanda"),
            "price_multiplier": st.column_config.NumberColumn("× Prezzo", format="×%.2f"),
            "source":         st.column_config.TextColumn("Fonte"),
        },
        use_container_width=True,
        hide_index=True,
        height=500,
    )

    csv_data = display.to_csv(index=False).encode("utf-8")
    st.download_button("⬇️ Esporta CSV", csv_data, "bologna_eventi.csv", "text/csv")

# ═══════════════════════════════════════════════════════════════════════════
# TAB 4 — PREZZI & RACCOMANDAZIONI
# ═══════════════════════════════════════════════════════════════════════════

with tab_price:
    st.subheader("💰 Analisi prezzi e raccomandazioni")

    col_data, col_rec = st.columns([1, 1.4])

    with col_data:
        st.markdown("#### 📊 Prezzi base Bologna (Inside Airbnb)")
        with st.spinner("Caricamento dati Airbnb…"):
            airbnb_df = load_airbnb_data()

        if airbnb_df is not None:
            stats = get_price_stats(airbnb_df)
            st.success(f"✅ {len(airbnb_df):,} annunci caricati")
            st.dataframe(
                stats,
                column_config={
                    "room_type_it":    st.column_config.TextColumn("Tipo alloggio"),
                    "prezzo_mediano":  st.column_config.NumberColumn("Mediana €/notte", format="€%.0f"),
                    "p25":             st.column_config.NumberColumn("P25 €", format="€%.0f"),
                    "p75":             st.column_config.NumberColumn("P75 €", format="€%.0f"),
                    "n_annunci":       st.column_config.NumberColumn("N° annunci"),
                },
                hide_index=True,
                use_container_width=True,
            )

            # Bar chart prezzi
            fig_p = px.bar(
                stats, x="room_type_it", y="prezzo_mediano",
                error_y=stats["p75"] - stats["prezzo_mediano"],
                error_y_minus=stats["prezzo_mediano"] - stats["p25"],
                labels={"room_type_it": "", "prezzo_mediano": "€/notte"},
                color="prezzo_mediano",
                color_continuous_scale="reds",
            )
            fig_p.update_layout(showlegend=False, coloraxis_showscale=False,
                                 margin=dict(t=10, b=10), height=250)
            st.plotly_chart(fig_p, use_container_width=True)

            base_prices = dict(zip(stats["room_type_it"], stats["prezzo_mediano"]))
        else:
            st.warning("Dati Airbnb non disponibili. Inserisci i tuoi prezzi base:")
            base_prices = {}
            c1, c2 = st.columns(2)
            with c1:
                base_prices["Intera abitazione"] = st.number_input("Intera abitazione (€)", value=95)
                base_prices["Camera privata"]     = st.number_input("Camera privata (€)", value=55)
            with c2:
                base_prices["Camera condivisa"]   = st.number_input("Camera condivisa (€)", value=35)
                base_prices["Suite/Premium"]       = st.number_input("Suite/Premium (€)", value=160)
            stats = None

    with col_rec:
        st.markdown("#### 🎯 Prezzi consigliati per evento")

        if not base_prices:
            st.info("Inserisci i prezzi base nel pannello a sinistra.")
        else:
            target_events = df_all[
                df_all["impact"].isin(["CRITICO", "ALTO", "MEDIO"])
                & (df_all["start_date"] >= pd.Timestamp(date.today()))
            ].head(12)

            if target_events.empty:
                st.info("Nessun evento con impatto significativo nel periodo.")
            else:
                for _, ev in target_events.iterrows():
                    mult = ev["price_multiplier"]
                    with st.expander(
                        f"{get_impact_emoji(ev['impact'])} **{ev['name']}** — "
                        f"{ev['start_date'].strftime('%d/%m/%Y')} · ×{mult:.2f}"
                    ):
                        st.caption(
                            f"📈 {ev['demand_increase']} · "
                            f"📍 {ev.get('venue', 'N/D')} · "
                            f"🏷️ {ev.get('category', 'N/D')}"
                        )
                        rec_cols = st.columns(len(base_prices))
                        for idx, (apt_type, base) in enumerate(base_prices.items()):
                            suggested = base * mult
                            delta = suggested - base
                            rec_cols[idx].metric(
                                apt_type,
                                f"€{suggested:.0f}",
                                f"+€{delta:.0f}",
                            )

        st.divider()
        st.markdown("#### 📖 Come leggere il moltiplicatore")
        st.markdown("""
| Impatto | Moltiplicatore | Significato |
|---------|----------------|-------------|
| 🔴 CRITICO | ×1.70 – ×1.90 | Alzare il prezzo base del 70-90% |
| 🟠 ALTO | ×1.35 – ×1.55 | Alzare del 35-55% |
| 🟡 MEDIO | ×1.15 – ×1.25 | Alzare del 15-25% |
| 🟢 BASSO | ×1.05 – ×1.10 | Alzare del 5-10% |
        """)
        st.caption("I moltiplicatori sono stime basate su tipo evento, capienza venue e presenze storiche. Affina con i tuoi dati di prenotazione reali.")
