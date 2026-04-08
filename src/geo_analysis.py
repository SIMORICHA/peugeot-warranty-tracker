"""
Analyse Geographique - Repartition des ventes par ville, pays, modele
Carte interactive avec zoom, filtres et drill-down
"""
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from database import get_connection, get_vin_reference_df

BLEU = "#003366"
BLEU2 = "#4472C4"
VERT = "#28a745"
ROUGE = "#dc3545"
ORANGE = "#fd7e14"
G5 = ["FR", "DE", "IT", "AT", "ES"]
G5_N = {"FR": "France", "DE": "Germany", "IT": "Italy", "AT": "Austria", "ES": "Spain"}

# Coordonnees approximatives des grandes villes pour la carte scatter
CITY_COORDS = {
    "PARIS": (48.86, 2.35), "MARSEILLE": (43.30, 5.37), "LYON": (45.76, 4.84),
    "TOULOUSE": (43.60, 1.44), "NICE": (43.71, 7.27), "NANTES": (47.22, -1.55),
    "MONTPELLIER": (43.61, 3.88), "STRASBOURG": (48.57, 7.75), "BORDEAUX": (44.84, -0.58),
    "LILLE": (50.63, 3.06), "RENNES": (48.11, -1.68), "TOULON": (43.12, 5.93),
    "GRENOBLE": (45.19, 5.72), "DIJON": (47.32, 5.04), "ANGERS": (47.47, -0.56),
    "BARCELONA": (41.39, 2.17), "MADRID": (40.42, -3.70), "VALENCIA": (39.47, -0.38),
    "SEVILLA": (37.39, -5.98), "MALAGA": (36.72, -4.42), "BILBAO": (43.26, -2.93),
    "ZARAGOZA": (41.65, -0.88), "MURCIA": (37.98, -1.13), "ALICANTE": (38.35, -0.48),
    "BERLIN": (52.52, 13.41), "HAMBURG": (53.55, 9.99), "MUNICH": (48.14, 11.58),
    "KOLN": (50.94, 6.96), "FRANKFURT": (50.11, 8.68), "STUTTGART": (48.78, 9.18),
    "DUSSELDORF": (51.23, 6.78), "LEIPZIG": (51.34, 12.37), "NURNBERG": (49.45, 11.08),
    "ROMA": (41.90, 12.50), "MILANO": (45.46, 9.19), "NAPOLI": (40.85, 14.27),
    "TORINO": (45.07, 7.69), "PALERMO": (38.12, 13.36), "GENOVA": (44.41, 8.93),
    "FIRENZE": (43.77, 11.25), "BOLOGNA": (44.49, 11.34), "CATANIA": (37.50, 15.09),
    "WIEN": (48.21, 16.37), "GRAZ": (47.07, 15.44), "LINZ": (48.31, 14.29),
    "SALZBURG": (47.80, 13.04), "INNSBRUCK": (47.26, 11.39),
}


