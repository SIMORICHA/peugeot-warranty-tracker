"""
database.py - Gestion de la base de donnees SQLite
Peugeot Motocycles - Warranty Extension Tracker

Colonnes sell-out (EXPORT SELL OUT):
  [0] VIN Number         [1] Material code      [2] Designation
  [3] Vehicle Type       [4] Vehicle Family     [5] Smartkey number
  [6] Engine number      [7] Battery number     [8] ABS Number
  [9] Manufacturing date [10] Shipping date     [11] Importer code
  [12] Dealer code       [13] Dealer name       [14] Country
  [15] Registration date [16] Warranty end date  [17] Civility
  [18] Customer name     [19] Customer email    [20] Customer address
  [21] Customer city     [22] Customer zip      [23] Customer country code
  [24] Customer phone    [25] Customer birth yr [26] Customer mobile
  [27] Technical consent [28] Commercial consent

Colonnes VIN reference:
  [0] VIN root  [1] Modele  [2] Type vehicle  [3] Description
  [4] Usine     [5] Nom Onglet  [6] Euro norm  [7] Sell In
  [8] Sell Out  [9] Nouveau nom  [10] Marque  [11] Extension Garantie
"""
import sqlite3
import os
import pandas as pd

DB_PATH = os.path.join(os.path.dirname(__file__), "data", "warranty.db")


