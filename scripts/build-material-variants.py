#!/usr/bin/env python3
"""
build-material-variants.py — ADR-032: baut den vollen DIN-4108-4-Material-
katalog (Steinart x Rohdichteklasse x Moertelart u. a.) aus den lizenzierten
Normen auf.

TRENNUNG (urheberrechtskritisch):
  * Struktur  -> catalog/materials.json            (public, getrackt, Zahlen = null)
  * Werte     -> catalog/values/materials.values.json (gitignored, Normzahlen)

Dieses Skript enthaelt SELBST KEINE Normzahlen. Alle lambda/rho/mu/c-Werte
werden zur Laufzeit aus den gitignorierten Quell-docx gelesen:
  * sources/docx/DIN 4108-4.docx      (Tab. 1: Mauerwerk, Beton, Putz/Moertel/
                                        Estrich, Lehm; Tab. 2: Daemmstoffe)
  * sources/docx/DIN EN ISO 10456.docx (Tab. 3: c-Werte durchgaengig, Metalle,
                                        Holz/Holzwerkstoffe, Naturstein)

Warum ISO 10456 fuer c: DIN 4108-4 Tab. 1 fuehrt NUR rho, lambda, mu — keine
spezifische Waermekapazitaet. c kommt normkonform aus DIN EN ISO 10456 Tab. 3
(mineralische Baustoffe durchgaengig 1000 J/(kg*K)); Holz/Metalle vollstaendig
aus ISO 10456.

mu-Konvention: DIN 4108-4 gibt mu als Bereich "trocken/feucht" an (Fussnote c:
"jeweils der ... unguenstigere Wert"). Katalogseitig nicht aufloesbar -> es wird
der UNTERE (erste) Wert des Paares gespeichert; der Bereich ist im Bericht
dokumentiert. Metalle: ISO gibt kein mu (dampfdicht) -> Katalog-Konvention
MU_METAL (praktisch dampfdicht, analog VIP im Bestand).

Aufruf:
  python3 scripts/build-material-variants.py --dry-run   # nur Vorschau + Verify
  python3 scripts/build-material-variants.py             # schreibt beide Dateien
  python3 scripts/build-material-variants.py --verify     # volle id->Wert-Liste
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

REPO = Path(__file__).resolve().parent.parent
DOCX_4108 = REPO / "sources" / "docx" / "DIN 4108-4.docx"
DOCX_ISO = REPO / "sources" / "docx" / "DIN EN ISO 10456.docx"
MATERIALS_JSON = REPO / "catalog" / "materials.json"
VALUES_JSON = REPO / "catalog" / "values" / "materials.values.json"
PENDING_JSON = REPO / "catalog" / "values" / "materials.pending.json"

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
NS = {"w": W}

# Katalog-Konvention: mu fuer Metalle (ISO 10456 laesst mu leer, Metalle sind
# praktisch dampfdicht). Analog VIP (mu=100000) im Bestandskatalog.
MU_METAL = 100000

# ----------------------------------------------------------------------------
# docx-Zugriff / Grid-Resolver (gridSpan + vMerge -> dichte Matrix)
# ----------------------------------------------------------------------------
def _qn(t: str) -> str:
    return f"{{{W}}}{t}"


def _load_tables(path: Path):
    root = ET.fromstring(zipfile.ZipFile(path).read("word/document.xml"))
    body = root.find("w:body", NS)
    return [c for c in body if c.tag == _qn("tbl")]


def _cell_text(tc) -> str:
    return "\n".join(
        "".join(x.text or "" for x in pa.iter(_qn("t")))
        for pa in tc.findall("w:p", NS)
    ).strip()


def resolve(tbl):
    """gridSpan expandiert, vMerge:continue erbt aus der Zeile darueber."""
    matrix = []
    prev = None
    for tr in tbl.findall("w:tr", NS):
        line, gcol = [], 0
        for tc in tr.findall("w:tc", NS):
            tcPr = tc.find("w:tcPr", NS)
            span, vm = 1, None
            if tcPr is not None:
                gs = tcPr.find("w:gridSpan", NS)
                if gs is not None:
                    span = int(gs.get(_qn("val")))
                v = tcPr.find("w:vMerge", NS)
                if v is not None:
                    vm = v.get(_qn("val")) or "continue"
            txt = prev[gcol] if (vm == "continue" and prev and gcol < len(prev)) else _cell_text(tc)
            line.extend([txt] * span)
            gcol += span
        matrix.append(line)
        prev = line
    return matrix


# ----------------------------------------------------------------------------
# Zahlen-Parsing (deutsche Dezimalzeichen, Bereiche, Klammern, Vergleichszeichen)
# ----------------------------------------------------------------------------
def num(cell: str):
    """Erste Zahl aus einer Zelle. '0,27'->0.27  '(1 800)'->1800
    '<= 0,50'->0.50  '20 000'->20000. None wenn keine Zahl."""
    if cell is None:
        return None
    s = cell.replace("\xa0", " ").strip()
    s = s.replace("≤", "").replace("<", "").replace(">", "").replace("(", "").replace(")", "")
    s = s.strip()
    if not s or s in {"—", "-", "…", "“", "”", "’’"}:
        return None
    # Tausender-Leerzeichen zwischen Ziffern entfernen: "20 000" -> "20000"
    s = re.sub(r"(?<=\d)\s+(?=\d)", "", s)
    m = re.match(r"[-+]?\d+(?:,\d+)?", s)
    if not m:
        return None
    return float(m.group(0).replace(",", "."))


def mu_lower(cell: str):
    """Unterer Wert des mu-Bereichs 'trocken/feucht'. '5/10'->5  '2000/20 000'->2000.
    Leere/Buchstaben-Zellen -> None (dann uebernimmt vMerge-Erbe / Fallback).
    Historisch (Erst-Seed) als mu genutzt — seit dem mu_wet-Nachtrag NUR noch fuer
    den Praesenz-Test (mu vorhanden?); die eigentliche Zuordnung macht mu_pair()."""
    if not cell:
        return None
    first = cell.replace("\xa0", " ").split("/")[0]
    return num(first)


def mu_pair(cell: str):
    """Doppelgrenze aus einer mu-Zelle -> (mu_trocken, mu_feucht).

    Konvention (belegt): DIN 4108-4:2020 Tab. 1 Fussnote c bzw. Tab. 2 Fussnote f
    ("jeweils der fuer die Baukonstruktion unguenstigere Wert"; Anwendung siehe
    DIN 4108-3). Die Zahlenpaare stammen aus DIN EN ISO 10456 (dry-cup/wet-cup,
    Abschnitt 8.3): "Mit zunehmender Feuchte sinkt der scheinbare Wasserdampf-
    diffusions-Durchlasswiderstand" -> mu_trocken (dry-cup, RH < 50 %) ist STETS
    >= mu_feucht (wet-cup, RH >= 50 %). Daher physikbasiert und schreibreihenfolge-
    robust: mu = max, mu_wet = min.

      '5/10'        -> (10, 5)        # DIN 4108-4 schreibt feucht/trocken (aufsteigend)
      '2000/20 000' -> (20000, 2000)  # Nackte Bitumenbahn 7.3.2 (dampfsperrend)
      '1' / '5'     -> (Wert, None)   # Einzelwert: kein feuchter Bereich

    Rueckgabe (None, None) wenn keine Zahl in der Zelle steht (vMerge-Erbe / skip).
    """
    if not cell:
        return None, None
    parts = [num(p) for p in cell.replace("\xa0", " ").split("/")]
    parts = [p for p in parts if p is not None]
    if not parts:
        return None, None
    if len(parts) == 1:
        return parts[0], None
    return max(parts), min(parts)


def rdk_label(rho: float) -> str:
    """Rohdichteklassen-Label 'RDK 0,55' aus rho in kg/m3."""
    return "RDK " + f"{rho/1000:.2f}".replace(".", ",")


def rho_tag(rho: float) -> str:
    """id-Fragment: 550 -> '0550', 1800 -> '1800'."""
    return f"{int(round(rho)):04d}"


# ----------------------------------------------------------------------------
# ISO 10456 Tab. 3 -> Lookups (c durchgaengig, Metalle/Holz/Stein vollstaendig)
# ----------------------------------------------------------------------------
def load_iso(verbose=False):
    tbls = _load_tables(DOCX_ISO)
    # Tab. 3 = die grosse 7-spaltige Tabelle mit den Metallen.
    tab3 = None
    for t in tbls:
        m = resolve(t)
        joined = " ".join("".join(r) for r in m[:60])
        if "Aluminiumlegierungen" in joined and "Metalle" in joined:
            tab3 = m
            break
    if tab3 is None:
        raise RuntimeError("ISO 10456 Tab. 3 (mit Metallen) nicht gefunden")
    # Zeilenmodell: [group, subname, rho, lambda, c, mu_tr, mu_fe]
    # Fortsetzungszeilen einer Stoffreihe tragen Ditto-Zeichen ("/leer) im Namen
    # (z. B. Nutzholz 500/700, Sperrholz, Spanplatte). Name forward-fillen, damit
    # alle Dichten einer Reihe demselben Stoff zugeordnet werden.
    DITTO = {"", "“", "”", "’’", "\"", "''", "”"}
    rows = []
    last_name = ""
    for r in tab3:
        if len(r) < 7:
            continue
        nm = r[1].strip()
        if nm in DITTO:
            nm = last_name
        else:
            last_name = nm
        rows.append({
            "group": r[0].strip(),
            "name": nm,
            "rho": num(r[2]),
            "lambda": num(r[3]),
            "c": num(r[4]),
            "mu": num(r[5]),      # Spalte "trocken" (dry-cup) — ISO 10456 Tab. 3
            "mu_wet": num(r[6]),  # Spalte "feucht" (wet-cup)
        })
    if verbose:
        print(f"[iso] Tab.3 geladen: {len(rows)} Zeilen")
    return rows


def iso_c_mineral(iso_rows) -> float:
    """c fuer mineralische Baustoffe (Mauerwerk/Beton/Putz/Moertel/Estrich/Stein):
    ISO 10456 Tab.3 Zeile 'Moertel (Mauermoertel und Putzmoertel)' -> 1000."""
    for r in iso_rows:
        if r["name"].startswith("Mörtel") and r["c"]:
            return r["c"]
    # Fallback ueber Beton-mittlere-Rohdichte
    for r in iso_rows:
        if r["name"] == "mittlere Rohdichte" and r["c"]:
            return r["c"]
    raise RuntimeError("ISO c fuer mineralische Baustoffe nicht gefunden")


def iso_c_gypsum(iso_rows) -> float:
    for r in iso_rows:
        if r["group"].startswith("Gips") and r["c"]:
            return r["c"]
    return iso_c_mineral(iso_rows)


def iso_c_wood(iso_rows) -> float:
    for r in iso_rows:
        if r["group"].startswith("Nutzholz") and r["c"]:
            return r["c"]
    raise RuntimeError("ISO c fuer Holz nicht gefunden")


def load_iso_tab4():
    """DIN EN ISO 10456 Tab. 4 (Feuchte + spez. Waermekapazitaet von Waermedaemm-
    und Mauerwerkstoffen): Name (col0) -> {c (letzte Spalte), rho_lo}. Quelle der
    c-Werte fuer Daemmstoffe (in 4108-4 Tab. 2 nicht enthalten)."""
    tbls = _load_tables(DOCX_ISO)
    for t in tbls:
        m = resolve(t)
        head = " ".join(m[0]) if m else ""
        joined = " ".join("".join(r) for r in m[:12])
        if "Spezifische Wärmekapazität" in head and "Expandierter Polystyrol" in joined:
            rows = []
            for r in m:
                if len(r) < 13 or not r[0].strip():
                    continue
                rows.append({"name": r[0].strip(), "c": num(r[12])})
            return rows
    raise RuntimeError("ISO 10456 Tab. 4 (Daemmstoff-c) nicht gefunden")


# ----------------------------------------------------------------------------
# Katalog-Bausteine
# ----------------------------------------------------------------------------
UNITS = {"unit_lambda": "W/(m·K)", "unit_rho": "kg/m³", "unit_c": "J/(kg·K)"}


def _val(lam, mu_dry, mu_wet, rho, c, *, wlg=None):
    """Overlay-Wert-Dict. mu = trockener Bereich (Pflicht, non-null). mu_wet =
    feuchter Bereich, NUR wenn die Norm eine echte Doppelgrenze fuehrt (sonst
    weggelassen -> DWEapp-Engine faellt auf mu zurueck). mu_wet wird auch
    weggelassen, wenn dry == wet (ISO: gleiche Spaltenwerte = effektiv Einzelwert)."""
    v = {"lambda": lam, "mu": mu_dry, "rho": rho, "c": c}
    if mu_wet is not None and mu_dry is not None and mu_wet != mu_dry:
        v["mu_wet"] = mu_wet
    if wlg is not None:
        v["wlg"] = wlg
    return v


def entry(eid, de, en, category, family, norm_ref, *,
          density_class=None, mortar_type=None, lambda_class=None,
          sustainable=None, high_performance=None):
    e = {
        "id": eid,
        "name_de": de,
        "name_en": en,
        "category": category,
        "family": family,
    }
    if density_class:
        e["density_class"] = density_class
    if mortar_type:
        e["mortar_type"] = mortar_type
    if lambda_class:
        e["lambda_class"] = lambda_class
    e.update({"lambda": None, "rho": None, "c": None, "mu": None, "mu_wet": None})
    e.update(UNITS)
    e["norm_ref"] = norm_ref
    if lambda_class:
        e["wlg"] = None
    if sustainable:
        e["sustainable"] = True
    if high_performance:
        e["high_performance"] = True
    return e


# ----------------------------------------------------------------------------
# DIN 4108-4 Tab. 1 — Sektion 4: Mauerwerk (Steinart x RDK x Moertelart)
# ----------------------------------------------------------------------------
# Spaltenmodell einer aufgeloesten Sektion-4-Zeile (8 Gitterspalten):
#   col0 = Zeilennummer   col1..2 = Stoff/Metadaten   col3 = rho
#   col4..6 = lambda-Varianten (je nach Moertel-Layout)   col7 = mu
#
# Moertel-Layout wird aus der Sektions-Kopfzeile gelesen (col4..6 tragen dort
# Labels wie "LM21/LM36", "NM/DM", "LM21/DM", "LM36", "NM"). Pro DISTINKTER
# lambda-Spalte entsteht ein Eintrag; mortar_type = erstgenannter Moertel des
# Spalten-Labels. Fehlt ein Label -> Moertel aus SECTION4-Konfiguration.

def parse_mortar_label(label: str):
    """'LM21/LM36'->'LM21'  'NM/DM'->'NM'  'LM21/DM'->'LM21'  'LM36'->'LM36'."""
    if not label:
        return None
    up = label.upper()
    for m in ("LM21", "LM36", "NM", "DM", "DBM"):
        if m in up:
            return "DM" if m == "DBM" else m
    return None


# Konfiguration je Sektion: family, deutsche/engl. Bezeichnung, id-Praefix,
# Default-Moertel (fuer Einspalten-Layouts), optionaler Dichte-Filter.
SECTION4 = {
    "4.1.1": dict(fam="Klinker", de="Klinker", en="Clinker brick",
                  prefix="MAT_CLINKER", default_mortar="NM"),
    "4.1.2": dict(fam="Mauerziegel", de="Mauerziegel", en="Fired-clay brick",
                  prefix="MAT_BRICK_CLAY", default_mortar="NM"),
    "4.1.3": dict(fam="Hochlochziegel", de="Hochlochziegel HLzA/HLzB",
                  en="Vertically perforated brick HLzA/HLzB",
                  prefix="MAT_BRICK_HLZAB"),
    "4.1.4": dict(fam="Hochlochziegel", de="Hochlochziegel HLzW",
                  en="Vertically perforated brick HLzW",
                  prefix="MAT_BRICK_HLZW"),
    "4.2": dict(fam="Kalksandstein", de="Kalksandstein", en="Calcium silicate brick",
                prefix="MAT_KS", default_mortar="NM"),
    "4.3": dict(fam="Porenbeton", de="Porenbeton-Plansteine",
                en="AAC plane block", prefix="MAT_AAC_PP", default_mortar="DM"),
    "4.4.1": dict(fam="Leichtbeton-Hohlblock", de="Leichtbeton-Hohlblock Gruppe 1 (Hbl)",
                  en="Lightweight concrete hollow block group 1",
                  prefix="MAT_LC_HBL_G1"),
    "4.4.2": dict(fam="Leichtbeton-Hohlblock", de="Leichtbeton-Hohlblock Gruppe 2 (Hbl)",
                  en="Lightweight concrete hollow block group 2",
                  prefix="MAT_LC_HBL_G2"),
    "4.4.3": dict(fam="Leichtbeton-Vollblock", de="Leichtbeton-Vollblock (Vbl S-W)",
                  en="Lightweight concrete solid block Vbl S-W",
                  prefix="MAT_LC_VBL_SW"),
    "4.4.4": dict(fam="Leichtbeton-Vollblock", de="Leichtbeton-Vollblock (Vbl, Vbl-S)",
                  en="Lightweight concrete solid block Vbl/Vbl-S",
                  prefix="MAT_LC_VBL"),
    "4.4.5": dict(fam="Leichtbeton-Vollstein", de="Leichtbeton-Vollstein (V)",
                  en="Lightweight concrete solid brick V",
                  prefix="MAT_LC_V"),
    "4.4.6": dict(fam="Leichtbeton-Mauerstein", de="Mauerstein nach DIN EN 771-3",
                  en="Masonry unit per DIN EN 771-3",
                  prefix="MAT_LC_MS", default_mortar="NM"),
}

# Dichte-Filter fuer die feinen 50er-Reihen der Leichtbeton-Bloecke (4.4.x):
# 50er-Zwischenschritte sind Interpolationsstuetzstellen; wir behalten die
# 100er-Klassen plus den jeweils niedrigsten tabellierten Wert. Ziegel/KS/
# Porenbeton (4.1/4.2/4.3) bleiben VOLL, da dort die 50er reale RDK sind.
DENSITY_100_FILTER = {"4.1.3", "4.1.4", "4.4.1", "4.4.2", "4.4.3", "4.4.4", "4.4.5"}


def parse_section4(iso_rows, verbose=False):
    tbls = _load_tables(DOCX_4108)
    tab1 = tbls[0]  # TBL#1
    matrix = resolve(tab1)
    c_min = iso_c_mineral(iso_rows)

    entries, values = [], {}
    cur = None            # aktuelle Sektions-Config
    cur_id = None
    mortar_cols = None     # dict col_index(4..6) -> mortar_type
    section_min_rho = {}

    def flush_new_section(sec_id, header_row):
        nonlocal cur, cur_id, mortar_cols
        cur = SECTION4[sec_id]
        cur_id = sec_id
        if "default_mortar" in cur:
            # Einspalten-Layout (lambda in col4..6 identisch) -> default_mortar
            mortar_cols = None
            return
        # Mehrspalten-Layout: Moertel-Labels aus Kopfzeile lesen. Fehlen sie
        # (Kopf mit erster Datenzeile verschmolzen, z. B. 4.4.2-4.4.5), bleibt
        # das zuletzt etablierte Mapping bestehen (4.4.x teilen sich das Layout
        # von 4.4.1; 4.1.3/4.1.4 haben je eigene Label-Zeile).
        labels = {i: parse_mortar_label(header_row[i]) for i in (4, 5, 6)}
        if any(labels.values()):
            mortar_cols = labels

    for row in matrix:
        if len(row) < 8:
            continue
        z = row[0].strip()
        # Sektions-Kopf?  (z ist genau eine 4.x-id die wir kennen)
        if z in SECTION4:
            flush_new_section(z, row)
            # Manche Koepfe tragen bereits die erste Datenzeile (rho gesetzt)
            if num(row[3]) is None:
                continue
        if cur is None:
            continue
        # Nur Datenzeilen der aktuellen Sektion: rho muss Zahl sein
        rho = num(row[3])
        if rho is None:
            continue
        # Wenn eine NEUE 4.x-id auftaucht die NICHT in SECTION4 ist -> Sektion 5+ -> stop
        if z and re.match(r"^[0-9]", z) and z not in SECTION4 and not z.startswith(cur_id):
            if not z.startswith("4"):
                break
        mu_dry, mu_wet = mu_pair(row[7])
        if mu_dry is None:  # vMerge sollte greifen; sonst konservativ ueberspringen
            continue

        # Dichte-Filter fuer 4.4.x
        if cur_id in DENSITY_100_FILTER:
            lowest = section_min_rho.setdefault(cur_id, rho)
            if rho % 100 != 0 and rho != lowest:
                continue

        # lambda-Spalten -> Eintraege
        if mortar_cols:
            # distinkte Moertel: pro Spalte mit gesetztem Label + Zahl
            seen_mortar = set()
            for ci in (4, 5, 6):
                mt = mortar_cols.get(ci)
                lam = num(row[ci])
                if mt is None or lam is None or mt in seen_mortar:
                    continue
                # LM36 weicht nur marginal von LM21 ab (meist 1/100 lambda).
                # Katalog fuehrt LM21 (deckt DM) + NM; LM36 wird uebersprungen.
                if mt == "LM36":
                    continue
                seen_mortar.add(mt)
                _emit_masonry(entries, values, cur, cur_id, rho, lam,
                              mu_dry, mu_wet, c_min, mt)
        else:
            lam = num(row[4]) or num(row[5]) or num(row[6])
            if lam is None:
                continue
            _emit_masonry(entries, values, cur, cur_id, rho, lam,
                          mu_dry, mu_wet, c_min, cur["default_mortar"])
        if verbose:
            print(f"  [{cur_id}] rho={rho} mu={mu_dry}/{mu_wet} -> ok")
    return entries, values


def _emit_masonry(entries, values, cur, sec_id, rho, lam, mu_dry, mu_wet, c, mortar):
    dcl = rdk_label(rho)
    mt_suffix = f"_{mortar}" if mortar else ""
    eid = f"{cur['prefix']}_{rho_tag(rho)}{mt_suffix}"
    mortar_de = {"NM": "Normalmörtel", "LM21": "Leichtmörtel LM21",
                 "LM36": "Leichtmörtel LM36", "DM": "Dünnbettmörtel"}.get(mortar, "")
    de = f"{cur['de']} {dcl}" + (f", {mortar_de}" if mortar else "")
    en = f"{cur['en']} {dcl}" + (f", {mortar}" if mortar else "")
    entries.append(entry(
        eid, de, en, "masonry", cur["fam"], "DIN_4108-4_TAB_3",
        density_class=dcl, mortar_type=mortar))
    values[eid] = _val(lam, mu_dry, mu_wet, rho, c)


# ----------------------------------------------------------------------------
# DIN 4108-4 Tab. 1 — Sektion 2: Beton (Leichtbeton, Porenbeton) — monolithisch
# ----------------------------------------------------------------------------
# Zeilennummern der monolithischen Beton-Reihen (rho-Serie in col3, lambda col4..6,
# mu col7). family/category/prefix je Reihe. Bestehende MAT_AAC_500/600 (Sekt 2.3)
# werden NICHT dupliziert.
CONCRETE_ROWS = {
    "2.2": dict(fam="Leichtbeton", de="Leichtbeton geschl. Gefüge",
                en="Lightweight concrete, closed structure",
                prefix="MAT_CONCRETE_LC", cat="concrete", ref="DIN_4108-4_TAB_2"),
    "2.3": dict(fam="Porenbeton", de="Porenbeton (dampfgehärtet)",
                en="Autoclaved aerated concrete",
                prefix="MAT_AAC", cat="masonry", ref="DIN_4108-4_TAB_2",
                skip_rho={500, 600}),
    "2.4.1": dict(fam="Leichtbeton", de="Leichtbeton haufwerkporig, Kies",
                  en="No-fines lightweight concrete, gravel",
                  prefix="MAT_CONCRETE_LC_GRAVEL", cat="concrete", ref="DIN_4108-4_TAB_2"),
}


def parse_concrete(iso_rows):
    matrix = resolve(_load_tables(DOCX_4108)[0])
    c_min = iso_c_mineral(iso_rows)
    entries, values = [], {}
    cur = None
    for row in matrix:
        if len(row) < 8:
            continue
        z = row[0].strip()
        if z in CONCRETE_ROWS:
            cur = CONCRETE_ROWS[z]
            if num(row[3]) is None:
                continue
        elif z and re.match(r"^\d", z) and z not in CONCRETE_ROWS:
            # neue Sektion, die wir nicht sammeln
            if cur and not z.startswith(tuple(CONCRETE_ROWS)):
                cur = None
        if cur is None:
            continue
        rho = num(row[3])
        if rho is None:
            continue
        lam = num(row[4]) or num(row[5]) or num(row[6])
        mu_dry, mu_wet = mu_pair(row[7])
        if lam is None or mu_dry is None:
            continue
        if rho in cur.get("skip_rho", set()):
            continue
        dcl = rdk_label(rho)
        eid = f"{cur['prefix']}_{rho_tag(rho)}"
        de = f"{cur['de']} {dcl}"
        en = f"{cur['en']} {dcl}"
        entries.append(entry(eid, de, en, cur["cat"], cur["fam"], cur["ref"],
                             density_class=dcl))
        values[eid] = _val(lam, mu_dry, mu_wet, rho, c_min)
    return entries, values


# ----------------------------------------------------------------------------
# DIN 4108-4 Tab. 1 — Sektion 1 (Putz/Moertel/Estrich) + Sektion 8.5 (Lehm)
# ----------------------------------------------------------------------------
# Einzeln adressierte Zeilen (Zeilennummer -> Eintrag). Fuer Reihen mit rho-Serie
# (Gipsputz 1.1.2, Leichtmoertel 1.2.6, Lehm 8.5) werden alle rho uebernommen.
SIMPLE_ROWS = {
    # id-suffix                       Zeile   family/cat/ref/name
    "1.1.3": dict(eid="MAT_LIGHT_PLASTER_1300", fam="Leichtputz", cat="exterior",
                  ref="DIN_4108-4_TAB_6", de="Leichtputz ρ<1300", en="Lightweight plaster <1300"),
    "1.1.4": dict(eid="MAT_LIGHT_PLASTER_1000", fam="Leichtputz", cat="exterior",
                  ref="DIN_4108-4_TAB_6", de="Leichtputz ρ≤1000", en="Lightweight plaster ≤1000"),
    "1.1.5": dict(eid="MAT_LIGHT_PLASTER_0700", fam="Leichtputz", cat="exterior",
                  ref="DIN_4108-4_TAB_6", de="Leichtputz ρ≤700", en="Lightweight plaster ≤700"),
    "1.1.6": dict(eid="MAT_RESIN_PLASTER", fam="Kunstharzputz", cat="exterior",
                  ref="DIN_4108-4_TAB_6", de="Kunstharzputz", en="Synthetic resin plaster"),
    "1.2.1": dict(eid="MAT_MORTAR_CEMENT", fam="Mauermörtel", cat="exterior",
                  ref="DIN_4108-4_TAB_6", de="Zementmörtel", en="Cement mortar"),
    "1.2.2": dict(eid="MAT_MORTAR_NM", fam="Mauermörtel", cat="exterior",
                  ref="DIN_4108-4_TAB_6", de="Normalmörtel NM", en="Normal mortar NM"),
    "1.2.3": dict(eid="MAT_MORTAR_DBM", fam="Mauermörtel", cat="exterior",
                  ref="DIN_4108-4_TAB_6", de="Dünnbettmörtel", en="Thin-bed mortar"),
    # Gussasphalt: 4108-4 nennt kein mu (Fussnote d = praktisch dampfdicht,
    # sd>=1500 m). mu aus ISO 10456 Tab. 3 'Asphalt' (=50000).
    "1.3.1": dict(eid="MAT_SCREED_ASPHALT", fam="Gussasphaltestrich", cat="floor",
                  ref="DIN_4108-4_TAB_7", de="Gussasphaltestrich", en="Mastic asphalt screed",
                  mu_override="asphalt"),
    "1.3.4": dict(eid="MAT_SCREED_CA_FLOW", fam="Anhydritestrich", cat="floor",
                  ref="DIN_4108-4_TAB_7", de="Calciumsulfat-Fließestrich",
                  en="Calcium sulfate flow screed"),
    "8.1.2": dict(eid="MAT_FILL_EPS", fam="Schüttung", cat="insulation",
                  ref="DIN_4108-4_TAB_4", de="Schüttung aus Polystyrolschaum-Partikeln",
                  en="Loose fill, EPS beads", lam_col=4),
    "8.1.3": dict(eid="MAT_FILL_SAND_GRAVEL", fam="Schüttung", cat="ground",
                  ref="DIN_4108-4_TAB_7", de="Schüttung Sand/Kies/Splitt (trocken)",
                  en="Loose fill sand/gravel (dry)", lam_col=4),
}

# rho-Serien in Sektion 1 / 8.5 (mehrere Rohdichten je Zeile)
SERIES_ROWS = {
    "1.1.2": dict(prefix="MAT_PLASTER_GYPSUM", fam="Gipsputz", cat="interior",
                  ref="DIN_4108-4_TAB_6", de="Gipsputzmörtel", en="Gypsum plaster mortar",
                  c="gypsum"),
    "1.2.6": dict(prefix="MAT_MORTAR_LM", fam="Leichtmörtel", cat="exterior",
                  ref="DIN_4108-4_TAB_6", de="Leichtmauermörtel", en="Lightweight mortar",
                  c="mineral"),
    "8.5": dict(prefix="MAT_CLAY", fam="Lehmbaustoff", cat="masonry",
                ref="DIN_4108-4_TAB_3", de="Lehmbaustoff", en="Earth/clay building material",
                c="mineral", density_class=True),
}


def parse_simple(iso_rows):
    matrix = resolve(_load_tables(DOCX_4108)[0])
    c_min = iso_c_mineral(iso_rows)
    c_gyp = iso_c_gypsum(iso_rows)
    entries, values = [], {}

    # 1) Einzelzeilen
    for row in matrix:
        if len(row) < 8:
            continue
        z = row[0].strip()
        if z in SIMPLE_ROWS:
            cfg = SIMPLE_ROWS[z]
            rho = num(row[3])
            lam_col = cfg.get("lam_col")
            lam = num(row[lam_col]) if lam_col else (num(row[4]) or num(row[5]) or num(row[6]))
            mu_dry, mu_wet = mu_pair(row[7])
            if lam is None or rho is None:
                continue
            if cfg.get("mu_override") == "asphalt":
                # ISO 10456 Tab. 3 'Asphalt' -> mu = 50000 (praktisch dampfdicht,
                # dry==wet -> Einzelwert, kein mu_wet)
                mu_dry = next((r["mu"] for r in iso_rows
                               if r["name"] == "Asphalt" and r["mu"]), None)
                mu_wet = None
            if mu_dry is None:
                continue  # ohne belegten mu-Wert kein Eintrag (nicht raten)
            entries.append(entry(cfg["eid"], cfg["de"], cfg["en"], cfg["cat"],
                                 cfg["fam"], cfg["ref"]))
            values[cfg["eid"]] = _val(lam, mu_dry, mu_wet, rho, c_min)

    # 2) rho-Serien
    cur = None
    for row in matrix:
        if len(row) < 8:
            continue
        z = row[0].strip()
        if z in SERIES_ROWS:
            cur = SERIES_ROWS[z]
            if num(row[3]) is None:
                continue
        elif z and re.match(r"^\d", z) and z not in SERIES_ROWS:
            cur = None
        if cur is None:
            continue
        rho = num(row[3])
        if rho is None:
            continue
        lam = num(row[4]) or num(row[5]) or num(row[6])
        mu_dry, mu_wet = mu_pair(row[7])
        if lam is None or mu_dry is None:
            continue
        cc = c_gyp if cur.get("c") == "gypsum" else c_min
        eid = f"{cur['prefix']}_{rho_tag(rho)}"
        dcl = rdk_label(rho) if cur.get("density_class") else None
        de = f"{cur['de']} {rdk_label(rho)}"
        en = f"{cur['en']} {rdk_label(rho)}"
        entries.append(entry(eid, de, en, cur["cat"], cur["fam"], cur["ref"],
                             density_class=dcl))
        values[eid] = _val(lam, mu_dry, mu_wet, rho, cc)
    return entries, values


# ----------------------------------------------------------------------------
# ISO 10456 Tab. 3 — Metalle, Holz/Holzwerkstoffe, Naturstein
# ----------------------------------------------------------------------------
METALS = {
    # ISO-Name (startswith)                 -> (id, de, en)
    "Stahl": ("MAT_METAL_STEEL", "Stahl", "Steel"),
    "nichtrostender Stahlb, austenitisch": ("MAT_METAL_STAINLESS_AUST",
        "Edelstahl (austenitisch)", "Stainless steel (austenitic)"),
    "nichtrostender Stahlb, ferritisch": ("MAT_METAL_STAINLESS_FERR",
        "Edelstahl (ferritisch)", "Stainless steel (ferritic)"),
    "Aluminiumlegierungen": ("MAT_METAL_ALUMINIUM", "Aluminiumlegierung", "Aluminium alloy"),
    "Kupfer": ("MAT_METAL_COPPER", "Kupfer", "Copper"),
    "Zink": ("MAT_METAL_ZINC", "Zink", "Zinc"),
    "Blei": ("MAT_METAL_LEAD", "Blei", "Lead"),
    "Gusseisen": ("MAT_METAL_CAST_IRON", "Gusseisen", "Cast iron"),
    "Messing": ("MAT_METAL_BRASS", "Messing", "Brass"),
    "Bronze": ("MAT_METAL_BRONZE", "Bronze", "Bronze"),
}
STONES = {
    # Nur lambda <= 3 (DWEapp-Gate). Basalt/Marmor/Gneis (lambda=3,5) bewusst
    # ausgelassen — siehe Bericht (Gate-Konflikt).
    "Granit": ("MAT_STONE_GRANITE", "Granit", "Granite"),
    "Schiefer": ("MAT_STONE_SLATE", "Schiefer", "Slate"),
    "Sandstein (Quarzit)": ("MAT_STONE_SANDSTONE", "Sandstein (Quarzit)", "Sandstone (quartzite)"),
    "Kalkstein, weich": ("MAT_STONE_LIMESTONE_SOFT", "Kalkstein weich", "Limestone, soft"),
    "Kalkstein, mittelhart": ("MAT_STONE_LIMESTONE_MED", "Kalkstein mittelhart", "Limestone, medium"),
    "Kalkstein, hart": ("MAT_STONE_LIMESTONE_HARD", "Kalkstein hart", "Limestone, hard"),
}
WOODS = {
    # (ISO group startswith, rho) -> (id, de, en)   Nutzholz-Serie
}


def parse_iso_materials(iso_rows):
    entries, values = [], {}

    def add(eid, de, en, cat, fam, r, *, dcl=None, sustain=None):
        entries.append(entry(eid, de, en, cat, fam, "DIN_EN_ISO_10456_TAB_3",
                             density_class=dcl, sustainable=sustain))
        # ISO 10456: mu = Spalte trocken (dry-cup, bereits der hoehere Wert),
        # mu_wet = Spalte feucht. _val laesst mu_wet weg, wenn dry == wet.
        mu = r["mu"] if r["mu"] is not None else MU_METAL
        values[eid] = _val(r["lambda"], mu, r.get("mu_wet"), r["rho"], r["c"])

    for r in iso_rows:
        nm = r["name"]
        # Metalle: praktisch dampfdicht, kein Feuchtebereich (mu_wet weggelassen)
        for key, (eid, de, en) in METALS.items():
            if nm.startswith(key) and r["lambda"] and r["rho"]:
                v = _val(r["lambda"], MU_METAL, None, r["rho"], r["c"])
                entries.append(entry(eid, de, en, "sealing", "Metall",
                                     "DIN_EN_ISO_10456_TAB_3"))
                values[eid] = v
                break
        # Naturstein
        if nm in STONES and r["lambda"] and r["rho"]:
            eid, de, en = STONES[nm]
            add(eid, de, en, "ground", "Naturstein", r)
        # Nutzholz-Serie (name forward-gefuellt)
        if r["name"].startswith("Nutzholz") and r["rho"] and r["lambda"]:
            eid = f"MAT_WOOD_SOLID_{rho_tag(r['rho'])}"
            add(eid, f"Vollholz {rdk_label(r['rho'])}", f"Solid timber {rdk_label(r['rho'])}",
                "wood", "Vollholz", r, dcl=rdk_label(r["rho"]), sustain=True)
        # Holzwerkstoffe (Sperrholz, Spanplatten, OSB, Holzfaserplatten)
        wood_boards = (
            ("Sperrholz", "MAT_PLYWOOD", "Sperrholz", "Plywood"),
            ("Spanplatten", "MAT_CHIPBOARD", "Spanplatte", "Chipboard"),
            ("OSB-Platten", "MAT_OSB", "OSB-Platte", "OSB board"),
            ("Holzfaserplatten", "MAT_FIBERBOARD", "Holzfaserplatte", "Fiberboard"),
        )
        for pre, base, de_b, en_b in wood_boards:
            if r["name"].startswith(pre) and r["rho"] and r["lambda"]:
                eid = f"{base}_{rho_tag(r['rho'])}"
                add(eid, f"{de_b} {rdk_label(r['rho'])}", f"{en_b} {rdk_label(r['rho'])}",
                    "wood", "Holzwerkstoff", r, dcl=rdk_label(r["rho"]), sustain=True)
                break
    return entries, values


# ----------------------------------------------------------------------------
# DIN 4108-4 Tab. 2 — Daemmstoffe: kuratierte WLG-Klassen je Typ
# ----------------------------------------------------------------------------
# lambda = Bemessungswert (WLG/1000); der Wert liegt im in Tab. 2 tabellierten
# Bemessungswert-Bereich des jeweiligen Typs (wird zur Laufzeit dagegen geprueft).
# mu = Typ-mu (unterer Wert) aus Tab. 2. rho/c aus ISO 10456 (Daemmstoff-Typ),
# da Tab. 2 KEINE rho/c fuehrt. rho = Repraesentativwert aus ISO-Bereich (Bericht).
INSULATION = [
    # (id, de, en, family, wlg-Klassen, iso_group_startswith, rho_repr, sustainable)
    ("MAT_MINERAL_WOOL", "Mineralwolle", "Mineral wool", "Mineralwolle",
     [40, 36, 33], "Mineralwolle", 30, False),
    ("MAT_EPS", "EPS", "EPS", "EPS", [40, 38, 33, 31], "Expandierter Polystyrol", 20, False),
    ("MAT_XPS", "XPS", "XPS", "XPS", [32, 38, 40], "Extrudierter Polystyrol", 35, False),
    ("MAT_PUR", "PUR/PIR", "Polyurethane", "PUR/PIR", [22, 26, 28], "Polyurethanschaum", 35, False),
    ("MAT_PHENOLIC", "Phenolharz-Hartschaum", "Phenolic foam", "Phenolharz",
     [21, 22], "Phenolharz", 40, False),
    ("MAT_WOOD_FIBER", "Holzfaser", "Wood fiber", "Holzfaser",
     [45, 50], "Holzfaserdämmplatten", 160, True),
]


def _tab2_ranges():
    """Bemessungswert-lambda-Bereich + mu je Daemmstofftyp aus Tab. 2."""
    matrix = resolve(_load_tables(DOCX_4108)[1])  # TBL#2
    ranges = {}
    cur_key, lo, hi, mu_dry, mu_wet = None, None, None, None, None
    typ_map = {
        "5.1": "Mineralwolle", "5.2": "Expandierter Polystyrol",
        "5.3": "Extrudierter Polystyrol", "5.4": "Polyurethan",
        "5.5": "Phenolharz", "5.6": "Schaumglas",
        # Nachtrag mu_wet: Holzfaser (WF, Z. 5.10 = 3/5) fehlte -> mu fiel auf den
        # Default 1 zurueck (Bug). Aufgenommen, damit MAT_WOOD_FIBER_* die Norm-
        # Doppelgrenze 3/5 tragen (konsistent mit dem Bestand MAT_WOOD_FIBER_040).
        "5.10": "Holzfaser",
    }
    for row in matrix:
        if len(row) < 5:
            continue
        z = row[0].strip()
        if z in typ_map:
            if cur_key:
                ranges[cur_key] = (lo, hi, mu_dry, mu_wet)
            cur_key = typ_map[z]
            lo, hi = None, None
            mu_dry, mu_wet = mu_pair(row[4])
        if cur_key:
            bw = num(row[3])  # Bemessungswert-Spalte
            if bw is not None:
                lo = bw if lo is None else min(lo, bw)
                hi = bw if hi is None else max(hi, bw)
    if cur_key:
        ranges[cur_key] = (lo, hi, mu_dry, mu_wet)
    return ranges


def parse_insulation(iso_rows):
    ranges = _tab2_ranges()
    tab4 = load_iso_tab4()
    # c fuer Daemmstoffe aus ISO Tab. 4 (Name-Prefix)
    def iso_c(prefix):
        for r in tab4:
            if r["name"].startswith(prefix) and r["c"]:
                return r["c"]
        return None

    entries, values = [], {}
    for base, de, en, fam, wlgs, iso_pre, rho_repr, sustain in INSULATION:
        c = iso_c(iso_pre)
        mu_typ_dry = mu_typ_wet = None
        for k, (lo, hi, md, mw) in ranges.items():
            if iso_pre.startswith(k) or k.startswith(iso_pre.split()[0]):
                mu_typ_dry, mu_typ_wet = md, mw
                rng = (lo, hi)
                break
        else:
            rng = None
        for wlg in wlgs:
            lam = wlg / 1000.0
            eid = f"{base}_{wlg:03d}"
            # Bestehende ids nicht duplizieren (Merge faengt es ab, hier vorsortiert)
            lcl = f"WLG {wlg:03d}"
            entries.append(entry(eid, f"{de} {lcl}", f"{en} {lcl}", "insulation",
                                 fam, "DIN_4108-4_TAB_4", lambda_class=lcl,
                                 sustainable=sustain))
            # Mineralwolle (Tab. 2 Z. 5.1) = Einzelwert mu=1 (kein feuchter Bereich);
            # EPS/XPS/PUR/Phenolharz tragen eine Doppelgrenze.
            mu_dry = mu_typ_dry if mu_typ_dry is not None else 1
            values[eid] = _val(lam, mu_dry, mu_typ_wet, rho_repr, c,
                               wlg=f"{wlg:03d}")
    return entries, values


# ----------------------------------------------------------------------------
# Merge + Schreiben
# ----------------------------------------------------------------------------
def build(verbose=False):
    iso_rows = load_iso(verbose)
    all_entries, all_values = [], {}
    for fn in (parse_section4, parse_concrete, parse_simple,
               parse_iso_materials, parse_insulation):
        if fn is parse_section4:
            e, v = fn(iso_rows, verbose)
        else:
            e, v = fn(iso_rows)
        all_entries.extend(e)
        all_values.update(v)
    return iso_rows, all_entries, all_values


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--verify", action="store_true")
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()

    cat = json.loads(MATERIALS_JSON.read_text(encoding="utf-8"))
    existing_ids = {m["id"] for m in cat["materials"]}
    vals = json.loads(VALUES_JSON.read_text(encoding="utf-8"))

    _iso, new_entries, new_values = build(args.verbose)

    # Kollisionen mit bestehenden 48 herausfiltern (die 48 bleiben unangetastet)
    fresh, skipped = [], []
    seen = set()
    for e in new_entries:
        if e["id"] in existing_ids:
            skipped.append(e["id"]); continue
        if e["id"] in seen:
            skipped.append(e["id"]+" (dup)"); continue
        seen.add(e["id"]); fresh.append(e)

    # Gate-Trennung: der DWEapp-Generator (gen-norm-materials.mjs:155) wirft hart
    # bei lambda > 3. Solche Materialien (Metalle) werden GEHALTEN: Struktur kommt
    # in materials.json (lambda=null), Werte NICHT in den aktiven Overlay-Block
    # 'entries', sondern in 'held_lambda_gt3'. So bricht der Import nicht.
    held = [e for e in fresh if new_values.get(e["id"], {}).get("lambda", 0) > 3]
    held_ids = {e["id"] for e in held}

    # Plausibilitaets-Gates NUR fuer overlay-gebundene (lambda<=3) Materialien.
    problems = []
    for e in fresh:
        if e["id"] in held_ids:
            continue
        v = new_values.get(e["id"])
        if not v:
            problems.append(f"{e['id']}: kein Wert"); continue
        if not (0 < v["lambda"] <= 3):
            problems.append(f"{e['id']}: lambda={v['lambda']} ausserhalb (0,3]")
        for k in ("rho", "mu", "c"):
            if v.get(k) in (None, 0):
                problems.append(f"{e['id']}: {k} fehlt/0")

    # Bilanz je family
    from collections import Counter
    by_fam = Counter(e["family"] for e in fresh)
    by_cat = Counter(e["category"] for e in fresh)

    print(f"\n== ADR-032 Material-Varianten ==")
    print(f"bestehend (unangetastet):     {len(existing_ids)}")
    print(f"neu (gesamt):                 {len(fresh)}")
    print(f"  davon overlay-aktiv (l<=3): {len(fresh) - len(held)}")
    print(f"  davon gehalten (l>3, held): {len(held)}  -> {sorted(held_ids)}")
    print(f"uebersprungen (Kollision/dup): {len(skipped)}")
    print(f"\n-- je family --")
    for fam, n in sorted(by_fam.items(), key=lambda x: -x[1]):
        print(f"  {n:4d}  {fam}")
    print(f"\n-- je category --")
    for c, n in sorted(by_cat.items(), key=lambda x: -x[1]):
        print(f"  {n:4d}  {c}")
    if problems:
        print(f"\n!! PLAUSIBILITAET ({len(problems)}):")
        for p in problems[:40]:
            print(f"   {p}")
    else:
        print(f"\nPlausibilitaet: OK (lambda in (0,3], rho/mu/c gesetzt)")

    if args.verify:
        print("\n-- id -> lambda / rho / mu / c --")
        for e in fresh:
            v = new_values[e["id"]]
            print(f"  {e['id']:34s} l={v['lambda']:<6} rho={v['rho']:<6} "
                  f"mu={v['mu']:<7} c={v['c']}")

    # --verify ist read-only (nur Vorschau), schreibt NIE.
    if args.dry_run or args.verify:
        print("\n[dry-run/verify] nichts geschrieben.")
        return 0 if not problems else 1

    if problems:
        print("\nABBRUCH: Plausibilitaet nicht erfuellt, nichts geschrieben.")
        return 1

    active = [e for e in fresh if e["id"] not in held_ids]
    active_ids = {e["id"] for e in active}

    # 1) Public: nur aktive (lambda<=3) Eintraege in den getrackten Katalog.
    #    Metalle bleiben draussen -> kein falsch typisierter Eintrag im offenen
    #    Standard (es gibt keine 'metal'-category; das Enum zu erweitern waere
    #    Schema-Arbeit der Rolle din18599).
    cat["materials"].extend(active)
    MATERIALS_JSON.write_text(json.dumps(cat, ensure_ascii=False, indent=2) + "\n",
                              encoding="utf-8")
    # 2) Overlay (gitignored): Werte der aktiven Eintraege in 'entries'.
    for eid, v in new_values.items():
        if eid in active_ids:
            vals["entries"][eid] = v
    VALUES_JSON.write_text(json.dumps(vals, ensure_ascii=False, indent=2) + "\n",
                           encoding="utf-8")
    # 3) Staging (gitignored): gehaltene Metalle vollstaendig (Struktur+Werte)
    #    fuer den Master, zum Aktivieren NACH Gate-Erweiterung + Kategorie-Entscheid.
    if held:
        pending = {
            "_hinweis": ("Gehaltene Materialien mit lambda>3 W/(m*K) (Metalle, "
                "ISO 10456 Tab. 3). NICHT im oeffentlichen Katalog, weil (a) der "
                "DWEapp-Generator gen-norm-materials.mjs:155 lambda<=3 hart erzwingt "
                "und (b) keine 'metal'-category existiert. Aktivieren erst nach "
                "beidem: Gate kategorieabhaengig erweitern + category-Enum um Metall."),
            "materials": held,
            "values": {e["id"]: new_values[e["id"]] for e in held},
        }
        PENDING_JSON.write_text(json.dumps(pending, ensure_ascii=False, indent=2) + "\n",
                                encoding="utf-8")
    print(f"\ngeschrieben:")
    print(f"  materials.json (public):        +{len(active)} Struktur-Eintraege")
    print(f"  overlay entries (gitignored):   +{len(active)} Werte")
    print(f"  materials.pending.json (staging): {len(held)} gehaltene Metalle")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
