"""
Page d'accueil - Resume du jour + Alertes + Funnel
"""
import streamlit as st
import pandas as pd
import plotly.graph_objects as go
from datetime import datetime, timedelta
from database import get_connection, get_dashboard_data, get_activations_df, get_stats, get_sell_in_stats

BLEU = "#003366"
BLEU2 = "#4472C4"
VERT = "#28a745"
ROUGE = "#dc3545"
ORANGE = "#fd7e14"
G5 = ["FR", "DE", "IT", "AT", "ES"]


def show():
    st.title("Peugeot Motocycles - Warranty Extension Tracker")

    stats = get_stats()
    si_stats = get_sell_in_stats()

    if stats["total_sellout"] == 0:
        st.warning("Aucune donnee. Allez dans **Import Donnees** pour commencer.")
        return

    conn = get_connection()
    df_si = pd.read_sql_query("SELECT COUNT(*) as n FROM sell_in", conn)
    si_total = df_si.iloc[0]["n"]

    # Stock usine / dealer / vendu
    stock_data = conn.execute("""
        SELECT
            SUM(CASE WHEN shipping_date = '' AND registration_date = '' THEN 1 ELSE 0 END) as stock_usine,
            SUM(CASE WHEN shipping_date != '' AND registration_date = '' THEN 1 ELSE 0 END) as stock_dealer,
            SUM(CASE WHEN registration_date != '' THEN 1 ELSE 0 END) as vendu
        FROM sell_in
    """).fetchone()
    stock_usine = stock_data[0] or 0
    stock_dealer = stock_data[1] or 0
    vendu_si = stock_data[2] or 0
    conn.close()

    df_so = get_dashboard_data()
    df_act = get_activations_df()

    total_so_2026 = stats["total_sellout"]
    total_elig = stats["total_eligible"]
    total_act_yes = stats["total_activated_yes"]
    total_act = stats["total_activations"]
    rate = (total_act_yes / total_elig * 100) if total_elig > 0 else 0

    # Activations non traitees
    non_traite = 0
    if not df_act.empty and "traite" in df_act.columns:
        non_traite = len(df_act[(df_act["traite"].isna()) | (df_act["traite"] != "Oui")])

    # ============================================================
    # KPIs PRINCIPAUX
    # ============================================================
    st.markdown("### Vue d'ensemble")
    c1, c2, c3, c4, c5, c6 = st.columns(6)
    c1.metric("Sell-in total", f"{si_total:,}")
    c2.metric("Stock usine", f"{stock_usine:,}")
    c3.metric("Stock dealer", f"{stock_dealer:,}")
    c4.metric("Sell-out 2026", f"{total_so_2026:,}")
    c5.metric("Eligible extension", f"{total_elig:,}")
    c6.metric("Taux activation", f"{rate:.1f}%")

    st.markdown("---")

    col_left, col_right = st.columns([2, 1])

    # ============================================================
    # FUNNEL
    # ============================================================
    with col_left:
        st.subheader("Funnel de conversion")

        funnel_data = [
            ("Sell-in (livres aux dealers)", si_total),
            ("Sell-out declare (vendus clients)", vendu_si),
            ("Sell-out 2026 (fichier dedie)", total_so_2026),
            ("Eligible extension (125cc+)", total_elig),
            ("Activations soumises", total_act),
            ("Activations validees", total_act_yes),
        ]

        fig = go.Figure(go.Funnel(
            y=[f[0] for f in funnel_data],
            x=[f[1] for f in funnel_data],
            textinfo="value+percent initial",
            marker=dict(color=[BLEU, BLEU2, "#5B9BD5", ORANGE, VERT, "#1a7a1a"]),
            connector=dict(line=dict(color="gray", width=1)),
        ))
        fig.update_layout(height=400, margin=dict(l=10, r=10, t=10, b=10))
        st.plotly_chart(fig, use_container_width=True)

    # ============================================================
    # ALERTES
    # ============================================================
    with col_right:
        st.subheader("Alertes")

        alerts = []

        # Activations a traiter
        if non_traite > 0:
            alerts.append(("warning", f"{non_traite} activation(s) a traiter"))

        # Dealers 0 activation
        if not df_so.empty:
            df_elig_so = df_so[(df_so["ref_extension_garantie"].str.upper() == "YES") & (df_so["registration_date"] >= "2026-01-01")]
            activated_vins = set(df_act[df_act["ok_extension"] == "Yes"]["vin"].dropna().unique()) if not df_act.empty else set()
            dealers_zero = 0
            for d in df_elig_so["dealer_name"].dropna().unique():
                sub = df_elig_so[df_elig_so["dealer_name"] == d]
                if len(sub[sub["vin"].isin(activated_vins)]) == 0 and len(sub) >= 3:
                    dealers_zero += 1
            if dealers_zero > 0:
                alerts.append(("error", f"{dealers_zero} dealers avec 0 activation"))

        # Taux activation bas
        for c in G5:
            sub = df_so[(df_so["country"] == c) & (df_so["ref_extension_garantie"].str.upper() == "YES") & (df_so["registration_date"] >= "2026-01-01")]
            if len(sub) > 10:
                act_c = len(sub[sub["statut_activation"] == "Activee"])
                rate_c = act_c / len(sub) * 100
                if rate_c < 10:
                    alerts.append(("error", f"{c}: taux activation {rate_c:.1f}% (critique)"))
                elif rate_c < 25:
                    alerts.append(("warning", f"{c}: taux activation {rate_c:.1f}% (a surveiller)"))

        # Dead stock
        dead = conn if False else 0  # Placeholder
        try:
            conn2 = get_connection()
            dead = conn2.execute("""
                SELECT COUNT(*) FROM sell_in
                WHERE shipping_date != '' AND registration_date = ''
                AND shipping_date < date('now', '-365 days')
            """).fetchone()[0]
            conn2.close()
        except:
            dead = 0
        if dead > 500:
            alerts.append(("warning", f"{dead:,} vehicules en dead stock (>12 mois)"))

        if alerts:
            for level, msg in alerts:
                if level == "error":
                    st.error(msg)
                else:
                    st.warning(msg)
        else:
            st.success("Aucune alerte !")

        # Quick actions
        st.markdown("---")
        st.subheader("Actions rapides")
        if st.button("Aller aux Activations", key="home_act"):
            st.session_state["nav"] = "activations"
        if st.button("Generer le PPT", key="home_ppt"):
            st.session_state["nav"] = "ppt"

    # ============================================================
    # TENDANCE 4 SEMAINES
    # ============================================================
    st.markdown("---")
    st.subheader("Tendance des 4 dernieres semaines")

    df_so_dated = df_so[pd.to_datetime(df_so["registration_date"], errors="coerce").notna()].copy()
    df_so_dated["reg_dt"] = pd.to_datetime(df_so_dated["registration_date"], errors="coerce")
    df_so_dated["week"] = df_so_dated["reg_dt"].dt.strftime("%Y-W%V")

    df_act_dated = df_act.copy()
    if not df_act_dated.empty:
        df_act_dated["act_dt"] = pd.to_datetime(df_act_dated["activation_date"], errors="coerce")
        df_act_dated = df_act_dated.dropna(subset=["act_dt"])
        df_act_dated["week"] = df_act_dated["act_dt"].dt.strftime("%Y-W%V")

    so_weekly = df_so_dated.groupby("week").size().reset_index(name="Sell-out")
    act_weekly = df_act_dated.groupby("week").size().reset_index(name="Activations") if not df_act_dated.empty else pd.DataFrame(columns=["week", "Activations"])

    merged = so_weekly.merge(act_weekly, on="week", how="outer").fillna(0).sort_values("week").tail(8)

    if not merged.empty:
        fig2 = go.Figure()
        fig2.add_trace(go.Bar(x=merged["week"], y=merged["Sell-out"], name="Sell-out", marker_color=BLEU2))
        fig2.add_trace(go.Scatter(x=merged["week"], y=merged["Activations"], name="Activations",
                                 mode="lines+markers", line=dict(color=VERT, width=3), yaxis="y2"))
        fig2.update_layout(
            height=350,
            yaxis=dict(title="Sell-out"),
            yaxis2=dict(title="Activations", overlaying="y", side="right"),
            legend=dict(orientation="h", y=-0.15),
        )
        st.plotly_chart(fig2, use_container_width=True)

    # ============================================================
    # M vs M-1
    # ============================================================
    st.markdown("---")
    st.subheader("Comparaison Mois en cours vs Mois precedent")

    now = datetime.now()
    current_month = now.strftime("%Y-%m")
    prev_month = (now.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")

    df_so_dated["month"] = df_so_dated["reg_dt"].dt.strftime("%Y-%m")

    comparison = []
    for c in G5:
        sub = df_so_dated[df_so_dated["country"] == c]
        cur = len(sub[sub["month"] == current_month])
        prev = len(sub[sub["month"] == prev_month])
        delta = cur - prev
        pct = ((cur - prev) / prev * 100) if prev > 0 else 0
        comparison.append({"Pays": c, f"Sell-out {current_month}": cur, f"Sell-out {prev_month}": prev,
                          "Delta": delta, "Evolution %": pct})

    comp_df = pd.DataFrame(comparison)
    total_cur = comp_df[f"Sell-out {current_month}"].sum()
    total_prev = comp_df[f"Sell-out {prev_month}"].sum()
    total_delta = total_cur - total_prev
    total_pct = ((total_cur - total_prev) / total_prev * 100) if total_prev > 0 else 0
    comp_df.loc[len(comp_df)] = ["TOTAL G5", total_cur, total_prev, total_delta, total_pct]

    def color_delta(val):
        if isinstance(val, (int, float)):
            if val > 0:
                return "color: green"
            elif val < 0:
                return "color: red"
        return ""

    comp_display = comp_df.copy()
    comp_display["Evolution %"] = comp_display["Evolution %"].apply(lambda x: f"{x:+.1f}%")
    comp_display["Delta"] = comp_display["Delta"].apply(lambda x: f"{x:+d}" if isinstance(x, int) else f"{x:+.0f}")

    st.dataframe(comp_display, use_container_width=True, hide_index=True)
