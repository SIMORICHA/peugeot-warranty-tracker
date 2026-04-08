"""
Page Gestion des Activations - Diagnostic, validation, actions
"""
import streamlit as st
import pandas as pd
import io
from database import get_activations_df, get_vin_reference_df, update_activation, update_activation_full

ELIGIBILITY_LIST = ["Yes", "No", "??"]

REASONS_LIST = [
    "",
    "Undeclared sell-out",
    "Sale date before 2026",
    "Vehicle not eligible",
    "VIN non reconnu, erreur VIN",
    "Vente dans un autre pays",
]

ACTIONS_LIST = [
    "",
    "Prendre contact avec le concessionnaire pour declarer le sell-out",
    "Prendre contact avec le concessionnaire",
    "Contacter le client pour l'informer que son vehicule n'est pas eligible, parce que l'achat a ete realise avant la date de l'offre.",
    "Contacter le client pour l'informer que son vehicule n'est pas eligible.",
    "Contacter le client pour s'assurer du bon VIN de son vehicule",
]

RESPONSABLES = ["", "Commerce", "Service client"]


def show():
    st.title("Gestion des Activations")

    # Messages persistants
    if "import_message" in st.session_state:
        msg = st.session_state.pop("import_message")
        if msg["type"] == "success":
            st.success(msg["text"])

    df = get_activations_df()

    if df.empty:
        st.warning("Aucune activation importee. Allez dans Import Donnees pour importer les fichiers Jotform.")
        return

    # Enrichir avec fiche VIN
    df_vin = get_vin_reference_df()
    if not df_vin.empty:
        vin_map = {}
        for _, vr in df_vin.iterrows():
            root = str(vr.get("vin_root", "")).strip().upper()
            if root:
                vin_map[root] = {
                    "vin_modele": str(vr.get("modele", "")),
                    "vin_euro": str(vr.get("euro_norm", "")),
                    "vin_eligible": str(vr.get("extension_garantie", "")),
                }
        df["vin_root"] = df["vin"].str[:9].str.upper()
        df["vin_modele"] = df["vin_root"].map(lambda x: vin_map.get(x, {}).get("vin_modele", ""))
        df["vin_euro"] = df["vin_root"].map(lambda x: vin_map.get(x, {}).get("vin_euro", ""))
        df["vin_eligible"] = df["vin_root"].map(lambda x: vin_map.get(x, {}).get("vin_eligible", ""))

    # KPIs
    total = len(df)
    yes_count = len(df[df["ok_extension"] == "Yes"])
    no_count = len(df[df["ok_extension"] == "No"])
    unknown_count = len(df[df["ok_extension"] == "??"])
    with_action = len(df[df["call_to_action"].str.len() > 0])
    traite_count = len(df[df["traite"] == "Oui"])
    non_traite = total - traite_count

    c1, c2, c3, c4, c5, c6 = st.columns(6)
    c1.metric("Total", total)
    c2.metric("Eligible", yes_count)
    c3.metric("Non eligible", no_count)
    c4.metric("En attente ??", unknown_count)
    c5.metric("A traiter", non_traite)
    c6.metric("Actions en cours", with_action)

    st.markdown("---")

    # Filtres
    col1, col2, col3, col4, col5 = st.columns(5)
    with col1:
        filter_traite = st.selectbox("Traite ?", ["Tous", "Non traite", "Deja traite"], key="act_traite")
    with col2:
        filter_country = st.multiselect("Pays", sorted(df["country"].dropna().unique()), key="act_country")
    with col3:
        filter_status = st.selectbox("Eligible ?", ["Tous", "Yes", "No", "??"], key="act_status")
    with col4:
        filter_so = st.selectbox("Sell-out declare ?", ["Tous", "Yes", "No"], key="act_so_decl")
    with col5:
        filter_action = st.selectbox("Action requise", ["Tous", "Avec action", "Sans action"], key="act_action")

    df_f = df.copy()
    if filter_traite == "Non traite":
        df_f = df_f[(df_f["traite"].isna()) | (df_f["traite"] != "Oui")]
    elif filter_traite == "Deja traite":
        df_f = df_f[df_f["traite"] == "Oui"]
    if filter_country:
        df_f = df_f[df_f["country"].isin(filter_country)]
    if filter_status != "Tous":
        df_f = df_f[df_f["ok_extension"] == filter_status]
    if filter_so == "Yes":
        df_f = df_f[df_f["so_sell_out_declared"] == "Yes"]
    elif filter_so == "No":
        df_f = df_f[(df_f["so_sell_out_declared"].isna()) | (df_f["so_sell_out_declared"] != "Yes")]
    if filter_action == "Avec action":
        df_f = df_f[df_f["call_to_action"].str.len() > 0]
    elif filter_action == "Sans action":
        df_f = df_f[(df_f["call_to_action"].isna()) | (df_f["call_to_action"].str.len() == 0)]

    st.caption(f"{len(df_f)} activations affichees")

    # ============================================================
    # TABS
    # ============================================================
    tab1, tab2, tab3 = st.tabs(["Liste + Edition", "Synthese", "Export"])

    with tab1:
        if df_f.empty:
            st.info("Aucune activation pour ces filtres.")
        else:
            # Tableau consultation
            display_cols = ["id", "traite", "vin", "activation_date", "country", "customer_name",
                          "vin_modele", "vin_euro", "vin_eligible",
                          "so_sell_out_declared", "so_registration_date",
                          "so_importer_code", "so_dealer_code", "so_dealer_name",
                          "ok_extension", "comments", "call_to_action", "responsable",
                          "notes_manuelles"]
            avail_cols = [c for c in display_cols if c in df_f.columns]
            df_display = df_f[avail_cols].fillna("")

            # Recherche VIN
            search_vin = st.text_input("🔍 Rechercher un VIN", key="search_vin", placeholder="Tapez un VIN ou une partie...")
            if search_vin:
                mask = df_display["vin"].str.contains(search_vin.upper(), case=False, na=False)
                df_display = df_display[mask]
                st.caption(f"{len(df_display)} resultat(s)")

            # Tableau cliquable (multi-selection)
            event = st.dataframe(
                df_display,
                use_container_width=True,
                hide_index=True,
                height=350,
                on_select="rerun",
                selection_mode="multi-row",
                key="act_table",
            )

            # Collecter toutes les actions et raisons existantes en base
            all_actions = list(ACTIONS_LIST)
            for ea in df["call_to_action"].dropna().unique():
                if ea and ea not in all_actions:
                    all_actions.append(ea)

            all_reasons = list(REASONS_LIST)
            for er in df["comments"].dropna().unique():
                if er and er not in all_reasons:
                    all_reasons.append(er)

            # Determiner les lignes selectionnees
            selected_rows = event.selection.rows if event and event.selection else []
            selected_ids = []
            for idx in selected_rows:
                if idx < len(df_display):
                    selected_ids.append(int(df_display.iloc[idx]["id"]))

            # ============================================================
            # ACTION EN MASSE (si plusieurs lignes selectionnees)
            # ============================================================
            if len(selected_ids) > 1:
                st.markdown("---")
                st.subheader(f"Action en masse ({len(selected_ids)} lignes selectionnees)")

                col_m1, col_m2 = st.columns(2)
                with col_m1:
                    mass_ok = st.selectbox("Eligible ?", ["-- Ne pas modifier --"] + ELIGIBILITY_LIST, key="mass_ok")
                    mass_reason_mode = st.radio("Raison", ["Liste", "Saisir"], horizontal=True, key="mass_reason_mode")
                    if mass_reason_mode == "Liste":
                        mass_reason = st.selectbox("Raison", ["-- Ne pas modifier --"] + all_reasons, key="mass_reason")
                    else:
                        mass_reason = st.text_input("Raison (texte libre)", key="mass_reason_free")

                with col_m2:
                    mass_action_mode = st.radio("Call to Action", ["Liste", "Saisir"], horizontal=True, key="mass_action_mode")
                    if mass_action_mode == "Liste":
                        mass_action = st.selectbox("Action", ["-- Ne pas modifier --"] + all_actions, key="mass_action")
                    else:
                        mass_action = st.text_input("Action (texte libre)", key="mass_action_free")
                    mass_resp = st.selectbox("Responsable", ["-- Ne pas modifier --"] + RESPONSABLES, key="mass_resp")

                if st.button(f"Appliquer a {len(selected_ids)} lignes", type="primary", key="btn_mass"):
                    updated = 0
                    for act_id in selected_ids:
                        act_row = df_f[df_f["id"] == act_id].iloc[0]
                        new_ok = mass_ok if mass_ok != "-- Ne pas modifier --" else (act_row.get("ok_extension", "") or "")
                        new_reason = mass_reason if mass_reason and mass_reason != "-- Ne pas modifier --" else (act_row.get("comments", "") or "")
                        new_action = mass_action if mass_action and mass_action != "-- Ne pas modifier --" else (act_row.get("call_to_action", "") or "")
                        new_resp = mass_resp if mass_resp != "-- Ne pas modifier --" else (act_row.get("responsable", "") or "")

                        update_activation_full(
                            act_id, new_ok, new_reason, new_action, new_resp,
                            act_row.get("so_registration_date", "") or "",
                            act_row.get("so_importer_code", "") or "",
                            act_row.get("so_dealer_code", "") or "",
                            act_row.get("so_dealer_name", "") or "",
                            act_row.get("notes_manuelles", "") or "",
                            "Oui",
                        )
                        updated += 1

                    st.session_state["import_message"] = {
                        "type": "success",
                        "text": f"{updated} activation(s) mises a jour en masse !"
                    }
                    st.rerun()

            # ============================================================
            # EDITION LIGNE PAR LIGNE (si 0 ou 1 ligne selectionnee)
            # ============================================================
            st.markdown("---")
            if len(selected_ids) == 1:
                selected_id = selected_ids[0]
                st.subheader(f"Traiter activation #{selected_id}")
            else:
                if df_display.empty:
                    st.info("Aucune activation a afficher.")
                    return
                selected_id = int(df_display.iloc[0]["id"])
                st.info("Cliquez sur une ou plusieurs lignes dans le tableau. 1 ligne = edition individuelle, plusieurs = action en masse.")
            act = df_f[df_f["id"] == selected_id].iloc[0]

            # Contexte
            col_i1, col_i2 = st.columns(2)
            with col_i1:
                st.markdown(f"**VIN:** `{act['vin']}`")
                st.markdown(f"**Client:** {act.get('customer_name', '')} | **Pays:** {act.get('country', '')} | **Date:** {act.get('activation_date', '')}")
                st.markdown(f"**Modele:** {act.get('vin_modele', '')} | **Norme:** {act.get('vin_euro', '')} | **Eligible ref VIN:** {act.get('vin_eligible', '')}")
            with col_i2:
                so_found = act.get("so_found", "")
                if so_found == "Yes":
                    st.success(f"VIN dans sell-out | Dealer: {act.get('so_dealer_name', '')} | Date vente: {act.get('so_registration_date', '')}")
                else:
                    st.error("VIN non trouve dans le sell-out")

            # Formulaire - cle unique par activation pour reset quand on change de ligne
            k = str(selected_id)

            col1, col2 = st.columns(2)

            with col1:
                cur_ok = act.get("ok_extension", "")
                new_ok = st.selectbox("Eligible ?", ELIGIBILITY_LIST,
                    index=ELIGIBILITY_LIST.index(cur_ok) if cur_ok in ELIGIBILITY_LIST else 0,
                    key="ed_ok_" + k)

                cur_reason = act.get("comments", "") or ""
                reason_mode = st.radio("Raison", ["Choisir dans la liste", "Saisir manuellement"], horizontal=True, key="reason_mode_" + k)
                if reason_mode == "Choisir dans la liste":
                    new_reason = st.selectbox("Raison (liste)", all_reasons,
                        index=all_reasons.index(cur_reason) if cur_reason in all_reasons else 0,
                        key="ed_reason_list_" + k)
                else:
                    new_reason = st.text_input("Raison (texte libre)", value=cur_reason, key="ed_reason_free_" + k)

                cur_action = act.get("call_to_action", "") or ""
                action_mode = st.radio("Call to Action", ["Choisir dans la liste", "Saisir manuellement"], horizontal=True, key="action_mode_" + k)
                if action_mode == "Choisir dans la liste":
                    new_action = st.selectbox("Action (liste)", all_actions,
                        index=all_actions.index(cur_action) if cur_action in all_actions else 0,
                        key="ed_action_list_" + k)
                else:
                    new_action = st.text_input("Action (texte libre)", value=cur_action, key="ed_action_free_" + k)

                cur_resp = act.get("responsable", "") or ""
                new_resp = st.selectbox("Responsable", RESPONSABLES,
                    index=RESPONSABLES.index(cur_resp) if cur_resp in RESPONSABLES else 0,
                    key="ed_resp_" + k)

            with col2:
                cur_date = act.get("so_registration_date", "") or ""
                new_date = st.text_input("Date vente (YYYY-MM-DD)", value=cur_date, key="ed_date_" + k)

                cur_imp = act.get("so_importer_code", "") or ""
                new_imp = st.text_input("Importer code", value=cur_imp, key="ed_imp_" + k)

                cur_dc = act.get("so_dealer_code", "") or ""
                new_dc = st.text_input("Code dealer", value=cur_dc, key="ed_dc_" + k)

                cur_dn = act.get("so_dealer_name", "") or ""
                new_dn = st.text_input("Dealer name", value=cur_dn, key="ed_dn_" + k)

                cur_notes = act.get("notes_manuelles", "") or ""
                new_notes = st.text_area("Notes", value=cur_notes, key="ed_notes_" + k)

            if st.button("Sauvegarder", type="primary", key="btn_save_line"):
                update_activation_full(
                    selected_id, new_ok, new_reason, new_action, new_resp,
                    new_date, new_imp, new_dc, new_dn, new_notes, "Oui"
                )
                st.session_state["import_message"] = {
                    "type": "success",
                    "text": f"Activation #{selected_id} sauvegardee et marquee comme traitee !"
                }
                st.rerun()

    with tab2:
        st.subheader("Synthese des diagnostics")
        col1, col2 = st.columns(2)
        with col1:
            st.markdown("**Par diagnostic**")
            diag = df_f["comments"].value_counts().reset_index()
            diag.columns = ["Diagnostic", "Nombre"]
            st.dataframe(diag, use_container_width=True, hide_index=True)
        with col2:
            st.markdown("**Par pays x statut**")
            if "country" in df_f.columns:
                country_diag = df_f.groupby(["country", "ok_extension"]).size().reset_index(name="Nombre")
                st.dataframe(country_diag, use_container_width=True, hide_index=True)

        st.markdown("---")
        st.markdown("**Actions en attente**")
        actions_pending = df_f[df_f["call_to_action"].str.len() > 0]
        if not actions_pending.empty:
            action_summary = actions_pending.groupby(["responsable", "call_to_action"]).size().reset_index(name="Nombre")
            st.dataframe(action_summary.sort_values("Nombre", ascending=False), use_container_width=True, hide_index=True)
        else:
            st.success("Aucune action en attente !")

    with tab3:
        st.subheader("Export")
        if not df_f.empty:
            col1, col2 = st.columns(2)
            with col1:
                buffer = io.BytesIO()
                df_f.to_excel(buffer, index=False, engine="xlsxwriter")
                st.download_button("Exporter tout (Excel)", buffer.getvalue(),
                    "activations_export.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            with col2:
                df_actions = df_f[df_f["call_to_action"].str.len() > 0]
                if not df_actions.empty:
                    buffer2 = io.BytesIO()
                    df_actions.to_excel(buffer2, index=False, engine="xlsxwriter")
                    st.download_button("Exporter actions requises", buffer2.getvalue(),
                        "activations_actions.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
