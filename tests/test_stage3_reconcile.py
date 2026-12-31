"""Stage 3: the reconciliation and the control that must fail."""
import pandas as pd
import pytest

from pipeline.dol_api import ROOT
from pipeline.reconcile import (PUBLISHED, PUBLISHED_ELSEWHERE, TOLERANCE, ReconciliationError,
                                reconcile)


def test_the_tolerance_and_the_published_totals_have_not_been_edited():
    """A guard against a later edit of the tolerance or the totals, and no more than that.
    Whether the totals are the ones on OSHA's pages is tested in tests/test_published.py,
    which reads them from the cached excerpts of those pages."""
    assert TOLERANCE == 0.01
    assert PUBLISHED == {2018: 32023, 2019: 33393, 2020: 21710, 2021: 24333,
                         2022: 31820, 2023: 34221, 2024: 34625, 2025: 30273}
    # Two official pages differ by 71 for FY2024. Both are kept.
    assert PUBLISHED_ELSEWHERE[2024][0] - PUBLISHED[2024] == 71


def test_control_a_dropped_year_fails_the_reconciliation():
    """Control that must fail: one fiscal year missing from the computed counts."""
    computed = dict(PUBLISHED)
    del computed[2021]
    with pytest.raises(ReconciliationError, match="2021"):
        reconcile(computed)


def test_a_year_with_no_published_total_is_not_reconciled_by_silence():
    with pytest.raises(ReconciliationError, match="2017"):
        reconcile({**PUBLISHED, 2017: 32408})


def test_one_percent_is_the_line():
    table = reconcile({**PUBLISHED, 2018: 32023 + 320, 2019: 33393 - 334, 2020: 21710 + 218})
    by_year = table.set_index("fiscal_year")
    assert by_year.loc[2018, "within_tolerance"]          # +320 of 32,023 is 0.999%
    assert not by_year.loc[2019, "within_tolerance"]      # -334 of 33,393 is 1.0002%
    assert not by_year.loc[2020, "within_tolerance"]      # +218 of 21,710 is 1.004%
    assert by_year.loc[2019, "difference_rows"] == -334
    assert by_year.loc[2021, "difference_pct"] == 0.0


def test_control_a_miss_stops_the_build_and_is_still_written(tmp_path, monkeypatch):
    """Control that must fail: with one published total moved 2% away, stage 3
    exits with an error, after writing the miss to its table."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "stage3_reconcile", ROOT / "scripts" / "stage3_reconcile.py")
    stage3 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(stage3)
    monkeypatch.setattr(stage3, "DERIVED", tmp_path)
    monkeypatch.setattr(stage3, "CHARTS", tmp_path)
    moved = dict(PUBLISHED)
    moved[2020] = round(moved[2020] * 0.98)
    with pytest.raises(SystemExit, match="MISS in fiscal year"):
        stage3.main(moved)
    written = pd.read_csv(tmp_path / "stage3_reconciliation.csv")
    assert list(written.loc[~written["within_tolerance"], "fiscal_year"]) == [2020]
    assert (tmp_path / "stage3_reconciliation.png").exists()


def test_the_real_reconciliation_passes(tmp_path, monkeypatch):
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "stage3_reconcile", ROOT / "scripts" / "stage3_reconcile.py")
    stage3 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(stage3)
    monkeypatch.setattr(stage3, "DERIVED", tmp_path)
    monkeypatch.setattr(stage3, "CHARTS", tmp_path)
    stage3.main()
    assert pd.read_csv(tmp_path / "stage3_reconciliation.csv")["within_tolerance"].all()


# --- what the reconciliation can and cannot see ------------------------------------------

def _stage3():
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "stage3_reconcile", ROOT / "scripts" / "stage3_reconcile.py")
    stage3 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(stage3)
    return stage3


def _federal_store_rows():
    from pipeline import pulls
    from pipeline.jurisdiction import FEDERAL

    federal_by_year = {fy: pulls.load_federal(fy)[0] for fy in pulls.RECON_YEARS}
    _, _, every = pulls.load_cstore()
    return federal_by_year, every[every["program"] == FEDERAL]


def test_every_federal_store_record_is_in_the_reconciled_files():
    stage3 = _stage3()
    federal_by_year, store = _federal_store_rows()
    table = stage3.store_rows(federal_by_year, store)
    in_years = store[store["fiscal_year"].isin(list(federal_by_year))]
    assert table["federal_store_records"].sum() == len(in_years) > 0
    assert (table["found_in_the_reconciled_file"] == table["federal_store_records"]).all()
    assert (table["with_the_same_scope_and_opening_date"] == table["federal_store_records"]).all()
    written = pd.read_csv(ROOT / "data" / "derived" / "stage3_store_rows.csv")
    pd.testing.assert_frame_equal(table, written, check_dtype=False)
    # The store series is far too small for the reconciliation to see.
    assert table["federal_store_inspections"].max() < (TOLERANCE * pd.Series(PUBLISHED)).min()


def test_control_a_store_record_missing_from_the_reconciled_files_is_counted():
    """Control that must fail: take one store record out of a reconciled file, and change
    the scope code of another."""
    stage3 = _stage3()
    federal_by_year, store = _federal_store_rows()
    victims = store[store["fiscal_year"] == 2023]["activity_nr"].head(2).tolist()
    year = federal_by_year[2023]
    year = year[year["activity_nr"] != victims[0]].copy()
    year.loc[year["activity_nr"] == victims[1], "insp_scope"] = "Z"
    table = stage3.store_rows({**federal_by_year, 2023: year}, store).set_index("fiscal_year")
    row = table.loc[2023]
    assert row["found_in_the_reconciled_file"] == row["federal_store_records"] - 1
    assert row["with_the_same_scope_and_opening_date"] == row["federal_store_records"] - 2


def test_the_rule_details_count_every_federal_inspection_once():
    details = pd.read_csv(ROOT / "data" / "derived" / "stage3_rule_details.csv")
    recon = pd.read_csv(ROOT / "data" / "derived" / "stage3_reconciliation.csv")
    assert (details["all_federal_inspections"] == recon["computed"].sum()).all()
    third_digit = details[details["part_of_the_rule"].str.startswith("third digit")]
    assert third_digit["federal_inspections"].sum() == recon["computed"].sum()
    assert set(details["grade"]) == {"Sourced", "Judgment"}
