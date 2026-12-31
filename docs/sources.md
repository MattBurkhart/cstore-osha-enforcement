# Sources

*Written by `scripts/stage0_sources.py` from the cached catalog and metadata. Do not edit by hand; run `make stage0`.*

Grades: **Sourced** means read from the publisher's own page or metadata. **Derived** means computed here from sourced data. **Judgment** means a rule this project chose because the publisher does not state one.

## The API

| Fact | Value | Source | Grade |
|---|---|---|---|
| Catalog | `https://apiprod.dol.gov/v4/datasets` (no key; paged; 45 datasets) | Catalog itself, retrieved 2026-11-21 | Sourced |
| Data | `https://apiprod.dol.gov/v4/get/<agency>/<endpoint>/<format>` | DOL API User Guide, last updated 08/05/2024 | Sourced |
| Metadata | `https://apiprod.dol.gov/v4/get/<agency>/<endpoint>/json/metadata` | DOL API User Guide | Sourced |
| Key | Query parameter `X-API-KEY`. As a request header it is refused (HTTP 401) | DOL API User Guide; header refusal tested 2026-11-21 | Sourced |
| Records per request | 10,000 records or 5 MB, whichever comes first | DOL API User Guide; portal FAQ | Sourced |
| Requests | 10 requests each 10 minutes | Portal FAQ (`dataportal.dol.gov/faq`, "Updated: July 2025") | Sourced |
| Paging and filters | `limit`, `offset`, `fields`, `sort`, `sort_by`, `filter_object` (eq, neq, gt, lt, in, not_in, like; and / or) | DOL API User Guide | Sourced |
| No matching rows | HTTP 204 with an empty body | Observed 2026-11-21 | Sourced |
| Key sharing | Forbidden, including in public code repositories | DOL API User Guide | Sourced |

Because the key travels in the URL, the client never stores or prints a request URL as sent. The manifest records the keyless form.

## Datasets

| Dataset | Catalog id | Endpoint | Table | Stated frequency | Catalog published_at | Catalog updated_at | Fields |
|---|---|---|---|---|---|---|---|
| Inspection | 10334 | `get/OSHA/inspection/json` | OSHA_inspection | Daily | 2026-06-03T20:33:20 | 2026-06-03T20:33:45 | 36 |
| Violation | 10338 | `get/OSHA/violation/json` | OSHA_violation | Daily | 2026-06-03T20:47:07 | 2026-06-03T20:48:44 | 29 |

### Update dates

The catalog dates above are when the catalog entry was last published, not when the rows were last loaded. The rows carry their own load timestamp (`load_dt`):

| Observation | Value | Grade |
|---|---|---|
| Newest inspection `open_date` in the table | 2026-11-17 | Sourced |
| `load_dt` of the newest inspections | 2026-11-20T00:20:28 | Sourced |
| Newest violation `load_dt` | 2026-11-20T00:24:28 | Sourced |
| Retrieved | 2026-11-21 |  |

The metadata does not state how long an inspection takes to appear, or when a recent period can be treated as complete. The dates above show the table is loaded daily and holds inspections opened a few days before retrieval. Completeness of the latest months is not established here; stage 3 tests it against published totals.

## Fields the pipeline uses

Source for every row: the portal's metadata for that dataset (`get/OSHA/<endpoint>/json/metadata`), cached under `data/raw/reference/`. Grade: Sourced.

### `inspection`

