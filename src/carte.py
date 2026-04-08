"""
Carte geographique Europe - Heatmap sell-out / activations
"""
import streamlit as st
import pandas as pd
import plotly.express as px
from database import get_dashboard_data, get_activations_df

COUNTRY_CODES = {
    "FR": "FRA", "DE": "DEU", "IT": "ITA", "AT": "AUT", "ES": "ESP",
    "GB": "GBR", "NL": "NLD", "PL": "POL", "GR": "GRC", "TR": "TUR",
    "TN": "TUN", "NO": "NOR", "CH": "CHE", "BA": "BIH", "HR": "HRV",
    "CZ": "CZE", "AD": "AND", "IL": "ISR", "AZ": "AZE", "KH": "KHM",
    "SG": "SGP", "RE": "REU", "MQ": "MTQ", "GF": "GUF", "MF": "MAF",
    "PF": "PYF", "IC": "ESP",
}


def show():
    st.title("Carte Geographique")

    df_so = get_dashboard_data()
    df_act = get_activations_df()

    if df_so.empty:
        st.warning("Aucune donnee.")
        return

    metric = st.radio("Indicateur", ["Sell-out", "Eligible", "Activations", "Taux activation (%)"],
                      horizontal=True, key="map_metric")

    # Agreger par pays
    map_data = []
    for c in df_so["country"].dropna().unique():
        sub = df_so[df_so["country"] == c]
        so = len(sub)
        elig = len(sub[sub["ref_extension_garantie"].str.upper() == "YES"])
        act = len(sub[sub["statut_activation"] == "Activee"])
        rate = (act / elig * 100) if elig > 0 else 0
        iso = COUNTRY_CODES.get(c, "")

        if metric == "Sell-out":
            value = so
        elif metric == "Eligible":
            value = elig
        elif metric == "Activations":
            value = act
        else:
            value = rate

        if iso:
            map_data.append({"country": c, "iso_alpha": iso, "value": value,
                            "Sell-out": so, "Eligible": elig, "Activations": act, "Taux": f"{rate:.1f}%"})

    mdf = pd.DataFrame(map_data)

    if mdf.empty:
        st.info("Pas de donnees geographiques.")
        return

    # Carte Europe
    fig = px.choropleth(
        mdf, locations="iso_alpha", color="value",
        hover_name="country",
        hover_data={"Sell-out": True, "Eligible": True, "Activations": True, "Taux": True, "iso_alpha": False, "value": False},
        color_continuous_scale="Blues" if metric != "Taux activation (%)" else "RdYlGn",
        scope="europe",
        labels={"value": metric},
    )
    fig.update_layout(height=600, margin=dict(l=0, r=0, t=30, b=0))
    fig.update_geos(
        showcoastlines=True, coastlinecolor="Gray",
        showland=True, landcolor="lightgray",
        showocean=True, oceancolor="aliceblue",
        showcountries=True, countrycolor="gray",
        lataxis_range=[35, 72], lonaxis_range=[-12, 35],
    )
    st.plotly_chart(fig, use_container_width=True)

    # Tableau
    st.subheader("Detail par Pays")
    table_data = []
    for c in sorted(df_so["country"].dropna().unique()):
        sub = df_so[df_so["country"] == c]
        elig = len(sub[sub["ref_extension_garantie"].str.upper() == "YES"])
        act = len(sub[sub["statut_activation"] == "Activee"])
        rate = (act / elig * 100) if elig > 0 else 0
        table_data.append({"Pays": c, "Sell-out": len(sub), "Eligible": elig,
                          "Activations": act, "Taux": f"{rate:.1f}%"})

    tdf = pd.DataFrame(table_data).sort_values("Sell-out", ascending=False)
    st.dataframe(tdf, use_container_width=True, hide_index=True)
