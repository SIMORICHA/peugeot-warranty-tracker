"""
Export Pack - PPT + Excel + Rapport hebdo
"""
import streamlit as st
import pandas as pd
import io
from datetime import datetime, timedelta
from database import get_connection, get_dashboard_data, get_activations_df, get_stats, get_sell_in_stats


def show():
    st.title("Export & Rapports")

    tab1, tab2 = st.tabs(["Rapport Hebdomadaire", "Export Pack Complet"])

    # ============================================================
    # RAPPORT HEBDO
    # ============================================================
    with tab1:
        st.subheader("Rapport Hebdomadaire Automatique")
        st.caption("Resume de la semaine : nouvelles ventes, activations, alertes")

        stats = get_stats()
        df_so = get_dashboard_data()
        df_act = get_activations_df()

        now = datetime.now()
        week_ago = now - timedelta(days=7)
        week_str = now.strftime("%Y-W%V")

        # Ventes cette semaine
        df_so["reg_dt"] = pd.to_datetime(df_so["registration_date"], errors="coerce")
        new_sales = len(df_so[df_so["reg_dt"] >= pd.Timestamp(week_ago)])

        # Activations cette semaine
        new_act = 0
        if not df_act.empty:
            df_act["act_dt"] = pd.to_datetime(df_act["activation_date"], errors="coerce")
            new_act = len(df_act[df_act["act_dt"] >= pd.Timestamp(week_ago)])

        # Non traites
        non_traite = 0
        if not df_act.empty and "traite" in df_act.columns:
            non_traite = len(df_act[(df_act["traite"].isna()) | (df_act["traite"] != "Oui")])

        # Taux
        rate = (stats['total_activated_yes'] / stats['total_eligible'] * 100) if stats['total_eligible'] > 0 else 0

        st.markdown(f"### Semaine {week_str}")

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Nouvelles ventes (7j)", new_sales)
        c2.metric("Nouvelles activations (7j)", new_act)
        c3.metric("A traiter", non_traite)
        c4.metric("Taux activation global", f"{rate:.1f}%")

        # Resume par pays
        st.markdown("### Detail par pays G5")
        G5 = ["FR", "DE", "IT", "AT", "ES"]
        G5_N = {"FR": "France", "DE": "Germany", "IT": "Italy", "AT": "Austria", "ES": "Spain"}

        weekly_data = []
        for c in G5:
            sub = df_so[df_so["country"] == c]
            new_c = len(sub[sub["reg_dt"] >= pd.Timestamp(week_ago)])
            elig = len(sub[sub["ref_extension_garantie"].str.upper() == "YES"])
            act_c = len(sub[sub["statut_activation"] == "Activee"])
            rate_c = (act_c / elig * 100) if elig > 0 else 0
            weekly_data.append({
                "Pays": G5_N[c], "Nouvelles ventes": new_c,
                "Total eligible": elig, "Activees": act_c, "Taux": f"{rate_c:.1f}%"
            })
        st.dataframe(pd.DataFrame(weekly_data), use_container_width=True, hide_index=True)

        # Generer rapport texte
        st.markdown("---")
        if st.button("Generer rapport texte", type="primary", key="btn_weekly"):
            report = f"""WEEKLY WARRANTY EXTENSION REPORT
Week {week_str} | Generated {now.strftime('%d/%m/%Y %H:%M')}
{'='*60}

HIGHLIGHTS:
- New sell-out registrations this week: {new_sales}
- New warranty activations this week: {new_act}
- Pending actions: {non_traite}
- Overall activation rate: {rate:.1f}%

G5 COUNTRY BREAKDOWN:
"""
            for d in weekly_data:
                report += f"  {d['Pays']}: {d['Nouvelles ventes']} new sales | {d['Activees']}/{d['Total eligible']} activated ({d['Taux']})\n"

            report += f"""
TOTAL CUMULATIVE:
- Sell-out 2026: {stats['total_sellout']:,}
- Eligible for extension: {stats['total_eligible']:,}
- Activations validated: {stats['total_activated_yes']}

{'='*60}
Peugeot Motocycles - 4-Year Warranty Extension Program
"""
            st.code(report)
            st.download_button("Telecharger rapport (.txt)", report,
                "weekly_report.txt", "text/plain")

    # ============================================================
    # EXPORT PACK
    # ============================================================
    with tab2:
        st.subheader("Export Pack Complet")
        st.caption("Telecharge toutes les donnees en un seul fichier Excel multi-onglets")

        if st.button("Generer le pack Excel", type="primary", key="btn_pack"):
            with st.spinner("Generation du pack..."):
                buffer = io.BytesIO()

                conn = get_connection()

                with pd.ExcelWriter(buffer, engine="xlsxwriter") as writer:
                    # Sell-out
                    df_so = pd.read_sql_query("SELECT * FROM sell_out", conn)
                    df_so.to_excel(writer, sheet_name="Sell-out 2026", index=False)

                    # Activations
                    df_act = pd.read_sql_query("SELECT * FROM activations", conn)
                    df_act.to_excel(writer, sheet_name="Activations", index=False)

                    # VIN reference
                    df_vin = pd.read_sql_query("SELECT * FROM vin_reference", conn)
                    df_vin.to_excel(writer, sheet_name="VIN Reference", index=False)

                    # KPIs summary
                    G5 = ["FR", "DE", "IT", "AT", "ES"]
                    kpi_data = []
                    for c in G5:
                        sub_so = df_so[df_so["country"] == c]
                        elig = len(sub_so[sub_so["ref_extension_garantie"].str.upper() == "YES"])
                        act_yes = len(df_act[(df_act["country"] == c) & (df_act["ok_extension"] == "Yes")])
                        rate = (act_yes / elig * 100) if elig > 0 else 0
                        kpi_data.append({"Country": c, "Sell-out": len(sub_so),
                                        "Eligible": elig, "Activated": act_yes, "Rate %": round(rate, 1)})
                    pd.DataFrame(kpi_data).to_excel(writer, sheet_name="KPI Summary", index=False)

                    # Actions en attente
                    if not df_act.empty:
                        df_actions = df_act[df_act["call_to_action"].str.len() > 0]
                        if not df_actions.empty:
                            df_actions.to_excel(writer, sheet_name="Actions en attente", index=False)

                conn.close()

            st.download_button(
                "Telecharger le pack complet",
                buffer.getvalue(),
                f"warranty_pack_{datetime.now().strftime('%Y%m%d')}.xlsx",
                "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            )
            st.success("Pack genere !")