def show():
    st.title("Analyse Geographique des Ventes")
    st.caption("Source: fichier VIN Extract (sell-in) - vehicules vendus (avec registration date)")

    conn = get_connection()
    df = pd.read_sql_query("""
        SELECT vin, designation, vehicle_type, country, customer_city, customer_zip,
               customer_country_code, registration_date, shipping_date, dealer_name,
               dealer_code, importer_code
        FROM sell_in
        WHERE registration_date != ''
    """, conn)
    conn.close()

    if df.empty:
        st.warning("Aucune vente avec ville renseignee.")
        return

    df["reg_dt"] = pd.to_datetime(df["registration_date"], errors="coerce", dayfirst=True)
    df["city_upper"] = df["customer_city"].str.upper().str.strip()

    # Enrichir avec VIN ref
    df_vin = get_vin_reference_df()
    vin_map = {}
    if not df_vin.empty:
        for _, vr in df_vin.iterrows():
            root = str(vr.get("vin_root", "")).strip().upper()
            if root:
                vin_map[root] = {"modele": str(vr.get("modele", "")), "famille": str(vr.get("nom_onglet", "")),
                                "eligible": str(vr.get("extension_garantie", ""))}
    df["vin_root"] = df["vin"].str[:9].str.upper()
    df["modele"] = df["vin_root"].map(lambda x: vin_map.get(x, {}).get("modele", ""))
    df["famille"] = df["vin_root"].map(lambda x: vin_map.get(x, {}).get("famille", ""))
    df["eligible"] = df["vin_root"].map(lambda x: vin_map.get(x, {}).get("eligible", ""))

    # ============================================================
    # FILTRES
    # ============================================================
    with st.expander("Filtres", expanded=True):
        c1, c2, c3, c4 = st.columns(4)
        with c1:
            all_countries = sorted(df["country"].dropna().unique())
            sel_countries = st.multiselect("Pays", all_countries,
                default=[c for c in G5 if c in all_countries], key="geo_country")
        with c2:
            all_models = sorted([m for m in df["modele"].dropna().unique() if m])
            sel_models = st.multiselect("Modele", all_models, default=[], key="geo_model",
                                       help="Vide = tous")
        with c3:
            year_filter = st.selectbox("Annee vente", ["Toutes", "2026", "2025", "2024", "2023"], key="geo_year")
        with c4:
            min_sales = st.number_input("Ventes minimum par ville", min_value=1, value=5, key="geo_min")

    df_f = df.copy()
    if sel_countries:
        df_f = df_f[df_f["country"].isin(sel_countries)]
    if sel_models:
        df_f = df_f[df_f["modele"].isin(sel_models)]
    if year_filter != "Toutes":
        df_f = df_f[df_f["reg_dt"].dt.year == int(year_filter)]

    df_f = df_f[df_f["city_upper"].str.len() > 0]

    if df_f.empty:
        st.warning("Aucun resultat pour ces filtres.")
        return

    # KPIs
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Vehicules vendus", f"{len(df_f):,}")
    c2.metric("Villes", f"{df_f['city_upper'].nunique():,}")
    c3.metric("Pays", f"{df_f['country'].nunique()}")
    c4.metric("Modeles", f"{df_f['modele'].nunique()}")

    st.markdown("---")

    tab1, tab2, tab3, tab4, tab5 = st.tabs([
        "Carte Interactive", "Top Villes", "Analyse par Ville", "Comparaison Pays", "Heatmap Modele x Ville"
    ])

    # ============================================================
    # TAB 1: CARTE INTERACTIVE
    # ============================================================
    with tab1:
        st.subheader("Carte des ventes par ville")

        # Agreger par ville
        city_agg = df_f.groupby(["city_upper", "country"]).agg(
            Ventes=("vin", "count"),
            Modeles=("modele", "nunique"),
            Top_modele=("modele", lambda x: x.value_counts().index[0] if len(x) > 0 else ""),
        ).reset_index()
        city_agg = city_agg[city_agg["Ventes"] >= min_sales]

        # Ajouter coordonnees
        city_agg["lat"] = city_agg["city_upper"].map(lambda x: CITY_COORDS.get(x, (None, None))[0])
        city_agg["lon"] = city_agg["city_upper"].map(lambda x: CITY_COORDS.get(x, (None, None))[1])

        # Pour les villes sans coordonnees, utiliser les coordonnees du pays
        COUNTRY_CENTER = {
            "FR": (46.6, 2.3), "DE": (51.2, 10.4), "IT": (42.5, 12.5),
            "AT": (47.5, 14.6), "ES": (40.0, -3.7), "NL": (52.1, 5.3),
            "GB": (54.0, -2.0), "PL": (52.0, 19.0), "GR": (39.0, 22.0),
        }
        for idx, row in city_agg.iterrows():
            if pd.isna(row["lat"]):
                center = COUNTRY_CENTER.get(row["country"], (46.0, 5.0))
                # Ajouter un petit offset aleatoire pour ne pas tout superposer
                import hashlib
                h = int(hashlib.md5(row["city_upper"].encode()).hexdigest()[:8], 16)
                city_agg.at[idx, "lat"] = center[0] + (h % 100 - 50) * 0.02
                city_agg.at[idx, "lon"] = center[1] + ((h >> 8) % 100 - 50) * 0.02

        city_agg = city_agg.dropna(subset=["lat", "lon"])

        if not city_agg.empty:
            fig = px.scatter_mapbox(
                city_agg,
                lat="lat", lon="lon",
                size="Ventes",
                color="country",
                hover_name="city_upper",
                hover_data={"Ventes": True, "Modeles": True, "Top_modele": True, "lat": False, "lon": False},
                size_max=40,
                zoom=4,
                center={"lat": 46.5, "lon": 5.0},
                mapbox_style="carto-positron",
                color_discrete_sequence=px.colors.qualitative.Set1,
                labels={"country": "Pays", "city_upper": "Ville"},
            )
            fig.update_layout(height=650, margin=dict(l=0, r=0, t=30, b=0))
            st.plotly_chart(fig, use_container_width=True)
        else:
            st.info("Pas assez de donnees pour la carte.")

    # ============================================================
    # TAB 2: TOP VILLES
    # ============================================================
    with tab2:
        st.subheader("Top Villes par volume de ventes")

        top_n = st.slider("Nombre de villes", 10, 100, 30, key="geo_topn")

        city_rank = df_f.groupby(["city_upper", "country"]).agg(
            Ventes=("vin", "count"),
            Modeles=("modele", "nunique"),
            Eligible=("eligible", lambda x: (x.str.upper() == "YES").sum()),
            Top_modele=("modele", lambda x: x.value_counts().index[0] if len(x) > 0 else ""),
        ).reset_index().sort_values("Ventes", ascending=False).head(top_n)

        city_rank.columns = ["Ville", "Pays", "Ventes", "Nb Modeles", "Eligible ext.", "Modele #1"]

        col1, col2 = st.columns(2)
        with col1:
            fig = px.bar(city_rank.head(20), x="Ville", y="Ventes", color="Pays",
                        labels={"Ventes": "Vehicules vendus"})
            fig.update_layout(height=450, xaxis_tickangle=-45)
            st.plotly_chart(fig, use_container_width=True)

        with col2:
            fig2 = px.treemap(city_rank, path=["Pays", "Ville"], values="Ventes",
                             color="Ventes", color_continuous_scale="Blues")
            fig2.update_layout(height=450)
            st.plotly_chart(fig2, use_container_width=True)

        st.dataframe(city_rank, use_container_width=True, hide_index=True, height=400)

    # ============================================================
    # TAB 3: ANALYSE PAR VILLE
    # ============================================================
    with tab3:
        st.subheader("Detail d'une ville")

        # Top villes pour le selecteur
        top_cities = df_f.groupby(["city_upper", "country"]).size().reset_index(name="n").sort_values("n", ascending=False)
        top_cities["label"] = top_cities["city_upper"] + " (" + top_cities["country"] + ") - " + top_cities["n"].astype(str) + " ventes"
        city_options = top_cities["label"].tolist()

        selected = st.selectbox("Ville", city_options[:200], key="geo_city_select")
        sel_city = selected.split(" (")[0]
        sel_city_country = selected.split("(")[1].split(")")[0]

        df_city = df_f[(df_f["city_upper"] == sel_city) & (df_f["country"] == sel_city_country)]

        if not df_city.empty:
            c1, c2, c3 = st.columns(3)
            c1.metric("Ventes", f"{len(df_city):,}")
            c2.metric("Modeles differents", df_city["modele"].nunique())
            c3.metric("Dealers", df_city["dealer_name"].nunique())

            col1, col2 = st.columns(2)
            with col1:
                model_city = df_city["modele"].value_counts().head(10).reset_index()
                model_city.columns = ["Modele", "Ventes"]
                fig = px.pie(model_city, values="Ventes", names="Modele",
                            color_discrete_sequence=px.colors.qualitative.Set2,
                            title=f"Modeles vendus a {sel_city}")
                fig.update_layout(height=400)
                st.plotly_chart(fig, use_container_width=True)

            with col2:
                dealer_city = df_city["dealer_name"].value_counts().head(10).reset_index()
                dealer_city.columns = ["Dealer", "Ventes"]
                fig2 = px.bar(dealer_city, x="Dealer", y="Ventes", color_discrete_sequence=[BLEU2],
                             title=f"Dealers a {sel_city}")
                fig2.update_layout(height=400, xaxis_tickangle=-45)
                st.plotly_chart(fig2, use_container_width=True)

            # Evolution dans cette ville
            df_city_ts = df_city[df_city["reg_dt"].notna()].copy()
            if not df_city_ts.empty:
                df_city_ts["mois"] = df_city_ts["reg_dt"].dt.to_period("M").astype(str)
                monthly = df_city_ts.groupby("mois").size().reset_index(name="Ventes").sort_values("mois")
                fig3 = px.bar(monthly, x="mois", y="Ventes", color_discrete_sequence=[VERT],
                             title=f"Evolution mensuelle - {sel_city}")
                fig3.update_layout(height=300)
                st.plotly_chart(fig3, use_container_width=True)

    # ============================================================
    # TAB 4: COMPARAISON PAYS
    # ============================================================
    with tab4:
        st.subheader("Comparaison de la concentration des ventes par pays")

        for c in [cc for cc in G5 if cc in df_f["country"].unique()]:
            df_c = df_f[df_f["country"] == c]
            top10 = df_c["city_upper"].value_counts().head(10)
            total_c = len(df_c)
            top10_pct = top10.sum() / total_c * 100 if total_c > 0 else 0

            with st.expander(f"{G5_N.get(c, c)} - {total_c:,} ventes ({df_c['city_upper'].nunique()} villes) | Top 10 = {top10_pct:.0f}%"):
                col1, col2 = st.columns(2)
                with col1:
                    top_df = top10.reset_index()
                    top_df.columns = ["Ville", "Ventes"]
                    fig = px.bar(top_df, x="Ville", y="Ventes", color_discrete_sequence=[BLEU2])
                    fig.update_layout(height=300)
                    st.plotly_chart(fig, use_container_width=True)

                with col2:
                    # Top modele par ville
                    top_model_city = df_c.groupby("city_upper").agg(
                        Ventes=("vin", "count"),
                        Top=("modele", lambda x: x.value_counts().index[0] if len(x) > 0 else ""),
                    ).reset_index().sort_values("Ventes", ascending=False).head(10)
                    top_model_city.columns = ["Ville", "Ventes", "Modele #1"]
                    st.dataframe(top_model_city, use_container_width=True, hide_index=True)

    # ============================================================
    # TAB 5: HEATMAP MODELE x VILLE
    # ============================================================
    with tab5:
        st.subheader("Heatmap Modele x Ville")

        hm_country = st.selectbox("Pays", [c for c in G5 if c in df_f["country"].unique()], key="hm_country")
        df_hm = df_f[(df_f["country"] == hm_country) & (df_f["modele"].str.len() > 0)]

        if df_hm.empty:
            st.info("Pas de donnees.")
        else:
            top_models_hm = df_hm["modele"].value_counts().head(12).index.tolist()
            top_cities_hm = df_hm["city_upper"].value_counts().head(20).index.tolist()

            cross = pd.crosstab(df_hm["modele"], df_hm["city_upper"])
            cross_f = cross.loc[cross.index.isin(top_models_hm), cross.columns.isin(top_cities_hm)]

            fig = px.imshow(cross_f, text_auto=True, color_continuous_scale="Blues",
                           labels={"x": "Ville", "y": "Modele", "color": "Ventes"},
                           aspect="auto")
            fig.update_layout(height=max(400, len(cross_f) * 35),
                            title=f"Top Modeles x Top Villes - {G5_N.get(hm_country, hm_country)}")
            st.plotly_chart(fig, use_container_width=True)

            st.caption("Ce heatmap montre quels modeles se vendent le mieux dans quelles villes. "
                      "Utile pour adapter l'allocation produit par dealer et les campagnes marketing locales.")
