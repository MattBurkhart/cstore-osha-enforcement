-- Question: how do inspections, citations and establishments fit together?
--
-- A star: three fact tables, each with its grain stated, around small tables for
-- state, year and standard. Keys are declared, so a repeated key, a missing value
-- or a link to nothing stops the build.

-- One row per fiscal year in the series, with the four-year period it belongs to.
CREATE TABLE dim_year (
    fiscal_year                      INTEGER PRIMARY KEY,
    period                           VARCHAR NOT NULL,
    is_provisional                   BOOLEAN NOT NULL,   -- the latest full year; can still change
    period_includes_provisional_year BOOLEAN NOT NULL,
    is_pandemic_year                 BOOLEAN NOT NULL    -- as OSHA's summaries mark them
);
INSERT INTO dim_year
WITH years AS (
    SELECT
        unnest(range(first_fiscal_year, last_full_fiscal_year + 1)) AS fiscal_year,
        first_fiscal_year, last_full_fiscal_year, years_in_a_period
    FROM settings
),
periods AS (
    SELECT
        fiscal_year,
        last_full_fiscal_year,
        fiscal_year - (fiscal_year - first_fiscal_year) % years_in_a_period AS first_year,
        least(first_year + years_in_a_period - 1, last_full_fiscal_year)    AS last_year
    FROM years
)
SELECT
    fiscal_year,
    'FY' || first_year || '-FY' || last_year,
    fiscal_year = last_full_fiscal_year,
    last_year = last_full_fiscal_year,
    fiscal_year IN (2020, 2021)
FROM periods;

-- One row per state or territory. The program is the one that covers private employers
-- there: 22 State Plans do; everywhere else is federal (osha.gov/stateplans).
CREATE TABLE dim_state (
    state                   VARCHAR PRIMARY KEY,
    fips                    VARCHAR UNIQUE,              -- none: not in the BLS files
    private_sector_program  VARCHAR NOT NULL
);
INSERT INTO dim_state
WITH bls_areas(fips, state) AS (
    VALUES
        ('01','AL'), ('02','AK'), ('04','AZ'), ('05','AR'), ('06','CA'), ('08','CO'), ('09','CT'),
        ('10','DE'), ('11','DC'), ('12','FL'), ('13','GA'), ('15','HI'), ('16','ID'), ('17','IL'),
        ('18','IN'), ('19','IA'), ('20','KS'), ('21','KY'), ('22','LA'), ('23','ME'), ('24','MD'),
        ('25','MA'), ('26','MI'), ('27','MN'), ('28','MS'), ('29','MO'), ('30','MT'), ('31','NE'),
        ('32','NV'), ('33','NH'), ('34','NJ'), ('35','NM'), ('36','NY'), ('37','NC'), ('38','ND'),
        ('39','OH'), ('40','OK'), ('41','OR'), ('42','PA'), ('44','RI'), ('45','SC'), ('46','SD'),
        ('47','TN'), ('48','TX'), ('49','UT'), ('50','VT'), ('51','VA'), ('53','WA'), ('54','WV'),
        ('55','WI'), ('56','WY'), ('72','PR'), ('78','VI')
),
inspected AS (
    SELECT DISTINCT site_state AS state FROM stg_inspections
)
SELECT
    state,
    fips,
    CASE
        WHEN state IN ('AK','AZ','CA','HI','IN','IA','KY','MD','MI','MN','NV','NM',
                       'NC','OR','PR','SC','TN','UT','VT','VA','WA','WY') THEN 'state_plan'
        ELSE 'federal'
    END
FROM bls_areas FULL JOIN inspected USING (state);

-- One row per standard as cited, with its section of 29 CFR where the citation uses the
-- federal numbering: '19101200 E01' is 1910.1200. A state's own code has no section.
-- Titles are from OSHA's standards listing; words in square brackets are added.
CREATE TABLE dim_standard (
    standard VARCHAR PRIMARY KEY,
    section  VARCHAR,
    title    VARCHAR
);
INSERT INTO dim_standard
WITH cited AS (
    SELECT DISTINCT
        standard,
        CASE
            WHEN regexp_matches(standard, '^19[0-9]{6}(\s|$)')
                THEN substr(standard, 1, 4) || '.' || substr(standard, 5, 4)::INTEGER
            WHEN starts_with(standard, '5A0001') THEN 'OSH Act 5(a)(1)'
        END AS section
    FROM stg_citations
),
titles(section, title) AS (
    VALUES
        ('1904.39',         'Reporting fatalities, hospitalizations, amputations, and losses of an eye'),
        ('1910.22',         'General requirements [walking-working surfaces]'),
        ('1910.23',         'Ladders'),
        ('1910.36',         'Design and construction requirements for exit routes'),
        ('1910.37',         'Maintenance, safeguards, and operational features for exit routes'),
        ('1910.132',        'General requirements [personal protective equipment]'),
        ('1910.133',        'Eye and face protection'),
        ('1910.141',        'Sanitation'),
        ('1910.146',        'Permit-required confined spaces'),
        ('1910.147',        'The control of hazardous energy (lockout/tagout)'),
        ('1910.151',        'Medical services and first aid'),
        ('1910.157',        'Portable fire extinguishers'),
        ('1910.303',        'General [electrical]'),
        ('1910.304',        'Wiring design and protection'),
        ('1910.305',        'Wiring methods, components, and equipment for general use'),
        ('1910.1030',       'Bloodborne pathogens'),
        ('1910.1200',       'Hazard Communication'),
        ('OSH Act 5(a)(1)', 'General duty clause')
)
SELECT standard, section, title
FROM cited LEFT JOIN titles USING (section);

