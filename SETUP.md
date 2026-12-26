# Setup Guide

## Requirements

- **Python 3.12, 3.13 or 3.14** (the tested range; the tested PySide6 6.11.0 does not install on 3.15)
- **libxcb-cursor0** (Linux only — required by PySide6/Qt for the GUI). **Not needed on macOS or Windows:**

```bash
sudo apt install libxcb-cursor0
```

> **macOS / Apple Silicon:** no extra system libraries are needed; every dependency has a native arm64 wheel. macOS's
> own `python3` (from the Xcode command line tools) is too old, so install a current one, e.g. with
> [Homebrew](https://brew.sh): `brew install git python@3.13`. The full walk-through is
> **Migrating to a New Machine** below.

## Python Libraries

| Library | Version | Purpose |
|---|---|---|
| `astroquery` | 0.4.11 | SIMBAD star lookups, NASA Exoplanet Archive queries, JPL Horizons ephemeris |
| `astropy` | 7.2.0 | Required by astroquery; astronomical data types and units |
| `requests` | 2.33.1 | HTTP calls to Hypatia Catalog API and NASA TAP endpoints |
| `PySide6` | 6.11.0 | Qt-based GUI (`gui_main.py`) |
| `matplotlib` | 3.10.8 | Embedded visualizations in the GUI (HZ diagrams, orbital maps, star maps, abundance charts) |
| `numpy` | 2.4.4 | Numeric arrays for the 3D star-map and abundance visualizations (imported directly by `gui/visualizations/plot_helpers.py`) |
| `pyvo` | 1.8.1 | GAVO TAP async jobs for the GCNS import (option 58 — Gaia Catalogue of Nearby Stars) |
| `pytest` | — | Test runner only (`venv/bin/python -m pytest`); the app itself does not need it |

> Versions above are the tested baseline; `requirements.txt` pins only the matplotlib range (`>=3.6,<4`) and otherwise installs the latest compatible release of each library. A fresh install today therefore gets newer, untested versions (including a new astropy major version, 8.x). Installation step 3 shows how to install the tested ones.

### Optional — Dust / ISM extra (Phase T2, WSL/Linux; macOS untested)

The 3D interstellar-dust query path — `query.py dust-sightline` / `dust-between`, the route planners'
`--weight dust`, and the dust-map fetch (CLI **option 59** / GUI **Utilities → Fetch Dust Map Data**) — needs
a separate **optional** extra, `requirements-dust.txt`:

| Library | Purpose |
|---|---|
| `dustmaps` | 3D Galactic dust maps (Leike 2020 + Edenhofer 2024) |
| `healpy` | HEALPix support required by `dustmaps` (Edenhofer map) |
| `h5py`, `scipy`, `progressbar2`, `six`, `tqdm` | `dustmaps` dependencies |

It is **not** in base `requirements.txt`. It is developed and tested **on WSL/Linux only**: `dustmaps` requires `healpy`, which
has **no native-Windows pip wheel**. On **macOS 14+ (Apple Silicon)** `healpy` does have wheels and the app checks only that
the extra imports, not the OS, so it should work there, but nobody has run it yet. A native-Windows checkout keeps the entire stellar layer working and just
skips the dust path behind an import gate (the dust subcommands/panel return a clean "install the dust extra"
message). `astropy`/`numpy`/`requests` are already in the base requirements. Install it on top of the base —
see Installation step 4.

Native Windows can instead serve the dust `query.py` subcommands (and `--weight dust`/`blend`) from a
conda-forge/micromamba env: install the dust set there (healpy etc. from conda-forge; `dustmaps` itself via
`pip install --no-deps`, since conda-forge has no win-64 dustmaps) and point **`SPACE_APP_DUST_PYTHON`** at its interpreter —
`query.py` re-dispatches just those commands to it (a no-op wherever the extra imports). One-time steps:
`DUST_WINDOWS_MICROMAMBA_PLAN.md` Part A (the native-Windows verification is still pending).

## Installation

1. **Clone or download** the repository to your local machine:

```bash
git clone https://github.com/gregbarnette-cyber/SpaceAndScienceFictionApp.git
cd SpaceAndScienceFictionApp
```

2. **Create and activate a virtual environment:**

```bash
python3 -m venv venv
source venv/bin/activate
```

On macOS with Homebrew use `python3.13 -m venv venv`; on Windows activate with `venv\Scripts\activate`.

3. **Install dependencies** using pip:

```bash
pip install -r requirements.txt
```

To get the tested versions instead of the newest ones (recommended on a new machine):

```bash
pip install -r requirements.txt PySide6==6.11.0 astroquery==0.4.11 astropy==7.2.0 \
    numpy==2.4.4 matplotlib==3.10.8 pyvo==1.8.1 requests==2.33.1
```

4. **(Optional) Install the Dust / ISM extra** — only for the Phase T2 dust path, in a **WSL/Linux** venv (or, untested, macOS 14+; see the optional-extra note above):

```bash
pip install -r requirements-dust.txt
```

This pulls `dustmaps` + `healpy` (and `h5py`/`scipy`/…). On **native Windows it fails** (no `healpy` pip wheel) — that is expected (or use the micromamba route above); the rest of the app is unaffected. After installing, fetch the map data via **CLI option 59 (Fetch Dust Map Data)** or the GUI **Utilities → Fetch Dust Map Data** panel. The maps are large (Leike 2020 ~2.4 GB, Edenhofer 2024 ~3.2 GB) and hosted on **Zenodo**, which bandwidth-throttles large downloads (~0.5 MB/s) and can't resume a broken transfer — so the GUI panel shows copyable, **resumable** `aria2c -c` / `wget -c` commands for a faster manual download into `data/dust/` (then click **Check Status**, which verifies the md5 and reuses the file). See the "Dust / ISM" section of `docs/integration.md`.

## Running the Application

**GUI (recommended):**
```bash
python gui_main.py
```

**CLI:**
```bash
python main.py
```

**JSON dispatcher** (for integration with other tools):
```bash
python query.py <subcommand> [arguments]
```

See `docs/integration.md` for all `query.py` subcommands and output format.

## Data Files

The following CSV files must be present in the project directory. They are auto-imported into the local SQLite database on first run, **except `hwc.csv` and `missionExocat.csv`**, which you import once with options 52 and 53 (GUI: Utilities):

| File | Used By |
|---|---|
| `spTypeHyperLM.csv` | Option 14 — Honorverse Hyper Limits |
| `missionExocat.csv` | Options 2, 5 — Mission Exocat Stars (**not** auto-seeded: run option 53) |
| `hwc.csv` | Option 6 — Habitable Worlds Catalog (**not** auto-seeded: run option 52) |
| `planetInfo.csv` | Seeds the `planets` table → Option 11 — Solar System Planets |
| `moonInfo.csv` | Seeds the `moons` table → Option 11 — Moon Data |
| `dwarfPlanetInfo.csv` | Seeds the `dwarf_planets` table → Option 11 — Dwarf Planets |
| `asteroidsInfo.csv` | Seeds the `asteroids` table → Option 11 — Major Asteroids |
| `gouldDesignations.csv` | Seeds the `gould_designations` table → the Gould designation block on the SIMBAD lookup (Phase AO; frozen 1879 data, no import option) |

> **Main-sequence reference data (CR-30)** is not a root CSV: options 8, 9, 12 (and every main-sequence relation) read the WB-owned S1 / MIST v2.5 / BHAC15-factor files in `data/cr30/` directly, md5-checked at load (`core/ms_reference_tables.py`); the `ms_reference_*` DB tables are display mirrors only. The old `propertiesOfMainSequenceStars.csv` is still in the repo but is read by nothing.

> The four solar-system CSVs (planets, moons, dwarf planets, asteroids) are the **seed source only**. Option 11 (and `query.py solar-system`) read the SQLite tables, not the CSVs — see the auto-seed caveat under *Migrating to a New Machine* below. *(`main.py`'s CLI copy of option 11 still reads the CSVs directly; it was never migrated and the CLI menu is deprecated.)*

> **Note:** The `star_systems` database table is populated by running **Option 50 (Star Systems DB Query)** from the menu. Options 18 and 19 (Stars within a Distance) require this table to have data. Option 51 can export the table to `starSystems.csv` if needed.

## Migrating to a New Machine

The code comes down with `git clone`, but the **local SQLite database (`data/space_app.db`) is gitignored and does not transfer with the repo**. Rebuilding it from scratch is slow:

- **Option 50 (Star Systems DB Query)** runs 17 sequential SIMBAD criteria queries (several minutes, network-bound).
- **Option 58 (Import GCNS Data)** pulls ~331k rows from GAVO TAP (~55–65 MB added to the DB). CR-26's `exclusion-*` blend detection reads this table — without it the X-ray tier's blend family reads as failed (`not_authoritative`).
- **Import Hypatia Cache** (GUI utility) makes ~112 throttled API calls (~14k stars / ~245k abundance rows).
- **Option 59 (Fetch Dust Map Data)** — *only if you use the optional dust extra* — downloads ~5.6 GB of map files into `data/dust/` (also gitignored). These don't live in `space_app.db`; copy the `data/dust/` directory across (or re-fetch) the same way.

To skip all of that, **copy the database from the old machine**. Step by step, for a new Mac:

1. **On the old machine**, close the app, commit and push all work, and make a clean copy of the database. The app uses
   SQLite's WAL mode, so copying `space_app.db` while something has it open can miss recent changes; this can't. Run it
   from the repo root; it writes `~/space_app-copy.db` (~260 MB):

   ```bash
   venv/bin/python -c "import sqlite3, pathlib; s = sqlite3.connect('data/space_app.db'); d = sqlite3.connect(pathlib.Path.home() / 'space_app-copy.db'); s.backup(d); d.close(); s.close()"
   ```

2. **On the Mac**, install Python and clone. Keep both repos side by side in one folder, because
   `scifiWorldBuilding-Claude/bin/sfq` looks for this app next to it:

   ```bash
   brew install git python@3.13
   mkdir -p ~/Claude && cd ~/Claude
   git clone https://github.com/gregbarnette-cyber/SpaceAndScienceFictionApp.git
   git clone https://github.com/gregbarnette-cyber/scifiWorldBuilding-Claude.git
   cd SpaceAndScienceFictionApp
   python3.13 -m venv venv && source venv/bin/activate
   ```

   (Skip the second clone if you don't use that repo.) Then run Installation step 3. Always create a new `venv/`; never copy one between machines.

3. **Copy across what git does not carry:**

   | What | Where it goes on the Mac | Needed? |
   |---|---|---|
   | the database copy from step 1 | `data/space_app.db` (rename it) | Yes, unless you want to rebuild it |
   | `data/dust/` (~5.3 GB) | same path | Only for the dust extra |
   | Gaia login | `~/.config/space_app/gaia_credentials` | Optional: re-enter it, see **Optional — ESA Gaia archive login** |
   | Besançon login | `~/.zshenv` | Optional: re-enter it, see **Optional — Besançon Galaxy Model login** |
   | `coordination-channel.md` (beside the repos, in no repo) | `~/Claude/` | Only for the two-repo Claude workflow |
   | `~/.claude/projects/<repo path with dashes>/memory/` | same place, but the folder name follows the Mac's repo path (`-Users-<you>-Claude-SpaceAndScienceFictionApp`) | Only to keep Claude Code's memory |

   `data/oec/`, `data/research_priors/` and `data/catalog_cache/` are caches and can be left behind. Don't copy
   `~/.config/space_app/cds_mirror` unless CDS is still down (see the TEMPORARY section below).

4. **Check it:**

   ```bash
   venv/bin/python query.py solar-system > /dev/null && echo OK
   venv/bin/python gui_main.py
   venv/bin/python -m pytest -q
   ```

   In the GUI, open **Utilities → Database Table Status** to see that the tables arrived. The test suite is offline and
   takes ~11–14 min on the WSL box.

Paths under `/home/greg/Claude/` become `/Users/<you>/Claude/` on a Mac. The app itself doesn't hard-code them, but the
examples in `docs/integration.md`, the coordination-channel path in `CLAUDE.md` and four opt-in live tests
(`test_cr24_live`, `test_cr25_live`, `test_cr26_live`, `test_cr30_live`) do.

If you don't copy the DB, the app still works: the reference CSVs travel with the repo and auto-seed on first run. Run
options 52 and 53 once (HWC and Mission Exocat are not auto-seeded), and options 50 / 58 and the Hypatia import when you
need those features.

> **Auto-seed only fires on an EMPTY table.** `_auto_seed` (`core/db.py`) skips any table where `COUNT(*) > 0`, so on a machine whose DB already exists, a `git pull` that **changes** a reference CSV has no effect — the new rows are ignored silently, with no error. This is not the fresh-clone case (which seeds correctly); it is the *already-set-up second machine* case.
>
> After pulling a commit that touches a reference CSV, run the matching import utility to force the replace:
>
> | changed CSV | run |
> |---|---|
> | `planetInfo.csv`, `moonInfo.csv`, `dwarfPlanetInfo.csv`, `asteroidsInfo.csv` | **Option 55** — Import Solar System Data |
> | `hwc.csv` | **Option 52** — Import HWC Data |
> | `missionExocat.csv` | **Option 53** — Import Mission Exocat Data |
> | `data/cr30/*` | **Option 54** — Import CR-30 Reference Tables (optional — the `ms_reference_*` mirrors also re-seed on their own when a file's md5 changes) |
> | `spTypeHyperLM.csv` | **Option 56** — Import Honorverse Hyper Limits |
>
> Each does `DELETE` + bulk `INSERT` in one transaction, so it picks up appended rows *and* corrected cells. (`gouldDesignations.csv` has no import option — it is frozen 1879 data; drop the `gould_designations` table to re-seed it.)

## Where the credentials live

Locations only: **never put a value in this file or anywhere else in a repo.** None of these travel with `git clone`.

| Credential | On the old (WSL) machine | On a new Mac | Used by |
|---|---|---|---|
| ESA Gaia username + password | `~/.config/space_app/gaia_credentials` (line 1 user, line 2 password) | same path; see the next section | This app (optional) |
| `BESANCON_USER` / `BESANCON_PASS` | `~/.zshenv`, `~/.zshrc`, `~/.bashrc` | `~/.zshenv`; see **Optional — Besançon Galaxy Model login** | This app, `besancon-query` only (optional) |
| `BRAVE_API_KEY` | `~/.zshrc`, `~/.bashrc`, and `env` in `~/.claude/settings.json` | `~/.zshenv` | Claude Code's Brave web search, not this app |
| `ADS_API_TOKEN` | `~/.zshrc`, `~/.bashrc` | `~/.zshenv` | Not this app (research tooling) |
| `OPENALEX_API_KEY` | `~/.zshrc`, `~/.bashrc` | `~/.zshenv` | Not this app (research tooling) |
| GitHub login | `~/.config/gh/hosts.yml` | don't copy: run `gh auth login` | `gh` |
| Claude Code login | `~/.claude/.credentials.json` | don't copy: sign in again | Claude Code |

- On the Mac, keep the environment variables in `~/.zshenv` only, so there is one copy to maintain.
- Make the files readable only by you: `chmod 600 ~/.zshenv` (on the old machine also `~/.zshrc` and `~/.bashrc`).
- View or edit them in an editor in your own terminal. Printing them inside a Claude Code session puts the values in its history.

## Optional — ESA Gaia archive login (permanent, 2026-11)

A free ESA Gaia archive account (https://www.cosmos.esa.int/web/gaia-users/register1) gives every Gaia query:
- its own 50-job queue (anonymous users share one pool worldwide, which causes HTTP 429s at busy times)
- a 120-minute async limit
- no 50,000-row cap

To use it, paste this block into a terminal. It asks for the username and password, so the password is neither shown nor
saved in the shell history. Run it in your own terminal, not through a Claude Code session:

```bash
( umask 077; mkdir -p ~/.config/space_app
  printf 'ESA username: '; IFS= read -r u
  printf 'ESA password (hidden): '; IFS= read -rs p; echo
  printf '%s\n%s\n' "$u" "$p" > ~/.config/space_app/gaia_credentials
  chmod 700 ~/.config/space_app; chmod 600 ~/.config/space_app/gaia_credentials )
```

The file has two lines: username, then password. Check it with `venv/bin/python query.py gaia-jobs`: it prints `[gaia-login] logged in` and never prints the password. After
a rejected password the app stays anonymous for 6 hours; once the file is fixed, delete
`~/.config/space_app/gaia_login_failed` to retry at once.

- `SPACE_APP_GAIA_CREDENTIALS=<path>` points elsewhere; an empty value forces anonymous.
- Without the file the app runs anonymously, exactly as before, and a login problem never breaks a query.
- `query.py gaia-jobs [--cleanup]` lists or cleans the app's own leftover `space_app-*` jobs.
- Details: `docs/integration.md`, **Gaia login**.

## Optional — Besançon Galaxy Model login

Only `query.py besancon-query` needs this. Register at https://model.obs-besancon.fr/ws/subscribe.php. The app reads
`BESANCON_USER` and `BESANCON_PASS` from the environment; put them in `~/.zshenv` (the Mac's default shell is zsh) so
subprocesses inherit them. Again in your own terminal, once:

```bash
( umask 077
  printf 'Besancon username: '; IFS= read -r u
  printf 'Besancon password (hidden): '; IFS= read -rs p; echo
  printf 'export BESANCON_USER=%q\nexport BESANCON_PASS=%q\n' "$u" "$p" >> ~/.zshenv
  chmod 600 ~/.zshenv )
```

Open a new terminal afterwards. Without them, `besancon-query` returns an error and everything else works.

Never commit either login or put it in a file inside the repo.

## TEMPORARY — CDS mirror mode (CDS outage, 2026-11)

While CDS Strasbourg is down, `touch ~/.config/space_app/cds_mirror` routes SIMBAD to `simbad.harvard.edu` and
VizieR to `vizier.idia.ac.za`. `rm` it (and restart an open GUI) to go back to CDS. X-Match has no mirror. Details:
`docs/integration.md`, **TEMPORARY — CDS mirror mode**. This section is removed by `CDS_RESTORE_PLAN.md`.

## Notes

- An internet connection is required for SIMBAD, NASA Exoplanet Archive, JPL Horizons, and Hypatia Catalog queries.
- The local SQLite database is created automatically on first run at `data/space_app.db` under the repo root (the `data/` directory is gitignored, except `data/cr24/`, `data/cr26/` and `data/cr30/` — the WB-owned CR-24 V_ISM, CR-26 wind-model and CR-30 main-sequence reference files, committed and md5-checked at load). Set the `SPACE_APP_DB` environment variable to override this path (see `docs/integration.md`).
- The `backups/` directory holds manual CSV snapshots (e.g. `starSystemsBackup-*.csv`, `templateStarSystems.csv`) that are **not** read by the app — they are retained for reference only.
- The **dust / ISM path is optional and tested on WSL/Linux only** (`requirements-dust.txt`; see above for macOS — native Windows can reach the dust `query.py` subcommands only through the `SPACE_APP_DUST_PYTHON` micromamba re-dispatch). Without it installed, every other feature works normally and the dust subcommands/panel are simply gated off. The dust map cache lives at `data/dust/` (gitignored) and is fetch-once/offline-after.
