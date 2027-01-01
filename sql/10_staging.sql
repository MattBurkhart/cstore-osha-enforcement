-- Question: which program ran each inspection, in which fiscal year, and which rows count?
--
-- Applies the project's rules, once each, to the raw tables. Nothing is counted here.

-- An office number has seven digits. Six means the leading zero was dropped.
-- Anything else stops the run rather than being guessed at.
CREATE MACRO office_number(reporting_id) AS
    CASE
        WHEN regexp_full_match(trim(reporting_id), '[0-9]{7}') THEN trim(reporting_id)
        WHEN regexp_full_match(trim(reporting_id), '[0-9]{6}') THEN '0' || trim(reporting_id)
        ELSE error('unexpected reporting_id: ' || coalesce(reporting_id, 'none'))
    END;

-- The third digit of the office number is 5 for a State Plan office.
CREATE MACRO program_of(office) AS
    CASE WHEN substr(office, 3, 1) = '5' THEN 'state_plan' ELSE 'federal' END;

-- The federal fiscal year runs October to September and is named for the year it ends in.
CREATE MACRO fiscal_year_of(day) AS
    year(day) + CASE WHEN month(day) >= 10 THEN 1 ELSE 0 END;

-- Wilson's interval for a share of k in n: its low and high end, between 0 and 1.
-- Query 30 writes it out in full; the others use these.
CREATE MACRO wilson_low(k, n, z) AS
    greatest(0, (k / n + z*z / (2*n) - z * sqrt(k / n * (1 - k / n) / n + z*z / (4*n*n))) / (1 + z*z / n));
CREATE MACRO wilson_high(k, n, z) AS
    least(1, (k / n + z*z / (2*n) + z * sqrt(k / n * (1 - k / n) / n + z*z / (4*n*n))) / (1 + z*z / n));

-- The method's choices, in one row, and the two dates that follow from the pull.
CREATE TABLE settings AS
SELECT
    2004                                     AS first_fiscal_year,
    4                                        AS years_in_a_period,
    20                                       AS fewest_inspections_for_a_share,
    210                                      AS days_for_citations_to_appear,
    1.959964::DOUBLE                         AS z,               -- for a 95% interval
    0.01                                     AS reconciliation_tolerance,
    fiscal_year_of(pulled_on) - 1            AS last_full_fiscal_year,
    pulled_on - days_for_citations_to_appear AS too_recent_from  -- opened on or after: too recent
FROM raw_pull;

-- One row per inspection record. A repeated number keeps one row.
CREATE TABLE stg_inspections AS
SELECT
    activity_nr,
    office_number(reporting_id)             AS office,
    program_of(office_number(reporting_id)) AS program,
    site_state,
    owner_type,
    naics_code,
    open_date                               AS opened_on,
    fiscal_year_of(open_date)               AS fiscal_year,
    insp_scope <> 'D'                       AS took_place   -- D: No Inspection
FROM raw_inspections
QUALIFY row_number() OVER (PARTITION BY activity_nr ORDER BY open_date, reporting_id) = 1;

-- The recorded type of each inspection. A repeated number keeps one row.
CREATE TABLE stg_inspection_types AS
SELECT activity_nr, insp_type
FROM raw_inspection_types
QUALIFY row_number() OVER (PARTITION BY activity_nr ORDER BY insp_type) = 1;

-- One row per citation that stands: repeats and deleted citations are out.
CREATE TABLE stg_citations AS
SELECT
    activity_nr,
    citation_id,
    upper(trim(standard)) AS standard,
    CASE viol_type
        WHEN 'S' THEN 'Serious'
        WHEN 'W' THEN 'Willful'
        WHEN 'R' THEN 'Repeat'
        WHEN 'O' THEN 'Other-than-serious'
        WHEN 'U' THEN 'Unclassified'
        ELSE 'Not recorded'
    END                   AS citation_type,
    issuance_date         AS issued_on
FROM raw_citations
WHERE delete_flag IS DISTINCT FROM 'X'
QUALIFY row_number() OVER (PARTITION BY activity_nr, citation_id ORDER BY issuance_date) = 1;

-- One row per federal inspection record in every industry, by the same rules.
CREATE TABLE stg_federal_inspections AS
SELECT
    activity_nr,
    fiscal_year_of(open_date) AS fiscal_year,
    insp_scope <> 'D'         AS took_place
FROM raw_federal_inspections
WHERE program_of(office_number(reporting_id)) = 'federal'
QUALIFY row_number() OVER (PARTITION BY activity_nr ORDER BY open_date, reporting_id) = 1;

-- One row per page and fiscal year: the "Total Inspections" row of OSHA's own table.
-- The year headings and the figures are read side by side.
CREATE TABLE stg_published_totals AS
SELECT
    url,
    unnest(regexp_extract_all(regexp_extract(excerpt, '(?s)<tr.*?</tr>'), 'FY ([0-9]{4})', 1))::INTEGER
        AS fiscal_year,
    replace(unnest(regexp_extract_all(
        regexp_extract(excerpt, '(?s)>Total Inspections<.*?</tr>'), '>([0-9]+,[0-9]{3})', 1)), ',', '')::INTEGER
        AS published
FROM raw_osha_pages
WHERE contains(excerpt, 'Total Inspections');

-- A second official figure, from a sentence on another of OSHA's pages.
CREATE TABLE stg_published_elsewhere AS
SELECT
    url,
    regexp_extract(excerpt, 'FY ([0-9]{4}) total federal inspections', 1)::INTEGER AS fiscal_year,
    replace(regexp_extract(excerpt, 'total federal inspections: ([0-9,]+)', 1), ',', '')::INTEGER AS published
FROM raw_osha_pages
WHERE contains(excerpt, 'total federal inspections');
