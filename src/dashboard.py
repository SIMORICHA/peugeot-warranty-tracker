"""
Dashboard principal - Vue d'ensemble complete
Sell-in / Sell-out / Activations / Extension Garantie
"""
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from database import get_stats, get_dashboard_data

BLEU = "#003366"
BLEU2 = "#4472C4"
VERT = "#28a745"
ROUGE = "#dc3545"
ORANGE = "#fd7e14"
GRIS = "#6c757d"
VIOLET = "#6f42c1"

STATUS_COLORS = {"Activee": VERT, "Non activee": ORANGE, "Rejetee": ROUGE, "En cours": GRIS}


def show():
    st.title("🏠 Dashboard - Extension Garantie 2026")

    stats = get_stats()
    if stats["total_sellout"] == 0:
        st.warning("⚠️ Aucune donnee importee. Allez dans **📥 Import Donnees** pour commencer.")
        return

    df = get_dashboard_data()
    if df.empty:
        return

    # Preparer les dates
    df["shipping_dt"] = pd.to_datetime(df["shipping_date"], errors="coerce")
    df["registration_dt"] = pd.to_datetime(df["registration_date"], errors="coerce")
    df["activation_dt"] = pd.to_datetime(df["activation_date"], errors="coerce")

    # ============================================================
    # FILTRES GLOBAUX (sidebar-like en haut)
    # ============================================================
    with st.expander("🔧 Filtres", expanded=True):
        row1_col1, row1_col2, row1_col3, row1_col4 = st.columns(4)
        with row1_col1:
            all_countries = sorted(df["country"].dropna().unique())
            G5 = [c for c in ["FR", "DE", "IT", "AT", "ES"] if c in all_countries]
            countries = st.multiselect("Pays", all_countries, default=G5, key="dash_countries")
        with row1_col2:
            all_models = sorted(df["ref_modele"].dropna().unique())
            all_models = [m for m in all_models if m != ""]
            models = st.multiselect("Modele", all_models, default=[], key="dash_models",
                                    help="Vide = tous les modeles")
        with row1_col3:
            all_usines = sorted(df["ref_usine"].dropna().unique())
            all_usines = [u for u in all_usines if u != ""]
            usines = st.multiselect("Usine", all_usines, default=[], key="dash_usines",
                                     help="Vide = toutes les usines")
        with row1_col4:
            period = st.selectbox("Periode", ["Tout", "Depuis 01/01/2026", "Depuis 26/01/2026",
                                               "Personnalise"], key="dash_period")

        row2_col1, row2_col2, row2_col3 = st.columns(3)
        with row2_col1:
            ext_filter = st.selectbox("Extension Garantie", ["Tous", "Eligible (Yes)", "Non eligible (No)"],
                                      key="dash_ext", help="Vehicules 125cc+ = eligibles")
        with row2_col2:
            all_euro = sorted([e for e in df["ref_euro_norm"].dropna().unique() if e != ""])
            euro_filter = st.multiselect("Norme Euro", all_euro, default=[], key="dash_euro",
                                         help="Vide = toutes les normes")
        with row2_col3:
            all_families = sorted([f for f in df["ref_nom_onglet"].dropna().unique() if f != ""])
            family_filter = st.multiselect("Famille vehicule", all_families, default=[], key="dash_family",
                                           help="Vide = toutes les familles")

    if period == "Personnalise":
        col_d1, col_d2 = st.columns(2)
        with col_d1:
            date_from = st.date_input("Du", value=pd.Timestamp("2026-01-01"), key="dash_from")
        with col_d2:
            date_to = st.date_input("Au", value=pd.Timestamp.now(), key="dash_to")

    # Appliquer filtres
    df_f = df.copy()
    if countries:
        df_f = df_f[df_f["country"].isin(countries)]
    if models:
        df_f = df_f[df_f["ref_modele"].isin(models)]
    if usines:
        df_f = df_f[df_f["ref_usine"].isin(usines)]
    if ext_filter == "Eligible (Yes)":
        df_f = df_f[df_f["ref_extension_garantie"].str.upper() == "YES"]
    elif ext_filter == "Non eligible (No)":
        df_f = df_f[df_f["ref_extension_garantie"].str.upper() != "YES"]
    if euro_filter:
        df_f = df_f[df_f["ref_euro_norm"].isin(euro_filter)]
    if family_filter:
        df_f = df_f[df_f["ref_nom_onglet"].isin(family_filter)]
    if period == "Depuis 01/01/2026":
        df_f = df_f[df_f["registration_date"] >= "2026-01-01"]
    elif period == "Depuis 26/01/2026":
        df_f = df_f[df_f["registration_date"] >= "2026-01-26"]
    elif period == "Personnalise":
        df_f = df_f[(df_f["registration_dt"] >= pd.Timestamp(date_from)) & (df_f["registration_dt"] <= pd.Timestamp(date_to))]

    if df_f.empty:
        st.warning("Aucun resultat pour ces filtres.")
        return

    # ============================================================
    # TABS
    # ============================================================
    tab1, tab2, tab3, tab4 = st.tabs([
        "📊 Vue Globale",
        "🚚 Sell-in / Sell-out",
        "🏭 Par Usine / Modele / Type",
        "🏆 Extension Garantie",
    ])

    # ============================================================
    # TAB 1 : VUE GLOBALE
    # ============================================================
    with tab1:
        total = len(df_f)
        eligible = len(df_f[df_f["ref_extension_garantie"].str.upper() == "YES"])
        activated = len(df_f[df_f["statut_activation"] == "Activee"])
        rejected = len(df_f[df_f["statut_activation"] == "Rejetee"])
        pending = eligible - activated
        rate = (activated / eligible * 100) if eligible > 0 else 0

        with_sellin = len(df_f[df_f["shipping_dt"].notna()])
        with_sellout = len(df_f[df_f["registration_dt"].notna()])

        c1, c2, c3, c4, c5, c6 = st.columns(6)
        c1.metric("Total vehicules", f"{total:,}")
        c2.metric("Sell-in (livres)", f"{with_sellin:,}")
        c3.metric("Sell-out (vendus)", f"{with_sellout:,}")
        c4.metric("Eligibles extension", f"{eligible:,}")
        c5.metric("Activations validees", f"{activated:,}")
        c6.metric("Taux activation", f"{rate:.1f}%")

        st.markdown("---")

        # Graphiques cote a cote
        col_g1, col_g2 = st.columns(2)

        with col_g1:
            st.subheader("Repartition par Pays")
            country_data = df_f.groupby("country").agg(
                Total=("vin", "count"),
                Eligibles=("ref_extension_garantie", lambda x: (x.str.upper() == "YES").sum()),
                Activees=("statut_activation", lambda x: (x == "Activee").sum()),
            ).reset_index().sort_values("Total", ascending=False)

            fig = px.bar(country_data, x="country", y=["Total", "Eligibles", "Activees"],
                        barmode="group", color_discrete_sequence=[BLEU, BLEU2, VERT],
                        labels={"country": "Pays", "value": "Nombre", "variable": ""})
            fig.update_layout(height=400, legend=dict(orientation="h", y=-0.15))
            st.plotly_chart(fig, use_container_width=True)

        with col_g2:
            st.subheader("Statut Activation (eligibles)")
            df_elig = df_f[df_f["ref_extension_garantie"].str.upper() == "YES"]
            if not df_elig.empty:
                status_ct = df_elig["statut_activation"].value_counts().reset_index()
                status_ct.columns = ["Statut", "Nombre"]
                fig2 = px.pie(status_ct, values="Nombre", names="Statut",
                             color="Statut", color_discrete_map=STATUS_COLORS, hole=0.45)
                fig2.update_layout(height=400)
                st.plotly_chart(fig2, use_container_width=True)

        # Taux activation par pays
        st.subheader("Taux d'activation par Pays")
        rate_data = []
        for c in sorted(df_f["country"].dropna().unique()):
            sub = df_f[(df_f["country"] == c) & (df_f["ref_extension_garantie"].str.upper() == "YES")]
            if len(sub) > 0:
                act = len(sub[sub["statut_activation"] == "Activee"])
                rate_data.append({"Pays": c, "Eligibles": len(sub), "Activees": act,
                                 "Taux": act / len(sub) * 100})
        if rate_data:
            rate_df = pd.DataFrame(rate_data).sort_values("Taux", ascending=True)
            fig3 = px.bar(rate_df, y="Pays", x="Taux", orientation="h",
                         text=rate_df["Taux"].apply(lambda x: f"{x:.1f}%"),
                         color="Taux", color_continuous_scale=["#dc3545", "#fd7e14", "#ffc107", "#28a745"],
                         hover_data=["Eligibles", "Activees"])
            fig3.update_traces(textposition="outside")
            fig3.update_layout(height=max(300, len(rate_data) * 35), coloraxis_showscale=False,
                              xaxis_title="Taux d'activation (%)")
            st.plotly_chart(fig3, use_container_width=True)

    # ============================================================
    # TAB 2 : SELL-IN / SELL-OUT
    # ============================================================
    with tab2:
        st.subheader("Evolution Sell-in vs Sell-out")

        # Mensuel
        df_si = df_f[df_f["shipping_dt"].notna()].copy()
        df_so = df_f[df_f["registration_dt"].notna()].copy()

        df_si["mois"] = df_si["shipping_dt"].dt.to_period("M").astype(str)
        df_so["mois"] = df_so["registration_dt"].dt.to_period("M").astype(str)

        si_monthly = df_si.groupby("mois").size().reset_index(name="Sell-in")
        so_monthly = df_so.groupby("mois").size().reset_index(name="Sell-out")

        merged = pd.merge(si_monthly, so_monthly, on="mois", how="outer").fillna(0).sort_values("mois")

        if not merged.empty:
            fig = go.Figure()
            fig.add_trace(go.Bar(x=merged["mois"], y=merged["Sell-in"], name="Sell-in (livraison dealer)",
                                marker_color=BLEU2, opacity=0.8))
            fig.add_trace(go.Bar(x=merged["mois"], y=merged["Sell-out"], name="Sell-out (vente client)",
                                marker_color=VERT, opacity=0.8))
            fig.update_layout(barmode="group", height=400, xaxis_title="Mois", yaxis_title="Nombre",
                             legend=dict(orientation="h", y=-0.15))
            st.plotly_chart(fig, use_container_width=True)

        st.markdown("---")

        # Par pays
        col1, col2 = st.columns(2)
        with col1:
            st.subheader("Sell-in par Pays")
            si_country = df_si.groupby("country").size().reset_index(name="Vehicules").sort_values("Vehicules", ascending=False)
            fig_si = px.bar(si_country.head(15), x="country", y="Vehicules",
                           color_discrete_sequence=[BLEU2], labels={"country": "Pays"})
            fig_si.update_layout(height=350)
            st.plotly_chart(fig_si, use_container_width=True)

        with col2:
            st.subheader("Sell-out par Pays")
            so_country = df_so.groupby("country").size().reset_index(name="Vehicules").sort_values("Vehicules", ascending=False)
            fig_so = px.bar(so_country.head(15), x="country", y="Vehicules",
                           color_discrete_sequence=[VERT], labels={"country": "Pays"})
            fig_so.update_layout(height=350)
            st.plotly_chart(fig_so, use_container_width=True)

        st.markdown("---")

        # Evolution hebdomadaire
        st.subheader("Evolution Hebdomadaire")
        granularity = st.radio("Granularite", ["Semaine", "Mois"], horizontal=True, key="si_so_gran")

        if granularity == "Semaine":
            df_si["period"] = df_si["shipping_dt"].dt.strftime("%Y-W%V")
            df_so["period"] = df_so["registration_dt"].dt.strftime("%Y-W%V")
        else:
            df_si["period"] = df_si["shipping_dt"].dt.to_period("M").astype(str)
            df_so["period"] = df_so["registration_dt"].dt.to_period("M").astype(str)

        si_w = df_si.groupby("period").size().reset_index(name="Sell-in")
        so_w = df_so.groupby("period").size().reset_index(name="Sell-out")
        merged_w = pd.merge(si_w, so_w, on="period", how="outer").fillna(0).sort_values("period")

        if not merged_w.empty:
            fig_w = go.Figure()
            fig_w.add_trace(go.Scatter(x=merged_w["period"], y=merged_w["Sell-in"],
                                       mode="lines+markers", name="Sell-in", line=dict(color=BLEU2, width=2)))
            fig_w.add_trace(go.Scatter(x=merged_w["period"], y=merged_w["Sell-out"],
                                       mode="lines+markers", name="Sell-out", line=dict(color=VERT, width=2)))
            fig_w.update_layout(height=400, legend=dict(orientation="h", y=-0.15))
            st.plotly_chart(fig_w, use_container_width=True)

        # Delai sell-in -> sell-out
        st.markdown("---")
        st.subheader("Delai Sell-in → Sell-out")
        df_delay = df_f[(df_f["shipping_dt"].notna()) & (df_f["registration_dt"].notna())].copy()
        df_delay["delai_jours"] = (df_delay["registration_dt"] - df_delay["shipping_dt"]).dt.days
        df_delay = df_delay[df_delay["delai_jours"] >= 0]

        if not df_delay.empty:
            c1, c2, c3 = st.columns(3)
            c1.metric("Delai moyen", f"{df_delay['delai_jours'].mean():.0f} jours")
            c2.metric("Delai median", f"{df_delay['delai_jours'].median():.0f} jours")
            c3.metric("Vehicules analyses", f"{len(df_delay):,}")

            fig_hist = px.histogram(df_delay, x="delai_jours", nbins=50,
                                   color_discrete_sequence=[BLEU2],
                                   labels={"delai_jours": "Jours entre livraison et vente"})
            fig_hist.update_layout(height=300)
            st.plotly_chart(fig_hist, use_container_width=True)

    # ============================================================
    # TAB 3 : PAR USINE / MODELE / TYPE
    # ============================================================
    with tab3:
        sub_tab = st.radio("Dimension", ["Par Usine", "Par Modele", "Par Type vehicule", "Par Norme Euro"],
                          horizontal=True, key="dim_radio")

        if sub_tab == "Par Usine":
            dim_col = "ref_usine"
            dim_label = "Usine"
        elif sub_tab == "Par Modele":
            dim_col = "ref_modele"
            dim_label = "Modele"
        elif sub_tab == "Par Type vehicule":
            dim_col = "ref_type_vehicle"
            dim_label = "Type"
        else:
            dim_col = "ref_euro_norm"
            dim_label = "Norme"

        df_dim = df_f[df_f[dim_col].notna() & (df_f[dim_col] != "")].copy()

        if df_dim.empty:
            st.info(f"Pas de donnees pour cette dimension.")
        else:
            # Volume par dimension
            st.subheader(f"Volume {dim_label}")
            dim_data = df_dim.groupby(dim_col).agg(
                Total=("vin", "count"),
                Eligibles=("ref_extension_garantie", lambda x: (x.str.upper() == "YES").sum()),
                Activees=("statut_activation", lambda x: (x == "Activee").sum()),
            ).reset_index().sort_values("Total", ascending=False)
            dim_data["Taux"] = (dim_data["Activees"] / dim_data["Eligibles"] * 100).fillna(0).round(1)

            col1, col2 = st.columns(2)

            with col1:
                fig_dim = px.bar(dim_data.head(20), x=dim_col, y="Total",
                                color_discrete_sequence=[BLEU],
                                labels={dim_col: dim_label, "Total": "Vehicules"},
                                text="Total")
                fig_dim.update_traces(textposition="outside")
                fig_dim.update_layout(height=450)
                st.plotly_chart(fig_dim, use_container_width=True)

            with col2:
                fig_dim2 = px.pie(dim_data.head(15), values="Total", names=dim_col,
                                 color_discrete_sequence=px.colors.qualitative.Set2)
                fig_dim2.update_layout(height=450)
                st.plotly_chart(fig_dim2, use_container_width=True)

            # Tableau detaille
            st.subheader(f"Detail {dim_label}")
            display_df = dim_data.copy()
            display_df.columns = [dim_label, "Total", "Eligibles", "Activees", "Taux (%)"]
            st.dataframe(display_df, use_container_width=True, hide_index=True)

            # Croisement dimension x pays
            st.markdown("---")
            st.subheader(f"{dim_label} x Pays (heatmap)")
            cross = pd.crosstab(df_dim[dim_col], df_dim["country"])
            # Garder top 15 dimensions et top pays
            top_dims = dim_data[dim_col].head(15).tolist()
            top_countries = df_dim["country"].value_counts().head(10).index.tolist()
            cross_f = cross.loc[cross.index.isin(top_dims), cross.columns.isin(top_countries)]

            if not cross_f.empty:
                fig_heat = px.imshow(cross_f, text_auto=True,
                                    color_continuous_scale="Blues",
                                    labels={"x": "Pays", "y": dim_label, "color": "Vehicules"})
                fig_heat.update_layout(height=max(300, len(cross_f) * 30))
                st.plotly_chart(fig_heat, use_container_width=True)

            # Evolution mensuelle par dimension
            st.markdown("---")
            st.subheader(f"Evolution mensuelle {dim_label}")
            df_dim["mois"] = pd.to_datetime(df_dim["registration_date"], errors="coerce").dt.to_period("M").astype(str)
            top5 = dim_data[dim_col].head(5).tolist()
            df_top = df_dim[df_dim[dim_col].isin(top5)]
            evol = df_top.groupby(["mois", dim_col]).size().reset_index(name="Vehicules")
            evol = evol.sort_values("mois")

            if not evol.empty:
                fig_evol = px.line(evol, x="mois", y="Vehicules", color=dim_col,
                                  markers=True, labels={"mois": "Mois", dim_col: dim_label})
                fig_evol.update_layout(height=400, legend=dict(orientation="h", y=-0.2))
                st.plotly_chart(fig_evol, use_container_width=True)

    # ============================================================
    # TAB 4 : EXTENSION GARANTIE
    # ============================================================
    with tab4:
        st.subheader("Suivi Extension Garantie")

        df_elig = df_f[df_f["ref_extension_garantie"].str.upper() == "YES"].copy()

        if df_elig.empty:
            st.info("Aucun vehicule eligible avec ces filtres.")
            return

        total_elig = len(df_elig)
        nb_act = len(df_elig[df_elig["statut_activation"] == "Activee"])
        nb_rej = len(df_elig[df_elig["statut_activation"] == "Rejetee"])
        nb_pend = len(df_elig[df_elig["statut_activation"] == "Non activee"])
        rate = nb_act / total_elig * 100

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Eligibles", f"{total_elig:,}")
        c2.metric("Activees", f"{nb_act:,}", delta=f"{rate:.1f}%")
        c3.metric("En attente", f"{nb_pend:,}")
        c4.metric("Rejetees", f"{nb_rej:,}")

        st.markdown("---")

        col1, col2 = st.columns(2)

        with col1:
            st.subheader("Taux activation par Pays")
            act_country = []
            for c in sorted(df_elig["country"].dropna().unique()):
                sub = df_elig[df_elig["country"] == c]
                a = len(sub[sub["statut_activation"] == "Activee"])
                act_country.append({"Pays": c, "Eligibles": len(sub), "Activees": a,
                                   "Taux": a / len(sub) * 100})
            act_df = pd.DataFrame(act_country).sort_values("Taux", ascending=True)

            fig = px.bar(act_df, y="Pays", x="Taux", orientation="h",
                        text=act_df["Taux"].apply(lambda x: f"{x:.1f}%"),
                        color="Taux", color_continuous_scale=["#dc3545", "#fd7e14", "#28a745"],
                        hover_data=["Eligibles", "Activees"])
            fig.update_traces(textposition="outside")
            fig.update_layout(height=max(300, len(act_df) * 30), coloraxis_showscale=False)
            st.plotly_chart(fig, use_container_width=True)

        with col2:
            st.subheader("Taux activation par Modele")
            act_model = []
            for m in df_elig["ref_modele"].dropna().unique():
                if m == "":
                    continue
                sub = df_elig[df_elig["ref_modele"] == m]
                a = len(sub[sub["statut_activation"] == "Activee"])
                if len(sub) >= 3:
                    act_model.append({"Modele": m, "Eligibles": len(sub), "Activees": a,
                                     "Taux": a / len(sub) * 100})
            if act_model:
                model_df = pd.DataFrame(act_model).sort_values("Taux", ascending=True)
                fig2 = px.bar(model_df, y="Modele", x="Taux", orientation="h",
                             text=model_df["Taux"].apply(lambda x: f"{x:.1f}%"),
                             color="Taux", color_continuous_scale=["#dc3545", "#fd7e14", "#28a745"],
                             hover_data=["Eligibles", "Activees"])
                fig2.update_traces(textposition="outside")
                fig2.update_layout(height=max(300, len(model_df) * 28), coloraxis_showscale=False)
                st.plotly_chart(fig2, use_container_width=True)

        # Evolution activations
        st.markdown("---")
        st.subheader("Evolution des activations")

        df_act_ts = df_elig[df_elig["activation_dt"].notna()].copy()
        if not df_act_ts.empty:
            gran = st.radio("Granularite", ["Semaine", "Mois"], horizontal=True, key="act_gran")
            if gran == "Semaine":
                df_act_ts["period"] = df_act_ts["activation_dt"].dt.strftime("%Y-W%V")
            else:
                df_act_ts["period"] = df_act_ts["activation_dt"].dt.to_period("M").astype(str)

            act_evol = df_act_ts.groupby("period").size().reset_index(name="Activations")
            act_evol = act_evol.sort_values("period")
            act_evol["Cumul"] = act_evol["Activations"].cumsum()

            fig_act = go.Figure()
            fig_act.add_trace(go.Bar(x=act_evol["period"], y=act_evol["Activations"],
                                     name="Activations", marker_color=VERT))
            fig_act.add_trace(go.Scatter(x=act_evol["period"], y=act_evol["Cumul"],
                                         name="Cumul", yaxis="y2", line=dict(color=BLEU, width=3)))
            fig_act.update_layout(
                height=400,
                yaxis=dict(title="Activations par periode"),
                yaxis2=dict(title="Cumul", overlaying="y", side="right"),
                legend=dict(orientation="h", y=-0.15),
            )
            st.plotly_chart(fig_act, use_container_width=True)

        # Top / Worst dealers
        st.markdown("---")
        st.subheader("Classement Concessionnaires")

        dealer_data = []
        for d in df_elig["dealer_name"].dropna().unique():
            sub = df_elig[df_elig["dealer_name"] == d]
            total = len(sub)
            act = len(sub[sub["statut_activation"] == "Activee"])
            pays = sub["country"].mode().iloc[0] if not sub["country"].mode().empty else ""
            if total >= 3:
                dealer_data.append({"Dealer": d, "Pays": pays, "Eligibles": total,
                                   "Activees": act, "Taux": act / total * 100})

        if dealer_data:
            dealer_df = pd.DataFrame(dealer_data).sort_values("Taux", ascending=False)

            col1, col2 = st.columns(2)
            with col1:
                st.markdown("**🏆 Top 15 Dealers**")
                top = dealer_df.head(15).copy()
                top["Taux"] = top["Taux"].apply(lambda x: f"{x:.1f}%")
                st.dataframe(top, use_container_width=True, hide_index=True)

            with col2:
                st.markdown("**⚠️ 15 Dealers a relancer**")
                worst = dealer_df.tail(15).sort_values("Taux").copy()
                worst["Taux"] = worst["Taux"].apply(lambda x: f"{x:.1f}%")
                st.dataframe(worst, use_container_width=True, hide_index=True)
