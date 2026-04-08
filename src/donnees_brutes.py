"""
Page donnees brutes - Consultation et export
"""
import streamlit as st
import pandas as pd
import io
from database import get_sell_out_df, get_activations_df, get_vin_reference_df


def show():
    st.title("📋 Donnees Brutes")

    tab1, tab2, tab3 = st.tabs(["Sell-Out", "Activations", "Reference VIN"])

    with tab1:
        st.subheader("Sell-Out")
        df = get_sell_out_df()
        st.caption(f"{len(df):,} vehicules en base")

        if not df.empty:
            # Filtres rapides
            col1, col2, col3 = st.columns(3)
            with col1:
                country_filter = st.multiselect("Pays", sorted(df["country"].dropna().unique()), key="so_country")
            with col2:
                ext_filter = st.selectbox("Extension", ["Tous", "YES", "NO"], key="so_ext")
            with col3:
                search = st.text_input("Recherche VIN", key="so_search")

            df_f = df.copy()
            if country_filter:
                df_f = df_f[df_f["country"].isin(country_filter)]
            if ext_filter != "Tous":
                df_f = df_f[df_f["ref_extension_garantie"].str.upper() == ext_filter]
            if search:
                df_f = df_f[df_f["vin"].str.contains(search, case=False, na=False)]

            st.caption(f"{len(df_f):,} resultats")

            # Colonnes principales
            main_cols = ["vin", "designation", "country", "dealer_name", "registration_date",
                        "ref_modele", "ref_extension_garantie", "customer_name", "customer_email",
                        "statut_activation" if "statut_activation" in df_f.columns else "extension"]
            display_cols = [c for c in main_cols if c in df_f.columns]
            st.dataframe(df_f[display_cols], use_container_width=True, hide_index=True, height=500)

            # Export
            buffer = io.BytesIO()
            df_f.to_excel(buffer, index=False, engine="xlsxwriter")
            st.download_button("📥 Exporter Excel", buffer.getvalue(),
                             "sell_out_export.xlsx",
                             "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

    with tab2:
        st.subheader("Activations")
        df_act = get_activations_df()
        st.caption(f"{len(df_act):,} activations en base")

        if not df_act.empty:
            col1, col2 = st.columns(2)
            with col1:
                act_country = st.multiselect("Pays", sorted(df_act["country"].dropna().unique()), key="act_country")
            with col2:
                act_status = st.selectbox("Statut", ["Tous", "Yes", "No"], key="act_status")

            df_af = df_act.copy()
            if act_country:
                df_af = df_af[df_af["country"].isin(act_country)]
            if act_status != "Tous":
                df_af = df_af[df_af["ok_extension"].str.upper() == act_status.upper()]

            st.dataframe(df_af, use_container_width=True, hide_index=True, height=500)

            buffer = io.BytesIO()
            df_af.to_excel(buffer, index=False, engine="xlsxwriter")
            st.download_button("📥 Exporter Excel", buffer.getvalue(),
                             "activations_export.xlsx",
                             "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
        else:
            st.info("Aucune activation importee.")

    with tab3:
        st.subheader("Reference VIN")
        df_vin = get_vin_reference_df()
        st.caption(f"{len(df_vin)} references")

        if not df_vin.empty:
            st.dataframe(df_vin, use_container_width=True, hide_index=True, height=500)
        else:
            st.info("Aucune reference VIN importee.")
