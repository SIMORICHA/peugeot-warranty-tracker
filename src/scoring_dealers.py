"""
Scoring Concessionnaires - Notation et classement
"""
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from database import get_connection, get_dashboard_data, get_activations_df

BLEU = "#003366"
VERT = "#28a745"
ROUGE = "#dc3545"
ORANGE = "#fd7e14"
G5 = ["FR", "DE", "IT", "AT", "ES"]
G5_N = {"FR": "France", "DE": "Germany", "IT": "Italy", "AT": "Austria", "ES": "Spain"}


def show():
    st.title("Scoring Concessionnaires")

    df_so = get_dashboard_data()
    df_act = get_activations_df()

    if df_so.empty:
        st.warning("Aucune donnee.")
        return

    conn = get_connection()
    df_si = pd.read_sql_query("SELECT vin, dealer_name, dealer_code, country FROM sell_in", conn)
    conn.close()

    # Filtres
    with st.expander("Filtres", expanded=True):
        c1, c2, c3 = st.columns(3)
        with c1:
            countries = st.multiselect("Pays", sorted(df_so["country"].dropna().unique()), default=G5, key="sc_country")
        with c2:
            min_vol = st.number_input("Volume minimum sell-out", min_value=1, value=5, key="sc_min")
        with c3:
            focus = st.radio("Focus", ["Eligible uniquement", "Tous vehicules"], horizontal=True, key="sc_focus")

    df_f = df_so[df_so["country"].isin(countries)] if countries else df_so.copy()
    if focus == "Eligible uniquement":
        df_f = df_f[df_f["ref_extension_garantie"].str.upper() == "YES"]

    # Calculer scores par dealer
    dealers = []
    for dealer in df_f["dealer_name"].dropna().unique():
        sub = df_f[df_f["dealer_name"] == dealer]
        if len(sub) < min_vol:
            continue

        country = sub["country"].mode().iloc[0] if not sub["country"].mode().empty else ""
        total_so = len(sub)
        eligible = len(sub[sub["ref_extension_garantie"].str.upper() == "YES"])
        activated = len(sub[sub["statut_activation"] == "Activee"])
        non_activated = eligible - activated

        # Taux activation
        rate_act = (activated / eligible * 100) if eligible > 0 else 0

        # Taux declaration sell-out
        with_date = len(sub[sub["registration_date"].str.len() > 0])
        rate_decl = (with_date / total_so * 100) if total_so > 0 else 0

        # Sell-in pour ce dealer
        si_dealer = len(df_si[df_si["dealer_name"] == dealer])
        stock = si_dealer - total_so
        rate_conv = (total_so / si_dealer * 100) if si_dealer > 0 else 0

        # Score composite (0-100)
        score_act = min(rate_act, 100) * 0.4
        score_decl = min(rate_decl, 100) * 0.3
        score_conv = min(rate_conv, 100) * 0.3
        score_total = score_act + score_decl + score_conv

        # Niveau
        if score_total >= 70:
            level = "A"
            color = "green"
        elif score_total >= 50:
            level = "B"
            color = "orange"
        elif score_total >= 30:
            level = "C"
            color = "red"
        else:
            level = "D"
            color = "darkred"

        dealers.append({
            "Dealer": dealer, "Pays": country, "Sell-in": si_dealer,
            "Sell-out": total_so, "Eligible": eligible, "Activees": activated,
            "Non activees": non_activated, "Stock est.": stock,
            "Taux activation": rate_act, "Taux declaration": rate_decl,
            "Taux conversion": rate_conv, "Score": round(score_total, 1),
            "Niveau": level,
        })

    if not dealers:
        st.info("Aucun dealer avec le volume minimum requis.")
        return

    ddf = pd.DataFrame(dealers).sort_values("Score", ascending=False)

    # KPIs
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Dealers analyses", len(ddf))
    c2.metric("Niveau A (>70)", len(ddf[ddf["Niveau"] == "A"]))
    c3.metric("Niveau B (50-70)", len(ddf[ddf["Niveau"] == "B"]))
    c4.metric("Niveau C/D (<50)", len(ddf[ddf["Niveau"].isin(["C", "D"])]))

    st.markdown("---")

    tab1, tab2, tab3 = st.tabs(["Classement", "Distribution", "Detail par Pays"])

    with tab1:
        st.subheader("Classement des Concessionnaires")

        # Color
        def color_level(val):
            colors = {"A": "background-color: #d4edda", "B": "background-color: #fff3cd",
                      "C": "background-color: #f8d7da", "D": "background-color: #f5c6cb"}
            return colors.get(val, "")

        display = ddf.copy()
        for col in ["Taux activation", "Taux declaration", "Taux conversion"]:
            display[col] = display[col].apply(lambda x: f"{x:.1f}%")

        styled = display.style.map(color_level, subset=["Niveau"])
        st.dataframe(styled, use_container_width=True, hide_index=True, height=500)

        # Export
        import io
        buffer = io.BytesIO()
        ddf.to_excel(buffer, index=False, engine="xlsxwriter")
        st.download_button("Exporter Scoring Excel", buffer.getvalue(),
            "scoring_dealers.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

    with tab2:
        st.subheader("Distribution des Scores")

        col1, col2 = st.columns(2)
        with col1:
            fig = px.histogram(ddf, x="Score", nbins=20, color_discrete_sequence=[BLEU],
                              labels={"Score": "Score (0-100)"})
            fig.update_layout(height=400)
            st.plotly_chart(fig, use_container_width=True)

        with col2:
            level_ct = ddf["Niveau"].value_counts().reset_index()
            level_ct.columns = ["Niveau", "Nombre"]
            color_map = {"A": VERT, "B": ORANGE, "C": ROUGE, "D": "#8B0000"}
            fig2 = px.pie(level_ct, values="Nombre", names="Niveau", color="Niveau",
                         color_discrete_map=color_map)
            fig2.update_layout(height=400)
            st.plotly_chart(fig2, use_container_width=True)

        # Scatter taux activation vs volume
        st.subheader("Taux activation vs Volume")
        fig3 = px.scatter(ddf, x="Sell-out", y="Taux activation", color="Niveau",
                         size="Eligible", hover_name="Dealer",
                         color_discrete_map={"A": VERT, "B": ORANGE, "C": ROUGE, "D": "#8B0000"},
                         labels={"Sell-out": "Volume Sell-out", "Taux activation": "Taux activation (%)"})
        fig3.update_layout(height=450)
        st.plotly_chart(fig3, use_container_width=True)

    with tab3:
        st.subheader("Detail par Pays")

        for c in sorted(ddf["Pays"].unique()):
            if c not in G5:
                continue
            sub = ddf[ddf["Pays"] == c].sort_values("Score", ascending=False)
            with st.expander(f"{G5_N.get(c, c)} - {len(sub)} dealers", expanded=False):
                cols = ["Dealer", "Sell-out", "Eligible", "Activees", "Taux activation", "Score", "Niveau"]
                display_sub = sub[cols].copy()
                display_sub["Taux activation"] = display_sub["Taux activation"].apply(lambda x: f"{x:.1f}%")
                st.dataframe(display_sub, use_container_width=True, hide_index=True)
