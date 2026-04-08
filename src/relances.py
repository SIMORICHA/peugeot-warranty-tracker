"""
Page Relances - Clients eligibles non actives
Email adapte par langue/pays
"""
import streamlit as st
import pandas as pd
import io
from datetime import datetime, timedelta
from database import get_dashboard_data

# Templates email par pays
EMAIL_TEMPLATES = {
    "FR": {
        "lang": "Francais",
        "subject": "Peugeot Motocycles - Activez votre extension de garantie gratuite !",
        "body": """Bonjour {NOM},

Vous avez fait l'acquisition de votre {MODELE} le {DATE_ACHAT} aupres de {DEALER}.

Saviez-vous que vous beneficiez d'une extension de garantie GRATUITE de 4 ans ?

Pour en profiter, il vous suffit d'activer votre extension de garantie en ligne :
https://www.peugeot-motocycles.com/extension-garantie

Cette demarche ne prend que quelques minutes et vous garantit une couverture etendue pour votre vehicule.

N'hesitez pas a contacter votre concessionnaire {DEALER} pour toute question.

Cordialement,
L'equipe Peugeot Motocycles""",
    },
    "DE": {
        "lang": "Deutsch",
        "subject": "Peugeot Motocycles - Aktivieren Sie Ihre kostenlose Garantieverlaengerung!",
        "body": """Sehr geehrte/r {NOM},

Sie haben Ihr {MODELE} am {DATE_ACHAT} bei {DEALER} erworben.

Wussten Sie, dass Sie eine KOSTENLOSE 4-Jahres-Garantieverlaengerung erhalten?

Aktivieren Sie diese jetzt online:
https://www.peugeot-motocycles.com/extension-garantie

Die Aktivierung dauert nur wenige Minuten und bietet Ihnen erweiterten Schutz fuer Ihr Fahrzeug.

Bei Fragen wenden Sie sich bitte an Ihren Haendler {DEALER}.

Mit freundlichen Gruessen,
Ihr Peugeot Motocycles Team""",
    },
    "IT": {
        "lang": "Italiano",
        "subject": "Peugeot Motocycles - Attiva la tua estensione di garanzia gratuita!",
        "body": """Gentile {NOM},

Ha acquistato il suo {MODELE} il {DATE_ACHAT} presso {DEALER}.

Sapeva che ha diritto a un'estensione di garanzia GRATUITA di 4 anni?

Per attivarla, visiti il nostro sito:
https://www.peugeot-motocycles.com/extension-garantie

L'attivazione richiede solo pochi minuti e le garantisce una copertura estesa per il suo veicolo.

Per qualsiasi domanda, contatti il suo concessionario {DEALER}.

Cordiali saluti,
Il team Peugeot Motocycles""",
    },
    "ES": {
        "lang": "Espanol",
        "subject": "Peugeot Motocycles - Active su extension de garantia gratuita!",
        "body": """Estimado/a {NOM},

Usted adquirio su {MODELE} el {DATE_ACHAT} en {DEALER}.

Sabia que tiene derecho a una extension de garantia GRATUITA de 4 anos?

Para activarla, visite nuestro sitio web:
https://www.peugeot-motocycles.com/extension-garantie

La activacion solo tarda unos minutos y le garantiza una cobertura ampliada para su vehiculo.

Para cualquier consulta, contacte con su concesionario {DEALER}.

Atentamente,
El equipo Peugeot Motocycles""",
    },
    "AT": {
        "lang": "Deutsch (AT)",
        "subject": "Peugeot Motocycles - Aktivieren Sie Ihre kostenlose Garantieverlaengerung!",
        "body": """Sehr geehrte/r {NOM},

Sie haben Ihr {MODELE} am {DATE_ACHAT} bei {DEALER} erworben.

Wussten Sie, dass Sie eine KOSTENLOSE 4-Jahres-Garantieverlaengerung erhalten?

Aktivieren Sie diese jetzt online:
https://www.peugeot-motocycles.com/extension-garantie

Die Aktivierung dauert nur wenige Minuten und bietet Ihnen erweiterten Schutz fuer Ihr Fahrzeug.

Bei Fragen wenden Sie sich bitte an Ihren Haendler {DEALER}.

Mit freundlichen Gruessen,
Ihr Peugeot Motocycles Team""",
    },
    "DEFAULT": {
        "lang": "English",
        "subject": "Peugeot Motocycles - Activate your free warranty extension!",
        "body": """Dear {NOM},

You purchased your {MODELE} on {DATE_ACHAT} from {DEALER}.

Did you know you are entitled to a FREE 4-year warranty extension?

Activate it now online:
https://www.peugeot-motocycles.com/extension-garantie

It only takes a few minutes and provides extended coverage for your vehicle.

For any questions, please contact your dealer {DEALER}.

Best regards,
The Peugeot Motocycles Team""",
    },
}


