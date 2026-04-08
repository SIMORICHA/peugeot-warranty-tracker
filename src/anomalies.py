"""
Anomaly Detection + Dealer Territories
"""
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from database import get_connection, get_dashboard_data, get_activations_df, get_vin_reference_df

BLEU = "#003366"
BLEU2 = "#4472C4"
VERT = "#28a745"
ROUGE = "#dc3545"
ORANGE = "#fd7e14"
G5 = ["FR", "DE", "IT", "AT", "ES"]
G5_N = {"FR": "France", "DE": "Germany", "IT": "Italy", "AT": "Austria", "ES": "Spain"}


def show():
    st.title("Anomalies & Territoires Dealers")

    tab1, tab2 = st.tabs(["Anomaly Detection", "Territoires Dealers"])

    # ============================================================
    # TAB 1: ANOMALY DETECTION
    # ============================================================
    with tab1:
        st.subheader("Detection d'anomalies")
        st.caption("Identification automatique de situations inhabituelles dans les ventes et activations")

        conn = get_connection()
        df_si = pd.read_sql_query("""
            SELECT vin, country, dealer_name, registration_date, shipping_date, designation
            FROM sell_in WHERE registration_date != ''
        """, conn)
        conn.close()

        df_si["reg_dt"] = pd.to_datetime(df_si["registration_date"], errors="coerce", dayfirst=True)
        df_si = df_si[df_si["reg_dt"].notna()]
        df_si["month"] = df_si["reg_dt"].dt.to_period("M").astype(str)

        df_so = get_dashboard_data()
        df_act = get_activations_df()

        anomalies = []

        # 1. Dealers avec chute brutale de ventes
        st.markdown("### 1. Dealers avec chute brutale de ventes")

        if not df_si.empty:
            recent_months = sorted(df_si["month"].unique())[-3:]
            prev_months = sorted(df_si["month"].unique())[-6:-3] if len(df_si["month"].unique()) >= 6 else []

            if recent_months and prev_months:
                dealer_chute = []
                for d in df_si["dealer_name"].dropna().unique():
                    sub = df_si[df_si["dealer_name"] == d]
                    recent = len(sub[sub["month"].isin(recent_months)])
                    prev = len(sub[sub["month"].isin(prev_months)])
                    if prev >= 10 and recent < prev * 0.3:  # Chute > 70%
                        country = sub["country"].mode().iloc[0] if not sub["country"].mode().empty else ""
                        dealer_chute.append({
                            "Dealer": d, "Pays": country,
                            "Ventes 3 mois prec.": prev, "Ventes 3 derniers mois": recent,
                            "Chute %": f"{(1 - recent/prev)*100:.0f}%"
                        })

                if dealer_chute:
                    dc_df = pd.DataFrame(dealer_chute).sort_values("Ventes 3 mois prec.", ascending=False)
                    st.warning(f"{len(dc_df)} dealers avec chute >70% des ventes")
                    st.dataframe(dc_df, use_container_width=True, hide_index=True)
                else:
                    st.success("Aucune chute brutale detectee.")
            else:
                st.info("Pas assez d'historique pour comparer.")

        # 2. Villes en croissance rapide
        st.markdown("### 2. Villes en forte croissance")
        conn2 = get_connection()
        df_city = pd.read_sql_query("""
            SELECT customer_city, country, registration_date FROM sell_in
            WHERE customer_city != '' AND registration_date != ''
        """, conn2)
        conn2.close()

        df_city["reg_dt"] = pd.to_datetime(df_city["registration_date"], errors="coerce", dayfirst=True)
        df_city = df_city[df_city["reg_dt"].notna()]
        df_city["month"] = df_city["reg_dt"].dt.to_period("M").astype(str)
        df_city["city"] = df_city["customer_city"].str.upper().str.strip()

        if not df_city.empty:
            recent_months = sorted(df_city["month"].unique())[-3:]
            prev_months = sorted(df_city["month"].unique())[-6:-3] if len(df_city["month"].unique()) >= 6 else []

            if recent_months and prev_months:
                city_growth = []
                for city in df_city["city"].unique():
                    sub = df_city[df_city["city"] == city]
                    recent = len(sub[sub["month"].isin(recent_months)])
                    prev = len(sub[sub["month"].isin(prev_months)])
                    if prev >= 5 and recent >= prev * 2:  # Doublement
                        country = sub["country"].mode().iloc[0] if not sub["country"].mode().empty else ""
                        city_growth.append({
                            "Ville": city, "Pays": country,
                            "Ventes 3 mois prec.": prev, "Ventes 3 derniers mois": recent,
                            "Croissance %": f"+{(recent/prev - 1)*100:.0f}%"
                        })

                if city_growth:
                    cg_df = pd.DataFrame(city_growth).sort_values("Ventes 3 derniers mois", ascending=False)
                    st.info(f"{len(cg_df)} villes en forte croissance (x2+)")
                    st.dataframe(cg_df.head(20), use_container_width=True, hide_index=True)
                else:
                    st.success("Pas de croissance exceptionnelle detectee.")

        # 3. Modeles dans de nouveaux pays
        st.markdown("### 3. Modeles apparaissant dans de nouveaux marches")
        if not df_si.empty:
            recent = df_si[df_si["month"].isin(sorted(df_si["month"].unique())[-3:])]
            older = df_si[~df_si["month"].isin(sorted(df_si["month"].unique())[-3:])]

            new_combos = []
            for _, row in recent.groupby(["designation", "country"]).size().reset_index(name="n").iterrows():
                model = row["designation"]
                country = row["country"]
                if len(older[(older["designation"] == model) & (older["country"] == country)]) == 0 and row["n"] >= 3:
                    new_combos.append({"Modele": model, "Pays": country, "Ventes recentes": row["n"]})

            if new_combos:
                nc_df = pd.DataFrame(new_combos).sort_values("Ventes recentes", ascending=False)
                st.info(f"{len(nc_df)} nouveaux modele/pays detectes")
                st.dataframe(nc_df.head(20), use_container_width=True, hide_index=True)
            else:
                st.success("Pas de nouveau modele/pays detecte.")

    # ============================================================
    # TAB 2: TERRITOIRES DEALERS
    # ============================================================
    with tab2:
        st.subheader("Territoires des Concessionnaires")
        st.caption("Analyse des zones de chalandise par code postal et ville")

        conn = get_connection()
        df_terr = pd.read_sql_query("""
            SELECT dealer_name, dealer_code, country, customer_city, customer_zip,
                   COUNT(*) as ventes
            FROM sell_in
            WHERE registration_date != '' AND customer_city != '' AND dealer_name != ''
            GROUP BY dealer_name, dealer_code, country, customer_city, customer_zip
            ORDER BY dealer_name, ventes DESC
        """, conn)
        conn.close()

        if df_terr.empty:
            st.info("Pas de donnees de territoire.")
            return

        sel_country = st.selectbox("Pays", [c for c in G5 if c in df_terr["country"].unique()], key="terr_country")
        df_terr_f = df_terr[df_terr["country"] == sel_country]

        # Nombre de villes par dealer
        dealer_coverage = df_terr_f.groupby("dealer_name").agg(
            Ventes=("ventes", "sum"),
            Villes=("customer_city", "nunique"),
            Codes_postaux=("customer_zip", "nunique"),
            Ville_principale=("customer_city", "first"),
        ).reset_index().sort_values("Ventes", ascending=False)

        c1, c2, c3 = st.columns(3)
        c1.metric("Dealers", len(dealer_coverage))
        c2.metric("Villes couvertes", df_terr_f["customer_city"].nunique())
        c3.metric("Codes postaux", df_terr_f["customer_zip"].nunique())

        st.dataframe(dealer_coverage.head(30), use_container_width=True, hide_index=True)

        # Zones a overlap
        st.markdown("---")
        st.subheader("Zones de chevauchement")
        st.caption("Villes avec plusieurs dealers actifs")

        city_dealers = df_terr_f.groupby("customer_city").agg(
            Nb_dealers=("dealer_name", "nunique"),
            Dealers=("dealer_name", lambda x: ", ".join(x.unique()[:5])),
            Ventes_totales=("ventes", "sum"),
        ).reset_index()
        overlap = city_dealers[city_dealers["Nb_dealers"] >= 2].sort_values("Ventes_totales", ascending=False)

        if not overlap.empty:
            st.info(f"{len(overlap)} villes avec 2+ dealers")
            st.dataframe(overlap.head(20), use_container_width=True, hide_index=True)
        else:
            st.success("Pas de chevauchement detecte.")

        # Detail d'un dealer
        st.markdown("---")
        st.subheader("Detail d'un dealer")
        dealers_list = dealer_coverage["dealer_name"].tolist()
        sel_dealer = st.selectbox("Dealer", dealers_list[:100], key="terr_dealer")

        df_dealer = df_terr_f[df_terr_f["dealer_name"] == sel_dealer].sort_values("ventes", ascending=False)
        st.dataframe(df_dealer[["customer_city", "customer_zip", "ventes"]].rename(
            columns={"customer_city": "Ville", "customer_zip": "Code postal", "ventes": "Ventes"}
        ), use_container_width=True, hide_index=True)
