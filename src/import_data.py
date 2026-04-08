"""
Page d'import des donnees
"""
import streamlit as st
import pandas as pd
from database import import_vin_reference, import_sell_out, import_sell_in, import_activations_jotform, enrich_activations_from_sell_in, get_stats, get_sell_in_stats


def show():
    st.title("📥 Import des Donnees")

    # Afficher les messages persistants
    if "import_message" in st.session_state:
        msg = st.session_state.pop("import_message")
        if msg["type"] == "success":
            st.success(msg["text"])
        elif msg["type"] == "warning":
            st.warning(msg["text"])
        elif msg["type"] == "error":
            st.error(msg["text"])
        elif msg["type"] == "multi":
            for m in msg["messages"]:
                if m["type"] == "success":
                    st.success(m["text"])
                elif m["type"] == "warning":
                    st.warning(m["text"])
                elif m["type"] == "info":
                    st.info(m["text"])

    stats = get_stats()
    si_stats = get_sell_in_stats()
    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.info(f"**References VIN** : {stats['total_vin_ref']} modeles")
    with col2:
        st.info(f"**Sell-in** : {si_stats['total_sell_in']:,} vehicules")
    with col3:
        st.info(f"**Sell-out** : {stats['total_sellout']:,} vehicules")
    with col4:
        st.info(f"**Activations** : {stats['total_activations']} enregistrements")

    st.markdown("---")

    # ============================================================
    # 1. IMPORT VIN REFERENCE
    # ============================================================
    st.subheader("1️⃣ Reference VIN")
    st.caption("Importez la feuille VIN de votre fichier. Colonnes : VIN root, Modele, Type, Description, Usine, Nom Onglet, Euro, Sell In, Sell Out, Nouveau nom, Marque, Extension Garantie")

    vin_file = st.file_uploader("Fichier Excel avec feuille VIN", type=["xlsx", "xlsm", "xls"], key="vin_upload")

    if vin_file:
        try:
            xls = pd.ExcelFile(vin_file)
            sheet_name = st.selectbox("Feuille a importer", xls.sheet_names, key="vin_sheet")

            if st.button("Importer Reference VIN", type="primary", key="btn_vin"):
                df = pd.read_excel(vin_file, sheet_name=sheet_name, header=0)
                with st.spinner("Import en cours..."):
                    result = import_vin_reference(df)
                st.session_state["import_message"] = {
                    "type": "success",
                    "text": f"✅ Reference VIN importee ! **{result['added']}** ajoutees, **{result['updated']}** mises a jour."
                }
                st.rerun()
        except Exception as e:
            st.error(f"Erreur : {e}")

    st.markdown("---")

    # ============================================================
    # 2. IMPORT SELL OUT
    # ============================================================
    st.subheader("2️⃣ Sell-Out Mensuel")
    st.caption("Importez votre fichier sell-out. Les doublons VIN sont automatiquement detectes. Les vehicules sont enrichis avec la reference VIN.")

    so_file = st.file_uploader("Fichier Sell-Out Excel", type=["xlsx", "xlsm", "xls"], key="so_upload")

    if so_file:
        try:
            xls = pd.ExcelFile(so_file)
            sheet_name = st.selectbox("Feuille a importer", xls.sheet_names, key="so_sheet")

            col1, col2 = st.columns([3, 1])
            with col1:
                batch_name = st.text_input("Nom du batch (optionnel)", value=so_file.name, key="batch_name")

            if st.button("Importer Sell-Out", type="primary", key="btn_so"):
                df = pd.read_excel(so_file, sheet_name=sheet_name, header=0)
                with st.spinner("Import et enrichissement en cours..."):
                    result = import_sell_out(df, batch_name)

                messages = []
                if result["added"] > 0:
                    messages.append({"type": "success", "text": f"✅ **{result['added']}** vehicules ajoutes avec succes !"})
                else:
                    messages.append({"type": "info", "text": "ℹ️ Aucun nouveau vehicule a ajouter."})
                if result["duplicates"] > 0:
                    messages.append({"type": "warning", "text": f"⚠️ **{result['duplicates']}** doublons detectes et ignores."})
                if result["blanks"] > 0:
                    messages.append({"type": "info", "text": f"ℹ️ **{result['blanks']}** lignes vides ignorees."})

                st.session_state["import_message"] = {"type": "multi", "messages": messages}
                st.rerun()
        except Exception as e:
            st.error(f"Erreur : {e}")

    st.markdown("---")

    # ============================================================
    # 2b. IMPORT SELL-IN
    # ============================================================
    st.subheader("2b. Sell-In (VIN Extract)")
    st.caption("Importez le fichier VIN Extract (sell-in). Seules les colonnes VIN, Importer, Dealer, Country et Shipping date sont stockees. Les activations sans sell-out seront automatiquement enrichies.")

    si_file = st.file_uploader("Fichier Sell-In Excel", type=["xlsx", "xlsm", "xls"], key="si_upload")

    if si_file:
        if st.button("Importer Sell-In + Enrichir activations", type="primary", key="btn_si"):
            try:
                df = pd.read_excel(si_file, sheet_name=0, header=0)
                messages = []

                with st.spinner(f"Import sell-in ({len(df):,} lignes)..."):
                    result = import_sell_in(df)
                messages.append({"type": "success", "text": f"Sell-in : **{result['added']:,}** ajoutes, {result['duplicates']:,} doublons, {result['blanks']} vides"})

                with st.spinner("Enrichissement des activations non declarees..."):
                    enrich = enrich_activations_from_sell_in()
                messages.append({"type": "success", "text": f"Enrichissement : **{enrich['enriched']}** activations pre-remplies (sur {enrich['activations_checked']} verifiees)"})

                st.session_state["import_message"] = {"type": "multi", "messages": messages}
                st.rerun()
            except Exception as e:
                st.error(f"Erreur : {e}")

    st.markdown("---")

    # ============================================================
    # 3. IMPORT ACTIVATIONS (format Jotform)
    # ============================================================
    st.subheader("3. Activations Garantie (Jotform)")
    st.caption("Importez les exports Jotform par pays. Le pays est deduit du nom de fichier (ex: ES_-_xxx.xlsx → ES). Le diagnostic est automatique.")
    st.caption("Format attendu : Submission Date | Type vehicule | VIN | Nom | Adresse | Email | Telephone | ...")

    act_files = st.file_uploader(
        "Fichier(s) Activation Jotform",
        type=["xlsx", "xlsm", "xls"],
        accept_multiple_files=True,
        key="act_upload",
    )

    if act_files:
        for act_file in act_files:
            prefix = act_file.name.split("_")[0].upper()
            st.markdown(f"📄 **{act_file.name}** → Pays detecte : **{prefix}**")

        if st.button("Importer & Diagnostiquer", type="primary", key="btn_act"):
            total_added = 0
            total_dup = 0
            total_blanks = 0
            file_results = []
            for act_file in act_files:
                try:
                    df = pd.read_excel(act_file, sheet_name=0, header=0)
                    with st.spinner(f"Import + diagnostic {act_file.name}..."):
                        result = import_activations_jotform(df, act_file.name)
                    total_added += result["added"]
                    total_dup += result["duplicates"]
                    total_blanks += result["blanks"]
                    file_results.append({"type": "success", "text": f"✅ {act_file.name} : **{result['added']}** importees, {result['duplicates']} doublons, {result['blanks']} vides"})
                except Exception as e:
                    file_results.append({"type": "error", "text": f"❌ {act_file.name} : {e}"})

            file_results.append({"type": "info", "text": f"**Total** : {total_added} activations importees et diagnostiquees, {total_dup} doublons ignores."})
            st.session_state["import_message"] = {"type": "multi", "messages": file_results}
            st.rerun()