def show():
    st.title("Relances - Clients a contacter")

    df = get_dashboard_data()

    if df.empty:
        st.warning("Aucune donnee. Importez d'abord vos sell-out.")
        return

    # ============================================================
    # FILTRES
    # ============================================================
    st.subheader("Parametres de filtrage")

    col1, col2, col3 = st.columns(3)
    with col1:
        delai_min = st.number_input("Delai minimum (jours depuis achat)", min_value=0, value=30, step=5)
    with col2:
        delai_max = st.number_input("Delai maximum (jours)", min_value=0, value=90, step=5,
                                     help="0 = pas de limite max")
    with col3:
        countries = st.multiselect("Pays", sorted(df["country"].dropna().unique()),
                                   default=["FR", "DE", "IT", "AT", "ES"])

    # Filtrage
    df_elig = df[
        (df["ref_extension_garantie"].str.upper() == "YES") &
        (df["statut_activation"] == "Non activee")
    ].copy()

    if countries:
        df_elig = df_elig[df_elig["country"].isin(countries)]

    df_elig["registration_date_dt"] = pd.to_datetime(df_elig["registration_date"], errors="coerce")
    df_elig = df_elig.dropna(subset=["registration_date_dt"])
    df_elig["jours_depuis_achat"] = (pd.Timestamp.now() - df_elig["registration_date_dt"]).dt.days

    df_elig = df_elig[df_elig["jours_depuis_achat"] >= delai_min]
    if delai_max > 0:
        df_elig = df_elig[df_elig["jours_depuis_achat"] <= delai_max]
    df_elig = df_elig[df_elig["registration_date"] >= "2026-01-01"]

    # KPIs
    st.markdown("---")
    total_relance = len(df_elig)
    with_email = len(df_elig[df_elig["customer_email"].str.contains("@", na=False)])

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Clients a relancer", f"{total_relance:,}")
    col2.metric("Avec email", f"{with_email:,}")
    col3.metric("Dealers concernes", f"{df_elig['dealer_name'].nunique():,}")
    col4.metric("Pays", f"{df_elig['country'].nunique()}")

    st.markdown("---")

    # ============================================================
    # TABS
    # ============================================================
    tab1, tab2, tab3, tab4 = st.tabs(["Liste Clients", "Par Concessionnaire", "Generer Emails", "Templates"])

    with tab1:
        st.subheader(f"Clients a relancer ({total_relance})")

        if not df_elig.empty:
            display_cols = ["vin", "ref_modele", "customer_name", "customer_email",
                          "customer_phone", "dealer_name", "country",
                          "registration_date", "jours_depuis_achat"]
            df_display = df_elig[display_cols].copy()
            df_display.columns = ["VIN", "Modele", "Client", "Email", "Telephone",
                                "Dealer", "Pays", "Date Achat", "Jours"]
            df_display = df_display.sort_values("Jours", ascending=False)

            search = st.text_input("Rechercher", key="search_client")
            if search:
                mask = df_display.apply(lambda r: r.astype(str).str.contains(search, case=False).any(), axis=1)
                df_display = df_display[mask]

            st.dataframe(df_display, use_container_width=True, hide_index=True, height=500)

            col_e1, col_e2 = st.columns(2)
            with col_e1:
                buffer = io.BytesIO()
                df_display.to_excel(buffer, index=False, engine="xlsxwriter")
                st.download_button("Exporter Excel", buffer.getvalue(),
                    "relance_clients.xlsx", "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
            with col_e2:
                csv = df_display.to_csv(index=False).encode("utf-8")
                st.download_button("Exporter CSV", csv, "relance_clients.csv", "text/csv")
        else:
            st.success("Aucun client a relancer !")

    with tab2:
        st.subheader("Vue par Concessionnaire")

        if not df_elig.empty:
            dealer_agg = df_elig.groupby(["dealer_name", "dealer_code", "country"]).agg(
                Nb_clients=("vin", "count"),
                Avec_email=("customer_email", lambda x: x.str.contains("@", na=False).sum()),
                Jours_moyen=("jours_depuis_achat", "mean"),
            ).reset_index()
            dealer_agg.columns = ["Dealer", "Code", "Pays", "Clients", "Avec email", "Jours moyen"]
            dealer_agg["Jours moyen"] = dealer_agg["Jours moyen"].round(0).astype(int)
            dealer_agg = dealer_agg.sort_values("Clients", ascending=False)

            st.dataframe(dealer_agg, use_container_width=True, hide_index=True, height=400)

            st.markdown("---")
            selected_dealer = st.selectbox("Detail concessionnaire", dealer_agg["Dealer"].tolist())
            if selected_dealer:
                df_dealer = df_elig[df_elig["dealer_name"] == selected_dealer]
                st.markdown(f"**{selected_dealer}** - {len(df_dealer)} clients")
                detail = df_dealer[["vin", "ref_modele", "customer_name", "customer_email", "country", "registration_date", "jours_depuis_achat"]].copy()
                detail.columns = ["VIN", "Modele", "Client", "Email", "Pays", "Date Achat", "Jours"]
                st.dataframe(detail, use_container_width=True, hide_index=True)
        else:
            st.success("Aucun concessionnaire a relancer !")

    # ============================================================
    # TAB 3: GENERER EMAILS
    # ============================================================
    with tab3:
        st.subheader("Generer les emails de relance")
        st.caption("Les emails sont adaptes automatiquement dans la langue du pays du client.")

        if df_elig.empty:
            st.info("Aucun client a relancer.")
        else:
            # Filtrer ceux avec email valide
            df_email = df_elig[df_elig["customer_email"].str.contains("@", na=False)].copy()
            invalid_emails = ["ohneemail@kunde.de", "noemail@client.fr", "test@test.com"]
            df_email = df_email[~df_email["customer_email"].str.lower().isin(invalid_emails)]

            st.info(f"{len(df_email)} clients avec email valide")

            # Repartition par langue
            lang_count = {}
            for _, row in df_email.iterrows():
                c = row.get("country", "")
                tmpl = EMAIL_TEMPLATES.get(c, EMAIL_TEMPLATES["DEFAULT"])
                lang = tmpl["lang"]
                lang_count[lang] = lang_count.get(lang, 0) + 1

            if lang_count:
                st.markdown("**Repartition par langue :**")
                for lang, count in sorted(lang_count.items(), key=lambda x: -x[1]):
                    st.markdown(f"- {lang} : {count} emails")

            st.markdown("---")

            # Preview
            st.subheader("Preview d'un email")
            preview_country = st.selectbox("Pays pour preview", list(EMAIL_TEMPLATES.keys()), key="preview_lang")
            tmpl = EMAIL_TEMPLATES[preview_country]

            preview = tmpl["body"].replace("{NOM}", "Jean Dupont").replace("{MODELE}", "Pulsion EVO") \
                .replace("{DATE_ACHAT}", "15/02/2026").replace("{DEALER}", "Moto Store Paris")

            st.markdown(f"**Objet :** {tmpl['subject']}")
            st.markdown(f"**Langue :** {tmpl['lang']}")
            st.text_area("Corps du mail", preview, height=300, key="preview_body", disabled=True)

            # Generer le fichier
            st.markdown("---")
            if st.button("Generer tous les emails", type="primary", key="btn_gen_emails"):
                emails = []
                for _, row in df_email.iterrows():
                    country = row.get("country", "")
                    tmpl = EMAIL_TEMPLATES.get(country, EMAIL_TEMPLATES["DEFAULT"])
                    nom = row.get("customer_name", "") or ""
                    modele = row.get("ref_modele", "") or ""
                    date_achat = str(row.get("registration_date", ""))[:10]
                    dealer = row.get("dealer_name", "") or ""
                    email_addr = row.get("customer_email", "")

                    body = tmpl["body"].replace("{NOM}", nom).replace("{MODELE}", modele) \
                        .replace("{DATE_ACHAT}", date_achat).replace("{DEALER}", dealer)

                    emails.append({
                        "To": email_addr,
                        "Subject": tmpl["subject"],
                        "Language": tmpl["lang"],
                        "Country": country,
                        "Customer": nom,
                        "Model": modele,
                        "Dealer": dealer,
                        "Body": body,
                        "VIN": row.get("vin", ""),
                    })

                df_emails = pd.DataFrame(emails)

                st.success(f"{len(df_emails)} emails generes !")
                st.dataframe(df_emails[["To", "Subject", "Language", "Customer", "Model"]],
                           use_container_width=True, hide_index=True, height=300)

                # Export
                col1, col2 = st.columns(2)
                with col1:
                    buffer = io.BytesIO()
                    df_emails.to_excel(buffer, index=False, engine="xlsxwriter")
                    st.download_button("Telecharger Excel (tous les emails)",
                        buffer.getvalue(), "relance_emails.xlsx",
                        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
                with col2:
                    # Export CSV pour import Mailchimp/Outlook
                    csv = df_emails[["To", "Subject", "Body"]].to_csv(index=False).encode("utf-8")
                    st.download_button("Telecharger CSV (import Outlook/Mailchimp)",
                        csv, "relance_emails.csv", "text/csv")

    # ============================================================
    # TAB 4: TEMPLATES
    # ============================================================
    with tab4:
        st.subheader("Templates email par langue")
        st.caption("Consultez et personnalisez les templates pour chaque pays. Les placeholders {NOM}, {MODELE}, {DATE_ACHAT}, {DEALER} sont remplaces automatiquement.")

        for country_code, tmpl in EMAIL_TEMPLATES.items():
            with st.expander(f"{country_code} - {tmpl['lang']}"):
                st.markdown(f"**Objet :** {tmpl['subject']}")
                st.text_area(f"Corps ({country_code})", tmpl["body"], height=250,
                           key=f"tmpl_{country_code}", disabled=True)
