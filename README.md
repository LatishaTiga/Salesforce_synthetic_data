# Synthetic Salesforce CRM Generator

Production-grade Python generator for synthetic Salesforce-style CRM data for a global B2B technical services company. The generator models standard Salesforce objects, realistic object relationships, long consultative services sales cycles, renewals, support cases, delivery-driven retention, campaign attribution, stakeholder mapping, and intentionally messy enterprise CRM data.

`rows` is now an account anchor, not a generic object-row count. For example, `python3 main.py generate --rows 500` targets roughly 500 base accounts and scales the rest of the Salesforce graph proportionally.

## What It Generates

The generator produces these Salesforce-style objects:

- `Account`
- `Lead`
- `Contact`
- `User`
- `Opportunity`
- `OpportunityContactRole`
- `OpportunityHistory`
- `Task`
- `Event`
- `Case`
- `Campaign`
- `CampaignMember`
- `Contract`

The model is built for:

- forecasting
- funnel analysis
- RevOps simulation
- attribution analysis
- stakeholder mapping
- opportunity progression analysis
- churn and expansion modeling
- AI copilot and coaching scenarios
- stage velocity and delivery quality analytics

## Medium-Scale Mode

For `--rows 500`, the generator is calibrated for medium-scale simulation mode with approximately:

- `Account`: 500 base rows before duplicate injection
- `User`: 40-70
- `Lead`: 8,000-15,000
- `Contact`: 3,000-7,000
- `Opportunity`: 2,000-5,000
- `OpportunityContactRole`: 6,000-20,000
- `OpportunityHistory`: 15,000-50,000
- `Task`: 25,000-100,000
- `Event`: 10,000-40,000
- `Case`: 3,000-12,000
- `Campaign`: 100-300
- `CampaignMember`: 15,000-80,000
- `Contract`: 500-2,000

The scaling is not uniform. Larger accounts generate more contacts, opportunities, committee members, activities, contracts, and support cases through heavy-tailed per-account distributions.

## Architecture

The code is organized around a deterministic generation context and object-specific generators:

- [synthetic_sf/context.py](/Users/ltiga/projects/salesforce%20data/synthetic_sf/context.py)
- [synthetic_sf/priors.py](/Users/ltiga/projects/salesforce%20data/synthetic_sf/priors.py)
- [synthetic_sf/generators/dataset.py](/Users/ltiga/projects/salesforce%20data/synthetic_sf/generators/dataset.py)
- [synthetic_sf/validators/rules.py](/Users/ltiga/projects/salesforce%20data/synthetic_sf/validators/rules.py)
- [synthetic_sf/io.py](/Users/ltiga/projects/salesforce%20data/synthetic_sf/io.py)
- [synthetic_sf/schemas/sqlalchemy_schema.py](/Users/ltiga/projects/salesforce%20data/synthetic_sf/schemas/sqlalchemy_schema.py)

Generation flow:

1. Load priors from `configs/priors.yaml`.
2. Seed `numpy` and `faker` for reproducibility.
3. Generate users, campaigns, leads, accounts, contacts, opportunities, stage history, OCRs, contracts, cases, and activities.
4. Recompute account health and expansion likelihood from delivery outcomes.
5. Inject realistic dirty-data issues at low rates.
6. Export CSV, Parquet, and SQLite outputs with a manifest hash.

Key scaling behavior:

- contact counts per account use heavy-tailed account-size and complexity signals
- opportunity counts per account use a gamma-poisson mixture
- committee size grows with ACV and account complexity
- activities per opportunity use negative-binomial sampling conditioned on ACV, committee size, region, and cycle length
- support cases scale with employee count, won-contract footprint, deployment activity, and managed-services likelihood

## Priors Mapping

Every statistical prior is loaded dynamically from `configs/priors.yaml` and used directly in generation logic.

