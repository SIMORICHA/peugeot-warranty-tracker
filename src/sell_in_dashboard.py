"""
Sell-in Dashboard - Basé uniquement sur le fichier sell-in (VIN Extract)
Sell-out = registration_date renseignée dans le sell-in
Stock = VINs sans registration_date
"""
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from database import get_connection

BLEU = "#003366"
BLEU2 = "#4472C4"
VERT = "#28a745"
ROUGE = "#dc3545"
ORANGE = "#fd7e14"
G5 = ["FR", "DE", "IT", "AT", "ES"]
G5_N = {"FR": "France", "DE": "Germany", "IT": "Italy", "AT": "Austria", "ES": "Spain"}


def show():
    st.title("Sell-in / Sell-out Dashboard")
    st.caption("Source: fichier VIN Extract (sell-in). Sell-out = vehicules avec date de vente (registration date) renseignee.")

    conn = get_connection()
    si_count = conn.execute("SELECT COUNT(*) FROM sell_in").fetchone()[0]
    if si_count == 0:
        st.warning("Aucun sell-in importe.")
        conn.close()
        return

    df = pd.read_sql_query("SELECT * FROM sell_in", conn)
    conn.close()

    df["shipping_dt"] = pd.to_datetime(df["shipping_date"], errors="coerce", dayfirst=True)
    df["registration_dt"] = pd.to_datetime(df["registration_date"], errors="coerce", dayfirst=True)
    df["vendu"] = df["registration_date"].str.len() > 0

    # Filtres
    with st.expander("Filtres", expanded=True):
        c1, c2, c3 = st.columns(3)
        with c1:
            all_countries = sorted(df["country"].dropna().unique())
            countries = st.multiselect("Pays", all_countries, default=[c for c in G5 if c in all_countries], key="si_country")
        with c2:
            ship_period = st.selectbox("Shipping date", ["Tout", "2023+", "2024+", "2025+", "2026+"], key="si_ship_period")
        with c3:
            so_period = st.selectbox("Sell-out date", ["Tout", "2024+", "2025+", "2026+"], key="si_so_period")

    df_f = df.copy()
    if countries:
        df_f = df_f[df_f["country"].isin(countries)]
    if ship_period != "Tout":
        year = ship_period.replace("+", "")
        df_f = df_f[(df_f["shipping_dt"].notna()) & (df_f["shipping_dt"] >= f"{year}-01-01")]
    if so_period != "Tout":
        year = so_period.replace("+", "")
        # Garder ceux qui n'ont pas de date (stock) + ceux avec date >= year
        df_f = df_f[(~df_f["vendu"]) | ((df_f["registration_dt"].notna()) & (df_f["registration_dt"] >= f"{year}-01-01"))]

    if df_f.empty:
        st.warning("Aucun resultat.")
        return

    # KPIs
    total = len(df_f)
    vendus = len(df_f[df_f["vendu"]])
    stock = total - vendus
    sellthrough = (vendus / total * 100) if total > 0 else 0

    # Delai moyen
    df_delay = df_f[(df_f["shipping_dt"].notna()) & (df_f["registration_dt"].notna())].copy()
    df_delay["delai"] = (df_delay["registration_dt"] - df_delay["shipping_dt"]).dt.days
    df_delay = df_delay[df_delay["delai"] >= 0]
    avg_delay = df_delay["delai"].mean() if not df_delay.empty else 0
    med_delay = df_delay["delai"].median() if not df_delay.empty else 0

    c1, c2, c3, c4, c5, c6 = st.columns(6)
    c1.metric("Total sell-in", f"{total:,}")
    c2.metric("Sell-out (vendus)", f"{vendus:,}")
    c3.metric("Stock dealer", f"{stock:,}")
    c4.metric("Sell-through", f"{sellthrough:.1f}%")
    c5.metric("Delai moyen", f"{avg_delay:.0f} j")
    c6.metric("Delai median", f"{med_delay:.0f} j")

    st.markdown("---")

    tab1, tab2, tab3, tab4 = st.tabs(["Par Pays", "Evolution", "Stock Dealer", "Delai Analyse"])

    # ============ PAR PAYS ============
    with tab1:
        st.subheader("Sell-in / Sell-out par Pays")

        country_data = []
        for c in sorted(df_f["country"].dropna().unique()):
            sub = df_f[df_f["country"] == c]
            si_c = len(sub)
            so_c = len(sub[sub["vendu"]])
            st_c = si_c - so_c
            conv = (so_c / si_c * 100) if si_c > 0 else 0
            country_data.append({"Pays": c, "Sell-in": si_c, "Sell-out": so_c, "Stock": st_c, "Sell-through %": conv})

        cdf = pd.DataFrame(country_data).sort_values("Sell-in", ascending=False)

        col1, col2 = st.columns(2)
        with col1:
            fig = px.bar(cdf.head(15), x="Pays", y=["Sell-in", "Sell-out", "Stock"],
                        barmode="group", color_discrete_sequence=[BLEU2, VERT, ORANGE])
            fig.update_layout(height=400, legend=dict(orientation="h", y=-0.15))
            st.plotly_chart(fig, use_container_width=True)

        with col2:
            fig2 = px.bar(cdf.head(15), x="Pays", y="Sell-through %",
                         text=cdf.head(15)["Sell-through %"].apply(lambda x: f"{x:.1f}%"),
                         color="Sell-through %", color_continuous_scale=["#dc3545", "#fd7e14", "#28a745"])
            fig2.update_traces(textposition="outside")
            fig2.update_layout(height=400, coloraxis_showscale=False)
            st.plotly_chart(fig2, use_container_width=True)

        cdf_d = cdf.copy()
        cdf_d["Sell-through %"] = cdf_d["Sell-through %"].apply(lambda x: f"{x:.1f}%")
        st.dataframe(cdf_d, use_container_width=True, hide_index=True)

    # ============ EVOLUTION ============
    with tab2:
        st.subheader("Evolution mensuelle")

        col_gran, col_metric = st.columns(2)
        with col_gran:
            gran = st.radio("Granularite", ["Mois", "Semaine"], horizontal=True, key="si_gran")
        with col_metric:
            show_what = st.radio("Afficher", ["Sell-in + Sell-out", "Stock evolution"], horizontal=True, key="si_show")

        df_si_ts = df_f[df_f["shipping_dt"].notna()].copy()
        df_so_ts = df_f[(df_f["vendu"]) & (df_f["registration_dt"].notna())].copy()

        if gran == "Mois":
            df_si_ts["period"] = df_si_ts["shipping_dt"].dt.to_period("M").astype(str)
            df_so_ts["period"] = df_so_ts["registration_dt"].dt.to_period("M").astype(str)
        else:
            df_si_ts["period"] = df_si_ts["shipping_dt"].dt.strftime("%Y-W%V")
            df_so_ts["period"] = df_so_ts["registration_dt"].dt.strftime("%Y-W%V")

        si_evol = df_si_ts.groupby("period").size().reset_index(name="Sell-in")
        so_evol = df_so_ts.groupby("period").size().reset_index(name="Sell-out")
        evol = si_evol.merge(so_evol, on="period", how="outer").fillna(0).sort_values("period")
        evol = evol.tail(60 if gran == "Mois" else 104)

        if show_what == "Sell-in + Sell-out":
            fig = go.Figure()
            fig.add_trace(go.Bar(x=evol["period"], y=evol["Sell-in"], name="Sell-in", marker_color=BLEU2))
            fig.add_trace(go.Bar(x=evol["period"], y=evol["Sell-out"], name="Sell-out", marker_color=VERT))
            fig.update_layout(height=450, barmode="group", legend=dict(orientation="h", y=-0.15))
            st.plotly_chart(fig, use_container_width=True)
        else:
            evol["SI cumul"] = evol["Sell-in"].cumsum()
            evol["SO cumul"] = evol["Sell-out"].cumsum()
            evol["Stock"] = evol["SI cumul"] - evol["SO cumul"]
            fig = go.Figure()
            fig.add_trace(go.Scatter(x=evol["period"], y=evol["Stock"], name="Stock estime",
                                    fill="tozeroy", line=dict(color=ORANGE, width=2)))
            fig.update_layout(height=400, title="Stock dealer cumule")
            st.plotly_chart(fig, use_container_width=True)

    # ============ STOCK DEALER ============
    with tab3:
        st.subheader("Stock par Concessionnaire")
        st.caption("Stock = vehicules livres (sell-in) sans date de vente (registration date)")

        stock_country = st.selectbox("Pays", ["Tous"] + G5, key="stock_country")

        df_stock = df_f.copy()
        if stock_country != "Tous":
            df_stock = df_stock[df_stock["country"] == stock_country]

        dealer_agg = df_stock.groupby(["dealer_name", "country"]).agg(
            Sell_in=("vin", "count"),
            Vendus=("vendu", "sum"),
        ).reset_index()
        dealer_agg["Stock"] = dealer_agg["Sell_in"] - dealer_agg["Vendus"]
        dealer_agg["Sell_through"] = (dealer_agg["Vendus"] / dealer_agg["Sell_in"] * 100).round(1)
        dealer_agg = dealer_agg.sort_values("Stock", ascending=False)
        dealer_agg.columns = ["Dealer", "Pays", "Sell-in", "Vendus", "Stock", "Sell-through %"]

        st.dataframe(dealer_agg, use_container_width=True, hide_index=True, height=500)

        # Top 20 plus gros stocks
        st.subheader("Top 20 plus gros stocks")
        top_stock = dealer_agg.head(20)
        fig = px.bar(top_stock, x="Dealer", y="Stock", color="Pays",
                    labels={"Stock": "Vehicules en stock"})
        fig.update_layout(height=400, xaxis_tickangle=-45)
        st.plotly_chart(fig, use_container_width=True)

    # ============ DELAI ANALYSE ============
    with tab4:
        st.subheader("Analyse des delais Sell-in -> Sell-out")

        if df_delay.empty:
            st.info("Pas de donnees de delai.")
        else:
            col1, col2 = st.columns(2)
            with col1:
                fig = px.histogram(df_delay, x="delai", nbins=50, color_discrete_sequence=[BLEU2],
                                  labels={"delai": "Jours entre livraison et vente"})
                fig.update_layout(height=350, title="Distribution des delais")
                st.plotly_chart(fig, use_container_width=True)

            with col2:
                # Delai par pays
                delay_country = df_delay.groupby("country").agg(
                    Moyen=("delai", "mean"), Median=("delai", "median"), Count=("delai", "count")
                ).reset_index().sort_values("Moyen")
                delay_country["Moyen"] = delay_country["Moyen"].round(0).astype(int)
                delay_country["Median"] = delay_country["Median"].round(0).astype(int)

                fig2 = px.bar(delay_country.head(15), x="country", y="Moyen",
                             text="Moyen", color_discrete_sequence=[ORANGE],
                             labels={"country": "Pays", "Moyen": "Delai moyen (jours)"})
                fig2.update_traces(textposition="outside")
                fig2.update_layout(height=350, title="Delai moyen par pays")
                st.plotly_chart(fig2, use_container_width=True)

            st.dataframe(delay_country.rename(columns={"country": "Pays", "Count": "Nb vehicules"}),
                        use_container_width=True, hide_index=True)
