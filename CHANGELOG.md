# Changelog

Alle wichtigen Änderungen an diesem Projekt werden in dieser Datei dokumentiert.

Das Format basiert auf [Keep a Changelog](https://keepachangelog.com/de/1.0.0/),
und dieses Projekt folgt [Semantic Versioning](https://semver.org/lang/de/).

---

## [4.0.2] - 2026-12-11 - Eigentum je Pfad (`x-owner`, additiv)

Sidecar-Schema **4.0.2** (`schema_info.version`, Muster `^4\.0\.\d+$` unverändert).
Rein additiv: nur Anmerkungen im Schema, **keine** neuen Felder, **keine** Änderung an
Typen, Pflichtfeldern oder Validierung. Bestehende Sidecars (4.0.0, 4.0.1) und
Beispiele bleiben gültig, **keine Migration nötig**. Grundlage: Spec GA-M (DWEapp),
Entscheidungen E2, E3, E11, E12 — der Standard legt fest, welches System welches Feld
besitzt, damit Revit-Ingest, EVEBI-Import und Akte dieselbe Liste lesen.

### Added

- **`x-owner`** (Schlüsselwort ohne Validierungswirkung) mit den Werten `revit`
  (Topologie und Geometrie), `evebi` (Aufbauten, Zuordnung, U-Werte, Anlagen),
  `akte` (Stammdaten, Beratung, Dokumente, Förderung) und `berechnung` (Ergebnisse,
  abgeleitete Kennwerte). Vererbt sich auf Unterpfade, bis ein Unterpfad es
  überschreibt; Vorgabe an der Wurzel: `akte`. Steht an Property-Knoten, auch neben
  einem `$ref`, **nie** an mehrfach referenzierten Definitionen (`shading`,
  `adjacency_type`, `*_system`, `polygon_*`, `ring_*`).
- **`paths.json`**: je Eintrag das Feld `owner` (704 Pfade, `readonly` und `kind`
  unverändert) und der Top-Level-Hinweis `owner_hinweis`. Verteilung: 296 `akte`,
  174 `revit`, 121 `evebi`, 113 `berechnung`.
- **`tools/test_build_paths.py`** und **`tools/golden_revit_paths.txt`**: jeder Pfad
  genau ein Eigentümer; Golden-Liste der `revit`-Pfade; je Revit-Objekt die Tabelle
  der direkten Felder; ein neues Feld in einem Revit-Objekt lässt den Test rot werden.

### Changed

- **`scripts/build-paths.py`** liest `x-owner` auch als Geschwister eines `$ref`,
  löst es pfadbasiert auf und bricht den Build ab, wenn ein Pfad zwei verschiedene
  Eigentümer bekommt, ein Wert außerhalb der Menge steht oder `x-owner` an einer
  mehrfach referenzierten Definition (auch transitiv) steht.

### Dokumentation

- `schema/MIGRATION_v4.0.1_to_v4.0.2.md`.
- Konsumenten (DWEapp): gebündelte Kopien `sidecar.schema.v4.json` und `paths.v4.json`
  neu ablegen; die CI klont den Herausgeber-`master` (Lockstep).

---

## [4.0.1] - 2026-12-08 - Geometrie im Sidecar (additiv)

Sidecar-Schema **4.0.1** (`schema_info.version`, Muster `^4\.0\.\d+$` unverändert).
Rein additiv: alle neuen Felder sind optional, bestehende Sidecars und Beispiele
bleiben gültig. **Keine Migration nötig.** Grundlage: E7 = O5, der Sidecar ist die
Wahrheit, auch für die Geometrie. Zweck: Die EVEBI-Übergabe-XML lässt sich allein
aus dem Sidecar erzeugen, ohne Zugriff auf das Autorensystem.

### Added

Alle Felder `readOnly` an **jeder** Fundstelle, auch an der Property neben einem
`$ref` (`scripts/build-paths.py` liest `readOnly` nur an der Property). Die Felder
kommen aus dem Autorensystem und werden beim Export neu berechnet.

- **`boundaries[].geometry_3d`** (`polygon_3d_set`) — Grenzfläche nach Maßbezug
  (DIN 18599-1 Abschnitt 8), **brutto**, Koordinatensystem `project` (Meter, 4
  Nachkommastellen). Die Newell-Normale des äußeren Rings zeigt aus `space_a`
  heraus, Löcher laufen gegenläufig. Gilt nicht für die Heizlast.
- **`boundaries[].source_element`** (`source_ref`) — Quell-Bauteil der Grenze.
- **`boundaries[].section_key`** — geometrisch definierter Abschnitt innerhalb von
  (Bauteil, Raumpaar). Zusammen mit `source_element.source_id` und dem
  **ungeordneten** Raumpaar bildet er den stabilen Schlüssel je Grenze.
- **`boundaries[].openings[].ifc_guid`**, **`.sill_height_m`**, **`.geometry_3d`**.
  Die vorhandenen Felder `width_m`, `height_m`, `area_m2`, `opening_type` bleiben
  unverändert und **ohne** `readOnly`.
- **`storeys[].levels`** — `structural_floor_m` (OKRD0), `finished_floor_m` (OKFF0),
  `structural_ceiling_bottom_m` (UKRD), `structural_ceiling_top_m` (OKRD); nur am
  untersten Geschoss `structural_floor_bottom_m`, nur am obersten
  `finished_floor_above_m`. Kein Wert steht doppelt.
- **`storeys[].footprint_outer`** (`polygon_2d_set`) — Fußabdruck nach Außenmaß.
- **`rooms[].footprint_structural`** (`polygon_2d_set`) — Rohbau-Innenkontur auf OKRD0.
- **`building.terrain_elevation_m`** — Geländeoberkante in Projekt-z.
- Definitionen `ring_3d`, `ring_2d`, `polygon_3d_set`, `polygon_2d_set`, `source_ref`.
- **Validator** (`tools/dwe_validate.py`, Regelsatz 0.2.0, alle Regeln nur Warnung):
  `GEOMETRY_AREA_MISMATCH`, `GEOMETRY_NOT_PLANAR`, `GEOMETRY_NORMAL_MISMATCH`,
  `GEOMETRY_TILT_MISMATCH`, `OPENING_OUTSIDE_BOUNDARY`, `LEVELS_ORDER`,
  `SOURCE_KEY_DUPLICATE`. Je Regel ein Gut- und ein Schlecht-Fall in
  `tools/test_dwe_validate.py`.
- **Golden** `examples/v4.0/quaderhaus-geometrie.json` (synthetisch, KG + EG,
  Gelände-Split, ein Fenster), erzeugt von `scripts/build-example-quaderhaus.py`.
- `schema/v4.0/paths.json` neu erzeugt (4.0.1, 62 neue Pfade, alle `readonly: true`).

### Changed (nur Beschreibungstexte)

- `storeys[].elevation_m`: „Höhe der Bezugsebene aus dem Autorensystem. Die Niveaus
  stehen in `levels`.“ (vorher: „OK Rohdecke“, was der Bestand nicht hielt).
- `boundaries[].geometry`: Hinweis, dass für 3D-Generatoren `geometry_3d` gilt.
- `boundaries[].id`: kein stabiler Schlüssel über Re-Exporte, dafür der Schlüssel aus
  Bauteil, Raumpaar und `section_key`.

### Notes

- `docs/DWE_CONTAINER.md` §2 und §6: Belege aus der Revit-Testphase (Juli) korrigiert.
- Konsumenten: DWEapp muss gebündelte Kopien (`sidecar.schema.v4.json`,
  `paths.v4.json`) und Typen nachziehen, sonst scheitert `schema:check`.

---

## [Unreleased] - Schema v4.0 (.dwe-Container)

### Fixed

- **`api/parsers/ifc_parser.py` wiederhergestellt (23.07.2026)** — `api/main.py`
  importiert `from parsers.ifc_parser import parse_ifc, ifc_geometry_to_dict`, aber
  das Modul fehlte auf `master`: bei der v3-Ablösung (`e1df13d`) wurde `main.py` nie
  auf die neue Parser-Struktur migriert, die Datei blieb nur unter
  `archive/roundtrip_development/ifc_parser.py` erhalten. Der `din18599-api`-Container
  (uvicorn `--reload`, Bind-Mount `api/`) lief dadurch in eine Crash-Loop
  (`ModuleNotFoundError: No module named 'parsers.ifc_parser'`). Wiederhergestellt
  **verbatim** aus dem Archiv (sha256 identisch) — reiner Restore-of-Service.
  Die saubere v3-Migration von `main.py` ist ein **separates Ticket**, weil sie die
  `/parse-ifc`- und `/process`-Contracts anfasst, die die DWEapp konsumiert.

- **Irreführende „psycopg2 fehlt"-Meldung korrigiert (`api/main.py`, 23.07.2026)** —
  der optionale `/db/*`-Router-Import scheiterte nicht an psycopg2 (steht in
  `api/requirements.txt` **und** ist im Image installiert, in `db.py` zusätzlich per
  `try/except` abgesichert), sondern an `No module named 'database'`: der api-only
  Container-Mount (`api/ -> /app`) hat das `database/`-Paket nicht im Python-Pfad.
  Die `except`-Branch hält jetzt den echten `ImportError` fest und meldet ihn, statt
  ihn pauschal psycopg2 anzulasten. **Kein** erzwungenes requirements-Update — der
  DB-Zweig ist bewusst optional (die DWEapp nutzt ihn nicht).

- **BEKANNT/ESKALATION: `/validate` an totem Schema-Pfad (`api/main.py:56`)** —
  `SCHEMA_PATH` zeigt auf `../gebaeude.din18599.schema.json`; diese Datei existiert
  nicht mehr (liegt archiviert unter `archive/old-versions/`, Vor-Versionierungs-Name).
  `/validate` liefert daher 503. **Nicht** stillschweigend umgebogen: welche
  Schema-Version der Endpoint durchsetzen soll (v3.0 = DWEapp-Baseline, v3.1 =
  eingefroren, v4.0 = Greenfield) ist eine **Contract-Entscheidung** für den Master.
  Empfehlung: `schema/v3.1-complete.json`, da die 2.1.0-Pipeline v3.x-Sidecars
  erzeugt und v4.0 (`.dwe`) noch Greenfield ist. Die DWEapp validiert lokal und ist
  davon nicht betroffen.

- **`output.base` als `required` markiert (23.07.2026)** — die `output`-Definition
  listete `base` explizit unter `properties` neben der `patternProperties`-Index-
  Signatur (`[k] -> output_snapshot`). Der Codegen (json2ts) erzeugte daraus ein
  optionales `base?` neben der Index-Signatur, was TypeScript im DWEapp-Konsumenten
  als TS2411 ablehnt (optionale benannte Property nicht der Index-Signatur zuweisbar).
  `base` ist der Ist-Zustands-Anker (Szenarien sind Deltas dagegen), also fachlich
  Pflicht; `output` selbst bleibt top-level optional. Löst den Typgenerator-Konflikt
  ohne Semantikverlust. Nötig für den DWEapp-Sidecar-v4.0-Flip (ADR-029).

### Security

- **`catalog/materials.json` entwertet (22.07.2026)** — 48 der 50 Einträge trugen
  Bemessungswerte aus DIN 4108-4 Tabelle 1 ff. (λ, μ, ρ, c) und standen im
  PUBLIC-Repo. Die frühere Einstufung als „Grenzfall, DIN 4108-4 abgeleitet"
  in `docs/v4/KATALOG_BESTANDSANALYSE.md` war falsch: es sind die Tabellenwerte
  selbst, referenziert als `DIN_4108-4_TAB_2` bis `TAB_8`.
  220 Zahlen wandern per `scripts/split-catalog-values.py` nach
  `catalog/values/materials.values.json` (gitignored). Struktur, Namen,
  Kategorien, Einheiten und `norm_ref` bleiben öffentlich.
- **Guard-Lücke geschlossen** — `materials.json` liegt in `catalog/` statt
  `catalog/core/` und nennt seine Liste `materials` statt `entries`; beide
  Prüfungen sahen die Datei deshalb nie. `check-catalog-structure.py` kennt
  jetzt `SONDERFAELLE` für Kataloge außerhalb von `core/`,
  `split-catalog-values.py` unterstützt abweichende Datei-, Listen- und
  Schlüsselnamen. Regressionstest: ein wieder eingetragener λ-Wert wird
  abgelehnt.
- **Hinweis zur Historie:** Die Git-Historie dieses öffentlichen Repos enthält
  die Werte weiterhin — Entfernen im HEAD genügt dafür nicht. Ob eine
  Historien-Bereinigung nötig ist, wird mit DIN Media bzw. anwaltlich geklärt.
  Gleiche Behandlung wie beim 605-KB-Befund.

### Added

- **`schema/v4.0/manifest.schema.json`** — Container-Manifest der `.dwe`-Datei (ZIP):
  Inhaltsverzeichnis, SHA256-Checksummen, GUID-Konsistenzprüfung IFC↔Sidecar,
  Validierungsgrad. Einzige Datei, die ein Konsument lesen muss, um zu entscheiden
  ob er den Container verarbeiten kann.
- **`schema/v4.0/sidecar.schema.json`** — Sidecar v4.0, Greenfield-Neuentwurf:
  - **`input.boundaries[]`** — Angrenzungsmatrix analog IfcRelSpaceBoundary 2nd Level.
    Wird extern berechnet und lebt im Sidecar; IFC-SpaceBoundaries sind Best-Effort
    und nie Rechengrundlage. Splits bei Raumwechsel, Wechsel der Angrenzungsart
    (Pflicht) und optional Materialwechsel. Geometrie als `z_range` oder `polygon`.
  - **`input.element_groups[]`** — Bauteilgruppen als berechnete Zwischenebene mit
    Koplanaritäts-Fingerprint im Projektsystem. DIN 18599 rechnet auf Gruppen-,
    Heizlast auf Boundary-Ebene. Fachdaten hängen an der Gruppe, nie an der Instanz.
  - **`rooms[].zone_memberships[]`** — Mehrfach-Zonenzugehörigkeit (thermal,
    dwelling_unit, ventilation, fire, acoustic) statt fester Einzel-Refs.
  - **`meta.norm_editions{}`** — Norm-Edition als projektweiter Default je Norm-Teil.
    Referenzen bleiben ohne Editions-Suffix stabil.
  - **`meta.catalogs[]`** + `catalog_ref`/`catalog_source` — reproduzierbare
    Katalogstände; ergänzt durch `zone.used_profile_values`-Snapshot.
  - **`meta.true_north_offset_deg`** + `azimuth_reference: "geographic"` — alle
    exportierten Azimute sind bereits geo-korrigiert, der Fingerprint bleibt im
    Projektsystem.
  - **`meta.ve_method`** — Ermittlungsmethode des beheizten Volumens ist immer zu
    dokumentieren; `room.volume_reported_m3` ist ausdrücklich nur Plausibilitätswert.
  - `adjacency_type`-Enum mit 15 Werten (Fx und Maßbezug im Katalog, nicht im Schema),
    `opening_type`-Enum mit 9 Werten, 5 Validierungsstufen `draft` … `calc_ready`.

- **`schema/v4.0/paths.json`** — generierte Pfad-Whitelist des Sidecars (615 Pfade,
  22 davon abgeleitet). Macht aus der Präfix-Konvention „abgeleitete Pfade nicht
  schreiben" eine prüfbare Liste. Zwei Konsumenten haben denselben Semantikbedarf —
  DWEapps `applyDotPath` und der Python-Export — deshalb liegt das Artefakt im
  Standard-Repo statt in einem der beiden. Erzeugt von `scripts/build-paths.py`,
  per `--check` in der CI verriegelt. Die Semantik kommt aus dem Schema
  (`readOnly`), nicht aus dem Generator.
- **`readOnly: true`** (Draft-07-Standardkeyword) auf `input.openings_index`,
  `element_groups[].aggregates` und `openings[].geg_reference_row`. Vererbt sich
  auf den Teilbaum und ist damit die Quelle für die `readonly`-Spalte in `paths.json`.

- **W1 — Hüllen- und Geometrie-Kennwerte** (Entscheidungen 22.07.2026):
  `building.airtightness` (n50/q50, Beiblatt 3 T.6.4.2), `building.thermal_mass`
  mit Zonen-Override `zone.thermal_mass` (T.6.6), `building.ground_geometry`
  (B'/P/Einbindetiefe, T.6.5.3/T.6.5.4) plus `boundaries[].ground` je Fläche, und
  `building.envelope_kpis` (H'T, mittlere U-Werte, Fensterflächenanteil) als
  `readOnly`. Der Klassen-Zahlenwert der Gebäudeschwere steht im Katalog, nicht
  im Schema — er ist editionsabhängig.
- **`adjacency_type: "internal_unheated"`** — Grenzfläche zwischen zwei unbeheizten
  Räumen innerhalb der Akte. Nie bilanzrelevant, wird für die vollständige
  Topologie-Dokumentation mitgeführt. Als **innere** Grenze mit
  `space_b_required: true` im Katalog, damit `BOUNDARY_SPACE_B_MISSING` greift.
- **`MEASUREMENT_CLEAR_RELEVANT`** — neue Validator-Warnung: Maßbezug
  `clear_structural` an einer Fläche mit `relevant_18599: true` sperrt
  `calc_ready`, weil die Hüllfläche dann zu klein gerechnet wäre.

### Changed

- **`measurement_reference` um `clear_structural` erweitert** — lichtes Rohbaumaß als
  Übergangszustand für Flächen, deren Umrechnung noch aussteht. Bewusst so benannt
  wie `opening.measurement_rule = "clear_structural"`: dieselbe Sache heißt an beiden
  Stellen gleich. Die Feldbeschreibung sagt jetzt „im Regelfall deterministisch aus
  `adjacency_type`" statt „deterministisch" — der neue Wert ist die dokumentierte
  Ausnahme und wird deshalb von `MEASUREMENT_REFERENCE_MISMATCH` ausgenommen.
- **`building.ngf_m2` / `ve_m3` / `envelope_area_m2`** — Beschreibungen geschärft.
  Sie lasen sich wie abgeleitete Größen („Summe der boundaries[]", „aggregiert aus
  rooms[]"), sind aber **deklarierte** Werte, die der Validator gegen die berechnete
  Summe hält (`ENVELOPE_AREA_MISMATCH`, `NGF_MISMATCH`, `VE_MISMATCH`). Als `readOnly`
  markiert verglichen sie sich gegen ihre eigene Quelle und die Stufe `balanced` wäre
  wertlos — der Unterschied zu `envelope_kpis` steht jetzt an beiden Feldern.
- **`fingerprint.tolerance.normal_decimals` → `angle_tolerance_deg`.** Rundungs-
  Dezimalen sind kein Toleranzmaß: gleich gerundete Werte trennen zwei Wände schon
  ab rund 0,3°, vereinigen aber nie zwei Wände über eine Rundungsgrenze hinweg. Die
  Regel war nicht transitiv und hatte bei `normal_x ≈ 0` einen Vorzeichen-Kipppunkt.
  Die Gruppierung vergleicht jetzt den Winkelabstand zum Gruppen-Repräsentanten;
  `normal_*`/`dist_m` werden in voller Rechenpräzision serialisiert. `tolerance` ist
  auf `additionalProperties: false` gesetzt — ein Sidecar mit `normal_decimals`
  fällt laut durch, statt lautlos den 1°-Default zu bekommen.
  Kein Versions-Bump: v4.0 ist unveröffentlicht, die Änderung fällt in 4.0.0.
- **`FINGERPRINT_COLLISION`** vergleicht Ebenen über den Winkelabstand statt über
  Gleichheit gerundeter Werte. Die Paar-Toleranz ist das Maximum beider Gruppen
  (sonst hängt der Befund von der Listenreihenfolge ab), `|n_a · n_b|` fängt den
  Kanonisierungs-Kipppunkt mit ab, und die Vorsortierung nach Bauteiltyp und
  `|dist|` hält den Aufwand bei vielen Gruppen im Rahmen. Sechs Grenzfälle sind
  in `tools/test_dwe_validate.py` abgesichert.
- **CI (`catalog-guard.yml`)** — der Schema-Check läuft nicht mehr über zwei hart
  verdrahtete Dateien, sondern über `schema/**/*.schema.json` plus die
  `v*-complete.json`. Bewusst kein `**/*.json`: unter `schema/` liegen auch reine
  Datendateien, bei denen `check_schema` vakuum „ok" sagt. Ergänzt um einen Guard
  auf `v3.0-complete.json` (DWEapp liest sie an vier Stellen) und `v3.1-complete.json`,
  sowie um eine Validierung von `catalog/core/*.json` gegen
  `catalog-envelope.schema.json` — das trifft die `catalog_version`-Falle am realen
  Objekt statt vakuum am Schema.

### Removed

- **Schema v3.2 verworfen.** Es war nie in einem Release dokumentiert und hatte zwei
  Defekte: `schema_info.url`-const und `version`-Pattern (`^3\.1\.\d+$`) wurden nie
  hochgezogen — das Schema lehnte seine eigene Version ab — und `step_refs[]` verwies
  auf `scenarios[].steps[].id`, was in keiner Version existierte. Beide v3.2-Felder
  (`funding_entry.step_refs[]`, `status_erweitert`) sind in v4.0 übernommen, `steps[]`
  dort erstmals als echte Struktur unter `scenarios[]` definiert.
- **v2.1 / v2.2 / v2.3** samt zugehörigen Migrations-Dokumenten nach
  `archive/schema-legacy/` verschoben.

### Notes

- v3.0 und v3.1 bleiben eingefroren in Betrieb, bis DWEapp auf v4.0 umgestellt ist.
  DWEapp generiert seine TS-Typen aus **v3.0** (`scripts/schema-check.mjs`) — diese
  Datei darf bis dahin nicht entfernt werden.
- v4.0 ist bewusst **kein** abwärtskompatibler Diff auf v3.x. Ein Migrationsskript ist
  keine Release-Pflicht; die Parser-Anpassung ist ein eigenes Arbeitspaket.
- Katalog-Format ist noch offen — siehe [docs/v4/KATALOG_BESTANDSANALYSE.md](docs/v4/KATALOG_BESTANDSANALYSE.md).

---

## [3.1.0] - 2026-04-13

### Added

#### Schema v3.1 (abwärtskompatibel zu v3.0)

- **`input.energy_certificate`** — Energieausweis-Daten (Typ `VERBRAUCH` oder `BEDARF`),
  alle Felder optional. `source` = `MANUAL_ENTRY | PDF_UPLOAD | NEXTCLOUD_LINK` für
  Audit-Trail (typischer Fall: Energieberater tippt Werte aus einem PDF ab).
- **`input.targets`** — freie Zielwerte (`FINAL_ENERGY_KWH_M2A`, `PRIMARY_ENERGY_KWH_M2A`,
  `CO2_KG_M2A`, `HEATING_ENERGY_KWH_M2A`, `OTHER`) mit Jahr und Source-Typ. Gedacht für
  den "nur IFC vorhanden"-Fall, wo noch keine Messwerte existieren.

### Changed

- `schema_info.$id` const + `version` pattern auf v3.1 hochgezogen.

### Migration

Siehe [schema/MIGRATION_v3.0_to_v3.1.md](schema/MIGRATION_v3.0_to_v3.1.md).
Jedes valide v3.0-Sidecar ist auch ein valides v3.1-Sidecar — keine Änderung an
bestehenden Dateien nötig.

---

## [3.0.0] - 2026-04-10

### 🏛️ Gebäudeakte-Release

**Additiv zu v2.3 — jedes valide v2.3-Sidecar ist auch ein valides v3.0-Sidecar.**
Erweitert das Schema um die für die energetische Gebäudeakte nötigen Sektionen
(Dokumente, Förderungen, Sanierungsfahrplan, SLA-Kontext).

### Added

#### Schema v3.0 — neue Top-Level-Sektionen

- **`documents[]`** — Pläne, Nachweise, Fotos, Rechnungen, Förderdokumente als
  Cloud-Links. Nutzt logische `storage_ref`-Pfade, die ein Storage-Resolver-Service
  auf Nextcloud, S3 o.ä. auflöst (Provider-Wechsel = nur Resolver-Config ändern).
- **`funding[]`** — Förderungen (BEG, KfW, BAFA) als Hybrid-Modell: technische
  Zuordnung im Sidecar + `erpnext_ref` zum ERPNext-Datensatz (Source of Truth für
  Finanzen) + `snapshot` mit letztem Sync-Stand (n8n-Workflow).
- **`roadmap`** — Sanierungsfahrplan mit priorisierten Schritten (`steps[]`), inkl.
  geplantem Jahr, Status, Priorität und geschätzten Kosten.
- **`sla_context`** — Brücke zur SLA-Sandbox: abgeleitete Parameter (BGF, WE, BT,
  Gebäudeart) und Mapping von Sidecar-Szenarien auf SLA-Szenarien + Maßnahmen.

#### Neue Definitions

`document`, `funding_entry`, `roadmap_step` — wiederverwendbare Strukturen für die
neuen Sektionen.

#### Datenbank (`database/schema.sql`)

- Statistik-Spalten auf `din18599.sidecars`: `document_count`, `funding_count`,
  `roadmap_step_count` (beim Import befüllt, vermeiden JSONB-Aggregation in Listen).
- Spiegelung der Stat-Felder in `din18599.v_projects_overview`.
- Helper-Funktionen für direkten Zugriff ohne Client-Side-JSONB-Logik:
  - `din18599.get_documents(sidecar_id)`
  - `din18599.get_funding(sidecar_id)`
  - `din18599.get_roadmap_steps(sidecar_id)`
  - `din18599.sum_approved_funding(sidecar_id)`

### Changed

- `schema_info.$id` auf `https://din18599-ifc.de/schema/v3.0/complete`,
  `version` pattern auf `^3\.0\.\d+$`.
- `database/schema.sql` Header auf v3.0, Kommentare aktualisiert.

### Migration

Siehe [schema/MIGRATION_v2.3_to_v3.0.md](schema/MIGRATION_v2.3_to_v3.0.md).

**Datenbank-Hinweis:** Bestehende Datenbanken benötigen ein Migrationsskript
(`ALTER TABLE` für die 3 neuen Statistik-Spalten + `CREATE FUNCTION` für die
Helper). `schema.sql` allein ist nur für frische Deployments autoritativ.

### Notes

- v2.1, v2.2 und v2.3 wurden zwischen v2.0 und v3.0 veröffentlicht, aber nicht im
  CHANGELOG dokumentiert. Siehe Git-History (`git log schema/`) für die Details.

---

## [2.0.0] - 2026-03-27

### 🎉 Major Release - Production Ready

**Vollständige Überarbeitung des Schemas und der Dokumentation**

### Added

#### Schema v2.0
- **LOD-Konzept** (Level of Detail 100-500) für verschiedene Planungsphasen
- **Varianten-Management** (Delta-Modell: Base + Scenarios)
- **Layer Structures** (Schichtaufbauten von außen nach innen)
- **Materials erweitert** (STANDARD + AIR_LAYER nach EN ISO 6946)
- **Wärmebrücken-Typen** (DEFAULT, REDUCED, DETAILED)
- **u_value_override** für manuelle U-Wert-Überschreibung
- **construction_catalog_ref** für Katalog-Referenzen
- **data_quality** Metadaten (geometry, envelope, systems)

#### Kataloge
- **Bundesanzeiger 2020** Katalog (97 U-Wert-Referenzen, BEG-konform)
- Katalog-Schema (`$schema: https://din18599-ifc.de/schema/catalog/v1`)
- 10 Baualtersklassen (bis 1918 bis ab 2010)
- Opake Bauteile (Wände, Dächer, Decken, Bodenplatten)
- Transparente Bauteile (Fenster, Türen)

#### Beispiele
- **LOD 100** - Schnellschätzung (Minimal-Input, Katalog-basiert)
- **LOD 200** - iSFP Bestandsaufnahme (Begehung, Bundesanzeiger)
- **LOD 300** - Sanierungsvarianten (Delta-Modell, Schichtaufbauten)
- **LOD 400** - GEG-Nachweis (Vollständig, Produktdatenblätter)

#### Viewer
- **Beispiel-Auswahl** Dropdown (LOD 100-400)
- **Bauteilliste** mit U-Werten und IFC GUIDs
- **Wärmebrücken-Analyse** (Ø ΔU_WB, Typen-Verteilung)
- **Fenster-Liste** (U_g, U_f, g-Wert, Rahmenanteil)

#### Dokumentation
- **ARCHITECTURE.md** - 5-Layer-Architektur, DB-Schema, Deployment
- **IFC_SIDECAR_LINK.md** - GUID-Mapping, Datenfluss, Best Practices
- **LOD_GUIDE.md** - LOD 100-500 Definitionen, Use Cases, Genauigkeit
- **KATALOG_VERWENDUNG.md** - Bundesanzeiger, Custom Catalogs
- **CONTRIBUTING.md** - Contribution Guidelines
- **CHANGELOG.md** - Versionshistorie (diese Datei)

#### Pläne & Konzepte
- **master-implementierung.md** - Master-Plan (LOD + Layer Structures)
- **ifc-viewer-integration-konzept.md** - IFC-Viewer Integration (Option C)
- **schichtaufbau-architektur.md** - Schichtaufbau-Konzept
- **lod-defaults-kataloge.md** - LOD-Konzept + Bundesanzeiger

### Changed

- **Schema-Struktur** - oneOf für Legacy vs. Varianten-Format
- **Materials** - `type` Feld hinzugefügt (STANDARD | AIR_LAYER)
- **Air Layers** - EN ISO 6946 konforme Luftschichten
- **README.md** - Vollständig überarbeitet (v2.0 Features, Quick Start)
- **Lizenz** - Von MIT zu Apache 2.0 (Patent-Klausel)

### Fixed

- **Validator** - Alle Ausgaben auf Deutsch übersetzt
- **API** - Alle Responses auf Deutsch übersetzt
- **Parameter-Matrix** - Feldnamen konsistent (`_kwh_a` Suffix)

### Deprecated

- **Legacy Format** - Einzelne Datei ohne Varianten (weiterhin unterstützt via oneOf)

---

## [1.0.0] - 2024-XX-XX

### Added

- **Initiales JSON Schema** (Draft-07)
- **Parameter-Matrix** (DIN 18599 Teil 1-10)
- **Python Validator** (CLI-Tool)
- **Web Viewer** (HTML/JS, Drag & Drop)
- **FastAPI Service** (REST-API für Validierung)
- **Beispiel-Datei** (musterhaus.din18599.json)
- **README.md** (Projekt-Übersicht)
- **LICENSE** (MIT)

### Schema v1.0

- **meta** - Projekt-Metadaten
- **input** - Eingabedaten (Zonen, Bauteile, Systeme)
- **output** - Ergebnisdaten (Energiebilanz, Kennwerte)
- **climate_location** - Klimadaten (Postleitzahl, TRY-Region)
- **zones** - Thermische Zonen
- **elements** - Opake Bauteile (U-Werte)
- **windows** - Transparente Bauteile
- **materials** - Materialien (λ, ρ, Ökobaudat)
- **systems** - Wärmeerzeuger
- **distribution** - Wärmeverteilung
- **dhw** - Trinkwarmwasser
- **ventilation** - Lüftung
- **lighting** - Beleuchtung
- **automation** - Gebäudeautomation
- **pv** - Photovoltaik

---

## [Unreleased]

### Geplant für v2.1

- **Validator-Erweiterung** (GUID-Checks, Referenz-Checks, LOD-Validierung)
- **Viewer-Erweiterung** (Layer Structures Visualisierung, Materials-Liste, LOD-Badge)
- **Editing MVP** (Inline-Edit U-Werte, Save/Export JSON)

### Geplant für v2.2

- **Schichtaufbau-Editor** (Modal, Drag-to-Reorder, Live U-Wert-Berechnung)
- **API-Erweiterung** (OpenAPI/Swagger, Merge-Endpoint)
- **Docker Compose** (Lokale Entwicklungsumgebung)

### Geplant für v3.0 (Optional)

- **IFC-Viewer Integration** (xeokit, GUID-Highlighting, Click-to-inspect)
- **IFC-Geometrie-Extraktion** (Normalenvektor → Orientierung, Flächen-Berechnung)
- **Multi-User-Editing** (WebSockets, Real-Time Collaboration)

---

## Versionsschema

**Format:** `MAJOR.MINOR.PATCH`

- **MAJOR:** Breaking Changes (Schema-Änderungen, API-Änderungen)
- **MINOR:** Neue Features (abwärtskompatibel)
- **PATCH:** Bugfixes (keine neuen Features)

**Beispiele:**
- `1.0.0` → `2.0.0` - Schema v2.0 (Breaking Changes)
- `2.0.0` → `2.1.0` - Validator-Erweiterung (neue Features)
- `2.1.0` → `2.1.1` - Bugfix (U-Wert-Berechnung korrigiert)

---

## Links

- **Repository:** https://github.com/DWEBeratungGmbH/din18599-ifc
- **Issues:** https://github.com/DWEBeratungGmbH/din18599-ifc/issues
- **Discussions:** https://github.com/DWEBeratungGmbH/din18599-ifc/discussions
- **Releases:** https://github.com/DWEBeratungGmbH/din18599-ifc/releases

---

[2.0.0]: https://github.com/DWEBeratungGmbH/din18599-ifc/releases/tag/v2.0.0
[1.0.0]: https://github.com/DWEBeratungGmbH/din18599-ifc/releases/tag/v1.0.0
[Unreleased]: https://github.com/DWEBeratungGmbH/din18599-ifc/compare/v2.0.0...HEAD
