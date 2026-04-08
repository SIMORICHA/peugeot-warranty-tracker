"""
Peugeot Motocycles - Warranty Extension Tracker
"""
import streamlit as st

st.set_page_config(
    page_title="Peugeot Warranty Tracker",
    page_icon="🏍️",
    layout="wide",
    initial_sidebar_state="expanded",
)

from database import init_db, get_stats
init_db()

# ============================================================
# SIDEBAR
# ============================================================
st.sidebar.title("🏍️ Peugeot Motocycles")
st.sidebar.caption("Warranty Extension Tracker 2026")

stats = get_stats()
if stats["total_sellout"] > 0:
    rate = (stats['total_activated_yes'] / stats['total_eligible'] * 100) if stats['total_eligible'] > 0 else 0
    st.sidebar.metric("Taux activation", f"{rate:.1f}%")
    st.sidebar.caption(f"{stats['total_sellout']:,} SO | {stats['total_eligible']:,} elig. | {stats['total_activated_yes']} act.")

st.sidebar.markdown("---")

page = st.sidebar.radio(
    "Navigation",
    [
        "🏠 Accueil",
        "📥 Import Donnees",
        "✅ Activations",
        "📈 Analyse Activations",
        "🚚 Sell-in Dashboard",
        "🏆 Scoring Dealers",
        "📊 Analyse par Pays",
        "🔬 Analyses Avancees",
        "👤 Profil Client",
        "🌍 Geo Ventes",
        "🗺️ Carte Activations",
        "⚠️ Anomalies & Territoires",
        "🔔 Relances",
        "📦 Export & Rapports",
        "📋 Donnees brutes",
        "💾 Backup & Admin",
    ],
    index=0,
)

st.sidebar.markdown("---")
st.sidebar.caption("Extension Garantie 4 ans | 26/01/2026")

# ============================================================
# ROUTING
# ============================================================
if page == "🏠 Accueil":
    from src import home
    home.show()
elif page == "📥 Import Donnees":
    from src import import_data
    import_data.show()
elif page == "✅ Activations":
    from src import activations
    activations.show()
elif page == "📈 Analyse Activations":
    from src import analyse_activations
    analyse_activations.show()
elif page == "🚚 Sell-in Dashboard":
    from src import sell_in_dashboard
    sell_in_dashboard.show()
elif page == "🏆 Scoring Dealers":
    from src import scoring_dealers
    scoring_dealers.show()
elif page == "📊 Analyse par Pays":
    from src import analyse_pays
    analyse_pays.show()
elif page == "🔬 Analyses Avancees":
    from src import analyses_avancees
    analyses_avancees.show()
elif page == "👤 Profil Client":
    from src import demographics
    demographics.show()
elif page == "🌍 Geo Ventes":
    from src import geo_analysis
    geo_analysis.show()
elif page == "🗺️ Carte Activations":
    from src import carte
    carte.show()
elif page == "⚠️ Anomalies & Territoires":
    from src import anomalies
    anomalies.show()
elif page == "🔔 Relances":
    from src import relances
    relances.show()
elif page == "📦 Export & Rapports":
    from src import export_pack
    export_pack.show()
elif page == "📋 Donnees brutes":
    from src import donnees_brutes
    donnees_brutes.show()
elif page == "💾 Backup & Admin":
    from src import backup
    backup.show()
