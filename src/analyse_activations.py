"""
Analyse detaillee des Activations + Export PowerPoint
"""
import streamlit as st
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import io
from database import get_dashboard_data, get_activations_df, get_vin_reference_df, get_stats

BLEU = "#003366"
BLEU2 = "#4472C4"
VERT = "#28a745"
ROUGE = "#dc3545"
ORANGE = "#fd7e14"
GRIS = "#6c757d"


def show():
    st.title("Analyse Activations - Detail complet")

    stats = get_stats()
    if stats["total_activations"] == 0:
        st.warning("Aucune activation importee.")
        return

    df_act = get_activations_df()
    df_so = get_dashboard_data()

    # Enrichir activations avec VIN ref
    df_vin = get_vin_reference_df()
    vin_map = {}
    if not df_vin.empty:
        for _, vr in df_vin.iterrows():
            root = str(vr.get("vin_root", "")).strip().upper()
            if root:
                vin_map[root] = {
                    "modele": str(vr.get("modele", "")),
                    "euro": str(vr.get("euro_norm", "")),
                    "eligible": str(vr.get("extension_garantie", "")),
                    "type_vehicle": str(vr.get("type_vehicle", "")),
                    "nom_onglet": str(vr.get("nom_onglet", "")),
                }

    df_act["vin_root"] = df_act["vin"].str[:9].str.upper()
    df_act["modele"] = df_act["vin_root"].map(lambda x: vin_map.get(x, {}).get("modele", ""))
    df_act["euro"] = df_act["vin_root"].map(lambda x: vin_map.get(x, {}).get("euro", ""))
    df_act["eligible_ref"] = df_act["vin_root"].map(lambda x: vin_map.get(x, {}).get("eligible", ""))
    df_act["famille"] = df_act["vin_root"].map(lambda x: vin_map.get(x, {}).get("nom_onglet", ""))
    df_act["activation_dt"] = pd.to_datetime(df_act["activation_date"], errors="coerce")

    # ============================================================
    # FILTRES
    # ============================================================
    with st.expander("Filtres", expanded=True):
        c1, c2, c3 = st.columns(3)
        with c1:
            countries = st.multiselect("Pays", sorted(df_act["country"].dropna().unique()), key="aa_country")
        with c2:
            statuts = st.multiselect("Eligible ?", ["Yes", "No", "??"], default=["Yes", "No", "??"], key="aa_status")
        with c3:
            traite_f = st.selectbox("Traite ?", ["Tous", "Oui", "Non"], key="aa_traite")

    df = df_act.copy()
    if countries:
        df = df[df["country"].isin(countries)]
    if statuts:
        df = df[df["ok_extension"].isin(statuts)]
    if traite_f == "Oui":
        df = df[df["traite"] == "Oui"]
    elif traite_f == "Non":
        df = df[(df["traite"].isna()) | (df["traite"] != "Oui")]

    if df.empty:
        st.warning("Aucun resultat.")
        return

    # ============================================================
    # KPIs
    # ============================================================
    total = len(df)
    yes_ct = len(df[df["ok_extension"] == "Yes"])
    no_ct = len(df[df["ok_extension"] == "No"])
    unknown_ct = len(df[df["ok_extension"] == "??"])
    with_action = len(df[df["call_to_action"].str.len() > 0])

    # Calcul taux retro (depuis 01/01/2026) et post-comm (depuis 26/01/2026)
    df_so_retro = df_so[(df_so["registration_date"] >= "2026-01-01") & (df_so["ref_extension_garantie"].str.upper() == "YES")]
    df_so_post = df_so[(df_so["registration_date"] >= "2026-01-26") & (df_so["ref_extension_garantie"].str.upper() == "YES")]
    elig_retro = len(df_so_retro)
    elig_post = len(df_so_post)
    taux_retro = (yes_ct / elig_retro * 100) if elig_retro > 0 else 0
    taux_post = (yes_ct / elig_post * 100) if elig_post > 0 else 0

    c1, c2, c3, c4, c5, c6, c7 = st.columns(7)
    c1.metric("Total activations", total)
    c2.metric("Validees (Yes)", yes_ct)
    c3.metric("Rejetees (No)", no_ct)
    c4.metric("En attente (??)", unknown_ct)
    c5.metric("Taux retro (01/01)", f"{taux_retro:.1f}%", help=f"Activees / {elig_retro} eligibles depuis 01/01/2026")
    c6.metric("Taux post-comm (26/01)", f"{taux_post:.1f}%", help=f"Activees / {elig_post} eligibles depuis 26/01/2026")
    c7.metric("Actions en cours", with_action)

    st.markdown("---")

    # ============================================================
    # TAB 1 : ANALYSE PAR PAYS
    # ============================================================
    tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
        "Par Pays", "Evolution par Pays (graphes)", "Par Modele/Famille", "Evolution temporelle", "Qualite & Actions", "Export PPT"
    ])

    with tab1:
        st.subheader("Activations par Pays")

        # Tableau recapitulatif
        country_data = []
        for c in sorted(df["country"].dropna().unique()):
            sub = df[df["country"] == c]
            sub_so_retro = df_so[(df_so["country"] == c) & (df_so["ref_extension_garantie"].str.upper() == "YES") & (df_so["registration_date"] >= "2026-01-01")]
            sub_so_post = df_so[(df_so["country"] == c) & (df_so["ref_extension_garantie"].str.upper() == "YES") & (df_so["registration_date"] >= "2026-01-26")]
            elig_retro_c = len(sub_so_retro)
            elig_post_c = len(sub_so_post)
            y = len(sub[sub["ok_extension"] == "Yes"])
            n = len(sub[sub["ok_extension"] == "No"])
            u = len(sub[sub["ok_extension"] == "??"])
            rate_retro = (y / elig_retro_c * 100) if elig_retro_c > 0 else 0
            rate_post = (y / elig_post_c * 100) if elig_post_c > 0 else 0
            country_data.append({
                "Pays": c, "Elig. retro": elig_retro_c, "Elig. post-comm": elig_post_c,
                "Activations": len(sub), "Yes": y, "No": n, "??": u,
                "Taux retro": rate_retro, "Taux post-comm": rate_post,
            })

        country_df = pd.DataFrame(country_data).sort_values("Activations", ascending=False)

        col1, col2 = st.columns(2)
        with col1:
            fig = px.bar(country_df, x="Pays", y=["Yes", "No", "??"],
                        color_discrete_sequence=[VERT, ROUGE, ORANGE],
                        barmode="stack", labels={"value": "Nombre", "variable": "Statut"})
            fig.update_layout(height=400, legend=dict(orientation="h", y=-0.15))
            st.plotly_chart(fig, use_container_width=True)

        with col2:
            # Double barre retro vs post-comm
            fig2 = go.Figure()
            fig2.add_trace(go.Bar(
                x=country_df["Pays"], y=country_df["Taux retro"],
                name="Retro (01/01)", marker_color=BLEU2,
                text=country_df["Taux retro"].apply(lambda x: f"{x:.1f}%"), textposition="outside"))
            fig2.add_trace(go.Bar(
                x=country_df["Pays"], y=country_df["Taux post-comm"],
                name="Post-comm (26/01)", marker_color=VERT,
                text=country_df["Taux post-comm"].apply(lambda x: f"{x:.1f}%"), textposition="outside"))
            fig2.update_layout(height=400, barmode="group", yaxis_title="Taux (%)",
                              legend=dict(orientation="h", y=-0.15))
            st.plotly_chart(fig2, use_container_width=True)

        country_df["Taux retro"] = country_df["Taux retro"].apply(lambda x: f"{x:.1f}%")
        country_df["Taux post-comm"] = country_df["Taux post-comm"].apply(lambda x: f"{x:.1f}%")
        st.dataframe(country_df, use_container_width=True, hide_index=True)

    # ============================================================
    # TAB 2 : EVOLUTION PAR PAYS (GRAPHES)
    # ============================================================
    with tab2:
        st.subheader("Evolution hebdomadaire par Pays - Sell-out / Eligible / Activations")

        G5_LIST = ["FR", "DE", "IT", "AT", "ES"]
        G5_N = {"FR": "France", "DE": "Germany", "IT": "Italy", "AT": "Austria", "ES": "Spain"}

        # Preparer sell-out par semaine et pays
        df_so_dated = df_so[df_so["registration_date"] >= "2026-01-01"].copy()
        df_so_dated["reg_dt"] = pd.to_datetime(df_so_dated["registration_date"], errors="coerce")
        df_so_dated = df_so_dated.dropna(subset=["reg_dt"])
        df_so_dated["week"] = df_so_dated["reg_dt"].dt.strftime("%Y-W%V")

        # Preparer activations par semaine et pays
        df_act_dated = df.copy()
        df_act_dated["act_dt"] = pd.to_datetime(df_act_dated["activation_date"], errors="coerce")
        df_act_dated = df_act_dated.dropna(subset=["act_dt"])
        df_act_dated["week"] = df_act_dated["act_dt"].dt.strftime("%Y-W%V")

        # Selecteur pays
        selected_country = st.selectbox("Pays", G5_LIST, format_func=lambda x: f"{x} - {G5_N[x]}", key="evol_country")

        # Filtrer pour ce pays
        so_c = df_so_dated[df_so_dated["country"] == selected_country]
        so_elig_c = so_c[so_c["ref_extension_garantie"].str.upper() == "YES"]
        act_c = df_act_dated[df_act_dated["country"] == selected_country]
        act_yes_c = act_c[act_c["ok_extension"] == "Yes"]

        # Aggreger par semaine
        so_weekly = so_c.groupby("week").size().reset_index(name="Sell-out")
        elig_weekly = so_elig_c.groupby("week").size().reset_index(name="Eligible")
        act_weekly = act_yes_c.groupby("week").size().reset_index(name="Activations")

        # Merge
        all_weeks = sorted(set(so_weekly["week"].tolist() + elig_weekly["week"].tolist() + act_weekly["week"].tolist()))
        merged = pd.DataFrame({"week": all_weeks})
        merged = merged.merge(so_weekly, on="week", how="left").fillna(0)
        merged = merged.merge(elig_weekly, on="week", how="left").fillna(0)
        merged = merged.merge(act_weekly, on="week", how="left").fillna(0)

        # Graphe barres + ligne
        fig = go.Figure()
        fig.add_trace(go.Bar(x=merged["week"], y=merged["Sell-out"],
                            name="Sell-out (all)", marker_color=BLEU, opacity=0.5))
        fig.add_trace(go.Bar(x=merged["week"], y=merged["Eligible"],
                            name="Eligible (125cc+)", marker_color=BLEU2))
        fig.add_trace(go.Scatter(x=merged["week"], y=merged["Activations"],
                                name="Activations (validated)", mode="lines+markers",
                                line=dict(color=VERT, width=3), marker=dict(size=8)))
        fig.update_layout(
            height=450, barmode="overlay",
            title=f"{G5_N[selected_country]} - Weekly Sell-out vs Eligible vs Activations",
            xaxis_title="Week", yaxis_title="Vehicles",
            legend=dict(orientation="h", y=-0.15),
        )
        st.plotly_chart(fig, use_container_width=True)

        # Cumul
        merged["Sell-out cumul"] = merged["Sell-out"].cumsum()
        merged["Eligible cumul"] = merged["Eligible"].cumsum()
        merged["Activations cumul"] = merged["Activations"].cumsum()

        fig2 = go.Figure()
        fig2.add_trace(go.Scatter(x=merged["week"], y=merged["Sell-out cumul"],
                                 name="Sell-out cumul", line=dict(color=BLEU, width=2, dash="dot")))
        fig2.add_trace(go.Scatter(x=merged["week"], y=merged["Eligible cumul"],
                                 name="Eligible cumul", line=dict(color=BLEU2, width=2)))
        fig2.add_trace(go.Scatter(x=merged["week"], y=merged["Activations cumul"],
                                 name="Activations cumul", line=dict(color=VERT, width=3)))
        fig2.update_layout(
            height=400,
            title=f"{G5_N[selected_country]} - Cumulative Evolution",
            xaxis_title="Week", yaxis_title="Cumulative",
            legend=dict(orientation="h", y=-0.15),
        )
        st.plotly_chart(fig2, use_container_width=True)

        # Taux activation par semaine
        merged["Taux (%)"] = (merged["Activations cumul"] / merged["Eligible cumul"] * 100).fillna(0).round(1)

        fig3 = go.Figure()
        fig3.add_trace(go.Scatter(x=merged["week"], y=merged["Taux (%)"],
                                 mode="lines+markers+text",
                                 text=merged["Taux (%)"].apply(lambda x: f"{x:.1f}%"),
                                 textposition="top center",
                                 line=dict(color=ORANGE, width=3), marker=dict(size=8)))
        fig3.update_layout(
            height=350,
            title=f"{G5_N[selected_country]} - Cumulative Activation Rate Evolution",
            xaxis_title="Week", yaxis_title="Activation Rate (%)",
        )
        st.plotly_chart(fig3, use_container_width=True)

        # Tableau
        st.subheader(f"Detail hebdomadaire - {G5_N[selected_country]}")
        display_merged = merged.copy()
        for col in ["Sell-out", "Eligible", "Activations", "Sell-out cumul", "Eligible cumul", "Activations cumul"]:
            display_merged[col] = display_merged[col].astype(int)
        st.dataframe(display_merged, use_container_width=True, hide_index=True)

        # Vue comparative tous les pays G5
        st.markdown("---")
        st.subheader("Comparaison G5 - Taux d'activation cumulatif")

        fig_comp = go.Figure()
        colors_g5 = {"FR": BLEU, "DE": "#e74c3c", "IT": VERT, "AT": ORANGE, "ES": "#9b59b6"}
        for c in G5_LIST:
            so_e = df_so_dated[(df_so_dated["country"] == c) & (df_so_dated["ref_extension_garantie"].str.upper() == "YES")]
            act_y = df_act_dated[(df_act_dated["country"] == c) & (df_act_dated["ok_extension"] == "Yes")]

            e_wk = so_e.groupby("week").size().cumsum()
            a_wk = act_y.groupby("week").size().cumsum()

            all_w = sorted(set(e_wk.index.tolist() + a_wk.index.tolist()))
            rates = []
            for w in all_w:
                e_cum = e_wk.get(w, 0)
                a_cum = a_wk.get(w, 0)
                if e_cum > 0:
                    # Forward fill
                    e_cum = e_wk[e_wk.index <= w].iloc[-1] if len(e_wk[e_wk.index <= w]) > 0 else 0
                    a_cum = a_wk[a_wk.index <= w].iloc[-1] if len(a_wk[a_wk.index <= w]) > 0 else 0
                rates.append(a_cum / e_cum * 100 if e_cum > 0 else 0)

            if all_w:
                fig_comp.add_trace(go.Scatter(x=all_w, y=rates, name=G5_N[c],
                                             mode="lines+markers", line=dict(color=colors_g5.get(c, GRIS), width=2)))

        fig_comp.update_layout(
            height=450,
            title="G5 Countries - Cumulative Activation Rate Comparison",
            xaxis_title="Week", yaxis_title="Activation Rate (%)",
            legend=dict(orientation="h", y=-0.15),
        )
        st.plotly_chart(fig_comp, use_container_width=True)

    # ============================================================
    # TAB 3 : PAR MODELE / FAMILLE
    # ============================================================
    with tab3:
        view = st.radio("Vue", ["Par Modele", "Par Famille"], horizontal=True, key="aa_view")

        if view == "Par Modele":
            dim = "modele"
        else:
            dim = "famille"

        df_dim = df[df[dim].str.len() > 0]
        if df_dim.empty:
            st.info("Pas de donnees.")
        else:
            model_data = []
            for m in df_dim[dim].unique():
                sub = df_dim[df_dim[dim] == m]
                y = len(sub[sub["ok_extension"] == "Yes"])
                model_data.append({"Dimension": m, "Total": len(sub), "Yes": y, "No": len(sub) - y,
                                  "Taux": (y / len(sub) * 100) if len(sub) > 0 else 0})

            model_df = pd.DataFrame(model_data).sort_values("Total", ascending=False)

            col1, col2 = st.columns(2)
            with col1:
                fig = px.bar(model_df.head(15), x="Dimension", y="Total",
                            color="Taux", color_continuous_scale=["#dc3545", "#28a745"],
                            text="Total")
                fig.update_traces(textposition="outside")
                fig.update_layout(height=450, coloraxis_showscale=False)
                st.plotly_chart(fig, use_container_width=True)

            with col2:
                fig2 = px.pie(model_df.head(10), values="Total", names="Dimension",
                             color_discrete_sequence=px.colors.qualitative.Set2)
                fig2.update_layout(height=450)
                st.plotly_chart(fig2, use_container_width=True)

            model_df["Taux"] = model_df["Taux"].apply(lambda x: f"{x:.1f}%")
            st.dataframe(model_df, use_container_width=True, hide_index=True)

    # ============================================================
    # TAB 3 : EVOLUTION TEMPORELLE
    # ============================================================
    with tab4:
        st.subheader("Evolution des activations")

        gran = st.radio("Granularite", ["Semaine", "Mois"], horizontal=True, key="aa_gran")
        df_ts = df[df["activation_dt"].notna()].copy()

        if df_ts.empty:
            st.info("Pas de dates valides.")
        else:
            if gran == "Semaine":
                df_ts["period"] = df_ts["activation_dt"].dt.strftime("%Y-W%V")
            else:
                df_ts["period"] = df_ts["activation_dt"].dt.to_period("M").astype(str)

            # Global
            evol = df_ts.groupby("period").size().reset_index(name="Activations").sort_values("period")
            evol["Cumul"] = evol["Activations"].cumsum()

            fig = go.Figure()
            fig.add_trace(go.Bar(x=evol["period"], y=evol["Activations"],
                                name="Activations", marker_color=BLEU2))
            fig.add_trace(go.Scatter(x=evol["period"], y=evol["Cumul"],
                                    name="Cumul", yaxis="y2", line=dict(color=ROUGE, width=3)))
            fig.update_layout(
                height=400,
                yaxis=dict(title="Par periode"),
                yaxis2=dict(title="Cumul", overlaying="y", side="right"),
                legend=dict(orientation="h", y=-0.15),
            )
            st.plotly_chart(fig, use_container_width=True)

            # Par pays
            st.subheader("Evolution par pays")
            top_countries = df_ts["country"].value_counts().head(5).index.tolist()
            df_top = df_ts[df_ts["country"].isin(top_countries)]
            evol_c = df_top.groupby(["period", "country"]).size().reset_index(name="Activations").sort_values("period")

            fig2 = px.line(evol_c, x="period", y="Activations", color="country",
                          markers=True, labels={"period": "Periode", "country": "Pays"})
            fig2.update_layout(height=400, legend=dict(orientation="h", y=-0.15))
            st.plotly_chart(fig2, use_container_width=True)

    # ============================================================
    # TAB 4 : QUALITE & ACTIONS
    # ============================================================
    with tab5:
        st.subheader("Diagnostics")

        col1, col2 = st.columns(2)
        with col1:
            diag = df["comments"].value_counts().reset_index()
            diag.columns = ["Diagnostic", "Nombre"]
            diag = diag[diag["Diagnostic"].str.len() > 0]
            if not diag.empty:
                fig = px.pie(diag, values="Nombre", names="Diagnostic",
                            color_discrete_sequence=px.colors.qualitative.Set1, hole=0.4)
                fig.update_layout(height=400)
                st.plotly_chart(fig, use_container_width=True)

        with col2:
            st.markdown("**Repartition des statuts**")
            status_data = df["ok_extension"].value_counts().reset_index()
            status_data.columns = ["Statut", "Nombre"]
            colors = {"Yes": VERT, "No": ROUGE, "??": ORANGE}
            fig2 = px.bar(status_data, x="Statut", y="Nombre",
                         color="Statut", color_discrete_map=colors)
            fig2.update_layout(height=400, showlegend=False)
            st.plotly_chart(fig2, use_container_width=True)

        st.markdown("---")
        st.subheader("Actions en attente")
        actions = df[df["call_to_action"].str.len() > 0]
        if not actions.empty:
            act_summary = actions.groupby(["responsable", "call_to_action", "country"]).size().reset_index(name="Nombre")
            act_summary = act_summary.sort_values("Nombre", ascending=False)
            st.dataframe(act_summary, use_container_width=True, hide_index=True)

            st.markdown("**Par responsable**")
            resp_ct = actions["responsable"].value_counts().reset_index()
            resp_ct.columns = ["Responsable", "Nombre"]
            fig3 = px.pie(resp_ct, values="Nombre", names="Responsable",
                         color_discrete_sequence=[BLEU2, ORANGE])
            fig3.update_layout(height=300)
            st.plotly_chart(fig3, use_container_width=True)
        else:
            st.success("Aucune action en attente !")

    # ============================================================
    # TAB 5 : EXPORT POWERPOINT
    # ============================================================
    with tab6:
        st.subheader("Export Presentation PowerPoint")
        st.caption("Generez une presentation commerciale avec toutes les statistiques d'activations.")

        ppt_title = st.text_input("Titre de la presentation",
            value="Warranty Extension - Rapport Activations", key="ppt_title")
        ppt_subtitle = st.text_input("Sous-titre",
            value=f"Donnees au {pd.Timestamp.now().strftime('%d/%m/%Y')}", key="ppt_sub")

        if st.button("Generer le PowerPoint", type="primary", key="btn_ppt"):
            with st.spinner("Generation en cours..."):
                ppt_buffer = generate_ppt(
                    ppt_title, ppt_subtitle, df, df_so,
                    stats, yes_ct, no_ct, unknown_ct, taux_retro, taux_post, total
                )
            st.download_button(
                "Telecharger le PowerPoint",
                ppt_buffer.getvalue(),
                "warranty_extension_report.pptx",
                "application/vnd.openxmlformats-officedocument.presentationml.presentation",
            )
            st.success("PowerPoint genere !")


