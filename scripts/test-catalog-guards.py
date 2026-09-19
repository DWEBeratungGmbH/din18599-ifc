#!/usr/bin/env python3
"""
test-catalog-guards.py — Selbsttest der Katalog-Waechter.

WARUM ES DIESE DATEI GIBT
-------------------------
Ein gruener Waechter beweist nichts, solange nicht feststeht, WORAN er gruen
geworden ist. Ein Tippfehler im Glob, ein Feldname, den es nicht mehr gibt, ein
.get() auf einen Punktpfad, der nie etwas findet — all das ist gruen und still.
Genau so ein Fehler steckte bis zum 19.09.2026 in check-catalog-structure.py:
die Extra-Pruefung las Felder mit eintrag.get(feld), und ein Punktpfad wie
"condition.value" haette dort nie etwas gefunden.

Dieser Test baut deshalb je Sabotage ein Wegwerf-Repo, macht darin GENAU EINEN
Fehler und verlangt, dass der zustaendige Waechter faellt. Und er prueft die
Gegenrichtung mit: am sauberen Baum muessen alle drei gruen sein, und ein
fehlendes Werte-Overlay darf KEINEN Fehlalarm ausloesen (das oeffentliche Repo
hat keine Normzahlen, die CI muss ohne sie gruen laufen).

Die Werte-Overlays werden SYNTHETISIERT, nicht kopiert: der Test fuellt jeden
null-Platzhalter mit einer Dummy-Zahl. Damit laeuft er identisch auf einer
Maschine mit Normlizenz und in der oeffentlichen CI — und es verlaesst nie ein
geschuetzter Zahlenwert das Verzeichnis catalog/values/.

Aufruf:
    python3 scripts/test-catalog-guards.py
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
WAECHTER = ["check-catalog-selection.py", "check-catalog-overlay.py",
            "check-catalog-structure.py"]

fehler = 0


def melde(name: str, bestanden: bool, detail: str = "") -> None:
    global fehler
    fehler += 0 if bestanden else 1
    print(f"{name:62} {'PASS' if bestanden else 'FAIL'}  {detail}")


# ---------------------------------------------------------------------------
# Wegwerf-Repo
# ---------------------------------------------------------------------------

def null_pfade(obj, praefix: str = "") -> list[str]:
    """Bewusst eigenstaendig statt aus dem Waechter importiert: ein Fixture,
    das die Funktion des Prueflings benutzt, kann dessen Fehler nicht zeigen."""
    treffer = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            pfad = f"{praefix}.{k}" if praefix else k
            if v is None:
                treffer.append(pfad)
            elif isinstance(v, dict):
                treffer.extend(null_pfade(v, pfad))
    return treffer


def lies(obj, pfad: str):
    ziel = obj
    for teil in pfad.split("."):
        if not isinstance(ziel, dict) or teil not in ziel:
            return None
        ziel = ziel[teil]
    return ziel


def optional(eintrag: dict, feld: str, regeln: list[dict]) -> bool:
    for r in regeln:
        if r.get("field") != feld:
            continue
        b = r.get("when")
        if not b or all(lies(eintrag, k) in v for k, v in b.items()):
            return True
    return False


def baue_repo(ziel: Path) -> None:
    (ziel / "scripts").mkdir(parents=True)
    (ziel / "catalog" / "core").mkdir(parents=True)
    (ziel / "catalog" / "values").mkdir(parents=True)
    for w in WAECHTER:
        shutil.copy2(REPO / "scripts" / w, ziel / "scripts" / w)
    for p in (REPO / "catalog" / "core").glob("*.json"):
        shutil.copy2(p, ziel / "catalog" / "core" / p.name)
    shutil.copy2(REPO / "catalog" / "materials.json", ziel / "catalog" / "materials.json")

    # Overlays synthetisieren
    quellen = list((ziel / "catalog" / "core").glob("*.json"))
    quellen.append(ziel / "catalog" / "materials.json")
    for pfad in quellen:
        katalog = json.loads(pfad.read_text(encoding="utf-8"))
        konfig = katalog.get("values_overlay") or {}
        if not konfig.get("required") or not konfig.get("expected_file"):
            continue
        merge_key = konfig.get("merge_key", "code")
        merge_list = konfig.get("merge_list", "entries")
        regeln = konfig.get("optional_placeholders") or []
        overlay = {
            "entries": {},
            "catalog_id": katalog.get("catalog_id") or pfad.stem,
            "catalog_version": katalog.get("catalog_version") or katalog.get("version"),
        }
        for e in katalog.get(merge_list, []):
            felder = {p: 0.1 for p in null_pfade(e) if not optional(e, p, regeln)}
            if felder:
                overlay["entries"][e.get(merge_key)] = felder
        for block_name, block in katalog.items():
            if block_name == merge_list or not isinstance(block, dict):
                continue
            for listen_name, liste in block.items():
                if not isinstance(liste, list):
                    continue
                for e in liste:
                    if not isinstance(e, dict):
                        continue
                    felder = {p: 0.1 for p in null_pfade(e) if not optional(e, p, regeln)}
                    if felder:
                        overlay.setdefault(block_name, {}).setdefault(
                            listen_name, {})[e.get("code")] = felder
        ziel_datei = ziel / konfig["expected_file"]
        ziel_datei.parent.mkdir(parents=True, exist_ok=True)
        ziel_datei.write_text(json.dumps(overlay, indent=2, ensure_ascii=False),
                              encoding="utf-8")


def lauf(repo: Path, waechter: str) -> tuple[int, str]:
    p = subprocess.run([sys.executable, str(repo / "scripts" / waechter)],
                       capture_output=True, text=True)
    return p.returncode, (p.stdout + p.stderr)


def mit_repo(fn):
    """Frisches Wegwerf-Repo je Sabotage — eine Sabotage darf die naechste
    nicht beeinflussen. Rueckbau durch Wegwerfen, nicht durch Zuruecksetzen:
    ein `git checkout -- <datei>` wuerde im echten Baum jede andere
    unversionierte Aenderung mitnehmen."""
    with tempfile.TemporaryDirectory(prefix="katalog-guard-test-") as d:
        repo = Path(d) / "repo"
        baue_repo(repo)
        return fn(repo)


def json_aendern(pfad: Path, fn) -> None:
    d = json.loads(pfad.read_text(encoding="utf-8"))
    fn(d)
    pfad.write_text(json.dumps(d, indent=2, ensure_ascii=False), encoding="utf-8")


def sabotage(name: str, waechter: str, datei: str, mutator, muster: str = "") -> None:
    def tue(repo: Path):
        json_aendern(repo / datei, mutator)
        rc, aus = lauf(repo, waechter)
        passt = rc != 0 and (not muster or muster in aus)
        melde(name, passt,
              f"rc={rc}" + ("" if passt else f" | {aus.strip()[:200]}"))
    mit_repo(tue)


def gegenprobe(name: str, waechter: str, datei: str, mutator) -> None:
    """
    Die ANDERE Richtung: eine Aenderung, die den Waechter NICHT ausloesen darf.

    Ohne sie belegt ein Waechter nur, dass er ueberhaupt ausloest — und ein
    Waechter, der bei jedem zweiten Kommentar schreit, wird abgeschaltet und
    schuetzt danach gar nichts. Drei der vier Fehler, die dieses Repo in seinen
    eigenen Waechtern gefunden hat, waren nur aus dieser Richtung sichtbar.
    """
    def tue(repo: Path):
        json_aendern(repo / datei, mutator)
        rc, aus = lauf(repo, waechter)
        melde(name, rc == 0, f"rc={rc}" + ("" if rc == 0 else f" | {aus.strip()[:220]}"))
    mit_repo(tue)


def text_sabotage(name: str, waechter: str, datei: str, alt: str, neu: str,
                  muster: str = "") -> None:
    """
    Sabotage an einer TEXTDATEI statt an JSON — fuer den Waechter-Quelltext
    selbst. Die Ausnahmeliste des Prosa-Guards lebt in Python, nicht im
    Katalog; ohne diesen Weg bliebe ungeprueft, ob ihre Selbstverteidigung
    (Ausnahme ohne Grund, Ausnahme ohne Treffer) ueberhaupt greift.
    """
    def tue(repo: Path):
        p = repo / datei
        s = p.read_text(encoding="utf-8")
        if s.count(alt) != 1:
            melde(name, False, f"Anker nicht eindeutig ({s.count(alt)}x)")
            return
        p.write_text(s.replace(alt, neu), encoding="utf-8")
        rc, aus = lauf(repo, waechter)
        passt = rc != 0 and (not muster or muster in aus)
        melde(name, passt,
              f"rc={rc}" + ("" if passt else f" | {aus.strip()[:200]}"))
    mit_repo(tue)


def main() -> int:
    print("--- Gegenrichtung zuerst: der saubere Baum muss gruen sein --------")

    def basis(repo: Path):
        for w in WAECHTER:
            rc, aus = lauf(repo, w)
            melde(f"sauberer Baum: {w}", rc == 0, aus.strip().splitlines()[-1][:120] if aus.strip() else "")
    mit_repo(basis)

    def ohne_overlay(repo: Path):
        for p in (repo / "catalog" / "values").glob("*.json"):
            p.unlink()
        rc, aus = lauf(repo, "check-catalog-overlay.py")
        melde("kein Werte-Overlay -> KEIN Fehlalarm (oeffentliche CI)",
              rc == 0 and "uebersprungen" in aus, f"rc={rc}")
    mit_repo(ohne_overlay)

    print()
    print("--- check-catalog-selection.py -----------------------------------")

    def s_gleichstand(d):
        for e in d["entries"]:
            if e["code"] == "verdunstungsperiode_dach_unverschattet_dunkel":
                e.pop("applies_to_roof_exposure", None)
                e.pop("applies_to_room_occupancy", None)
    sabotage("Dach-Eintrag verliert seine Abgrenzung -> Gleichstand",
             "check-catalog-selection.py",
             "catalog/core/moisture_conditions.json", s_gleichstand,
             "Gleichstand")

    sabotage("selection-Block geloescht -> Reihenfolge waere wieder Wahrheit",
             "check-catalog-selection.py",
             "catalog/core/moisture_conditions.json",
             lambda d: d.pop("selection"), "keinen selection-Block")

    sabotage("selection.strategy auf 'first_match' gedreht",
             "check-catalog-selection.py",
             "catalog/core/surface_resistances.json",
             lambda d: d["selection"].update({"strategy": "first_match"}),
             "strategy")

    def s_achse_verschwiegen(d):
        d["selection"]["axes"] = ["applies_to_adjacency"]
    sabotage("selection.axes verschweigt eine benutzte Achse",
             "check-catalog-selection.py",
             "catalog/core/surface_resistances.json", s_achse_verschwiegen,
             "axes")

    print()
    print("--- check-catalog-overlay.py -------------------------------------")

    sabotage("Overlay-Version faellt hinter den Kern zurueck",
             "check-catalog-overlay.py",
             "catalog/values/surface_resistances.2018-03.values.json",
             lambda d: d.update({"catalog_version": "1.0.0"}),
             "laeuft auseinander")

    sabotage("Kern-Platzhalter ohne Overlay-Wert",
             "check-catalog-overlay.py",
             "catalog/values/surface_resistances.2018-03.values.json",
             lambda d: d["entries"]["ground_contact_upward"].pop("rsi"),
             "wird vom Overlay nicht gefuellt")

    sabotage("Overlay-Eintrag ohne Kern-Gegenstueck (umbenannter Code)",
             "check-catalog-overlay.py",
             "catalog/values/surface_resistances.2018-03.values.json",
             lambda d: d["entries"].update({"ground_contact_alt": {"rsi": 0.1}}),
             "der Kern nicht")

    sabotage("Overlay setzt ein Feld, das es im Kern nicht gibt",
             "check-catalog-overlay.py",
             "catalog/values/surface_resistances.2018-03.values.json",
             lambda d: d["entries"]["ground_contact"].update({"rsi_alt": 0.1}),
             "gibt es")

    sabotage("neuer Kern-Eintrag, Overlay nicht nachgezogen",
             "check-catalog-overlay.py",
             "catalog/core/surface_resistances.json",
             lambda d: d["entries"].append(
                 {"code": "neu_ohne_werte", "name_de": "Testeintrag",
                  "heat_flow": "horizontal", "rsi": None, "rse": None}),
             "neu_ohne_werte")

    print()
    print("--- check-catalog-structure.py -----------------------------------")

    def s_schwellwert_im_kern(d):
        for f in d["method_scope"]["further_exclusions"]:
            if f["code"] == "hoehenlage":
                f["condition"]["value"] = 700
    sabotage("Normzahl im oeffentlichen Kern: Schwellwert 5.2.1 eingetragen",
             "check-catalog-structure.py",
             "catalog/core/moisture_conditions.json", s_schwellwert_im_kern,
             "condition.value")

    def s_rsi_im_kern(d):
        d["entries"][0]["rsi"] = 0.13
    sabotage("Normzahl im oeffentlichen Kern: Rsi direkt eingetragen",
             "check-catalog-structure.py",
             "catalog/core/surface_resistances.json", s_rsi_im_kern, "rsi")

    print()
    print("--- check-catalog-structure.py: Normzahlen in der PROSA ----------")
    # Die Feld-Pruefung sieht nur Zahlenfelder. Ein Normwert, den jemand in ein
    # note_de schreibt, ging bis zum 19.09.2026 still durch — genau so stand
    # der tabellierte Saettigungsdampfdruck wochenlang im Fliesstext von
    # moisture_conditions, in einer Datei unter Apache 2.0.

    def s_normzahl_in_prosa(d):
        d["entries"][0]["note_de"] += " Der Wert betraegt 4242 Pa."
    sabotage("Normzahl mit Einheit in note_de geschmuggelt",
             "check-catalog-structure.py",
             "catalog/core/moisture_conditions.json", s_normzahl_in_prosa,
             "Normzahl in Prosa")

    def s_normzahl_in_name(d):
        d["entries"][0]["name_de"] += " (R = 7,7 m2K/W)"
    sabotage("Normzahl in name_de — nicht nur note_de wird gelesen",
             "check-catalog-structure.py",
             "catalog/core/surface_resistances.json", s_normzahl_in_name,
             "Normzahl in Prosa")

    def s_normzahl_in_beschreibung(d):
        d["description"] += " Grenzwert 8,8 kg/m2."
    sabotage("Normzahl in der Katalog-description (kein entries-Feld)",
             "check-catalog-structure.py",
             "catalog/core/thermal_corrections.json", s_normzahl_in_beschreibung,
             "Normzahl in Prosa")

    # DIE WICHTIGERE RICHTUNG: was KEINE Normzahl ist, darf nicht schreien.
    # Abschnitte, Tabellen, Zeilen, Normausgaben, Katalogversionen, Datums-
    # angaben und Zaehlungen tragen nie eine Einheit — daran haengt die ganze
    # Trennung. Ein Waechter, der hier ausloest, waere nach einer Woche aus.
    def g_abschnittsnummern(d):
        d["entries"][0]["note_de"] += (
            " Siehe Abschnitt 5.2.1 und 6.1.4.3, Tabelle A.3 Zeile 4, "
            "Bild 2, Ausgabe 2018-10, DIN EN ISO 6946, DIN 68800-2:2022-02, "
            "Katalogversion 1.3.0, geprueft am 19.09.2026; die Norm zaehlt "
            "dort neun Spiegelstriche und 67 Eintraege auf, davon 2 bis 3 "
            "strittig.")
    gegenprobe("Gegenprobe: Abschnitte, Tabellen, Jahre, Zaehlungen -> KEIN Alarm",
               "check-catalog-structure.py",
               "catalog/core/moisture_conditions.json", g_abschnittsnummern)

    # Selbstverteidigung der Ausnahmeliste, beide Faelle.
    def s_ausnahme_verwaist(d):
        for f in d["method_scope"]["explicitly_in_scope"]:
            if f["code"] == "low_heated":
                f["note_de"] = f["note_de"].replace("12 Grad C", "zwoelf Grad")
    sabotage("Prosa umformuliert -> Ausnahme trifft nichts mehr (verwaist)",
             "check-catalog-structure.py",
             "catalog/core/moisture_conditions.json", s_ausnahme_verwaist,
             "trifft nichts mehr")

    text_sabotage("Ausnahme ohne Begruendung eingetragen",
                  "check-catalog-structure.py",
                  "scripts/check-catalog-structure.py",
                  '"grund": "Teil einer Bauteilbezeichnung',
                  '"grund": "", "_alt": "Teil einer Bauteilbezeichnung',
                  "keine Begruendung")

    print()
    print(f"{'ALLE SABOTAGEN HABEN GEGRIFFEN' if fehler == 0 else str(fehler) + ' SABOTAGE(N) UNENTDECKT'}")
    return 1 if fehler else 0


if __name__ == "__main__":
    raise SystemExit(main())
