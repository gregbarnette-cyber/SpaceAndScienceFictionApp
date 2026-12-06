# Gaia DR4 — Candidate Features (HELD)

**Status:** HELD — not to be built until (1) WB reviews these candidates via the coordination channel and
(2) the Gaia archive overload has cleared (2026-12-06: sync queue routinely full — "maximum number of
synchronous queued jobs (150) reached").
**Evaluated:** 2026-12-06 (DR4 opened 2026-12-02 in the Gaia ESA Archive, schema `gaiadr4`).
**Nothing built.** This file is an inventory + evaluation, not a plan.

---

## 0. Baseline — what DR4 did *not* break

- `gaiadr3` is still served (as are `gaiadr1`, `gaiadr2`, `gaiaedr3`). Live probes on 2026-12-06 confirmed all
  four tables the app reads still answer: `gaiadr3.gaia_source`, `gaiadr3.nss_two_body_orbit`,
  `gaiadr3.binary_masses`, `gaiadr3.astrophysical_parameters`.
- `core.shared`'s designation prefix map captures only `Gaia EDR3 ` / `Gaia DR3 `; a SIMBAD `Gaia DR4 <id>`
  identifier is not captured, so it cannot be mistaken for a DR3 source_id.
- **Access-rule change (archive-wide):** anonymous users are now capped at **50,000 rows per query**
  (authenticated: unlimited rows, 120 min async, 5 active queries, 20 GB jobs). The app's only bulk Gaia pull
  is the `close-binary-census` NSS sweep (`core/binary.py::_census_nss`); within 100 pc it returns 4,224 rows,
  so it is safe. An anonymous census past roughly 300 pc could hit the cap. The Part B ESA Gaia login
  (`core/gaia_auth.py`) removes the cap. A possible small follow-up: flag `truncated` when an anonymous async
  result comes back with exactly 50,000 rows.

## 1. Cross-cutting rule for any DR4 work

**DR4 source_ids are independent of DR3.** ESA warns that the DR4 record with the same `source_id` as a DR3
source is *not* necessarily that star. The app keys everything on DR3 ids (SIMBAD `Gaia DR3 …`, GCNS
`gaia_source_id`, VizieR I/355). Any DR4 lookup must bridge through
**`gaiadr4.dr3_neighbourhood`** (`source_id`, `dr3_source_id`, `magnitude_difference`, `angular_distance`,
`proper_motion_propagation`, `probable_match`), filtering on `probable_match`. A DR4 source can have zero,
one, or (rarely) several DR3 counterparts. That case needs an explicit rule, which is WB's decision.

DR4 also ships **no pre-computed external crossmatches** (2MASS, AllWISE, PS1). ESA's workaround is
DR4 → `dr3_neighbourhood` → the DR3 crossmatch tables.

---

## 2. Candidate features

Ranked by fit to the app. Row counts are from live `COUNT(*)` queries on 2026-12-06 unless noted.

### A. `gaiadr4.nearest_stars_dynamics`: nearby-star dynamics (RECOMMENDED FIRST)

- **What:** 1,077 rows (some stars have more than one row per model; Proxima Cen appears 3×). The table is
  curated and reaches out to 29.07 pc. Per star it gives `common_name`, `gliese`, `hip`, `simbad`,
  `dr3_source_id` (so no bridge table is needed), `sptype`, `teff`, `mass`, `radius`, `distance_pc`,
  `multiplicity`, `objtype`, `model_type`, galactic position and velocity (`gal_u/v/w`, `gal_vel_u/v/w`),
  `vtan`, the Hipparcos–Gaia proper-motion anomaly (`hg_pma_*`, `hg_pma_snr`), astrometric acceleration and
  jerk (`accel_*`, `jerk_*`, with SNRs), perspective acceleration, gravitational redshift (`grav_shift`),
  convective shift, `rv_spect`/`rv_astrom`, and `j/h/k_mag`.
- **Why it fits:** the app is built around nearby stars. This is a vetted mass/radius/kinematics/
  unseen-companion table for the same volume that GCNS, the dossier, kinematics, multiplicity and the
  exclusion work already cover.
- **Possible surfaces:**
  - a new `query.py` subcommand (per-star lookup + list);
  - a dossier section;
  - a new mass-tier rung for the stellar-mass ladder (would change WB-visible `mass_provenance`, so it needs WB);
  - an unseen-companion signal for `multiplicity` (acceleration / PM-anomaly SNR);
  - an optional offline SQLite table + import option, like GCNS. At about 1k rows it can be cached.
- **Open questions for WB:**
  - how to handle multiple `model_type` rows per star;
  - where it ranks in the mass ladder compared with FLAME / CR-30;
  - whether it is a new tier or display-only.

### B. Upgrade the existing Gaia reads to DR4

This replaces data the app already uses rather than adding a feature, but it changes WB-visible numbers.

| App use today (DR3) | DR4 successor | Schema notes |
|---|---|---|
| `astrophysical_parameters` (`core/catalog.py::gaia_astrophysical`, the FLAME tier, dossier age) | `gaiadr4.ap_xp` (GSP-Phot + FLAME) and `gaiadr4.ap_rvs` (GSP-Spec + `*_flame_spec`) | The `teff/logg/mh/radius/distance_gspphot` and `mass/radius/lum/age_flame(+_lower/_upper)`, `evolstage_flame` columns keep their names. **`ra`/`dec` are absent** from `ap_xp`. New columns include `gravredshift_flame`, `bc_flame`, `*_flame_model`, `teff_espucd` / `youthindex_espucd` (ultracool dwarfs) and `ew_espels_halpha` |
| `binary_masses` (`core/catalog.py` mass cross-check) | `gaiadr4.nss_masses` (4,323,300 rows, per ESA Cosmos) | `m1/m2` (+ lower/upper), `m1_ref`, `combination_method`, `flag`, `fluxratio`, plus new `exoplanet_candidate_hrd_proba` and `lowmass_candidate_hrd_proba` |
| `nss_two_body_orbit` (`core/binary.py` per-star orbit + census) | `gaiadr4.nss_two_body_orbit` (5,901,111 rows, per ESA Cosmos) | **`nss_solution_type` → `solution_type`**, with a new `subtype`. Thiele–Innes, `semi_amplitude_*`, `parallax`, `significance`, `ra`/`dec` are unchanged. New `_supp` table and `tuwe` column |
| `gaia_source` (`binary.py` coords, `xray_catalog.py`) | `gaiadr4.gaia_source` | `parallax`, `pm*`, `ruwe`, `radial_velocity`, `phot_g_mean_mag`, `bp_rp` persist. New per-field `*_origin` columns and `unreliable_astrometry` / `unreliable_g_photometry` flags. GSP-Phot Teff is no longer here |
| — | `gaiadr4.rvs_two_body_orbit` (new, 638,966 rows, per ESA Cosmos) | RVS spectroscopic binary orbits |

- **Impact:** FLAME masses, ages and luminosities, NSS orbits and mass cross-checks all shift (66-month
  baseline instead of 34). This affects the shared FLAME tier ladder (CR-23), CR-27.3 `lum_flame`, the dossier
  age, `binary-orbit`, `close-binary-census` and stability. The anchors in the CR test batteries would move.
- **Open questions for WB:**
  - DR3 → DR4 cut-over, or DR4-first with DR3 fallback?
  - the bridge rule from §1;
  - whether a `gaia_release` provenance field is added to every Gaia-sourced output;
  - whether the FLAME age caveat (η Cas A) still holds in DR4.

### C. Multiplicity: resolved pairs, higher-order systems, optical pairs

- `gaiadr4.resolved_pair_orbit` (480 rows): full visual-binary orbits with `mass_primary`, `mass_secondary`,
  `mass_ratio` and bounds, period, semi-major axis, eccentricity and inclination.
- `gaiadr4.nss_resolved_pair` (new): physically bound resolved pairs, with relative motion, curvature and
  acceleration-based fractional masses.
- `gaiadr4.nss_multiple_orbits` (new): solutions with more than two bodies (triples and higher).
- `gaiadr4.nss_multiplicity` (new): `number_of_pairs` and `related_sources` per source.
- `gaiadr4.optical_pair` (new): line-of-sight (unbound) pairs, the opposite signal.
- **Why it fits:** CR-20's tri-state `multiplicity_class` / `bound_multiple`, binary stability, and the
  census's `--include` routes. `optical_pair` gives an affirmative *optical* verdict, and
  `nss_multiple_orbits` covers hierarchical systems the two-body path cannot.
- **Open questions for WB:**
  - how these feed the tri-state (CR-20 hint set);
  - whether they become new census routes.

### D. `gaiadr4.gaia_exoplanet_candidates`: Gaia astrometric planet candidates

- **What:** 9,595 rows: `gaia_candidate_id` (e.g. `Gaia-ASOI-00094`), `gaia_confirmed_id`, `known_system`,
  `solution_type` (Orbital / OrbitalAlternative / OrbitalPoorlyConstrained), `origin` (selection criteria,
  e.g. `ExoProba;PDark`) and `comments`. It pairs with `nss_masses.exoplanet_candidate_hrd_proba` for m2.
- **Why it fits:** the dossier's planet section, the exoplanet surfaces, `detection`, and `exoplanet-batch`
  (CR-8). Gaia candidates are an astrometric population that NASA Exoplanet Archive transit and RV lists miss.
- **Open questions for WB:**
  - candidates vs confirmed labelling (CR-9 disposition fields);
  - whether to show them alongside NASA, HWC and OEC planets, or in a separate block.

### E. `gaiadr4.bh_two_body_orbit`: dormant black-hole binaries

- **What:** 126 rows: `gaia_black_hole_name`, `gaia_black_hole_candidate_id`, `m1`/`m2` (+ bounds), the full
  orbit (period, eccentricity, inclination, `semi_major_axis`), astrometric/spectroscopic mass functions,
  `parallax`, `refute_reason`, `confidence_level` and `notes`. Press coverage says DR4 reveals 23–26
  previously unknown dormant black holes.
- **Why it fits:** the `black_hole` calculator pack (Phase AI). It also gives the worldbuilding repo a list
  of real nearby black-hole locations. A natural `query.py` list/lookup subcommand, optionally fed straight
  into the black-hole calculators.
- **Open questions for WB:** whether it is wanted, and the distance or `confidence_level` filters.

### F. `gaiadr4.vari_flaring_star`: Gaia flare detections

- **What:** 89,355 rows: `num_flares`, `flares_time`, flare amplitudes in G/BP/RP, quiescent levels, etc.
- **Why it fits:** CR-25/CR-26 decide a star's wind state ("active") mainly from SIMBAD otypes
  (`Fl*`, `UV*`, `BY*`, `RS*`, `Er*`). A Gaia-detected flare would be an independent activity signal that
  doesn't depend on SIMBAD, which helps while CDS is out.
- **Risk:** this changes the auto-detect in the CR-25 wind-wiring, which affects WB's exclusion outputs.
  It would need a CR.
- **Open questions for WB:** a new `wind_otype_source` value, and the minimum number of flares to count as active.

### G. `gaiadr4.vari_planetary_transit`: Gaia transit candidates

- **What:** 1,007 rows: `transit_period`, `transit_depth`, `transit_duration`, `transit_reference_time` and
  `num_in_transit`.
- **Why it fits:** a minor addition to D (the exoplanet surfaces). Low priority.

---

## 3. Evaluated and not recommended

- `total_galactic_extinction_map(_opt)`, `interstellar_medium_params`: 2D total extinction. The Phase T
  3D dust maps (Leike 2020, Edenhofer 2024) are better for sightlines between stars.
- The epoch DataLink products (`epoch_astrometry`, `epoch_photometry`, `rvs_epoch_spectrum`,
  `xp_epoch_spectrum`, …): no app consumer.
- The gravitational-lens, galaxy, QSO, CRF4, simulation (`gum_*`), solar-system-object and auxiliary tables:
  out of scope.
- There is no DR4 successor to GCNS. A, `nearest_stars_dynamics`, is the closest analogue, but it covers
  only 29 pc compared with GCNS's 100 pc.
- **Due in 2027:** `cluster_members`, `cluster_means`, `epoch_photometry_time_delays`.

## 4. Recommended order (subject to WB)

**A → B → C**, then D / E as WB wants, then F (needs a CR-25 change) and G.

## 5. Gate checklist before any build

- [ ] Post a WB message on the coordination channel listing A–G; get WB's picks and answers to the open questions.
- [ ] The Gaia archive is no longer rejecting sync jobs (re-probe `SELECT TOP 1 source_id FROM gaiadr4.gaia_source`).
- [ ] Check https://www.cosmos.esa.int/web/gaia/dr4-known-issues for anything affecting the chosen tables.
- [ ] Re-read the DR4 data model for the chosen tables (column units and null semantics):
      https://gea.esac.esa.int/archive/documentation/GDR4/Gaia_archive/chap_datamodel/
- [ ] Respect the guardrails: `core/catalog.py` stays the only `astroquery.gaia` importer; tests stay
      anonymous; all Gaia calls stay inside the CR-19 bounds.

## Sources

- ESA Cosmos — Gaia DR4 content: https://www.cosmos.esa.int/web/gaia/dr4
- ESA Cosmos — Gaia Data Release 4: https://www.cosmos.esa.int/web/gaia/data-release-4
- Gaia DR4 archive paper: https://arxiv.org/html/2612.02808
- Gaia DR4 Content and Properties: https://arxiv.org/pdf/2612.06191
- Gaia DR4 astrophysical parameters: https://arxiv.org/pdf/2612.04802
- Live `tap_schema` / `COUNT(*)` probes against https://gea.esac.esa.int/tap-server/tap (2026-12-06)