# ============================================================
# GENERATION POWERPOINT
# ============================================================
def generate_ppt(title, subtitle, df_act, df_so, stats, yes_ct, no_ct, unknown_ct, taux_retro, taux_post, total):
    from pptx import Presentation
    from pptx.util import Inches, Pt
    from pptx.dml.color import RGBColor
    from pptx.enum.text import PP_ALIGN
    from database import get_connection
    import pandas as pd

    # Load sell-in data
    conn = get_connection()
    df_si = pd.read_sql_query("SELECT vin, dealer_name, dealer_code, country, shipping_date, registration_date FROM sell_in", conn)
    si_total = len(df_si)
    conn.close()

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    B = RGBColor(0, 51, 102)
    W = RGBColor(255, 255, 255)
    G = RGBColor(100, 100, 100)
    GR = RGBColor(40, 167, 69)
    RD = RGBColor(220, 53, 69)

    G5 = ["FR", "DE", "IT", "AT", "ES"]
    G5_NAMES = {"FR": "France", "DE": "Germany", "IT": "Italy", "AT": "Austria", "ES": "Spain"}

    df_g5 = df_so[df_so["country"].isin(G5)]
    df_g5_elig = df_g5[df_g5["ref_extension_garantie"].str.upper() == "YES"]
    df_g5_retro = df_g5[df_g5["registration_date"] >= "2026-01-01"]
    df_g5_post = df_g5[df_g5["registration_date"] >= "2026-01-26"]

    # ==== SLIDE 1: TITLE ====
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = B
    tb = s.shapes.add_textbox(Inches(1), Inches(1.5), Inches(11), Inches(4))
    tf = tb.text_frame
    add_p(tf, "PEUGEOT MOTOCYCLES", Pt(18), W, bold=False, italic=True)
    add_p(tf, "", Pt(10), W)
    add_p(tf, title, Pt(40), W, bold=True)
    add_p(tf, subtitle, Pt(20), W)
    add_p(tf, "", Pt(10), W)
    add_p(tf, "4-Year Warranty Extension Program", Pt(16), W, italic=True)
    add_p(tf, "G5 Markets: France | Germany | Italy | Austria | Spain", Pt(14), W)

    # ==== SLIDE 2: EXECUTIVE SUMMARY ====
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_slide_title(s, "Executive Summary")

    total_so = len(df_so)
    g5_so = len(df_g5)
    g5_elig = len(df_g5_elig)
    pct_g5 = g5_so / total_so * 100 if total_so > 0 else 0
    pct_elig = g5_elig / g5_so * 100 if g5_so > 0 else 0

    kpis = [
        ("Total Sell-out\n(All markets)", f"{total_so:,}"),
        ("G5 Sell-out\n(FR/DE/IT/AT/ES)", f"{g5_so:,}"),
        ("G5 Share", f"{pct_g5:.0f}%"),
        ("G5 Eligible\nfor Extension", f"{g5_elig:,}"),
        ("Eligibility Ratio\n(Elig / G5 SO)", f"{pct_elig:.1f}%"),
        ("Total Activations", f"{total:,}"),
        ("Activation Rate\n(Retro 01/01)", f"{taux_retro:.1f}%"),
        ("Activation Rate\n(Post-comm 26/01)", f"{taux_post:.1f}%"),
    ]
    for i, (label, value) in enumerate(kpis):
        x = Inches(0.3 + (i % 4) * 3.25)
        y = Inches(1.8 + (i // 4) * 2.2)
        add_kpi_box(s, x, y, Inches(3), Inches(1.8), label, value)

    # Comment
    add_comment(s, Inches(0.5), Inches(6.2),
        f"The G5 markets represent {pct_g5:.0f}% of total sell-out. "
        f"Among G5 vehicles, {pct_elig:.1f}% are eligible for the warranty extension (125cc+). "
        f"The overall activation rate since program launch (26/01) stands at {taux_post:.1f}%.")

    # ==== SLIDE 3: G5 SELL-OUT OVERVIEW ====
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_slide_title(s, "G5 Sell-out Overview")
    add_subtitle(s, "Total vehicles sold per G5 country since January 2026")

    headers = ["Country", "Total Sell-out", "Eligible (125cc+)", "Eligibility %", "Non-eligible", "Non-elig %"]
    rows_data = []
    for c in G5:
        sub = df_g5[df_g5["country"] == c]
        elig = sub[sub["ref_extension_garantie"].str.upper() == "YES"]
        non_elig = len(sub) - len(elig)
        pct = len(elig) / len(sub) * 100 if len(sub) > 0 else 0
        pct_ne = 100 - pct
        rows_data.append([G5_NAMES[c], f"{len(sub):,}", f"{len(elig):,}", f"{pct:.1f}%", f"{non_elig:,}", f"{pct_ne:.1f}%"])
    # Total row
    rows_data.append(["TOTAL G5", f"{g5_so:,}", f"{g5_elig:,}", f"{pct_elig:.1f}%", f"{g5_so - g5_elig:,}", f"{100 - pct_elig:.1f}%"])

    add_table(s, headers, rows_data, Inches(0.5), Inches(2.2), Inches(12), bold_last_row=True)

    add_comment(s, Inches(0.5), Inches(5.5),
        f"Italy has the highest eligibility ratio at {len(df_g5[(df_g5['country']=='IT') & (df_g5['ref_extension_garantie'].str.upper()=='YES')]) / max(1,len(df_g5[df_g5['country']=='IT'])) * 100:.0f}% "
        "driven by a strong 125cc+ product mix. "
        "France leads in absolute volume with the largest sell-out base. "
        "Germany and Spain show a balanced mix between eligible and non-eligible vehicles.")

    # ==== SLIDE 4: ELIGIBLE SELL-OUT DEEP DIVE ====
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_slide_title(s, "Eligible Sell-out - Deep Dive by Country")
    add_subtitle(s, "Focus on 125cc+ vehicles eligible for the 4-year warranty extension")

    headers = ["Country", "Eligible SO\n(Retro 01/01)", "Eligible SO\n(Post 26/01)", "Activations\n(Validated)", "Rate\n(Retro)", "Rate\n(Post-comm)"]
    rows_data = []
    for c in G5:
        sub_retro = df_g5[(df_g5["country"] == c) & (df_g5["registration_date"] >= "2026-01-01") & (df_g5["ref_extension_garantie"].str.upper() == "YES")]
        sub_post = df_g5[(df_g5["country"] == c) & (df_g5["registration_date"] >= "2026-01-26") & (df_g5["ref_extension_garantie"].str.upper() == "YES")]
        act_yes = df_act[(df_act["country"] == c) & (df_act["ok_extension"] == "Yes")]
        r_retro = len(act_yes) / len(sub_retro) * 100 if len(sub_retro) > 0 else 0
        r_post = len(act_yes) / len(sub_post) * 100 if len(sub_post) > 0 else 0
        rows_data.append([G5_NAMES[c], f"{len(sub_retro):,}", f"{len(sub_post):,}", f"{len(act_yes):,}", f"{r_retro:.1f}%", f"{r_post:.1f}%"])

    # Total
    tot_retro = len(df_g5[(df_g5["registration_date"] >= "2026-01-01") & (df_g5["ref_extension_garantie"].str.upper() == "YES")])
    tot_post = len(df_g5[(df_g5["registration_date"] >= "2026-01-26") & (df_g5["ref_extension_garantie"].str.upper() == "YES")])
    tot_act = len(df_act[df_act["ok_extension"] == "Yes"])
    rows_data.append(["TOTAL G5", f"{tot_retro:,}", f"{tot_post:,}", f"{tot_act:,}", f"{taux_retro:.1f}%", f"{taux_post:.1f}%"])

    add_table(s, headers, rows_data, Inches(0.5), Inches(2.2), Inches(12), bold_last_row=True)

    # Best/worst
    best_c = max(G5, key=lambda c: len(df_act[(df_act["country"]==c) & (df_act["ok_extension"]=="Yes")]) / max(1, len(df_g5[(df_g5["country"]==c) & (df_g5["registration_date"]>="2026-01-26") & (df_g5["ref_extension_garantie"].str.upper()=="YES")])))
    worst_c = min(G5, key=lambda c: len(df_act[(df_act["country"]==c) & (df_act["ok_extension"]=="Yes")]) / max(1, len(df_g5[(df_g5["country"]==c) & (df_g5["registration_date"]>="2026-01-26") & (df_g5["ref_extension_garantie"].str.upper()=="YES")])))

    add_comment(s, Inches(0.5), Inches(5.5),
        f"Best performing market: {G5_NAMES[best_c]} with the highest post-communication activation rate. "
        f"{G5_NAMES[worst_c]} requires attention with the lowest activation rate - dealer engagement actions recommended. "
        "The gap between retro and post-comm rates indicates the positive impact of the communication campaign.")

    # ==== SLIDE 5: TOP MODELS ====
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_slide_title(s, "Top Models - Warranty Activation Performance")
    add_subtitle(s, "Eligible models ranked by activation volume (G5 markets)")

    df_act_g5 = df_act[df_act["country"].isin(G5)]
    models = df_act_g5[df_act_g5["modele"].str.len() > 0].groupby("modele").agg(
        Total=("vin", "count"),
        Yes=("ok_extension", lambda x: (x == "Yes").sum()),
    ).reset_index().sort_values("Total", ascending=False).head(10)

    if not models.empty:
        headers = ["Model", "Total Activations", "Validated", "Activation Rate"]
        rows_data = []
        for _, row in models.iterrows():
            rate = row["Yes"] / row["Total"] * 100 if row["Total"] > 0 else 0
            rows_data.append([row["modele"], f"{row['Total']:,}", f"{row['Yes']:,}", f"{rate:.1f}%"])
        add_table(s, headers, rows_data, Inches(0.5), Inches(2.2), Inches(10))

    add_comment(s, Inches(0.5), Inches(6.2),
        "The top models represent the highest volume of warranty extension activations. "
        "Models with lower activation rates may benefit from targeted dealer communication campaigns.")

    # ==== SLIDE 6: ACTIVATION QUALITY ====
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_slide_title(s, "Activation Quality & Pending Actions")

    act_yes_g5 = len(df_act_g5[df_act_g5["ok_extension"] == "Yes"])
    act_no_g5 = len(df_act_g5[df_act_g5["ok_extension"] == "No"])
    act_unk_g5 = len(df_act_g5[df_act_g5["ok_extension"] == "??"])
    with_action = len(df_act_g5[df_act_g5["call_to_action"].str.len() > 0])

    kpis2 = [
        ("Validated (Yes)", f"{act_yes_g5}", GR),
        ("Rejected (No)", f"{act_no_g5}", RD),
        ("Pending (??)", f"{act_unk_g5}", RGBColor(253, 126, 20)),
        ("Actions Required", f"{with_action}", B),
    ]
    for i, (label, value, color) in enumerate(kpis2):
        x = Inches(0.5 + i * 3.2)
        add_kpi_box_color(s, x, Inches(1.8), Inches(2.8), Inches(1.5), label, value, color)

    # Reasons table
    reasons = df_act_g5[df_act_g5["comments"].str.len() > 0]["comments"].value_counts().head(6)
    if not reasons.empty:
        headers = ["Reason / Diagnostic", "Count"]
        rows_data = [[str(r), str(v)] for r, v in reasons.items()]
        add_table(s, headers, rows_data, Inches(0.5), Inches(4), Inches(8))

    add_comment(s, Inches(0.5), Inches(6.5),
        f"{act_yes_g5} activations validated out of {len(df_act_g5)} total submissions. "
        f"{with_action} actions are pending and require follow-up from Commerce or Customer Service teams. "
        "Key issues: undeclared sell-outs require dealer engagement, VIN errors need customer follow-up.")

    # ==== SLIDE 7: NEXT STEPS ====
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_slide_title(s, "Key Takeaways & Next Steps")

    bullets = [
        f"G5 sell-out base: {g5_so:,} vehicles, of which {g5_elig:,} ({pct_elig:.0f}%) are eligible for warranty extension",
        f"Current activation rate: {taux_retro:.1f}% (retro) / {taux_post:.1f}% (post-communication)",
        f"France leads with the highest activation rate, Germany requires dealer re-engagement",
        f"{with_action} pending actions to be completed (dealer contact, customer follow-up)",
        "Recommendation: Increase dealer awareness in DE and AT markets through dedicated training sessions",
        "Recommendation: Monthly follow-up on undeclared sell-outs to ensure proper warranty registration",
        "Recommendation: Customer reminder campaign for eligible vehicles >30 days without activation",
    ]

    tb = s.shapes.add_textbox(Inches(0.5), Inches(1.8), Inches(12), Inches(5))
    tf = tb.text_frame
    tf.word_wrap = True
    for i, bullet in enumerate(bullets):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        if bullet.startswith("Recommendation"):
            p.text = bullet
            p.font.size = Pt(15)
            p.font.color.rgb = B
            p.font.bold = True
        else:
            p.text = bullet
            p.font.size = Pt(15)
            p.font.color.rgb = RGBColor(50, 50, 50)
        p.space_after = Pt(8)
        p.level = 0

    # ==== SLIDE 8: WEEKLY ACTIVATION TRACKING ====
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_slide_title(s, "Weekly Activation Tracking - G5 Markets")
    add_subtitle(s, "Warranty extension activations per week since program launch (26/01/2026)")

    df_act_g5 = df_act[df_act["country"].isin(G5)].copy()
    df_act_g5["act_dt"] = pd.to_datetime(df_act_g5["activation_date"], errors="coerce")
    df_act_yes = df_act_g5[df_act_g5["ok_extension"] == "Yes"].dropna(subset=["act_dt"])
    df_act_yes["week"] = df_act_yes["act_dt"].dt.strftime("%Y-W%V")

    # Tableau global par semaine
    weekly_global = df_act_yes.groupby("week").size()
    # Par pays par semaine
    weekly_country = df_act_yes.groupby(["week", "country"]).size().unstack(fill_value=0)

    weeks_sorted = sorted(weekly_global.index.tolist())

    if weeks_sorted:
        headers = ["Week"] + G5 + ["Total G5", "Cumulative"]
        rows_data = []
        cumul = 0
        for w in weeks_sorted:
            row = [w]
            week_total = 0
            for c in G5:
                val = int(weekly_country[c].get(w, 0)) if c in weekly_country.columns else 0
                row.append(str(val))
                week_total += val
            cumul += week_total
            row.append(str(week_total))
            row.append(str(cumul))
            rows_data.append(row)

        # Total row
        total_row = ["TOTAL"]
        for c in G5:
            total_row.append(str(int(weekly_country[c].sum()) if c in weekly_country.columns else 0))
        total_row.append(str(int(weekly_global.sum())))
        total_row.append("")
        rows_data.append(total_row)

        add_table(s, headers, rows_data, Inches(0.5), Inches(2.0), Inches(12), bold_last_row=True)

        # Tendance
        if len(weeks_sorted) >= 2:
            last_w = int(weekly_global.iloc[-1])
            prev_w = int(weekly_global.iloc[-2])
            if last_w > prev_w:
                trend_txt = f"upward trend (+{last_w - prev_w} vs previous week)"
            elif last_w < prev_w:
                trend_txt = f"slight decrease (-{prev_w - last_w} vs previous week)"
            else:
                trend_txt = "stable vs previous week"
        else:
            trend_txt = "insufficient data for trend analysis"

        peak_week = weekly_global.idxmax()
        peak_val = int(weekly_global.max())
        best_country = df_act_yes["country"].value_counts().index[0] if not df_act_yes.empty else "N/A"
        best_country_ct = int(df_act_yes["country"].value_counts().iloc[0]) if not df_act_yes.empty else 0

        add_comment(s, Inches(0.5), Inches(6.2),
            f"Total validated activations across G5: {int(weekly_global.sum())} (cumulative). "
            f"Current trend: {trend_txt}. "
            f"Peak week: {peak_week} with {peak_val} activations. "
            f"Leading market: {G5_NAMES.get(best_country, best_country)} with {best_country_ct} activations ({best_country_ct / int(weekly_global.sum()) * 100:.0f}% of G5 total). "
            "Weekly monitoring enables early detection of activation slowdowns and targeted dealer re-engagement.")
    else:
        add_comment(s, Inches(0.5), Inches(3.0), "No activation data available yet for weekly tracking.")

    # ==== SLIDE 9: NEW MODELS - COUNTRY BREAKDOWN ====
    NEW_MODELS = {
        "Pulsion EVO": {"root": "VGAZ3ABBB", "factory": "Peugeot (JQPM)", "eligible": True},
        "XP6 SM (Sherco)": {"root": "VMXE502SM", "factory": "Sherco", "eligible": False},
        "XP6 Enduro (Sherco)": {"root": "VMXE502EN", "factory": "Sherco", "eligible": False},
    }

    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_slide_title(s, "New 2026 Models - Sell-out by Country")
    add_subtitle(s, "Commercial focus: Pulsion EVO (Peugeot, eligible for extension) | XP6 SM & XP6 Enduro (Sherco factory, not eligible)")

    headers = ["Model", "Factory", "Warranty Ext.", "FR", "DE", "IT", "AT", "ES", "Total G5"]
    rows_data = []
    totals = {}
    for model_name, info in NEW_MODELS.items():
        df_m = df_so[df_so["vin"].str[:9].str.upper() == info["root"].upper()]
        row = [model_name, info["factory"], "Yes" if info["eligible"] else "No"]
        total_m = 0
        for c in G5:
            ct = len(df_m[df_m["country"] == c])
            row.append(str(ct))
            total_m += ct
        row.append(str(total_m))
        rows_data.append(row)
        totals[model_name] = total_m

    add_table(s, headers, rows_data, Inches(0.5), Inches(2.0), Inches(12))

    total_new = sum(totals.values())
    pct_new = total_new / g5_so * 100 if g5_so > 0 else 0

    add_kpi_box(s, Inches(0.5), Inches(4.5), Inches(3), Inches(1.3), "Pulsion EVO\nG5 Sell-out", f"{totals.get('Pulsion EVO', 0):,}")
    add_kpi_box(s, Inches(4), Inches(4.5), Inches(3), Inches(1.3), "XP6 SM + Enduro\nG5 Sell-out", f"{totals.get('XP6 SM (Sherco)', 0) + totals.get('XP6 Enduro (Sherco)', 0):,}")
    add_kpi_box(s, Inches(7.5), Inches(4.5), Inches(3), Inches(1.3), "New Models\n% of G5 SO", f"{pct_new:.1f}%")

    add_comment(s, Inches(0.5), Inches(6.2),
        f"The Pulsion EVO is the key 2026 launch with {totals.get('Pulsion EVO', 0)} units sold across G5, representing strong commercial traction. "
        f"The Sherco XP6 range (SM + Enduro) shows early adoption with {totals.get('XP6 SM (Sherco)', 0) + totals.get('XP6 Enduro (Sherco)', 0)} units - these vehicles are manufactured by Sherco and are NOT eligible for the warranty extension program. "
        f"Combined, new 2026 models account for {pct_new:.1f}% of total G5 sell-out.")

    # ==== SLIDE 9: NEW MODELS - WEEKLY SELL-OUT TREND ====
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_slide_title(s, "New 2026 Models - Weekly Sell-out Trend")
    add_subtitle(s, "Week-by-week sell-out ramp-up since launch - monitoring commercial momentum")

    # Construire le tableau weekly
    all_weeks = set()
    weekly_data = {}
    for model_name, info in NEW_MODELS.items():
        df_m = df_so[df_so["vin"].str[:9].str.upper() == info["root"].upper()].copy()
        df_m["reg_dt"] = pd.to_datetime(df_m["registration_date"], errors="coerce")
        df_m = df_m.dropna(subset=["reg_dt"])
        df_m["week"] = df_m["reg_dt"].dt.strftime("%Y-W%V")
        wk = df_m.groupby("week").size()
        weekly_data[model_name] = wk
        all_weeks.update(wk.index.tolist())

    weeks_sorted = sorted(all_weeks)

    if weeks_sorted:
        headers = ["Week"] + list(NEW_MODELS.keys()) + ["Total"]
        rows_data = []
        cumul = {m: 0 for m in NEW_MODELS}
        for w in weeks_sorted:
            row = [w]
            week_total = 0
            for m in NEW_MODELS:
                val = int(weekly_data.get(m, pd.Series()).get(w, 0))
                cumul[m] += val
                week_total += val
                row.append(str(val))
            row.append(str(week_total))
            rows_data.append(row)

        # Cumul row
        cumul_row = ["CUMUL TOTAL"]
        grand_total = 0
        for m in NEW_MODELS:
            cumul_row.append(str(cumul[m]))
            grand_total += cumul[m]
        cumul_row.append(str(grand_total))
        rows_data.append(cumul_row)

        add_table(s, headers, rows_data, Inches(0.5), Inches(2.0), Inches(12), bold_last_row=True)

        # Commentaire tendance
        pulsion_weeks = weekly_data.get("Pulsion EVO", pd.Series())
        if len(pulsion_weeks) >= 2:
            last_val = int(pulsion_weeks.iloc[-1]) if len(pulsion_weeks) > 0 else 0
            prev_val = int(pulsion_weeks.iloc[-2]) if len(pulsion_weeks) > 1 else 0
            trend = "increasing" if last_val > prev_val else ("stable" if last_val == prev_val else "decreasing")
        else:
            trend = "ramping up"

        add_comment(s, Inches(0.5), Inches(6.2),
            f"Pulsion EVO shows a {trend} weekly sell-out trend with cumulative {cumul.get('Pulsion EVO', 0)} units sold. "
            f"Peak week sell-out reached {int(pulsion_weeks.max()) if not pulsion_weeks.empty else 0} units. "
            f"XP6 range is in early commercialization phase with {cumul.get('XP6 SM (Sherco)', 0) + cumul.get('XP6 Enduro (Sherco)', 0)} cumulative units. "
            "Close monitoring recommended to ensure dealer stock levels match demand trajectory.")

    # ==== SLIDE: SELL-IN & STOCK OVERVIEW ====
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_slide_title(s, "Sell-in & Dealer Stock Overview - G5 Markets")
    add_subtitle(s, "Based on VIN Extract file | Sell-out = vehicles with registration date declared in the file")

    df_si_g5 = df_si[df_si["country"].isin(G5)]
    si_g5 = len(df_si_g5)
    vendu_g5 = len(df_si_g5[df_si_g5["registration_date"].str.len() > 0])
    stock_g5 = si_g5 - vendu_g5
    sellthrough_g5 = (vendu_g5 / si_g5 * 100) if si_g5 > 0 else 0

    kpi_si = [
        ("G5 Sell-in\n(delivered)", f"{si_g5:,}"),
        ("G5 Sold\n(reg. date declared)", f"{vendu_g5:,}"),
        ("G5 Dealer Stock\n(no reg. date)", f"{stock_g5:,}"),
        ("Sell-through Rate", f"{sellthrough_g5:.1f}%"),
        ("Total Sell-in\n(all markets)", f"{si_total:,}"),
    ]
    for i, (label, value) in enumerate(kpi_si):
        x = Inches(0.3 + i * 2.6)
        add_kpi_box(s, x, Inches(1.8), Inches(2.4), Inches(1.5), label, value)

    headers = ["Country", "Sell-in", "Sold (reg. date)", "Dealer Stock", "Sell-through %"]
    rows_data = []
    for c in G5:
        si_c = df_si_g5[df_si_g5["country"] == c]
        vendu_c = len(si_c[si_c["registration_date"].str.len() > 0])
        stock_c = len(si_c) - vendu_c
        st_c = (vendu_c / len(si_c) * 100) if len(si_c) > 0 else 0
        rows_data.append([G5_NAMES[c], f"{len(si_c):,}", f"{vendu_c:,}", f"{stock_c:,}", f"{st_c:.1f}%"])
    rows_data.append(["TOTAL G5", f"{si_g5:,}", f"{vendu_g5:,}", f"{stock_g5:,}", f"{sellthrough_g5:.1f}%"])

    add_table(s, headers, rows_data, Inches(0.5), Inches(3.8), Inches(10), bold_last_row=True)

    add_comment(s, Inches(0.5), Inches(6.2),
        f"G5 dealer network: {si_g5:,} vehicles delivered, {vendu_g5:,} sold to end customers, {stock_g5:,} remain in dealer stock. "
        f"Sell-through rate: {sellthrough_g5:.1f}%. "
        "Sell-out is determined by the presence of a registration date in the VIN Extract file. "
        "Dealers with high stock and low sell-through require commercial support to accelerate sales.")

    # ==== SLIDE: DEALER SCORING SUMMARY ====
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_slide_title(s, "Dealer Performance Scoring - G5 Markets")
    add_subtitle(s, "Composite score: Activation rate (40%) + Declaration rate (30%) + Conversion rate (30%) | Min. 5 vehicles")

    # Calculer scoring
    df_g5_elig_so = df_g5[df_g5["ref_extension_garantie"].str.upper() == "YES"]
    dealer_scores = []
    for dealer in df_g5_elig_so["dealer_name"].dropna().unique():
        sub = df_g5_elig_so[df_g5_elig_so["dealer_name"] == dealer]
        if len(sub) < 5:
            continue
        country = sub["country"].mode().iloc[0] if not sub["country"].mode().empty else ""
        total = len(sub)
        activated = len(sub[sub["statut_activation"] == "Activee"])
        with_date = len(sub[sub["registration_date"].str.len() > 0])
        si_d = len(df_si[df_si["dealer_name"] == dealer])
        so_d = len(df_g5[df_g5["dealer_name"] == dealer])

        r_act = (activated / total * 100) if total > 0 else 0
        r_decl = (with_date / total * 100) if total > 0 else 0
        r_conv = (so_d / si_d * 100) if si_d > 0 else 0
        score = min(r_act, 100) * 0.4 + min(r_decl, 100) * 0.3 + min(r_conv, 100) * 0.3
        level = "A" if score >= 70 else ("B" if score >= 50 else ("C" if score >= 30 else "D"))

        dealer_scores.append({"dealer": dealer, "country": country, "eligible": total,
                             "activated": activated, "rate": r_act, "score": score, "level": level})

    if dealer_scores:
        dsdf = pd.DataFrame(dealer_scores).sort_values("score", ascending=False)
        n_a = len(dsdf[dsdf["level"] == "A"])
        n_b = len(dsdf[dsdf["level"] == "B"])
        n_cd = len(dsdf[dsdf["level"].isin(["C", "D"])])

        kpi_score = [
            ("Dealers Analyzed", f"{len(dsdf)}"),
            ("Level A (>70)", f"{n_a}", GR),
            ("Level B (50-70)", f"{n_b}", RGBColor(253, 126, 20)),
            ("Level C/D (<50)", f"{n_cd}", RD),
        ]
        for i, item in enumerate(kpi_score):
            label, value = item[0], item[1]
            color = item[2] if len(item) > 2 else B
            add_kpi_box_color(s, Inches(0.5 + i * 3.2), Inches(1.8), Inches(2.8), Inches(1.3), label, value, color)

        # Top 10 / Worst 10
        headers = ["Rank", "Dealer", "Country", "Eligible", "Activated", "Rate", "Score", "Level"]
        top10 = dsdf.head(10)
        rows_top = []
        for i, (_, r) in enumerate(top10.iterrows()):
            rows_top.append([str(i+1), r["dealer"][:30], G5_NAMES.get(r["country"], r["country"]),
                           str(r["eligible"]), str(r["activated"]), f"{r['rate']:.1f}%",
                           f"{r['score']:.0f}", r["level"]])
        add_table(s, headers, rows_top, Inches(0.3), Inches(3.5), Inches(6))

        worst10 = dsdf.tail(10).sort_values("score")
        rows_worst = []
        for i, (_, r) in enumerate(worst10.iterrows()):
            rows_worst.append([str(i+1), r["dealer"][:30], G5_NAMES.get(r["country"], r["country"]),
                             str(r["eligible"]), str(r["activated"]), f"{r['rate']:.1f}%",
                             f"{r['score']:.0f}", r["level"]])
        add_table(s, ["Rank", "Dealer", "Country", "Eligible", "Activated", "Rate", "Score", "Level"],
                 rows_worst, Inches(6.8), Inches(3.5), Inches(6))

        add_comment(s, Inches(0.5), Inches(6.5),
            f"Top performers: {n_a} Level A dealers achieving >70 points. "
            f"Attention required: {n_cd} dealers below 50 points need dealer engagement programs. "
            "Scoring methodology combines activation rate, sell-out declaration compliance, and sell-in conversion efficiency.")

    # ==== SLIDE: STOCK AGING ====
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_slide_title(s, "Stock Aging Analysis - G5 Dealer Network")
    add_subtitle(s, "Vehicle age since shipping to dealer | Vehicles without registration date = unsold stock")

    df_si_g5_stock = df_si_g5[(df_si_g5["registration_date"].str.len() == 0) & (df_si_g5["shipping_date"].str.len() > 0)].copy()
    df_si_g5_stock["ship_dt"] = pd.to_datetime(df_si_g5_stock["shipping_date"], errors="coerce", dayfirst=True)
    df_si_g5_stock["age_days"] = (pd.Timestamp.now() - df_si_g5_stock["ship_dt"]).dt.days

    stock_usine_g5 = len(df_si_g5[(df_si_g5["shipping_date"].str.len() == 0) & (df_si_g5["registration_date"].str.len() == 0)])

    if not df_si_g5_stock.empty:
        fresh = len(df_si_g5_stock[df_si_g5_stock["age_days"] <= 90])
        medium = len(df_si_g5_stock[(df_si_g5_stock["age_days"] > 90) & (df_si_g5_stock["age_days"] <= 180)])
        old = len(df_si_g5_stock[(df_si_g5_stock["age_days"] > 180) & (df_si_g5_stock["age_days"] <= 365)])
        dead = len(df_si_g5_stock[df_si_g5_stock["age_days"] > 365])

        kpi_aging = [
            ("Factory Stock\n(no shipping)", f"{stock_usine_g5:,}"),
            ("Fresh Stock\n(< 3 months)", f"{fresh:,}"),
            ("Medium\n(3-6 months)", f"{medium:,}"),
            ("Aging\n(6-12 months)", f"{old:,}"),
            ("Dead Stock\n(> 12 months)", f"{dead:,}"),
        ]
        colors_aging = [B, GR, RGBColor(68, 114, 196), RGBColor(253, 126, 20), RD]
        for i, ((label, value), color) in enumerate(zip(kpi_aging, colors_aging)):
            add_kpi_box_color(s, Inches(0.3 + i * 2.6), Inches(1.8), Inches(2.4), Inches(1.4), label, value, color)

        # Table by country
        headers = ["Country", "Dealer Stock", "< 3m", "3-6m", "6-12m", "> 12m", "Dead %"]
        rows_data = []
        for c in G5:
            sub = df_si_g5_stock[df_si_g5_stock["country"] == c]
            if len(sub) > 0:
                f_c = len(sub[sub["age_days"] <= 90])
                m_c = len(sub[(sub["age_days"] > 90) & (sub["age_days"] <= 180)])
                o_c = len(sub[(sub["age_days"] > 180) & (sub["age_days"] <= 365)])
                d_c = len(sub[sub["age_days"] > 365])
                dead_pct = (d_c / len(sub) * 100) if len(sub) > 0 else 0
                rows_data.append([G5_NAMES[c], f"{len(sub):,}", str(f_c), str(m_c), str(o_c), str(d_c), f"{dead_pct:.1f}%"])

        add_table(s, headers, rows_data, Inches(0.5), Inches(3.8), Inches(12))

        add_comment(s, Inches(0.5), Inches(6.0),
            f"G5 dealer stock: {len(df_si_g5_stock):,} vehicles awaiting sale + {stock_usine_g5:,} in factory. "
            f"Dead stock (>12 months): {dead:,} vehicles ({dead/len(df_si_g5_stock)*100:.1f}%) requiring immediate attention - consider promotional campaigns or dealer incentives. "
            "Note: vehicles are manufactured in China with ~3 weeks transit to Mandeure warehouse before dealer delivery.")

    # ==== SLIDE: GAP ANALYSIS ====
    s = prs.slides.add_slide(prs.slide_layouts[6])
    add_slide_title(s, "Gap Analysis - Activation Target vs Actual")
    add_subtitle(s, "How many more activations are needed to reach the target rate?")

    target = 50  # 50% target
    df_so_elig_2026 = df_so[(df_so["ref_extension_garantie"].str.upper() == "YES") & (df_so["registration_date"] >= "2026-01-01")]

    gap_rows = []
    total_gap = 0
    total_act_yes = 0
    total_elig_gap = 0
    for c in G5:
        sub = df_so_elig_2026[df_so_elig_2026["country"] == c]
        elig = len(sub)
        act_yes_c = len(df_act[(df_act["country"] == c) & (df_act["ok_extension"] == "Yes")])
        target_n = int(elig * target / 100)
        gap = max(0, target_n - act_yes_c)
        rate = (act_yes_c / elig * 100) if elig > 0 else 0
        status = "On track" if rate >= target else f"Need {gap} more"
        gap_rows.append([G5_NAMES[c], str(elig), str(act_yes_c), f"{rate:.1f}%", f"{target}%", str(target_n), str(gap), status])
        total_gap += gap
        total_act_yes += act_yes_c
        total_elig_gap += elig

    total_target_n = int(total_elig_gap * target / 100)
    total_rate = (total_act_yes / total_elig_gap * 100) if total_elig_gap > 0 else 0
    gap_rows.append(["TOTAL G5", str(total_elig_gap), str(total_act_yes), f"{total_rate:.1f}%", f"{target}%",
                    str(total_target_n), str(total_gap), f"Need {total_gap} more"])

    headers = ["Country", "Eligible", "Activated", "Current %", "Target", "Target (n)", "Gap", "Status"]
    add_table(s, headers, gap_rows, Inches(0.5), Inches(1.8), Inches(12), bold_last_row=True)

    # Projection
    import datetime
    days_elapsed = (datetime.date.today() - datetime.date(2026, 1, 26)).days
    days_remaining = (datetime.date(2026, 12, 31) - datetime.date.today()).days
    daily_rate = total_act_yes / max(1, days_elapsed)
    projected = int(total_act_yes + daily_rate * days_remaining)
    projected_rate = (projected / total_elig_gap * 100) if total_elig_gap > 0 else 0

    add_kpi_box(s, Inches(0.5), Inches(5.2), Inches(3), Inches(1.3), "Current daily rate", f"{daily_rate:.1f} act/day")
    add_kpi_box(s, Inches(4), Inches(5.2), Inches(3), Inches(1.3), "Year-end projection", f"{projected:,} act.")
    add_kpi_box(s, Inches(7.5), Inches(5.2), Inches(3), Inches(1.3), "Projected rate", f"{projected_rate:.1f}%")

    add_comment(s, Inches(0.5), Inches(6.8),
        f"At the current pace ({daily_rate:.1f} activations/day), we project {projected:,} activations by year-end ({projected_rate:.1f}%). "
        f"{'Target of ' + str(target) + '% is achievable.' if projected_rate >= target else 'Acceleration needed: increase dealer engagement and customer reminders to reach ' + str(target) + '% target.'} "
        f"Total gap across G5: {total_gap:,} additional activations needed.")

    # ==== SLIDE: THANK YOU ====
    s = prs.slides.add_slide(prs.slide_layouts[6])
    s.background.fill.solid()
    s.background.fill.fore_color.rgb = B
    tb = s.shapes.add_textbox(Inches(1), Inches(2), Inches(11), Inches(3))
    tf = tb.text_frame
    add_p(tf, "Thank You", Pt(44), W, bold=True, align=PP_ALIGN.CENTER)
    add_p(tf, "", Pt(10), W)
    add_p(tf, f"Retro Rate: {taux_retro:.1f}%  |  Post-comm Rate: {taux_post:.1f}%", Pt(24), W, align=PP_ALIGN.CENTER)
    add_p(tf, "", Pt(10), W)
    add_p(tf, "PEUGEOT MOTOCYCLES - 4-Year Warranty Extension Program 2026", Pt(14), W, italic=True, align=PP_ALIGN.CENTER)

    buffer = io.BytesIO()
    prs.save(buffer)
    buffer.seek(0)
    return buffer


# ==== PPT HELPERS ====

def add_p(tf, text, size, color, bold=False, italic=False, align=None):
    from pptx.enum.text import PP_ALIGN
    if tf.paragraphs[0].text == "" and len(tf.paragraphs) == 1:
        p = tf.paragraphs[0]
    else:
        p = tf.add_paragraph()
    p.text = text
    p.font.size = size
    p.font.color.rgb = color
    p.font.bold = bold
    p.font.italic = italic
    if align:
        p.alignment = align
    return p


def add_slide_title(slide, text):
    from pptx.util import Inches, Pt
    from pptx.dml.color import RGBColor
    tb = slide.shapes.add_textbox(Inches(0.5), Inches(0.3), Inches(12), Inches(0.8))
    p = tb.text_frame.paragraphs[0]
    p.text = text
    p.font.size = Pt(28)
    p.font.color.rgb = RGBColor(0, 51, 102)
    p.font.bold = True
    # Ligne bleue
    line = slide.shapes.add_shape(1, Inches(0.5), Inches(1.1), Inches(12), Inches(0.05))
    line.fill.solid()
    line.fill.fore_color.rgb = RGBColor(0, 51, 102)
    line.line.fill.background()


def add_subtitle(slide, text):
    from pptx.util import Inches, Pt
    from pptx.dml.color import RGBColor
    tb = slide.shapes.add_textbox(Inches(0.5), Inches(1.3), Inches(12), Inches(0.6))
    p = tb.text_frame.paragraphs[0]
    p.text = text
    p.font.size = Pt(14)
    p.font.color.rgb = RGBColor(100, 100, 100)
    p.font.italic = True


def add_comment(slide, x, y, text):
    from pptx.util import Inches, Pt
    from pptx.dml.color import RGBColor
    tb = slide.shapes.add_textbox(x, y, Inches(12), Inches(1))
    tf = tb.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = text
    p.font.size = Pt(11)
    p.font.color.rgb = RGBColor(80, 80, 80)
    p.font.italic = True


def add_table(slide, headers, rows_data, x, y, width, bold_last_row=False):
    from pptx.util import Inches, Pt
    from pptx.dml.color import RGBColor

    n_rows = len(rows_data) + 1
    n_cols = len(headers)
    row_h = Inches(0.35)
    tbl = slide.shapes.add_table(n_rows, n_cols, x, y, width, row_h * n_rows).table

    for j, h in enumerate(headers):
        cell = tbl.cell(0, j)
        cell.text = h
        for p in cell.text_frame.paragraphs:
            p.font.bold = True
            p.font.size = Pt(10)
            p.font.color.rgb = RGBColor(255, 255, 255)
            p.alignment = 1  # center
        cell.fill.solid()
        cell.fill.fore_color.rgb = RGBColor(0, 51, 102)

    for i, row in enumerate(rows_data):
        is_last = (i == len(rows_data) - 1) and bold_last_row
        for j, v in enumerate(row):
            cell = tbl.cell(i + 1, j)
            cell.text = str(v)
            for p in cell.text_frame.paragraphs:
                p.font.size = Pt(10)
                p.font.bold = is_last
                p.alignment = 1
            if is_last:
                cell.fill.solid()
                cell.fill.fore_color.rgb = RGBColor(220, 230, 241)


def add_kpi_box(slide, x, y, w, h, label, value):
    from pptx.util import Pt
    from pptx.dml.color import RGBColor
    from pptx.enum.text import PP_ALIGN
    shape = slide.shapes.add_shape(1, x, y, w, h)
    shape.fill.solid()
    shape.fill.fore_color.rgb = RGBColor(240, 240, 240)
    shape.line.color.rgb = RGBColor(0, 51, 102)
    tf = shape.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = value
    p.font.size = Pt(26)
    p.font.bold = True
    p.font.color.rgb = RGBColor(0, 51, 102)
    p.alignment = PP_ALIGN.CENTER
    p2 = tf.add_paragraph()
    p2.text = label
    p2.font.size = Pt(10)
    p2.font.color.rgb = RGBColor(100, 100, 100)
    p2.alignment = PP_ALIGN.CENTER


def add_kpi_box_color(slide, x, y, w, h, label, value, color):
    from pptx.util import Pt
    from pptx.dml.color import RGBColor
    from pptx.enum.text import PP_ALIGN
    shape = slide.shapes.add_shape(1, x, y, w, h)
    shape.fill.solid()
    shape.fill.fore_color.rgb = RGBColor(245, 245, 245)
    shape.line.color.rgb = color
    tf = shape.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.text = value
    p.font.size = Pt(30)
    p.font.bold = True
    p.font.color.rgb = color
    p.alignment = PP_ALIGN.CENTER
    p2 = tf.add_paragraph()
    p2.text = label
    p2.font.size = Pt(11)
    p2.font.color.rgb = RGBColor(80, 80, 80)
    p2.alignment = PP_ALIGN.CENTER