| Field | Name | Type | Portal description | Allowed values | Used for |
|---|---|---|---|---|---|
| `activity_nr` | Activity NR | number | Unique identifier for the inspection |  | Stage 0: Inspection identifier; the paging sort key and the link to violations |
| `reporting_id` | Reporting ID | varchar | Identifies the OSHA federal or state reporting jurisdiction |  | Stage 0: Separates federal from State Plan inspections (third digit) |
| `site_state` | Site State | varchar | State postal abbreviation of site inspected |  | Stage 0: State of the inspected site |
| `owner_type` | Owner Type | varchar | A=Private. B=LocalGovt. C=StateGovt. D=Federal | A;Private\|B;LocalGovt\|C;StateGovt\|D;Federal | Stage 0: Private, local government, state government or federal employer |
| `open_date` | Open Date | date | Indicates when the inspection was started. |  | Stage 0: Date the inspection started; sets the fiscal year |
| `load_dt` | Load Date Timestamp | timestamp_ntz | Load Date Timestamp |  | Stage 0: When the record was last loaded; shows how fresh the table is |
| `naics_code` | NAICS Code | varchar | The unique code number that is assigned to the NAICS. |  | Stage 1: Industry code; the scope filter |
| `sic_code` | SIC | varchar | SIC code |  | Stage 1: Older industry code; shows what was recorded before NAICS |
| `insp_scope` | Inspection Scope | varchar | A=Complete.B=Partial.C=Records.D=NoInspection | A;Complete\|B;Partial\|C;Records\|D;NoInspection | Stage 2: D marks a record where no inspection took place; stage 6 also splits by the other codes |
| `insp_type` | Inspection Type | varchar | A=Accident. B=Complaint. C=Referral. D=Monitoring. E=Variance. F=FollowUp. G=Unprog Rel. H=Planned. I=Prog Related. J=Unprog Other. K=Prog Other. L=Other-L. M=Fat/Cat. N=Unprog Emph | A;Accident\|B;Complaint\|C;Referral\|D;Monitoring\|E;Variance\|F;FollowUp\|G;Unprog Rel\|H;Planned\|I;Prog Related\|J;Unprog Other\|K;Prog Other\|L;Other-L\|M;Fat/Cat | Stage 3: Complaint, referral, planned and so on. Stage 3: to look for the source of the difference. Stage 6: the check of the result by type of inspection |
| `why_no_insp` | Why No Inspection | varchar | A=No Insp/Not Found.B=No Insp/Out of Business.C=No Insp/Process Inactive.D=No Insp/10 or Fewer Empe.E=No Insp/Denied Entry.F=No Insp/SIC not on PG.G=No Insp/Exempt Voluntary.H=No Insp/NonExempt Consult.I=No Insp/Other.J=No Insp/Employer Exempted By Appropriation Act | A;No Insp/Not Found\|B;No Insp/Out of Business\|C;No Insp/Process Inactive\|D;No Insp/10 or Fewer Empe\|E;No Insp/Denied Entry\|F;No Insp/SIC not on PG\|G;No Insp/Exempt Voluntary\|H;No Insp/NonExempt Consult\|I;No Insp/Other\|J;No Insp/Employer Exempted By Appropriation Act | Stage 3: Reason no inspection took place; only to look for the source of the stage 3 difference |
| `safety_hlth` | Safety/Health | varchar | Safety/Health indicator (S=Safety. H=Health) | H;health\|S;safety | Stage 3: Safety or health inspection; only to look for the source of the stage 3 difference |

### `violation`

| Field | Name | Type | Portal description | Allowed values | Used for |
|---|---|---|---|---|---|
| `activity_nr` | Activity NR | number | Unique identifier for each inspection |  | Stage 2: Links a citation to its inspection |
| `citation_id` | Citation ID | varchar | Identifies the citation number. item number. and item group of the issued citation. |  | Stage 2: Citation, item and group number within an inspection (used at stage 6) |
| `delete_flag` | Delete Flag | varchar | Violation Deleted Indicator | X;Deleted | Stage 2: X marks a deleted citation, which is excluded |
| `standard` | Standard | varchar | OSHA Standard Cited |  | Stage 2: OSHA standard cited (used at stage 6) |
| `viol_type` | Violation Type | varchar | Violation Type | S;Serious\|W;Willful\|R;Repeat\|O;Other\|U;Unclassified | Stage 2: Serious, willful, repeat, other or unclassified (used at stage 6) |
| `issuance_date` | Issuance Date | date | Citation Issuance Date |  | Stage 2: Date the citation was issued (used at stage 6) |
| `load_dt` | Load Date Timestamp | timestamp_ntz | The date the load was completed. |  | Stage 0: When the record was last loaded; shows how fresh the table is |

## Federal or State Plan

The metadata has no field that says which program ran an inspection. `state_flag` is described there as "not populated". `reporting_id` "identifies the OSHA federal or state reporting jurisdiction", but the metadata does not publish its coding.

**Rule (Sourced):** the third digit of the seven-digit `reporting_id` is 5 for a State Plan office. Source: the FAQ of the retired `enforcedata.dol.gov` (OSHA question 4), as captured by the Internet Archive on 2026-02-22: `web.archive.org/web/20260222152243/https://enforcedata.dol.gov/views/faq.php`. It says the first two digits are the region, every State Plan office has 5 as the third digit, federal offices have 1, 2 or 3, and `state_flag` should not be used.

**Two details beyond that source (Judgment):** any third digit other than 5 is treated as federal (a few rows carry 0 or 7); and a six-digit value, which has lost its leading zero, is padded back to seven digits before the rule is applied.

**Evidence (Derived):** the 10,000 most recently opened inspections, split by the rule and set against OSHA's own State Plan lists (`osha.gov/stateplans`, read 2026-11-21). Full table by state: `data/derived/stage0_jurisdiction_by_state.csv`.

