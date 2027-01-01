-- Question: what do the raw files hold, before anything is changed?
--
-- Reads the committed files as they were pulled. Every column's type is stated;
-- none is guessed. A value that does not fit its type stops the load. A field that is
-- missing from a file does not: it loads as NULL, which is why the model's tables
-- (20_model.sql) refuse a NULL in every column that must be filled.
--
-- Run from the repository's top folder, in an empty database, before 10 and 20.

-- The day the convenience-store records were pulled, from the pull's own manifest.
CREATE TABLE raw_pull AS
SELECT stage2_cstore_inspections.retrieved AS pulled_on
FROM read_json('data/raw/manifest.json',
    columns = {stage2_cstore_inspections: 'STRUCT(retrieved DATE)'});

-- One row per inspection record at a convenience store, federal and State Plan.
CREATE TABLE raw_inspections AS
SELECT *
FROM read_json('data/raw/stage2_cstore_inspections.json.gz', format = 'array',
    columns = {
        activity_nr:  'BIGINT',
        reporting_id: 'VARCHAR',    -- text: the leading zero matters
        site_state:   'VARCHAR',
        owner_type:   'VARCHAR',
        naics_code:   'VARCHAR',
        open_date:    'DATE',
        insp_scope:   'VARCHAR'
    });

-- One row per cited item on those inspections, deleted ones included.
CREATE TABLE raw_citations AS
SELECT *
FROM read_json('data/raw/stage2_cstore_violations/*.json.gz', format = 'array',
    columns = {
        activity_nr:   'BIGINT',
        citation_id:   'VARCHAR',
        delete_flag:   'VARCHAR',   -- X marks a deleted citation; empty otherwise
        standard:      'VARCHAR',
        viol_type:     'VARCHAR',
        issuance_date: 'DATE'
    });

-- One row per inspection record: the type of inspection, from a small pull of its own.
CREATE TABLE raw_inspection_types AS
SELECT *
FROM read_json('data/raw/stage6_cstore_types.json.gz', format = 'array',
    columns = {
        activity_nr: 'BIGINT',
        insp_type:   'VARCHAR'      -- one letter: B complaint, C referral, H planned, and others
    });

-- One row per area, owner and industry code in a year. BLS writes its numbers as text.
CREATE TABLE raw_establishments AS
SELECT *
FROM read_json('data/raw/stage4_qcew/*.json.gz', format = 'array',
    columns = {
        area_fips:         'VARCHAR',
        own_code:          'VARCHAR',
        industry_code:     'VARCHAR',
        agglvl_code:       'VARCHAR',
        year:              'INTEGER',
        annual_avg_estabs: 'INTEGER'
    });

-- One row per federal inspection record in every industry, FY2018 to FY2025.
-- Used only to check the federal count against OSHA's published totals.
CREATE TABLE raw_federal_inspections AS
SELECT *
FROM read_json('data/raw/stage2_federal_inspections/*.json.gz', format = 'array',
    columns = {
        activity_nr:  'BIGINT',
        reporting_id: 'VARCHAR',
        open_date:    'DATE',
        insp_scope:   'VARCHAR'
    });

-- One row per page of OSHA's published statistics, as served: its address and its text.
CREATE TABLE raw_osha_pages AS
SELECT *
FROM read_json('data/raw/published/*.json.gz', format = 'array',
    columns = {url: 'VARCHAR', excerpt: 'VARCHAR'});