def get_connection():
    conn = sqlite3.connect(DB_PATH, detect_types=sqlite3.PARSE_DECLTYPES)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    conn = get_connection()
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS vin_reference (
            vin_root TEXT PRIMARY KEY,
            modele TEXT,
            type_vehicle TEXT,
            description TEXT,
            usine TEXT,
            nom_onglet TEXT,
            euro_norm TEXT,
            sell_in INTEGER DEFAULT 0,
            sell_out_ref INTEGER DEFAULT 0,
            nouveau_nom TEXT,
            marque TEXT,
            extension_garantie TEXT DEFAULT 'No'
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS sell_out (
            vin TEXT PRIMARY KEY,
            material_code TEXT,
            designation TEXT,
            vehicle_type TEXT,
            vehicle_family TEXT,
            smartkey_number TEXT,
            engine_number TEXT,
            battery_number TEXT,
            abs_number TEXT,
            manufacturing_date TEXT,
            shipping_date TEXT,
            importer_code TEXT,
            dealer_code TEXT,
            dealer_name TEXT,
            country TEXT,
            registration_date TEXT,
            warranty_end_date TEXT,
            civility TEXT,
            customer_name TEXT,
            customer_email TEXT,
            customer_address TEXT,
            customer_city TEXT,
            customer_zip TEXT,
            customer_country_code TEXT,
            customer_phone TEXT,
            customer_birth_year TEXT,
            customer_mobile TEXT,
            technical_consent TEXT,
            commercial_consent TEXT,
            -- Enrichissement VIN reference
            ref_modele TEXT,
            ref_type_vehicle TEXT,
            ref_usine TEXT,
            ref_euro_norm TEXT,
            ref_nom_onglet TEXT,
            ref_extension_garantie TEXT,
            -- Meta
            import_date TEXT DEFAULT (date('now')),
            import_batch TEXT
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS activations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            vin TEXT,
            activation_date TEXT,
            vehicle_type_declared TEXT,
            customer_name TEXT,
            customer_address TEXT,
            customer_email TEXT,
            customer_phone TEXT,
            country TEXT,
            -- Diagnostic auto (rempli a l'import)
            ok_extension TEXT,
            comments TEXT,
            call_to_action TEXT,
            responsable TEXT,
            -- Infos croisees sell-out
            so_found TEXT DEFAULT 'No',
            so_sell_out_declared TEXT DEFAULT '',
            so_registration_date TEXT,
            so_importer_code TEXT,
            so_dealer_code TEXT,
            so_dealer_name TEXT,
            so_country TEXT,
            ref_extension_garantie TEXT,
            -- Meta
            source_file TEXT,
            import_date TEXT DEFAULT (date('now')),
            -- Champ libre pour notes manuelles
            notes_manuelles TEXT DEFAULT '',
            -- Suivi traitement
            traite TEXT DEFAULT 'Non'
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS sell_in (
            vin TEXT PRIMARY KEY,
            material_code TEXT,
            designation TEXT,
            vehicle_type TEXT,
            manufacturing_date TEXT,
            shipping_date TEXT,
            importer_code TEXT,
            dealer_code TEXT,
            dealer_name TEXT,
            country TEXT,
            registration_date TEXT,
            customer_city TEXT,
            customer_zip TEXT,
            customer_country_code TEXT
        )
    """)

    c.execute("CREATE INDEX IF NOT EXISTS idx_si_vin ON sell_in(vin)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_si_country ON sell_in(country)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_so_country ON sell_out(country)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_so_ext ON sell_out(ref_extension_garantie)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_so_reg ON sell_out(registration_date)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_so_dealer ON sell_out(dealer_name)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_act_vin ON activations(vin)")
    c.execute("CREATE INDEX IF NOT EXISTS idx_act_country ON activations(country)")

    conn.commit()
    conn.close()


# ============================================================
# IMPORT VIN REFERENCE
# ============================================================
def import_vin_reference(df: pd.DataFrame) -> dict:
    conn = get_connection()
    added = 0
    updated = 0

    for _, row in df.iterrows():
        vin_root = str(row.iloc[0]).strip()
        if not vin_root or len(vin_root) < 3:
            continue

        data = (
            vin_root,
            _clean(row, 1), _clean(row, 2), _clean(row, 3),
            _clean(row, 4), _clean(row, 5), _clean(row, 6),
            _int(row, 7), _int(row, 8),
            _clean(row, 9), _clean(row, 10),
            _clean(row, 11) or "No",
        )

        existing = conn.execute("SELECT vin_root FROM vin_reference WHERE vin_root=?", (vin_root,)).fetchone()

        if existing:
            conn.execute("""
                UPDATE vin_reference SET modele=?, type_vehicle=?, description=?,
                usine=?, nom_onglet=?, euro_norm=?, sell_in=?, sell_out_ref=?,
                nouveau_nom=?, marque=?, extension_garantie=?
                WHERE vin_root=?
            """, data[1:] + (vin_root,))
            updated += 1
        else:
            conn.execute("""
                INSERT INTO vin_reference VALUES (?,?,?,?,?,?,?,?,?,?,?,?)
            """, data)
            added += 1

    conn.commit()
    conn.close()
    return {"added": added, "updated": updated}


# ============================================================
# IMPORT SELL OUT
# ============================================================
def import_sell_out(df: pd.DataFrame, batch_name: str = "") -> dict:
    """
    Importe un fichier sell-out.
    Mapping colonnes:
      0=VIN, 1=Material, 2=Designation, 3=VehicleType, 4=VehicleFamily,
      5=Smartkey, 6=Engine, 7=Battery, 8=ABS, 9=ManufDate, 10=ShipDate,
      11=ImporterCode, 12=DealerCode, 13=DealerName, 14=Country,
      15=RegistrationDate, 16=WarrantyEnd, 17=Civility, 18=CustomerName,
      19=CustomerEmail, 20=CustomerAddress, 21=CustomerCity, 22=CustomerZip,
      23=CustomerCountryCode, 24=CustomerPhone, 25=CustomerBirthYear,
      26=CustomerMobile, 27=TechnicalConsent, 28=CommercialConsent
    """
    conn = get_connection()
    added = 0
    duplicates = 0
    blanks = 0

    # Charger VIN reference pour enrichissement
    vin_map = {}
    for r in conn.execute("""
        SELECT vin_root, modele, type_vehicle, usine, euro_norm, nom_onglet, extension_garantie
        FROM vin_reference
    """).fetchall():
        vin_map[r[0].upper()] = {
            "ref_modele": r[1], "ref_type_vehicle": r[2],
            "ref_usine": r[3], "ref_euro_norm": r[4],
            "ref_nom_onglet": r[5], "ref_extension_garantie": r[6],
        }

    for _, row in df.iterrows():
        vin = _clean(row, 0)
        if not vin or len(vin) < 5:
            blanks += 1
            continue

        if conn.execute("SELECT 1 FROM sell_out WHERE vin=?", (vin,)).fetchone():
            duplicates += 1
            continue

        # Enrichissement
        vin_root = vin[:9].upper()
        ref = vin_map.get(vin_root, {})

        conn.execute("""
            INSERT INTO sell_out (
                vin, material_code, designation, vehicle_type, vehicle_family,
                smartkey_number, engine_number, battery_number, abs_number,
                manufacturing_date, shipping_date, importer_code,
                dealer_code, dealer_name, country,
                registration_date, warranty_end_date,
                civility, customer_name, customer_email,
                customer_address, customer_city, customer_zip,
                customer_country_code, customer_phone,
                customer_birth_year, customer_mobile,
                technical_consent, commercial_consent,
                ref_modele, ref_type_vehicle, ref_usine,
                ref_euro_norm, ref_nom_onglet, ref_extension_garantie,
                import_batch
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            vin,
            _clean(row, 1), _clean(row, 2), _clean(row, 3), _clean(row, 4),
            _clean(row, 5), _clean(row, 6), _clean(row, 7), _clean(row, 8),
            _clean_date(row, 9), _clean_date(row, 10), _clean(row, 11),
            _clean(row, 12), _clean(row, 13), _clean(row, 14),
            _clean_date(row, 15), _clean_date(row, 16),
            _clean(row, 17), _clean(row, 18), _clean(row, 19),
            _clean(row, 20), _clean(row, 21), _clean(row, 22),
            _clean(row, 23), _clean(row, 24),
            _clean(row, 25), _clean(row, 26),
            _clean(row, 27), _clean(row, 28),
            ref.get("ref_modele", ""),
            ref.get("ref_type_vehicle", ""),
            ref.get("ref_usine", ""),
            ref.get("ref_euro_norm", ""),
            ref.get("ref_nom_onglet", ""),
            ref.get("ref_extension_garantie", ""),
            batch_name,
        ))
        added += 1

    conn.commit()
    conn.close()
    return {"added": added, "duplicates": duplicates, "blanks": blanks}


# ============================================================
# IMPORT SELL-IN
# ============================================================
# Colonnes: [0]=VIN, [2]=Designation, [3]=VehicleType,
#   [10]=ShippingDate, [11]=ImporterCode, [12]=DealerCode, [13]=DealerName, [14]=Country

def import_sell_in(df: pd.DataFrame) -> dict:
    """Importe le fichier sell-in. Colonnes A=VIN, L=Importer, M=DealerCode, N=DealerName."""
    conn = get_connection()
    added = 0
    duplicates = 0
    blanks = 0

    for _, row in df.iterrows():
        vin = _clean(row, 0)
        if not vin or len(vin) < 5:
            blanks += 1
            continue

        if conn.execute("SELECT 1 FROM sell_in WHERE vin=?", (vin,)).fetchone():
            duplicates += 1
            continue

        conn.execute("""
            INSERT INTO sell_in (vin, material_code, designation, vehicle_type,
            manufacturing_date, shipping_date, importer_code, dealer_code,
            dealer_name, country, registration_date,
            customer_city, customer_zip, customer_country_code)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            vin, _clean(row, 1), _clean(row, 2), _clean(row, 3),
            _clean_date(row, 9), _clean_date(row, 10), _clean(row, 11),
            _clean(row, 12), _clean(row, 13), _clean(row, 14),
            _clean_date(row, 15), _clean(row, 21), _clean(row, 22),
            _clean(row, 23),
        ))
        added += 1

    conn.commit()
    conn.close()
    return {"added": added, "duplicates": duplicates, "blanks": blanks}


def enrich_activations_from_sell_in() -> dict:
    """Pour les activations avec sell-out non declare, cherche le VIN dans sell-in
    et pre-remplit importer_code, dealer_code, dealer_name."""
    conn = get_connection()

    # Activations sans sell-out declare et sans dealer rempli
    acts = conn.execute("""
        SELECT a.id, a.vin
        FROM activations a
        WHERE (a.so_found = 'No' OR a.so_sell_out_declared = 'No' OR a.so_sell_out_declared = '')
        AND (a.so_dealer_name IS NULL OR a.so_dealer_name = '')
    """).fetchall()

    enriched = 0
    for act_id, vin in acts:
        si = conn.execute("""
            SELECT importer_code, dealer_code, dealer_name, country, shipping_date
            FROM sell_in WHERE vin=?
        """, (vin,)).fetchone()

        if si:
            conn.execute("""
                UPDATE activations SET
                    so_importer_code=?, so_dealer_code=?, so_dealer_name=?,
                    so_country=?
                WHERE id=?
            """, (si[0] or "", si[1] or "", si[2] or "", si[3] or "", act_id))
            enriched += 1

    conn.commit()
    conn.close()
    return {"activations_checked": len(acts), "enriched": enriched}


def get_sell_in_stats() -> dict:
    conn = get_connection()
    c = conn.cursor()
    total = c.execute("SELECT COUNT(*) FROM sell_in").fetchone()[0]
    conn.close()
    return {"total_sell_in": total}


# ============================================================
# IMPORT ACTIVATIONS (format Jotform)
# ============================================================
# Colonnes Jotform:
#   [0] Submission Date      [1] Type vehicule (125cc o +, etc.)
#   [2] VIN                  [3] Nom client
#   [4] Adresse              [5] Email
#   [6] Telephone            [7-10] Conditions legales

def import_activations_jotform(df: pd.DataFrame, source_file: str = "") -> dict:
    """Importe un fichier Jotform d'activations avec diagnostic automatique."""
    conn = get_connection()
    added = 0
    duplicates = 0
    blanks = 0

    # Deduire le pays du nom de fichier (ex: ES_-_ACTIVER...)
    country = ""
    if source_file:
        prefix = source_file.split("_")[0].upper().strip()
        if len(prefix) == 2:
            country = prefix

    # Charger les sell-out pour le croisement
    sell_out_map = {}
    for r in conn.execute("""
        SELECT vin, registration_date, dealer_name, dealer_code, country,
               ref_extension_garantie, importer_code
        FROM sell_out
    """).fetchall():
        sell_out_map[r[0].upper()] = {
            "registration_date": r[1],
            "dealer_name": r[2],
            "dealer_code": r[3],
            "country": r[4],
            "ref_extension_garantie": r[5],
            "importer_code": r[6],
        }

    for _, row in df.iterrows():
        # Colonne 2 = VIN
        vin = _clean(row, 2).upper()
        if not vin or len(vin) < 5:
            blanks += 1
            continue

        # Colonne 0 = Submission Date
        act_date = _parse_jotform_date(_clean(row, 0))

        # Dedoublonnage
        if conn.execute(
            "SELECT 1 FROM activations WHERE UPPER(vin)=? AND activation_date=?",
            (vin, act_date)
        ).fetchone():
            duplicates += 1
            continue

        # Donnees client
        vehicle_type_decl = _clean(row, 1)
        customer_name = _clean(row, 3)
        customer_address = _clean(row, 4)
        customer_email = _clean(row, 5)
        customer_phone = _clean(row, 6)

        # ======= DIAGNOSTIC AUTOMATIQUE =======
        so = sell_out_map.get(vin, None)

        if so is None:
            # VIN non trouve dans sell-out
            ok_ext = "No"
            comments = "VIN non reconnu, erreur VIN"
            call_to_action = "Contacter le client pour s'assurer du bon VIN de son vehicule"
            responsable = "Service client"
            so_found = "No"
            so_sell_out_declared = "No"
            so_reg_date = ""
            so_importer_code = ""
            so_dealer_code = ""
            so_dealer = ""
            so_country = ""
            ref_ext = ""
        else:
            so_found = "Yes"
            so_reg_date = so["registration_date"] or ""
            so_importer_code = so["importer_code"] or ""
            so_dealer = so["dealer_name"] or ""
            so_dealer_code = so["dealer_code"] or ""
            so_country = so["country"] or ""
            ref_ext = so["ref_extension_garantie"] or ""
            so_sell_out_declared = "Yes" if so_reg_date else "No"

            if ref_ext.upper() != "YES":
                # Vehicule non eligible
                ok_ext = "No"
                comments = "Vehicle not eligible"
                call_to_action = "Contacter le client pour l'informer que son vehicule n'est pas eligible."
                responsable = "Service client"
            elif not so_reg_date or so_reg_date.strip() == "":
                # Pas de date de vente = on ne sait pas
                ok_ext = "??"
                comments = "Undeclared sell-out"
                call_to_action = "Prendre contact avec le concessionnaire pour declarer le sell-out"
                responsable = "Commerce"
            elif so_reg_date < "2026-01-01":
                # Date de vente avant 2026
                ok_ext = "No"
                comments = "Sale date before 2026"
                call_to_action = "Prendre contact avec le client pour l'informer que son vehicule n'est pas eligible, parce que l'achat a ete realise avant la date de l'offre."
                responsable = "Service client"
            else:
                # Tout est OK - eligible, pas de raison, pas d'action
                ok_ext = "Yes"
                comments = ""
                call_to_action = ""
                responsable = ""

        # Auto-traite si eligible sans action
        auto_traite = "Oui" if (ok_ext == "Yes" and call_to_action == "") else "Non"

        conn.execute("""
            INSERT INTO activations (
                vin, activation_date, vehicle_type_declared,
                customer_name, customer_address, customer_email, customer_phone,
                country, ok_extension, comments, call_to_action, responsable,
                so_found, so_sell_out_declared, so_registration_date,
                so_importer_code, so_dealer_code, so_dealer_name,
                so_country, ref_extension_garantie, source_file, traite
            ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
        """, (
            vin, act_date, vehicle_type_decl,
            customer_name, customer_address, customer_email, customer_phone,
            country, ok_ext, comments, call_to_action, responsable,
            so_found, so_sell_out_declared, so_reg_date,
            so_importer_code, so_dealer_code, so_dealer,
            so_country, ref_ext, source_file, auto_traite,
        ))
        added += 1

    conn.commit()
    conn.close()
    return {"added": added, "duplicates": duplicates, "blanks": blanks}


def _parse_jotform_date(s: str) -> str:
    """Parse 'Apr 8, 2026' or 'Feb 13, 2026' -> '2026-04-08'"""
    if not s:
        return ""
    try:
        dt = pd.to_datetime(s, format="mixed", dayfirst=False)
        return dt.strftime("%Y-%m-%d")
    except Exception:
        return s


def update_activation(act_id: int, ok_extension: str, comments: str,
                      call_to_action: str, responsable: str, notes: str):
    """Met a jour une activation manuellement."""
    conn = get_connection()
    conn.execute("""
        UPDATE activations SET ok_extension=?, comments=?, call_to_action=?,
        responsable=?, notes_manuelles=? WHERE id=?
    """, (ok_extension, comments, call_to_action, responsable, notes, act_id))
    conn.commit()
    conn.close()


def update_activation_full(act_id: int, ok_extension: str, comments: str,
                           call_to_action: str, responsable: str,
                           registration_date: str, importer_code: str,
                           dealer_code: str, dealer_name: str, notes: str,
                           traite: str = "Non"):
    """Met a jour une activation avec date vente/importer/dealer."""
    conn = get_connection()
    conn.execute("""
        UPDATE activations SET ok_extension=?, comments=?, call_to_action=?,
        responsable=?, so_registration_date=?, so_importer_code=?,
        so_dealer_code=?, so_dealer_name=?, notes_manuelles=?, traite=?
        WHERE id=?
    """, (ok_extension, comments, call_to_action, responsable,
          registration_date, importer_code, dealer_code, dealer_name,
          notes, traite, act_id))
    conn.commit()
    conn.close()


# ============================================================
# RESET DB
# ============================================================
def reset_sell_out():
    """Vide la table sell_out."""
    conn = get_connection()
    conn.execute("DELETE FROM sell_out")
    conn.commit()
    conn.close()


def reset_activations():
    conn = get_connection()
    conn.execute("DELETE FROM activations")
    conn.commit()
    conn.close()


def reset_all():
    conn = get_connection()
    conn.execute("DELETE FROM sell_out")
    conn.execute("DELETE FROM activations")
    conn.execute("DELETE FROM vin_reference")
    conn.commit()
    conn.close()


# ============================================================
# QUERIES
# ============================================================
def get_sell_out_df() -> pd.DataFrame:
    conn = get_connection()
    df = pd.read_sql_query("SELECT * FROM sell_out", conn)
    conn.close()
    return df


def get_activations_df() -> pd.DataFrame:
    conn = get_connection()
    df = pd.read_sql_query("SELECT * FROM activations", conn)
    conn.close()
    return df


def get_vin_reference_df() -> pd.DataFrame:
    conn = get_connection()
    df = pd.read_sql_query("SELECT * FROM vin_reference", conn)
    conn.close()
    return df


def get_dashboard_data() -> pd.DataFrame:
    """Sell-out enrichis avec statut activation."""
    conn = get_connection()
    df = pd.read_sql_query("""
        SELECT
            s.*,
            CASE WHEN a.vin IS NOT NULL AND UPPER(a.ok_extension) IN ('YES','OUI') THEN 'Activee'
                 WHEN a.vin IS NOT NULL AND UPPER(a.ok_extension) IN ('NO','NON') THEN 'Rejetee'
                 WHEN a.vin IS NOT NULL THEN 'En cours'
                 ELSE 'Non activee'
            END AS statut_activation,
            a.activation_date,
            a.ok_extension AS act_ok_extension,
            a.comments AS act_comments
        FROM sell_out s
        LEFT JOIN (
            SELECT vin, activation_date, ok_extension, comments,
                   ROW_NUMBER() OVER (PARTITION BY vin ORDER BY activation_date DESC) as rn
            FROM activations
        ) a ON s.vin = a.vin AND a.rn = 1
    """, conn)
    conn.close()
    return df


def get_stats() -> dict:
    conn = get_connection()
    c = conn.cursor()
    stats = {
        "total_sellout": c.execute("SELECT COUNT(*) FROM sell_out").fetchone()[0],
        "total_eligible": c.execute("SELECT COUNT(*) FROM sell_out WHERE UPPER(ref_extension_garantie) IN ('YES','OUI')").fetchone()[0],
        "total_activations": c.execute("SELECT COUNT(*) FROM activations").fetchone()[0],
        "total_activated_yes": c.execute("SELECT COUNT(*) FROM activations WHERE UPPER(ok_extension) IN ('YES','OUI')").fetchone()[0],
        "total_vin_ref": c.execute("SELECT COUNT(*) FROM vin_reference").fetchone()[0],
        "countries": [r[0] for r in c.execute("SELECT DISTINCT country FROM sell_out WHERE country IS NOT NULL AND country != '' ORDER BY country").fetchall()],
    }
    conn.close()
    return stats


# ============================================================
# HELPERS
# ============================================================
def _clean(row, idx):
    try:
        val = row.iloc[idx]
        if pd.isna(val):
            return ""
        return str(val).strip()
    except (IndexError, KeyError):
        return ""


def _int(row, idx):
    try:
        val = row.iloc[idx]
        if pd.isna(val):
            return 0
        return int(float(val))
    except (IndexError, KeyError, ValueError):
        return 0


def _clean_date(row, idx):
    try:
        val = row.iloc[idx]
        if pd.isna(val):
            return ""
        if hasattr(val, "strftime"):
            return val.strftime("%Y-%m-%d")
        s = str(val).strip()
        if len(s) > 10:
            s = s[:10]
        return s
    except (IndexError, KeyError):
        return ""