| Where the site is | Employer | Federal by the rule | State Plan by the rule |
|---|---|---|---|
| Federal OSHA state | federal agency | 22 | 0 |
| Federal OSHA state | private | 2632 | 4 |
| Federal OSHA state | state or local government | 1 | 0 |
| State Plan, all sectors | federal agency | 91 | 0 |
| State Plan, all sectors | private | 101 | 5088 |
| State Plan, all sectors | state or local government | 0 | 430 |
| State Plan, government workers only | federal agency | 3 | 0 |
| State Plan, government workers only | private | 1265 | 1 |
| State Plan, government workers only | state or local government | 0 | 362 |

## Other sources

| What | Where | Read | Grade |
|---|---|---|---|
| Industry code titles and the 2017 to 2022 concordance | U.S. Census Bureau, `census.gov/naics` | 2026-11-21 | Sourced |
| State Plan lists (22 all-sector, 7 government-only) | `osha.gov/stateplans` | 2026-11-21 | Sourced |
| Inspection field definitions | `osha.gov/data/inspection-detail-definitions` | 2026-11-21 | Sourced |
| The `reporting_id` rule; OSHA began using NAICS on 1 January 2003; the inspection table includes "No Inspection" records; citations appear 30 days after the employer receives them | `enforcedata.dol.gov/views/faq.php`, Internet Archive capture of 2026-02-22 | 2026-11-21 | Sourced |
| OSHA has up to six months to issue a citation (same FAQ) | `enforcedata.dol.gov/views/faq.php`, Internet Archive capture of 2026-02-22 | 2026-11-21 | Sourced |
| Published federal inspection totals, and their breakdown by type of inspection | `osha.gov/enforcement/2019-enforcement-summary` and the 2021, 2022, 2023, 2024 and current pages; `osha.gov/data/commonstats` for the second FY2024 figure. The statistics table of each page is cached as served (`pipeline/published.py`); the whole page is not, because osha.gov refuses scripted requests | 2026-11-21; excerpts cached 2026-11-22 | Sourced |
| State Plan approval dates; the Virgin Islands gave up private-sector coverage on 2003-07-01 | `osha.gov/stateplans/approvedstateplans` | 2026-11-21 | Sourced |
| Private establishments by state and year (the denominator) | BLS Quarterly Census of Employment and Wages, `data.bls.gov/cew/data/api/<year>/a/industry/<code>.csv`; files exist for 2014 to 2025 | 2026-11-21 | Sourced |
| Titles of the cited standards | `osha.gov/laws-regs/regulations/standardnumber/1910` and `.../1904` | 2026-11-21 | Sourced |
| Rates on fewer than 20 events are marked unreliable | CDC WONDER documentation, `wonder.cdc.gov/wonder/help/ucd.html` | 2026-11-21 | Sourced |
| Standard for presenting a proportion: denominator of at least 30; a 95% Clopper-Pearson interval narrower than 0.30; and, where that interval is wider than 0.05, no wider than 130% of the proportion | Parker JD and others, NCHS data presentation standards for proportions, Vital Health Stat 2(175), 2017, `cdc.gov/nchs/data/series/sr_02/sr02_175.pdf`. The report's text was read. Clopper and Pearson's 1934 paper was not; the interval is computed from its definition and tested against that definition | 2026-11-21 | Sourced |
| Method for splitting a change in a share into the part within groups and the part from the mix of groups | Kitagawa EM, Components of a difference between two rates, Journal of the American Statistical Association 50(272), 1955, 1168-1194, `doi.org/10.1080/01621459.1955.10501299`. The citation was checked in Crossref; the paper was not read | 2026-11-21 | Sourced |
| Method for the interval on a difference between two shares (the score method built from two Wilson intervals) | Newcombe RG, Interval estimation for the difference between independent proportions: comparison of eleven methods, Statistics in Medicine 17(8), 1998, 873-890. The citation was checked in Crossref; the paper was not read | 2026-11-21 | Sourced |
| The formula for Newcombe's interval and a worked example (9 of 10 against 3 of 10 gives 0.1705 to 0.8090), both attributed there to pages 876 and 877 of his paper | NCSS, PASS documentation, chapter 216, Confidence Intervals for the Difference Between Two Proportions, `ncss.com/wp-content/themes/ncss/pdf/Procedures/PASS/Confidence_Intervals_for_the_Difference_Between_Two_Proportions.pdf` | 2026-11-21 | Sourced |

## All fields in the portal's metadata

### `inspection` (36 fields)

