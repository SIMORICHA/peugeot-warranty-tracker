"""
Backup & Securite - Sauvegarde et restauration de la base
"""
import streamlit as st
import os
import shutil
import io
from datetime import datetime
from database import DB_PATH, get_stats, get_sell_in_stats, get_connection, reset_all


def show():
    st.title("Backup & Administration")

    stats = get_stats()
    si_stats = get_sell_in_stats()

    st.subheader("Etat de la base de donnees")

    db_size = os.path.getsize(DB_PATH) if os.path.exists(DB_PATH) else 0
    db_size_mb = db_size / (1024 * 1024)

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Taille base", f"{db_size_mb:.1f} MB")
    c2.metric("References VIN", stats["total_vin_ref"])
    c3.metric("Sell-in", f"{si_stats['total_sell_in']:,}")
    c4.metric("Sell-out", f"{stats['total_sellout']:,}")
    c5.metric("Activations", stats["total_activations"])

    st.markdown("---")

    tab1, tab2, tab3 = st.tabs(["Sauvegarde", "Restauration", "Administration"])

    with tab1:
        st.subheader("Sauvegarder la base de donnees")
        st.caption("Telecharge une copie complete de la base SQLite.")

        if st.button("Generer le backup", type="primary", key="btn_backup"):
            if os.path.exists(DB_PATH):
                with open(DB_PATH, "rb") as f:
                    db_bytes = f.read()
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                st.download_button(
                    f"Telecharger warranty_backup_{timestamp}.db",
                    db_bytes,
                    f"warranty_backup_{timestamp}.db",
                    "application/octet-stream",
                    key="dl_backup",
                )
                st.success(f"Backup pret ! ({db_size_mb:.1f} MB)")

        # Backup automatique local
        st.markdown("---")
        st.subheader("Backup automatique local")
        backup_dir = os.path.join(os.path.dirname(DB_PATH), "backups")

        if st.button("Creer un backup local", key="btn_local_backup"):
            os.makedirs(backup_dir, exist_ok=True)
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            backup_path = os.path.join(backup_dir, f"warranty_backup_{timestamp}.db")
            shutil.copy2(DB_PATH, backup_path)
            st.success(f"Backup sauvegarde : {backup_path}")

        # Lister backups existants
        if os.path.exists(backup_dir):
            backups = sorted(os.listdir(backup_dir), reverse=True)
            if backups:
                st.markdown(f"**{len(backups)} backup(s) existant(s) :**")
                for b in backups[:10]:
                    size = os.path.getsize(os.path.join(backup_dir, b)) / (1024*1024)
                    st.text(f"  {b} ({size:.1f} MB)")

    with tab2:
        st.subheader("Restaurer depuis un backup")
        st.warning("Attention : la restauration remplacera TOUTES les donnees actuelles !")

        uploaded_db = st.file_uploader("Fichier backup (.db)", type=["db"], key="restore_upload")

        if uploaded_db:
            st.info(f"Fichier : {uploaded_db.name} ({uploaded_db.size / (1024*1024):.1f} MB)")

            if st.button("Restaurer", type="primary", key="btn_restore"):
                confirm = st.checkbox("Je confirme vouloir ecraser toutes les donnees actuelles", key="confirm_restore")
                if confirm:
                    with open(DB_PATH, "wb") as f:
                        f.write(uploaded_db.read())
                    st.success("Base restauree avec succes ! Rafraichissez la page (F5).")
                else:
                    st.warning("Cochez la case de confirmation pour continuer.")

    with tab3:
        st.subheader("Administration")

        st.markdown("**Purger les tables**")
        st.caption("Supprime toutes les donnees d'une table. Action irreversible !")

        col1, col2, col3, col4 = st.columns(4)
        with col1:
            if st.button("Purger Sell-out", key="purge_so"):
                conn = get_connection()
                conn.execute("DELETE FROM sell_out")
                conn.commit()
                conn.close()
                st.success("Sell-out purge.")
                st.rerun()
        with col2:
            if st.button("Purger Sell-in", key="purge_si"):
                conn = get_connection()
                conn.execute("DELETE FROM sell_in")
                conn.commit()
                conn.close()
                st.success("Sell-in purge.")
                st.rerun()
        with col3:
            if st.button("Purger Activations", key="purge_act"):
                conn = get_connection()
                conn.execute("DELETE FROM activations")
                conn.commit()
                conn.close()
                st.success("Activations purgees.")
                st.rerun()
        with col4:
            if st.button("TOUT PURGER", type="secondary", key="purge_all"):
                reset_all()
                conn = get_connection()
                conn.execute("DELETE FROM sell_in")
                conn.commit()
                conn.close()
                st.success("Toutes les tables purgees.")
                st.rerun()

        st.markdown("---")
        st.subheader("Statistiques base de donnees")
        conn = get_connection()
        tables = conn.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
        for t in tables:
            name = t[0]
            count = conn.execute(f"SELECT COUNT(*) FROM {name}").fetchone()[0]
            st.text(f"  {name}: {count:,} lignes")
        conn.close()
