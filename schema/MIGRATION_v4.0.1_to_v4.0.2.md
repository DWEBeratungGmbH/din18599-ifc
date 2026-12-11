# Migration Schema 4.0.1 auf 4.0.2

**Art:** additiv, nur Anmerkungen. **Migration der Daten: nicht nötig.**

## Was sich ändert

| Artefakt | Änderung |
|---|---|
| `schema/v4.0/sidecar.schema.json` | `version` 4.0.2; Anmerkung `x-owner` an Property-Knoten (Werte `revit` \| `evebi` \| `akte` \| `berechnung`); Vorgabe an der Wurzel `akte` |
| `schema/v4.0/paths.json` | je Pfad zusätzlich `owner`; Top-Level `owner_hinweis`; `schema_version` 4.0.2. 704 Pfade, `readonly` und `kind` unverändert |
| `scripts/build-paths.py` | liest `x-owner` (auch neben `$ref`), vererbt pfadbasiert, bricht bei Widerspruch ab |
| `tools/test_build_paths.py`, `tools/golden_revit_paths.txt` | neu |

## Was gleich bleibt

- Keine neuen Felder, keine Typ-, Pflichtfeld- oder Mustertänderung. `x-owner` ist kein
  Validierungsschlüsselwort: Draft-07-Validatoren ignorieren es (Ajv nur mit `strict: false`
  oder bekanntem Schlüsselwort — DWEapp läuft mit `strict: false`).
- 4.0.0- und 4.0.1-Sidecars validieren unverändert (`schema_info.version`-Muster `^4\.0\.\d+$`).
- `buildings_v2.sidecar_version` bestehender Gebäude bleibt auf dem alten Stand.

## Regeln für `x-owner`

1. Wertemenge: `revit`, `evebi`, `akte`, `berechnung`.
2. Vererbung: ein Pfad erbt vom Eltern-Pfad, bis ein Property-Knoten es überschreibt.
3. Platzierung: am Property-Knoten, auch neben `$ref`. **Nie** an einer Definition, die
   mehrfach referenziert wird (`shading`, `adjacency_type`, `*_system`, `polygon_*`,
   `ring_*`); `build-paths.py` bricht sonst ab.
4. In Revit-Objekten (`meta`, `building`, `storeys[]`, `rooms[]`, `zones[]`,
   `element_groups[]`, `boundaries[]`, `boundaries[].openings[]`) steht der Eigentümer an
   **jedem** direkten Feld. Ein neues Feld braucht eine Anmerkung und eine Zeile in der
   Golden-Liste, sonst schlägt `tools/test_build_paths.py` an.

## Für Konsumenten

- **DWEapp (Lockstep, DoD 3–5):** Kopien `sidecar.schema.v4.json` und `paths.v4.json`
  byte-gleich aus diesem Stand ablegen, `npm run schema:generate`, `npm run schema:check`,
  `npx tsc --noEmit`; Dossier `02-datenmodell.md` und `03-integrationen.md`. Die CI klont
  den Herausgeber-`master`: Merge-Fenster ansagen, Herausgeber zuerst, Konsument direkt danach.
- **Eigentümer lesen:** aus `paths.json`, Feld `owner`; Listenindex als `[]`. Unbekannter
  Pfad: nicht Revit-eigen.
- **Alte `paths.json`-Leser:** zusätzliches Feld `owner` und `owner_hinweis` ignorieren.

## Prüfung

```bash
python3 scripts/build-paths.py --check
python3 tools/test_build_paths.py
python3 tools/test_dwe_validate.py
python3 tools/dwe_validate.py examples/v4.0/beispiel1/energy.din18599.json
```
