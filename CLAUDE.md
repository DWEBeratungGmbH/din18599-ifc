# DIN 18599 IFC — Entwicklungsregeln

> Offener Datenstandard für energetische Gebäudeakten (Software-neutral)
> Lizenz: Apache 2.0 | Organisation: DWE Beratung GmbH

## Tech Stack

- **Backend/API:** Python 3.12, FastAPI, SQLAlchemy, PostgreSQL
- **Frontend/Viewer:** React 19, TypeScript, Vite, Three.js (3D/Web-IFC)
- **Datenformat:** JSON Schema (Draft-07). **Produktiv: v4.0** (.dwe-Container, seit 23.07.2026; aktuell 4.0.2: additiv, 4.0.1 Geometriefelder, 4.0.2 Eigentümer-Anmerkungen `x-owner`). v3.1 eingefroren, nur als Altstand.
- **Standards:** DIN 18599 (Energetische Bewertung von Gebäuden)

## Projektstruktur

```
api/                    # FastAPI Backend
├── main.py             # Endpunkte: /process, /health, /parse-ifc
├── parsers/            # IFC, EVEBI Parser
└── generators/         # Sidecar JSON Generator

viewer/                 # React/Vite Frontend
├── src/components/     # FileUpload, Dashboard, 3D-Viewer
└── vite.config.ts

database/               # PostgreSQL + TypeScript CLI
├── schema.sql
├── migrations/
└── cli.ts

docs/                   # Umfangreiche Dokumentation
├── ARCHITECTURE.md     # 5-Layer Architektur (34 KB)
├── EVEBI_FORMAT.md     # EVEBI Parser Spezifikation
├── LOD_GUIDE.md        # Level of Detail (100-500)
└── PARAMETER_MATRIX.md # DIN 18599 Parameter

catalog/                # Kern-Kataloge (Struktur, öffentlich)
catalog-private/        # Normwerte (gitignored, DIN/Beuth-Urheberrecht)
examples/               # LOD 100-400 Beispiel-JSON
tools/                  # CLI Validator (validate.py)
.plans/                 # Implementierungspläne (18 Dateien)
```

## Regeln

### Code-Stil
- **Python:** PEP 8
- **JavaScript/TypeScript:** ESLint + Prettier
- **Versionierung:** Semantic Versioning (MAJOR.MINOR.PATCH)

### Commits
- Conventional Commits: `feat:`, `fix:`, `docs:`, `style:`, `refactor:`, `test:`, `chore:`
- Branch-Naming: `feature/`, `fix/`, `docs/`, `refactor/`, `test/`

### Schema-Änderungen
- **Schema-First-Workflow:** JSON Schema in `schema/` ist die Single Source of Truth — DB, TS-Typen und Doku werden daraus abgeleitet.
- Abwärtskompatibilität beachten, SemVer-Bump + CHANGELOG-Eintrag pflegen.
- Bei jedem Release auch `database/schema.sql` mitziehen und Migration-Dokument (`schema/MIGRATION_vX.Y_to_vX.Z.md`) schreiben.
- DWEapp (`/opt/weclapp-manager`) ist primärer Konsument — nach Schema-Änderungen dort `npm run schema:check` ausführen.
- Details: siehe [CONTRIBUTING.md](CONTRIBUTING.md).

## Wichtige Dateien

- **Container-Spezifikation v4.0:** [`docs/DWE_CONTAINER.md`](docs/DWE_CONTAINER.md) — Einstieg
- **Schema v4.0 (produktiv, aktuell 4.0.2):** `schema/v4.0/sidecar.schema.json` + `manifest.schema.json` + `catalog-envelope.schema.json`
- **Kern-Kataloge:** `catalog/core/` (Struktur, öffentlich) · `catalog/values/` + `catalog-private/` (Normwerte, gitignored)
- **Pfad-Whitelist:** `schema/v4.0/paths.json` (generiert, `readOnly`-Semantik und ab 4.0.2 `owner` aus `x-owner` im Schema) — Konsumenten verriegeln damit ihre Dot-Path-Schreibpfade und lesen den Eigentümer (`revit` | `evebi` | `akte` | `berechnung`). `x-owner` steht am Property-Knoten (auch neben `$ref`), nie an mehrfach referenzierten Definitionen; Golden-Liste der `revit`-Pfade: `tools/golden_revit_paths.txt`
- **Referenz-Container:** `examples/v4.0/beispiel1/` · Geometrie-Golden `examples/v4.0/quaderhaus-geometrie.json` (erzeugt von `scripts/build-example-quaderhaus.py`)
- **Validator:** `tools/dwe_validate.py` (5 Stufen) · Tests `tools/test_dwe_validate.py`
- **Schema v3.1 (produktiv eingefroren):** `schema/v3.1-complete.json`
- **Schema v3.0 (Basis der DWEapp-TS-Typen — nicht entfernen):** `schema/v3.0-complete.json`
- **Altstände v2.x:** `archive/schema-legacy/` (v3.2 verworfen, siehe CHANGELOG)

### Regenerieren und prüfen

```bash
python3 scripts/build-usage-profiles-catalog.py --edition 2018-09
python3 scripts/build-room-types-catalog.py
python3 scripts/build-example-beispiel1.py
python3 scripts/build-paths.py                # Pfad-Whitelist (--check in der CI)
python3 tools/test_dwe_validate.py            # Validator-Regeln
python3 tools/test_build_paths.py             # Eigentümer (x-owner), Golden revit-Pfade
python3 tools/test_u_value.py                 # U-Wert-Rechenkern
bash scripts/check-catalog-values.sh --all    # Rechtsschutz: Verzeichnisse gesperrt
python3 scripts/check-catalog-structure.py    # Rechtsschutz: keine Normwerte in core/
python3 scripts/split-catalog-values.py --dry-run   # Werte-Trennung nachvollziehen
```

> **Normwerte:** `catalog/core/` enthält nur Struktur mit `null`-Platzhaltern.
> Die Zahlen liegen in `catalog/values/` (gitignored) und werden zur Laufzeit
> gemerged. Ohne Overlay bleibt der Katalog nutzbar, aber nicht rechenbar.
- **Datenbank-Schema:** `database/schema.sql` (v3.0 mit Helper-Funktionen)
- **Roadmap:** `ROADMAP.md`
- **Contributing:** `CONTRIBUTING.md`
- **Changelog:** `CHANGELOG.md`
- **Tests:** `TESTING.md`