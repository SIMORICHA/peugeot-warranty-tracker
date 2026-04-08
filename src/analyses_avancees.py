"""
Analyses Avancees - Stock Aging, Saisonnalite, Product Mix, Dealers 0 act, Time-to-activate, Objectifs
"""
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
from database import get_connection, get_dashboard_data, get_activations_df, get_vin_reference_df
import io

BLEU = "#003366"
BLEU2 = "#4472C4"
VERT = "#28a745"
ROUGE = "#dc3545"
ORANGE = "#fd7e14"
GRIS = "#6c757d"
G5 = ["FR", "DE", "IT", "AT", "ES"]
G5_N = {"FR": "France", "DE": "Germany", "IT": "Italy", "AT": "Austria", "ES": "Spain"}


def show():
    st.title("Analyses Avancees")

    conn = get_connection()
    df_si = pd.read_sql_query("SELECT * FROM sell_in", conn)
    conn.close()

    df_so = get_dashboard_data()
    df_act = get_activations_df()

    if df_si.empty:
        st.warning("Aucun sell-in.")
        return

    df_si["mfg_dt"] = pd.to_datetime(df_si["manufacturing_date"], errors="coerce", dayfirst=True)
    df_si["ship_dt"] = pd.to_datetime(df_si["shipping_date"], errors="coerce", dayfirst=True)
    df_si["reg_dt"] = pd.to_datetime(df_si["registration_date"], errors="coerce", dayfirst=True)

    # Statut stock
    df_si["statut"] = "Vendu"
    df_si.loc[df_si["registration_date"].str.len() == 0, "statut"] = "Stock dealer"
    df_si.loc[(df_si["shipping_date"].str.len() == 0) & (df_si["registration_date"].str.len() == 0), "statut"] = "Stock usine"

    # Enrichir avec VIN ref
    df_vin = get_vin_reference_df()
    vin_map = {}
    if not df_vin.empty:
        for _, vr in df_vin.iterrows():
            root = str(vr.get("vin_root", "")).strip().upper()
            if root:
                vin_map[root] = {"modele": str(vr.get("modele", "")), "eligible": str(vr.get("extension_garantie", "")),
                                "nom_onglet": str(vr.get("nom_onglet", "")), "euro": str(vr.get("euro_norm", ""))}
    df_si["vin_root"] = df_si["vin"].str[:9].str.upper()
    df_si["modele"] = df_si["vin_root"].map(lambda x: vin_map.get(x, {}).get("modele", ""))
    df_si["eligible"] = df_si["vin_root"].map(lambda x: vin_map.get(x, {}).get("eligible", ""))
    df_si["famille"] = df_si["vin_root"].map(lambda x: vin_map.get(x, {}).get("nom_onglet", ""))

    # Filtre pays
    with st.expander("Filtres", expanded=True):
        c1, c2 = st.columns(2)
        with c1:
            countries = st.multiselect("Pays", sorted(df_si["country"].dropna().unique()),
                                       default=[c for c in G5 if c in df_si["country"].unique()], key="adv_country")
        with c2:
            stock_only = st.checkbox("Stock uniquement (non vendus)", value=False, key="adv_stock")

    df_f = df_si[df_si["country"].isin(countries)] if countries else df_si.copy()
    if stock_only:
        df_f = df_f[df_f["statut"] != "Vendu"]

    tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
        "Stock Aging", "Saisonnalite", "Product Mix", "Dealers 0 activation", "Time-to-activate", "Objectifs"
    ])

    # ============================================================
    # 1. STOCK AGING
    # ============================================================
    with tab1:
        st.subheader("Analyse d'anciennete du stock")
        st.caption("Age calcule depuis la date de fabrication (ou shipping si pas de fab). Stock usine = pas de shipping, Stock dealer = pas de registration.")

        now = pd.Timestamp.now()

        # Stock dealer
        df_stock_dealer = df_f[df_f["statut"] == "Stock dealer"].copy()
        df_stock_usine = df_f[df_f["statut"] == "Stock usine"].copy()

        c1, c2, c3 = st.columns(3)
        c1.metric("Stock usine", f"{len(df_stock_usine):,}")
        c2.metric("Stock dealer", f"{len(df_stock_dealer):,}")
        c3.metric("Total stock", f"{len(df_stock_usine) + len(df_stock_dealer):,}")

        # Aging stock dealer
        if not df_stock_dealer.empty:
            df_stock_dealer["age_date"] = df_stock_dealer["ship_dt"].fillna(df_stock_dealer["mfg_dt"])
            df_stock_dealer["age_jours"] = (now - df_stock_dealer["age_date"]).dt.days

            bins = [0, 90, 180, 365, 730, 99999]
            labels = ["< 3 mois", "3-6 mois", "6-12 mois", "1-2 ans", "> 2 ans"]
            df_stock_dealer["tranche"] = pd.cut(df_stock_dealer["age_jours"], bins=bins, labels=labels)

            st.subheader("Stock Dealer - Aging")
            col1, col2 = st.columns(2)
            with col1:
                aging = df_stock_dealer["tranche"].value_counts().reset_index()
                aging.columns = ["Tranche", "Vehicules"]
                colors = {"< 3 mois": VERT, "3-6 mois": BLEU2, "6-12 mois": ORANGE, "1-2 ans": ROUGE, "> 2 ans": "#8B0000"}
                fig = px.pie(aging, values="Vehicules", names="Tranche", color="Tranche",
                            color_discrete_map=colors, hole=0.4)
                fig.update_layout(height=400)
                st.plotly_chart(fig, use_container_width=True)

            with col2:
                # Par pays
                aging_country = df_stock_dealer.groupby(["country", "tranche"]).size().reset_index(name="Vehicules")
                fig2 = px.bar(aging_country, x="country", y="Vehicules", color="tranche",
                             color_discrete_map=colors, barmode="stack")
                fig2.update_layout(height=400, legend=dict(orientation="h", y=-0.15))
                st.plotly_chart(fig2, use_container_width=True)

            # Dead stock
            dead_stock = df_stock_dealer[df_stock_dealer["age_jours"] > 365]
            st.subheader(f"Dead Stock (> 12 mois) : {len(dead_stock):,} vehicules")
            if not dead_stock.empty:
                dead_by_model = dead_stock.groupby(["modele", "country"]).size().reset_index(name="Vehicules").sort_values("Vehicules", ascending=False)
                st.dataframe(dead_by_model.head(20), use_container_width=True, hide_index=True)

        # Stock usine aging
        if not df_stock_usine.empty:
            st.subheader("Stock Usine - Aging")
            df_stock_usine["age_date"] = df_stock_usine["mfg_dt"]
            df_stock_usine["age_jours"] = (now - df_stock_usine["age_date"]).dt.days
            df_stock_usine["tranche"] = pd.cut(df_stock_usine["age_jours"].fillna(0), bins=bins, labels=labels)

            aging_usine = df_stock_usine["tranche"].value_counts().reset_index()
            aging_usine.columns = ["Tranche", "Vehicules"]
            st.dataframe(aging_usine, use_container_width=True, hide_index=True)
            st.caption("Note: vehicules fabriques en Chine arrivent en ~3 semaines a Mandeure. Stock usine = fabrique mais pas encore expedie au dealer.")

    # ============================================================
    # 2. SAISONNALITE
    # ============================================================
    with tab2:
        st.subheader("Saisonnalite des ventes")

        df_sold = df_f[(df_f["statut"] == "Vendu") & (df_f["reg_dt"].notna())].copy()
        if df_sold.empty:
            st.info("Pas de donnees de vente.")
        else:
            df_sold["mois"] = df_sold["reg_dt"].dt.month
            df_sold["annee"] = df_sold["reg_dt"].dt.year
            df_sold["mois_nom"] = df_sold["reg_dt"].dt.strftime("%b")

            # Par mois (toutes annees confondues)
            monthly = df_sold.groupby("mois").size().reset_index(name="Vehicules")
            month_names = {1:"Jan",2:"Feb",3:"Mar",4:"Apr",5:"May",6:"Jun",7:"Jul",8:"Aug",9:"Sep",10:"Oct",11:"Nov",12:"Dec"}
            monthly["Mois"] = monthly["mois"].map(month_names)

            fig = px.bar(monthly, x="Mois", y="Vehicules", color_discrete_sequence=[BLEU2],
                        title="Ventes par mois (toutes annees)")
            fig.update_layout(height=400)
            st.plotly_chart(fig, use_container_width=True)

            # Par annee + mois
            yearly = df_sold.groupby(["annee", "mois"]).size().reset_index(name="Vehicules")
            yearly["Mois"] = yearly["mois"].map(month_names)
            fig2 = px.line(yearly, x="Mois", y="Vehicules", color="annee",
                          markers=True, title="Comparaison par annee")
            fig2.update_layout(height=400)
            st.plotly_chart(fig2, use_container_width=True)

            # Saisonnalite par pays
            st.subheader("Saisonnalite par pays")
            for c in G5:
                sub = df_sold[df_sold["country"] == c]
                if len(sub) > 100:
                    monthly_c = sub.groupby(["annee", "mois"]).size().reset_index(name="Vehicules")
                    monthly_c["Mois"] = monthly_c["mois"].map(month_names)
                    with st.expander(f"{G5_N.get(c, c)} ({len(sub):,} ventes)"):
                        fig_c = px.line(monthly_c, x="Mois", y="Vehicules", color="annee", markers=True)
                        fig_c.update_layout(height=300)
                        st.plotly_chart(fig_c, use_container_width=True)

    # ============================================================
    # 3. PRODUCT MIX
    # ============================================================
    with tab3:
        st.subheader("Product Mix par pays")

        df_mix = df_f[df_f["modele"].str.len() > 0].copy()
        if df_mix.empty:
            st.info("Pas de donnees modele.")
        else:
            view = st.radio("Vue", ["Sell-in total", "Vendu seulement", "Stock seulement"], horizontal=True, key="mix_view")
            if view == "Vendu seulement":
                df_mix = df_mix[df_mix["statut"] == "Vendu"]
            elif view == "Stock seulement":
                df_mix = df_mix[df_mix["statut"] != "Vendu"]

            # Heatmap pays x modele
            cross = pd.crosstab(df_mix["modele"], df_mix["country"])
            top_models = df_mix["modele"].value_counts().head(15).index.tolist()
            top_countries = [c for c in G5 if c in cross.columns]
            cross_f = cross.loc[cross.index.isin(top_models), top_countries] if top_countries else cross.loc[cross.index.isin(top_models)]

            fig = px.imshow(cross_f, text_auto=True, color_continuous_scale="Blues",
                           labels={"x": "Pays", "y": "Modele", "color": "Vehicules"})
            fig.update_layout(height=max(400, len(cross_f) * 30), title="Product Mix - Top 15 modeles x Pays G5")
            st.plotly_chart(fig, use_container_width=True)

            # Part de marche par modele dans chaque pays
            st.subheader("Part de marche par modele")
            selected_c = st.selectbox("Pays", G5, key="mix_country")
            sub_c = df_mix[df_mix["country"] == selected_c]
            if not sub_c.empty:
                model_share = sub_c["modele"].value_counts().head(10).reset_index()
                model_share.columns = ["Modele", "Vehicules"]
                fig2 = px.pie(model_share, values="Vehicules", names="Modele",
                             color_discrete_sequence=px.colors.qualitative.Set2)
                fig2.update_layout(height=400, title=f"Top 10 modeles - {G5_N.get(selected_c, selected_c)}")
                st.plotly_chart(fig2, use_container_width=True)

    # ============================================================
    # 4. DEALERS 0 ACTIVATION
    # ============================================================
    with tab4:
        st.subheader("Dealers avec 0 activation malgre des vehicules eligibles")
        st.caption("Dealers ayant vendu des vehicules eligibles a l'extension mais dont aucun client n'a active.")

        # Sell-out eligible par dealer
        df_so_elig = df_so[(df_so["ref_extension_garantie"].str.upper() == "YES") & (df_so["registration_date"] >= "2026-01-01")]

        # VINs actives
        activated_vins = set()
        if not df_act.empty:
            activated_vins = set(df_act[df_act["ok_extension"] == "Yes"]["vin"].dropna().unique())

        dealer_zero = []
        for dealer in df_so_elig["dealer_name"].dropna().unique():
            sub = df_so_elig[df_so_elig["dealer_name"] == dealer]
            activated = len(sub[sub["vin"].isin(activated_vins)])
            if activated == 0 and len(sub) >= 1:
                country = sub["country"].mode().iloc[0] if not sub["country"].mode().empty else ""
                dealer_zero.append({
                    "Dealer": dealer, "Pays": country,
                    "Vehicules eligibles vendus": len(sub),
                    "Activations": 0,
                })

        if dealer_zero:
            dzdf = pd.DataFrame(dealer_zero).sort_values("Vehicules eligibles vendus", ascending=False)

            c1, c2 = st.columns(2)
            c1.metric("Dealers a 0 activation", len(dzdf))
            c2.metric("Vehicules eligibles concernes", dzdf["Vehicules eligibles vendus"].sum())

            # Par pays
            dz_country = dzdf.groupby("Pays").agg(
                Dealers=("Dealer", "count"), Vehicules=("Vehicules eligibles vendus", "sum")
            ).reset_index().sort_values("Vehicules", ascending=False)
            st.dataframe(dz_country, use_container_width=True, hide_index=True)

            st.markdown("---")
            st.subheader("Liste des dealers a relancer")
            st.dataframe(dzdf, use_container_width=True, hide_index=True, height=400)

            buffer = io.BytesIO()
            dzdf.to_excel(buffer, index=False, engine="xlsxwriter")
            st.download_button("Exporter liste dealers 0 activation", buffer.getvalue(),
                "dealers_zero_activation.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        else:
            st.success("Tous les dealers ont au moins une activation !")

    # ============================================================
    # 5. TIME-TO-ACTIVATE
    # ============================================================
    with tab5:
        st.subheader("Delai entre achat et activation")

        if df_act.empty or df_so.empty:
            st.info("Pas assez de donnees.")
        else:
            # Merger activations avec sell-out pour avoir la date d'achat
            df_act_m = df_act[df_act["ok_extension"] == "Yes"].copy()
            df_act_m["act_dt"] = pd.to_datetime(df_act_m["activation_date"], errors="coerce")

            df_so_dates = df_so[["vin", "registration_date"]].copy()
            df_so_dates["reg_dt"] = pd.to_datetime(df_so_dates["registration_date"], errors="coerce")

            merged = df_act_m.merge(df_so_dates, on="vin", how="inner")
            merged = merged.dropna(subset=["act_dt", "reg_dt"])
            merged["delai"] = (merged["act_dt"] - merged["reg_dt"]).dt.days
            merged = merged[merged["delai"] >= 0]

            if merged.empty:
                st.info("Pas de donnees de delai.")
            else:
                c1, c2, c3 = st.columns(3)
                c1.metric("Delai moyen", f"{merged['delai'].mean():.0f} jours")
                c2.metric("Delai median", f"{merged['delai'].median():.0f} jours")
                c3.metric("Vehicules analyses", f"{len(merged):,}")

                col1, col2 = st.columns(2)
                with col1:
                    fig = px.histogram(merged, x="delai", nbins=30, color_discrete_sequence=[BLEU2],
                                      labels={"delai": "Jours entre achat et activation"})
                    fig.update_layout(height=350, title="Distribution des delais")
                    st.plotly_chart(fig, use_container_width=True)

                with col2:
                    # Par pays
                    delay_c = merged.groupby("country").agg(
                        Moyen=("delai", "mean"), Median=("delai", "median"), Nb=("delai", "count")
                    ).reset_index()
                    delay_c["Moyen"] = delay_c["Moyen"].round(0).astype(int)
                    delay_c["Median"] = delay_c["Median"].round(0).astype(int)
                    fig2 = px.bar(delay_c, x="country", y="Moyen", text="Moyen",
                                 color_discrete_sequence=[ORANGE], labels={"country": "Pays", "Moyen": "Jours"})
                    fig2.update_traces(textposition="outside")
                    fig2.update_layout(height=350, title="Delai moyen par pays")
                    st.plotly_chart(fig2, use_container_width=True)

                # Clients lents (> 30 jours)
                slow = merged[merged["delai"] > 30]
                st.info(f"{len(slow)} clients ont mis plus de 30 jours pour activer ({len(slow)/len(merged)*100:.0f}%)")

    # ============================================================
    # 6. OBJECTIFS & GAP ANALYSIS
    # ============================================================
    with tab6:
        st.subheader("Objectifs & Gap Analysis")

        target_rate = st.slider("Objectif taux d'activation (%)", 10, 100, 50, 5, key="target_rate")

        df_so_elig = df_so[(df_so["ref_extension_garantie"].str.upper() == "YES") & (df_so["registration_date"] >= "2026-01-01")]

        gap_data = []
        for c in G5:
            sub = df_so_elig[df_so_elig["country"] == c]
            elig = len(sub)
            activated = len(sub[sub["statut_activation"] == "Activee"])
            target_n = int(elig * target_rate / 100)
            gap = max(0, target_n - activated)
            current_rate = (activated / elig * 100) if elig > 0 else 0
            gap_data.append({
                "Pays": G5_N.get(c, c), "Eligible": elig, "Activees": activated,
                "Taux actuel": current_rate, "Objectif": target_rate,
                "Cible (nb)": target_n, "Gap": gap,
                "Atteint": "Oui" if current_rate >= target_rate else "Non",
            })

        gdf = pd.DataFrame(gap_data)

        # KPIs
        total_elig = gdf["Eligible"].sum()
        total_act = gdf["Activees"].sum()
        total_target = gdf["Cible (nb)"].sum()
        total_gap = gdf["Gap"].sum()

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total eligible G5", f"{total_elig:,}")
        c2.metric("Total activees", f"{total_act:,}")
        c3.metric(f"Cible ({target_rate}%)", f"{total_target:,}")
        c4.metric("Gap (manquant)", f"{total_gap:,}", delta=f"-{total_gap}" if total_gap > 0 else "Objectif atteint !")

        # Graphe
        fig = go.Figure()
        fig.add_trace(go.Bar(x=gdf["Pays"], y=gdf["Activees"], name="Activees", marker_color=VERT))
        fig.add_trace(go.Bar(x=gdf["Pays"], y=gdf["Gap"], name="Gap (manquant)", marker_color=ROUGE, opacity=0.6))
        fig.add_trace(go.Scatter(x=gdf["Pays"], y=gdf["Cible (nb)"], name=f"Cible {target_rate}%",
                                mode="markers+lines", line=dict(color="black", width=2, dash="dash"),
                                marker=dict(size=10)))
        fig.update_layout(height=450, barmode="stack", legend=dict(orientation="h", y=-0.15),
                         title=f"Gap Analysis - Objectif {target_rate}% d'activation")
        st.plotly_chart(fig, use_container_width=True)

        # Tableau
        gdf_d = gdf.copy()
        gdf_d["Taux actuel"] = gdf_d["Taux actuel"].apply(lambda x: f"{x:.1f}%")
        gdf_d["Objectif"] = gdf_d["Objectif"].apply(lambda x: f"{x}%")
        st.dataframe(gdf_d, use_container_width=True, hide_index=True)

        # Projection fin d'annee
        st.markdown("---")
        st.subheader("Projection fin d'annee")
        import datetime
        today = datetime.date.today()
        days_elapsed = (today - datetime.date(2026, 1, 26)).days
        days_remaining = (datetime.date(2026, 12, 31) - today).days
        if days_elapsed > 0 and total_act > 0:
            daily_rate = total_act / days_elapsed
            projected = int(total_act + daily_rate * days_remaining)
            projected_rate = (projected / total_elig * 100) if total_elig > 0 else 0

            c1, c2, c3 = st.columns(3)
            c1.metric("Rythme actuel", f"{daily_rate:.1f} act/jour")
            c2.metric("Projection fin 2026", f"{projected:,} activations")
            c3.metric("Taux projete", f"{projected_rate:.1f}%",
                      delta=f"{'Objectif atteint' if projected_rate >= target_rate else f'{target_rate - projected_rate:.0f}% sous objectif'}")
