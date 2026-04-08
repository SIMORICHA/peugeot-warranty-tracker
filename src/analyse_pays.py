"""
Analyse detaillee par pays
"""
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from database import get_dashboard_data

COLORS = {"Activee": "#28a745", "Non activee": "#fd7e14", "Rejetee": "#dc3545", "En cours": "#6c757d"}


def show():
    st.title("📊 Analyse par Pays")

    df = get_dashboard_data()

    if df.empty:
        st.warning("Aucune donnee. Importez d'abord vos sell-out.")
        return

    # Filtres
    col1, col2 = st.columns(2)
    with col1:
        selected_country = st.selectbox("Pays", sorted(df["country"].dropna().unique()))
    with col2:
        date_filter = st.radio("Periode", ["Tout", "Depuis 01/01/2026", "Depuis 26/01/2026"], horizontal=True)

    df_c = df[df["country"] == selected_country].copy()

    if date_filter == "Depuis 01/01/2026":
        df_c = df_c[df_c["registration_date"] >= "2026-01-01"]
    elif date_filter == "Depuis 26/01/2026":
        df_c = df_c[df_c["registration_date"] >= "2026-01-26"]

    # Filtrer eligibles
    eligible_only = st.checkbox("Eligibles uniquement", value=True, key="elig_pays")
    if eligible_only:
        df_c = df_c[df_c["ref_extension_garantie"].str.upper() == "YES"]

    if df_c.empty:
        st.info("Pas de donnees pour ces filtres.")
        return

    # KPIs pays
    total = len(df_c)
    activated = len(df_c[df_c["statut_activation"] == "Activee"])
    rejected = len(df_c[df_c["statut_activation"] == "Rejetee"])
    pending = len(df_c[df_c["statut_activation"] == "Non activee"])
    rate = activated / total * 100 if total > 0 else 0

    col1, col2, col3, col4 = st.columns(4)
    col1.metric(f"Total {selected_country}", f"{total:,}")
    col2.metric("Activees", f"{activated:,}")
    col3.metric("En attente", f"{pending:,}")
    col4.metric("Taux activation", f"{rate:.1f}%")

    st.markdown("---")

    # Graphiques
    col_g1, col_g2 = st.columns(2)

    with col_g1:
        st.subheader("Repartition des statuts")
        status_counts = df_c["statut_activation"].value_counts().reset_index()
        status_counts.columns = ["Statut", "Nombre"]
        fig = px.pie(status_counts, values="Nombre", names="Statut",
                    color="Statut", color_discrete_map=COLORS, hole=0.4)
        fig.update_layout(height=350)
        st.plotly_chart(fig, use_container_width=True)

    with col_g2:
        st.subheader("Par modele vehicule")
        model_data = df_c.groupby("ref_modele").agg(
            Total=("vin", "count"),
            Activees=("statut_activation", lambda x: (x == "Activee").sum())
        ).reset_index()
        model_data = model_data[model_data["ref_modele"] != ""]
        model_data["Taux"] = (model_data["Activees"] / model_data["Total"] * 100).round(1)
        model_data = model_data.sort_values("Total", ascending=True).tail(15)

        fig2 = px.bar(model_data, y="ref_modele", x="Total", orientation="h",
                     color="Taux", color_continuous_scale=["#dc3545", "#fd7e14", "#28a745"],
                     labels={"ref_modele": "Modele", "Total": "Vehicules"},
                     text="Taux")
        fig2.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
        fig2.update_layout(height=400, coloraxis_showscale=False)
        st.plotly_chart(fig2, use_container_width=True)

    # Evolution mensuelle
    st.subheader("Evolution mensuelle des ventes")
    df_c["reg_month"] = pd.to_datetime(df_c["registration_date"], errors="coerce").dt.to_period("M").astype(str)
    monthly = df_c.groupby("reg_month").size().reset_index(name="Vehicules")
    monthly = monthly.sort_values("reg_month")

    fig3 = px.bar(monthly, x="reg_month", y="Vehicules",
                 labels={"reg_month": "Mois", "Vehicules": "Nombre"},
                 color_discrete_sequence=["#003366"])
    fig3.update_layout(height=300)
    st.plotly_chart(fig3, use_container_width=True)

    # Top dealers du pays
    st.subheader(f"Top Concessionnaires - {selected_country}")
    dealer_data = []
    for dealer in df_c["dealer_name"].dropna().unique():
        sub = df_c[df_c["dealer_name"] == dealer]
        t = len(sub)
        a = len(sub[sub["statut_activation"] == "Activee"])
        if t >= 3:
            dealer_data.append({"Dealer": dealer, "Vehicules": t, "Activees": a, "Taux": f"{a/t*100:.1f}%"})

    if dealer_data:
        dealer_df = pd.DataFrame(dealer_data).sort_values("Vehicules", ascending=False)
        st.dataframe(dealer_df, use_container_width=True, hide_index=True, height=400)