| Prior | Used In | How It Maps |
|---|---|---|
| `visitor_to_lead_rate` | Lead, Campaign | Controls how often campaign activity generates leads versus direct-origin leads. |
| `lead_to_mql_conversion` | Lead | Shapes lead progression from raw lead to contacted/MQL-like states. |
| `mql_to_sql_conversion` | Lead, Opportunity | Controls lead conversion into account/contact/opportunity using time-decay after delayed follow-up. |
| `pipeline_coverage_ratio` | Reserved for forecast tuning | Loaded and available for future pipeline-volume calibration. |
| `velocity_by_lead_source` | Opportunity | Changes sales-cycle duration by source, with referrals moving faster than outbound. |
| `win_probability_by_acv` | Opportunity | Sets the base logistic win chance as ACV grows. |
| `sales_cycle_duration` | Opportunity | Drives total cycle duration for services deals. |
| `stage_duration_proportions` | OpportunityHistory | Splits the cycle across stage buckets and stage history timestamps. |
| `post_proposal_win_rate_modifier` | Opportunity | Increases win probability for deals that reach proposal and negotiation. |
| `buying_committee_size` | OpportunityContactRole | Controls stakeholder committee size per opportunity. |
| `win_rate_multithreading_modifier` | Opportunity | Adjusts win rate based on deal multithreading depth. |
| `internal_team_size` | Reserved for future team-selling extension | Loaded and available for richer seller-team modeling. |
| `digital_interaction_regional_scalar` | Task, Event | Scales touchpoint volume by region. |
| `regional_churn_risk_modifier` | Case, Account, Contract | Increases support and churn pressure for higher-risk regions. |
| `touchpoints_per_deal` | Task, Event | Controls activity volume per opportunity. |

## Dirty Data Behavior

The generator intentionally injects realistic CRM issues:

- duplicate accounts with altered naming
- inconsistent capitalization
- stale open opportunities with slipped close dates
- missing `NextStep` values
- invalid phone formatting
- delayed task logging
- orphan references at low rates
- stale contacts with outdated activity dates

These show up as warnings in validation rather than hard failures.

## Commands

```bash
python3 main.py generate --rows 100
python3 main.py validate
python3 main.py export parquet
python3 main.py profile
python3 main.py tune-priors
pytest
```

Important CLI notes:

- `generate` writes `csv/`, `parquet/`, `salesforce.db`, and `manifest.json` into `outputs/latest` by default.
- `validate` checks picklists, dates, FK integrity, stage coherence, impossible transitions, probability ranges, and deterministic regeneration from the saved seed.
- `validate` also includes statistical checks for funnel consistency, ACV sanity, stage timing, activity-per-opportunity, regional mix, and win-rate calibration.
- `export` can target `csv`, `parquet`, `sqlite`, or `all`.
- `profile` emits object counts, relationship cardinality summaries, regional mix, ACV percentiles, and stage velocity.
- `tune-priors` writes a YAML recommendation file without modifying the source priors.

## Output Layout

The default sample dataset lives in:

- [outputs/latest/manifest.json](/Users/ltiga/projects/salesforce%20data/outputs/latest/manifest.json)
- [outputs/latest/csv](/Users/ltiga/projects/salesforce%20data/outputs/latest/csv)
- [outputs/latest/parquet](/Users/ltiga/projects/salesforce%20data/outputs/latest/parquet)
- [outputs/latest/salesforce.db](/Users/ltiga/projects/salesforce%20data/outputs/latest/salesforce.db)

## Validation Model

Hard validation rules:

- valid picklists
- probability within `0..100`
- no impossible opportunity stage transitions
- terminal stage and `IsClosed` / `IsWon` coherence
- date ordering consistency

Soft validation rules:

- orphan references introduced intentionally for dirty-data realism
- delayed activity logging

Statistical validation rules:

- opportunity stage distribution
- conversion funnel consistency
- ACV distribution sanity
- stage-duration sanity
- activity-per-opportunity calibration
- regional distribution checks
- win-rate calibration

`validate` returns `valid=true` when hard rules pass and `strict_valid=true` only when warnings are absent.

## Scale Notes

The current implementation is optimized for a realistic initial synthetic snapshot and modular scale-out:

- deterministic seeding
- YAML-driven statistical behavior
- per-object generators
- dataframe-based export
- SQLAlchemy schema metadata
- reusable manifest hash for reproducibility checks

For 10K to multi-million row scale, the same architecture can be extended with chunked generation, batched export writers, and optional database-backed staging without changing the object model or prior-loading contract.
