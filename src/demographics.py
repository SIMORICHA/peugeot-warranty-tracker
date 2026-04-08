"""
Profil Client - Demographics par age, modele, pays
"""
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from database import get_connection, get_vin_reference_df
from datetime import datetime

BLEU = "#003366"
BLEU2 = "#4472C4"
VERT = "#28a745"
ORANGE = "#fd7e14"
G5 = ["FR", "DE", "IT", "AT", "ES"]
G5_N = {"FR": "France", "DE": "Germany", "IT": "Italy", "AT": "Austria", "ES": "Spain"}

CURRENT_YEAR = datetime.now().year

# Tranches d'age
AGE_BINS = [0, 18, 25, 35, 45, 55, 65, 100]
AGE_LABELS = ["< 18", "18-25", "25-35", "35-45", "45-55", "55-65", "65+"]


def show():
    st.title("Profil Client - Demographics")
    st.caption("Source: fichier VIN Extract (sell-in) - clients avec annee de naissance valide (1930-2010)")

    import os
    sell_in_path = r'C:\Users\Moham\Downloads\VIN_EXTRACT_avril_2026.xlsx'

    if not os.path.exists(sell_in_path):
        st.warning("Fichier VIN Extract non trouve dans Downloads.")
        return

    @st.cache_data(ttl=3600)
    def load_demographics():
        df_raw = pd.read_excel(sell_in_path, sheet_name=0, header=0,
                              usecols=[0, 2, 13, 14, 15, 21, 22, 25])
        df_raw.columns = ["vin", "designation", "dealer_name", "country",
                         "registration_date", "customer_city", "customer_zip", "birth_year_raw"]
        df_raw["birth_year"] = pd.to_numeric(df_raw["birth_year_raw"], errors="coerce")
        df_raw = df_raw[(df_raw["birth_year"] >= 1930) & (df_raw["birth_year"] <= 2012)]
        return df_raw

    try:
        df = load_demographics()
    except Exception as e:
        st.error(f"Erreur lecture: {e}")
        return

    if df.empty:
        st.warning("Aucune donnee valide.")
        return

    df["age"] = CURRENT_YEAR - df["birth_year"]
    df["tranche"] = pd.cut(df["age"], bins=AGE_BINS, labels=AGE_LABELS)

    # Enrichir avec VIN ref
    df_vin = get_vin_reference_df()
    vin_map = {}
    if not df_vin.empty:
        for _, vr in df_vin.iterrows():
            root = str(vr.get("vin_root", "")).strip().upper()
            if root:
                vin_map[root] = {"modele": str(vr.get("modele", "")), "eligible": str(vr.get("extension_garantie", ""))}
    df["vin_root"] = df["vin"].str[:9].str.upper()
    df["ref_modele"] = df["vin_root"].map(lambda x: vin_map.get(x, {}).get("modele", ""))
    df["ref_extension_garantie"] = df["vin_root"].map(lambda x: vin_map.get(x, {}).get("eligible", ""))

    st.success(f"{len(df):,} clients avec annee de naissance valide (1930-2012)")

    # Filtres
    with st.expander("Filtres", expanded=True):
        c1, c2 = st.columns(2)
        with c1:
            countries = st.multiselect("Pays", sorted(df["country"].dropna().unique()),
                default=[c for c in G5 if c in df["country"].unique()], key="demo_country")
        with c2:
            models = st.multiselect("Modele", sorted([m for m in df["ref_modele"].dropna().unique() if m]),
                default=[], key="demo_model", help="Vide = tous")

    df_f = df.copy()
    if countries:
        df_f = df_f[df_f["country"].isin(countries)]
    if models:
        df_f = df_f[df_f["ref_modele"].isin(models)]

    # KPIs
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Clients analyses", f"{len(df_f):,}")
    c2.metric("Age moyen", f"{df_f['age'].mean():.0f} ans")
    c3.metric("Age median", f"{df_f['age'].median():.0f} ans")
    c4.metric("Tranche dominante", df_f["tranche"].mode().iloc[0] if not df_f["tranche"].mode().empty else "-")

    st.markdown("---")

    tab1, tab2, tab3, tab4 = st.tabs(["Distribution age", "Age par Modele", "Age par Pays", "Ciblage Marketing"])

    # ============================================================
    # TAB 1: DISTRIBUTION AGE
    # ============================================================
    with tab1:
        col1, col2 = st.columns(2)
        with col1:
            fig = px.histogram(df_f, x="age", nbins=40, color_discrete_sequence=[BLEU2],
                              labels={"age": "Age"}, title="Distribution des ages")
            fig.update_layout(height=400)
            st.plotly_chart(fig, use_container_width=True)

        with col2:
            tranche_ct = df_f["tranche"].value_counts().reset_index()
            tranche_ct.columns = ["Tranche", "Clients"]
            fig2 = px.pie(tranche_ct, values="Clients", names="Tranche",
                         color_discrete_sequence=px.colors.qualitative.Set2, hole=0.4,
                         title="Repartition par tranche d'age")
            fig2.update_layout(height=400)
            st.plotly_chart(fig2, use_container_width=True)

    # ============================================================
    # TAB 2: AGE PAR MODELE
    # ============================================================
    with tab2:
        st.subheader("Profil age par modele")
        df_model = df_f[df_f["ref_modele"].str.len() > 0]

        if not df_model.empty:
            # Top modeles
            top_models = df_model["ref_modele"].value_counts().head(12).index.tolist()
            df_top = df_model[df_model["ref_modele"].isin(top_models)]

            fig = px.box(df_top, x="ref_modele", y="age", color="ref_modele",
                        labels={"ref_modele": "Modele", "age": "Age"},
                        title="Distribution d'age par modele (box plot)")
            fig.update_layout(height=500, showlegend=False)
            st.plotly_chart(fig, use_container_width=True)

            # Tableau age moyen par modele
            model_age = df_model.groupby("ref_modele").agg(
                Clients=("vin", "count"),
                Age_moyen=("age", "mean"),
                Age_median=("age", "median"),
                Tranche_dom=("tranche", lambda x: x.mode().iloc[0] if not x.mode().empty else "-"),
            ).reset_index().sort_values("Clients", ascending=False)
            model_age["Age_moyen"] = model_age["Age_moyen"].round(1)
            model_age["Age_median"] = model_age["Age_median"].round(0).astype(int)
            model_age.columns = ["Modele", "Clients", "Age moyen", "Age median", "Tranche dominante"]
            st.dataframe(model_age, use_container_width=True, hide_index=True)

    # ============================================================
    # TAB 3: AGE PAR PAYS
    # ============================================================
    with tab3:
        st.subheader("Profil age par pays")

        country_age = df_f.groupby("country").agg(
            Clients=("vin", "count"), Age_moyen=("age", "mean"), Age_median=("age", "median"),
        ).reset_index().sort_values("Clients", ascending=False)
        country_age["Age_moyen"] = country_age["Age_moyen"].round(1)
        country_age["Age_median"] = country_age["Age_median"].round(0).astype(int)

        col1, col2 = st.columns(2)
        with col1:
            fig = px.bar(country_age, x="country", y="Age_moyen", text="Age_moyen",
                        color_discrete_sequence=[BLEU2], title="Age moyen par pays",
                        labels={"country": "Pays", "Age_moyen": "Age moyen"})
            fig.update_traces(texttemplate="%{text:.1f}", textposition="outside")
            fig.update_layout(height=400)
            st.plotly_chart(fig, use_container_width=True)

        with col2:
            # Heatmap tranche x pays
            cross = pd.crosstab(df_f["tranche"], df_f["country"], normalize="columns") * 100
            fig2 = px.imshow(cross.round(1), text_auto=True, color_continuous_scale="YlOrRd",
                            labels={"x": "Pays", "y": "Tranche", "color": "%"},
                            title="% par tranche d'age par pays")
            fig2.update_layout(height=400)
            st.plotly_chart(fig2, use_container_width=True)

    # ============================================================
    # TAB 4: CIBLAGE MARKETING
    # ============================================================
    with tab4:
        st.subheader("Recommandations de ciblage")

        df_model = df_f[df_f["ref_modele"].str.len() > 0]
        if not df_model.empty:
            reco = df_model.groupby("ref_modele").agg(
                Clients=("vin", "count"),
                Age_moyen=("age", "mean"),
                Tranche_dom=("tranche", lambda x: x.mode().iloc[0] if not x.mode().empty else "-"),
                Top_pays=("country", lambda x: x.mode().iloc[0] if not x.mode().empty else "-"),
                Top_ville=("customer_city", lambda x: x.mode().iloc[0] if not x.dropna().mode().empty else "-"),
            ).reset_index().sort_values("Clients", ascending=False)
            reco["Age_moyen"] = reco["Age_moyen"].round(0).astype(int)
            reco.columns = ["Modele", "Clients", "Age moyen", "Cible age", "Pays #1", "Ville #1"]

            st.markdown("**Profil type par modele** - Utiliser pour le ciblage des campagnes marketing")
            st.dataframe(reco, use_container_width=True, hide_index=True)

            st.markdown("---")
            st.markdown("**Insights cles :**")
            for _, r in reco.head(5).iterrows():
                st.markdown(f"- **{r['Modele']}** : cible {r['Cible age']} ans, marche principal {r['Pays #1']}, ville #{1} {r['Ville #1']}")