-- One row per inspection that took place in the series' fiscal years.
CREATE TABLE fact_inspection (
    activity_nr         BIGINT  PRIMARY KEY,
    fiscal_year         INTEGER NOT NULL REFERENCES dim_year,
    state               VARCHAR NOT NULL REFERENCES dim_state,
    program             VARCHAR NOT NULL,                -- by the office that ran it
    industry_code       VARCHAR NOT NULL,
    is_private_employer BOOLEAN NOT NULL,
    opened_on           DATE    NOT NULL,
    citations_had_time  BOOLEAN NOT NULL                 -- opened 210 days or more before the pull
);
INSERT INTO fact_inspection
SELECT
    i.activity_nr, i.fiscal_year, i.site_state, i.program, i.naics_code,
    i.owner_type = 'A',
    i.opened_on,
    i.opened_on < s.too_recent_from
FROM stg_inspections i
CROSS JOIN settings s
WHERE i.took_place
  AND i.fiscal_year BETWEEN s.first_fiscal_year AND s.last_full_fiscal_year;

-- One row per citation on an inspection in the model. Deleted citations are already out.
CREATE TABLE fact_citation (
    activity_nr   BIGINT  NOT NULL REFERENCES fact_inspection,
    citation_id   VARCHAR NOT NULL,
    standard      VARCHAR NOT NULL REFERENCES dim_standard,
    citation_type VARCHAR NOT NULL,
    issued_on     DATE    NOT NULL,
    PRIMARY KEY (activity_nr, citation_id)
);
INSERT INTO fact_citation
SELECT c.activity_nr, c.citation_id, c.standard, c.citation_type, c.issued_on
FROM stg_citations c
SEMI JOIN fact_inspection i USING (activity_nr);

-- One row per state and year with a BLS count: private establishments under the
-- convenience-store codes. A calendar year is matched to the fiscal year of its number.
CREATE TABLE fact_establishments (
    state          VARCHAR NOT NULL REFERENCES dim_state,
    fiscal_year    INTEGER NOT NULL REFERENCES dim_year,
    establishments INTEGER NOT NULL,
    industry_codes VARCHAR NOT NULL,                     -- BLS changes edition in 2022
    PRIMARY KEY (state, fiscal_year)
);
INSERT INTO fact_establishments
SELECT
    s.state,                                             -- an unknown area has none, and stops here
    e.year,
    sum(e.annual_avg_estabs),
    string_agg(e.industry_code, '+' ORDER BY e.industry_code)
FROM raw_establishments e
LEFT JOIN dim_state s ON s.fips = left(e.area_fips, 2)
WHERE e.own_code = '5'                                   -- private owners
  AND e.agglvl_code = '58'                               -- state totals
GROUP BY ALL;

-- One row per inspection that counts toward a share, and whether it ended in a citation.
CREATE VIEW inspections_in_share AS
SELECT
    i.activity_nr, i.program, i.fiscal_year, y.period,
    i.activity_nr IN (SELECT activity_nr FROM fact_citation) AS has_citation
FROM fact_inspection i
JOIN dim_year y USING (fiscal_year)
WHERE i.citations_had_time;

-- One row per cited inspection, recent ones included, and its wait in days. The wait runs
-- from the opening to the first citation that was not deleted. An inspection with no type in
-- the file of types keeps its row, with none, so that a quality check can find it.
CREATE VIEW waits AS
SELECT
    i.activity_nr, i.program, i.state, i.fiscal_year, i.is_private_employer,
    t.insp_type,
    min(c.issued_on) - i.opened_on AS days
FROM fact_inspection i
JOIN fact_citation c USING (activity_nr)
LEFT JOIN stg_inspection_types t USING (activity_nr)
GROUP BY i.activity_nr, i.program, i.state, i.fiscal_year, i.is_private_employer, i.opened_on, t.insp_type;