| Field | Type | Portal description |
|---|---|---|
| `activity_nr` | number | Unique identifier for the inspection |
| `reporting_id` | varchar | Identifies the OSHA federal or state reporting jurisdiction |
| `state_flag` | varchar | The flag used to identify a State. (Note: This field is not populated) |
| `estab_name` | varchar | Establishment being inspected |
| `site_address` | varchar | Street address of site inspected |
| `site_city` | varchar | City of site inspected |
| `site_state` | varchar | State postal abbreviation of site inspected |
| `site_zip` | varchar | Postal zip code of site inspected |
| `owner_type` | varchar | A=Private. B=LocalGovt. C=StateGovt. D=Federal |
| `owner_code` | varchar | Used for owner=D only |
| `adv_notice` | varchar | Y/N/blank |
| `safety_hlth` | varchar | Safety/Health indicator (S=Safety. H=Health) |
| `sic_code` | varchar | SIC code |
| `naics_code` | varchar | The unique code number that is assigned to the NAICS. |
| `insp_type` | varchar | A=Accident. B=Complaint. C=Referral. D=Monitoring. E=Variance. F=FollowUp. G=Unprog Rel. H=Planned. I=Prog Related. J=Unprog Other. K=Prog Other. L=Other-L. M=Fat/Cat. N=Unprog Emph |
| `insp_scope` | varchar | A=Complete.B=Partial.C=Records.D=NoInspection |
| `why_no_insp` | varchar | A=No Insp/Not Found.B=No Insp/Out of Business.C=No Insp/Process Inactive.D=No Insp/10 or Fewer Empe.E=No Insp/Denied Entry.F=No Insp/SIC not on PG.G=No Insp/Exempt Voluntary.H=No Insp/NonExempt Consult.I=No Insp/Other.J=No Insp/Employer Exempted By Appropriation Act |
| `union_status` | varchar | Indicates union representation during inspection (Yes=Y/U/A. No=N/B/blank) |
| `safety_manuf` | varchar | Safety planning guide manufacturing (X/blank) |
| `safety_const` | varchar | Safety planning guide construction (X/blank) |
| `safety_marit` | varchar | Safety planning guide maritime (X/blank) |
| `health_manuf` | varchar | Health planning guide manufacturing (X/blank) |
| `health_const` | varchar | Health planning guide construction (X/blank) |
| `health_marit` | varchar | Health planning guide maritime (X/blank) |
| `migrant` | varchar | Migrant labor inspection (X/blank) |
| `mail_street` | varchar | Mailing address street |
| `mail_city` | varchar | Mailing address city |
| `mail_state` | varchar | Mailing address state postal abbreviation |
| `mail_zip` | varchar | Mailing address postal zip code |
| `host_est_key` | varchar | Internal establishment key |
| `nr_in_estab` | varchar | Number of employees in establishment |
| `open_date` | date | Indicates when the inspection was started. |
| `case_mod_date` | date | Date the inspection or associated violations were last affected by updating (yyyymmdd). Note: this field was only recently added to the database to facilitate the transfer process.  Therefore. case not affected by updating in April. 2004 or later will have zero in this field. |
| `close_conf_date` | date | Closing conference date (yyyymmdd) |
| `close_case_date` | date | Close date of inspection (yyyymmdd) |
| `load_dt` | timestamp_ntz | Load Date Timestamp |

### `violation` (29 fields)

| Field | Type | Portal description |
|---|---|---|
| `activity_nr` | number | Unique identifier for each inspection |
| `citation_id` | varchar | Identifies the citation number. item number. and item group of the issued citation. |
| `delete_flag` | varchar | Violation Deleted Indicator |
| `standard` | varchar | OSHA Standard Cited |
| `viol_type` | varchar | Violation Type |
| `issuance_date` | date | Citation Issuance Date |
| `abate_date` | date | Abatement Due Date |
| `abate_complete` | varchar | Abatement Completion Code |
| `current_penalty` | varchar | Current Penalty Amount |
| `initial_penalty` | varchar | Initial Penalty Amount |
| `contest_date` | date | Date Contested |
| `final_order_date` | date | Final Order Date |
| `nr_instances` | number | Number of Instances |
| `nr_exposed` | number | Number of Employees Exposed |
| `rec` | varchar | Related Event Code |
| `gravity` | varchar | Level of Gravity for Serious Violations |
| `emphasis` | varchar | Emphasis Program Indicator |
| `hazcat` | varchar | General Industry Standard Hazard Category |
| `fta_insp_nr` | number | Failure-To-Abate (FTA) Inspection Number |
| `fta_issuance_date` | date | Failure-To-Abate (FTA) Issuance Date |
| `fta_penalty` | varchar | Failure-To-Abate (FTA) Penalty Amount |
| `fta_contest_date` | date | Failure-To-Abate (FTA) Date Contested |
| `fta_final_order_date` | date | Failure-To-Abate (FTA) Final Order Date |
| `hazsub1` | varchar | Hazardous Substance Code 1 |
| `hazsub2` | varchar | Hazardous Substance Code 2 |
| `hazsub3` | varchar | Hazardous Substance Code 3 |
| `hazsub4` | varchar | Hazardous Substance Code 4 |
| `hazsub5` | varchar | Hazardous Substance Code 5 |
| `load_dt` | timestamp_ntz | The date the load was completed. |
