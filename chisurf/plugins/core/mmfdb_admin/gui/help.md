# MMFDB Admin

Look after the records of the database (MMFDB, Multiparametric Fluorescence Database): samples and their chemistry, experiments and their data, provenance,
users, curated spectra and the workflow records (studies, protocols, lifecycle,
calibrations, reagent lots, pipelines). MMFDB Admin is a client: every change is
made by the MMFDB server, which checks who you are and what you may do.

You need the account of an administrator.

## Steps

1. Enter the [server](chisurf:tool/mmfdb_admin#host) and your account, and press **Login**. The [dot](chisurf:tool/mmfdb_admin#status_dot) turns green.
2. Choose a panel on the left, for example [Samples](chisurf:tool/mmfdb_admin#nav.sample).
3. Click a [row](chisurf:tool/mmfdb_admin#table_rows) and edit the [fields](chisurf:tool/mmfdb_admin#description). Each field is saved when you leave it.
4. To see where data came from, open [Raw Data](chisurf:tool/mmfdb_admin#nav.raw_data) and choose [Use as provenance seed](chisurf:tool/mmfdb_admin#use_as_seed).

## Signing in

The toolbar names the server (**Host** and **Port**, or a base URL for a
standalone server), the **User** and a **Password**. **Login** connects and signs
in (so does **Enter** in any of the four fields): a session this ChiSurf process
already holds is reused, an account that may sign in without a password needs
none, and otherwise the login dialog asks.
**...** opens that dialog directly (its *Advanced* fold changes user, host and
ports). **Logout** drops the session. The dot is green when connected, yellow
while connecting and red when not.

MMFDB Admin is for **administrators**. A user who is not one is signed in but
refused: the panels stay empty and the status bar says why. While no
administrator exists yet (a fresh database) anyone may administer it.

Passwords are never stored by MMFDB Admin.

## The rail

The left rail lists the panels, grouped as the database is: *Samples &
chemistry*, *Experiments & data*, *Provenance*, *Administration* and *Workflows &
QC*. Type in **Search...** to find one. **Back** and **Next** in the status bar
step through the rail. A panel loads when you first open it; **Refresh** reloads
the open one.

## Results

A change is stored in the database at once and is seen by everybody who uses it. Before a large change, use **File → Backup database**.

## Problems

- The panels are empty: your account is not that of an administrator.
- A record cannot be deleted: another one refers to it. Delete or change that one first.
- The dot is red: the server cannot be reached. Check host and port.

## Entity panels

Most panels are one table of the database (Samples, Experiments, Setups, Raw
Data, Users, ...). The **table** lists its records: click a row to open it in the
**form** below, click a header to sort, type in the filter box to keep the
matching rows, right-click the header to choose columns. Drag the bar between
table and form to share the space.

The form's fields come from the mmCIF dictionary (the FLR / PDBx categories), so
a field's tooltip is its dictionary definition. **An edit is saved when you
commit the field** (Enter, or a click elsewhere): there is no Save button. Read-only entities (raw data, products, analyses, objects, projects,
the setup's channels) show their fields read-only. Hover a row to see the record's
UUID, when it has one.

An **underlined** cell names another record (a sample's condition, an
experiment's setup): **double-click** it to open that record in its own panel.

**New** creates a record at once (an `untitled_N` id you then rename, or an id
the server assigns) and opens it. **Delete** deletes the **ticked** rows, after
asking.

Some entities have their own actions:

| Panel | Actions |
|---|---|
| Users | **Change password** (administrators need a medium-strength password and cannot be cleared), **Jump to branch** (start a branch at a recorded operation and make it the user's active branch) |
| Branches | **Set head** |
| Raw Data, Processed Products | **Copy ID**, **Reveal** (open the file or URL), **Use as provenance seed**, **Validate** (set the validation status), **Delete** (soft delete, asks) |
| Processed Products | **Open in ndX** (the product's file or folder; *Save → Burst IDs* there records the selection against the product) |
| Analyses | **Copy ID**, **Details** (parameters and input / output products), **Use as provenance seed** |
| Objects | **Copy UUID**, **Reveal** (a downloaded copy; the server path is never shown), **Delete object** (drops one reference while others remain) |
| Experiments | **Experiment data / links** sub-table under the form: **Add data**, **Save data**, **Delete data** (asks), **Open data**; click a cell to edit it |
| Setups | **Validate setup** (the server checks name and version; the result shows below the button) |
| Projects | **Archived versions** table: **Restore project to ChiSurf** (the picked version, else the latest) and **Delete archived version** (only the picked one, asks) |
| every panel (right-click a row, or Shift+F10) | **Copy row**, **Copy selected cell**, **Copy checked IDs**, **Select all rows**, **Check all**, **Uncheck all**, **Invert checks** |

## The other panels

* **Overview** — the connection, the database's location, schema and counts, and
  samples without a description.
* **All items** — every record of every type; double-click a row to open it.
* **Measurements** — raw data, processing runs and processed products together.
* **Sample Metadata** — one sample's key / value / details rows. Pick a key from
  the mmCIF catalogue (type in the list to filter it) or type your own in the
  table; **Known values** offers values other samples use for the key.
  **Save all** writes the rows.
* **Spectra** — curate fluorophores, filters, dichroics, detectors and light
  sources: **Approve**, **Reject**, the **Review queue**, **AI triage**
  (deterministic checks), **Import ref. set**, **Find Duplicates** (merge
  near-duplicates into a primary; a progress bar with **Cancel** while it
  searches). Tick rows to overlay their spectra. **Search** lists as you type
  (with **Auto** on; turn it off for a large database and press Enter).
  Right-click a row for **Open details**, **Copy selected row** / **cell**,
  **Copy checked IDs**, **Check** / **Uncheck selected rows**, the tick helpers,
  **Select all rows** and **Clear selection**.
* **Provenance Graph** — pick a seed (type and ID) and load its **upstream**,
  **downstream** or **full** graph; export it as JSON or a ZIP archive. *Use as
  provenance seed* on a record loads it here directly. Click a node or an edge
  (in the graph or the table) to read its record on the right.
* **Import / Export** — import a PDBx / PDB-IHM / FLR CIF file, export the sample
  selected in Samples as FLR CIF (validated first; a validation that cannot run
  says so and asks), preview it, export the sample table. **Demo data…** fills
  the database with the packaged synthetic smFRET burst tables (metadata
  examples with lineage, after asking).
* **eLabFTW** — connect to an eLabFTW notebook (the API key is kept in memory
  only), list its experiments (**Refresh**, or Enter in the search box), import
  ticked experiments, export ours.
* **Studies**, **Protocols**, **Lifecycle**, **Calibrations**, **Reagent Lots**,
  **Pipelines** — the workflow and QC records.

## Menus

**File**: Import, Export selected sample, Backup database, Reset (replaces the
user database with the curated source; a backup is written first and the
default administrator restored), Close. **Settings**: Reset window layout.
**Help**: this help, the guided tour, About.

## Learn more

- Theory: [The measurement database: records, provenance and who may change them](docs/concepts/measurement_database.md)
- Theory: [The flrCIF and MMFDB vocabulary](docs/concepts/flrcif_vocabulary.md)
- Guide: [Administering the measurement database: MMFDB Admin](docs/guides/102_mmfdb_admin.md)
