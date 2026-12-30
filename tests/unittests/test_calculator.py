"""
Unit tests for budget/calculator.py

The calculator is tested in isolation by injecting a FakeRepository via
the `repo` fixture (defined in conftest.py). The module-level db functions
used by calculator.py are patched to delegate to the fixture's repo instance,
so no Supabase connection is ever made.
"""

from __future__ import annotations

from unittest.mock import patch

import pytest

from budget import calculator
from budget.fake_repository import FakeRepository
from tests.seed_data import MONTH, YEAR

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _run_calculator(repo: FakeRepository) -> dict:
    """Patch db module-level functions to use the given repo, then calculate."""
    with (
        patch(
            "budget.calculator.db.get_transactions", side_effect=repo.get_transactions
        ),
        patch(
            "budget.calculator.db.get_fixed_expenses",
            side_effect=repo.get_fixed_expenses,
        ),
        patch(
            "budget.calculator.db.get_direct_expenses",
            side_effect=repo.get_direct_expenses,
        ),
        patch(
            "budget.calculator.db.upsert_monthly_summary",
            side_effect=repo.upsert_monthly_summary,
        ),
        patch(
            "budget.calculator.db.get_monthly_summary",
            side_effect=repo.get_monthly_summary,
        ),
    ):
        return calculator.calculate_settlement(MONTH, YEAR)


def _run_ensure_month(repo: FakeRepository) -> None:
    with (
        patch(
            "budget.calculator.db.get_monthly_summary",
            side_effect=repo.get_monthly_summary,
        ),
        patch(
            "budget.calculator.db.upsert_monthly_summary",
            side_effect=repo.upsert_monthly_summary,
        ),
    ):
        calculator.ensure_month_exists(MONTH, YEAR)


def _run_get_or_calculate(repo: FakeRepository) -> dict | None:
    with (
        patch(
            "budget.calculator.db.get_transactions", side_effect=repo.get_transactions
        ),
        patch(
            "budget.calculator.db.get_fixed_expenses",
            side_effect=repo.get_fixed_expenses,
        ),
        patch(
            "budget.calculator.db.get_direct_expenses",
            side_effect=repo.get_direct_expenses,
        ),
        patch(
            "budget.calculator.db.upsert_monthly_summary",
            side_effect=repo.upsert_monthly_summary,
        ),
        patch(
            "budget.calculator.db.get_monthly_summary",
            side_effect=repo.get_monthly_summary,
        ),
    ):
        return calculator.get_or_calculate(MONTH, YEAR)


# ---------------------------------------------------------------------------
# Tests — settlement calculation
# ---------------------------------------------------------------------------


class TestCalculateSettlement:
    @pytest.fixture(autouse=True)
    def _result(self, repo: FakeRepository) -> None:
        """Run calculator once for the whole class, store on self."""
        self.result = _run_calculator(repo)
        self.repo = repo

    def test_returns_correct_keys(self, repo: FakeRepository) -> None:
        expected_keys = {
            "month",
            "year",
            "laerke_common",
            "hector_common",
            "fixed_laerke",
            "fixed_hector",
            "laerke_personal",
            "hector_personal",
            "balance",
            "who_pays_whom",
            "fair_share",
            "laerke_income",
            "hector_income",
            "laerke_savings",
            "hector_savings",
            "direct_per_person",
        }
        assert expected_keys == set(self.result.keys())

    def test_month_year_correct(self, repo: FakeRepository) -> None:
        assert self.result["month"] == MONTH
        assert self.result["year"] == YEAR

    def test_hector_common_sum(self, repo: FakeRepository) -> None:
        # From conftest: Mercadona 85.30 + Netflix 15.99 + Ikea 60.50
        #                + El Corte Ingles 25.00 + Carrefour 47.60 = 234.39
        assert self.result["hector_common"] == pytest.approx(234.39, abs=0.01)

    def test_laerke_common_sum(self, repo: FakeRepository) -> None:
        # From conftest: Netto 72.40 + IKEA 44.90 + Bioparc 28.00 + Lidl 55.10 = 200.40
        # Netto duplicate is dropped by upsert, so counted once only.
        assert self.result["laerke_common"] == pytest.approx(200.40, abs=0.01)

    def test_fixed_expenses_only_active(self, repo: FakeRepository) -> None:
        # Hector active fixed: 250.00 + 45.00 = 295.00
        # Laerke active fixed: 180.00 only (Phone plan is inactive)
        assert self.result["fixed_hector"] == pytest.approx(295.00, abs=0.01)
        assert self.result["fixed_laerke"] == pytest.approx(180.00, abs=0.01)

    def test_balance_formula(self, repo: FakeRepository) -> None:
        total_laerke = self.result["laerke_common"] + self.result["fixed_laerke"]
        total_hector = self.result["hector_common"] + self.result["fixed_hector"]
        expected_balance = total_laerke - (total_laerke + total_hector) / 2
        assert self.result["balance"] == pytest.approx(expected_balance, abs=0.01)

    def test_who_pays_whom_text(self, repo: FakeRepository) -> None:
        wph = self.result["who_pays_whom"]
        balance = self.result["balance"]
        if balance > 0.005:
            assert wph.startswith("Hector pays Laerke")
        elif balance < -0.005:
            assert wph.startswith("Laerke pays Hector")
        else:
            assert wph == "All settled ✓"

    def test_result_persisted_to_repo(self, repo: FakeRepository) -> None:
        saved = repo.get_monthly_summary(MONTH, YEAR)
        assert saved is not None
        assert saved["month"] == MONTH
        assert saved["year"] == YEAR

    def test_personal_not_included_in_balance(self, repo: FakeRepository) -> None:
        """Personal expenses are tracked but must NOT affect balance."""
        result_before = self.result
        balance_before = result_before["balance"]

        # Add a large personal expense for Hector — balance must stay the same
        repo.upsert_transactions(
            [
                {
                    "user": "Hector",
                    "month": MONTH,
                    "year": YEAR,
                    "date": "2026-03-29",
                    "description": "Personal splurge",
                    "amount": -999.00,
                    "source": "card",
                    "category": "personal",
                }
            ]
        )
        result_after = _run_calculator(repo)
        assert result_after["balance"] == pytest.approx(balance_before, abs=0.01)


class TestCommonRefunds:
    @pytest.mark.parametrize("refund_source", ["account", "card"])
    def test_refund_reduces_net_common_and_settlement(self, refund_source: str) -> None:
        r = FakeRepository()
        r.upsert_transactions(
            [
                {
                    "user": "Laerke",
                    "month": MONTH,
                    "year": YEAR,
                    "date": "2026-03-01",
                    "description": "Shared purchase",
                    "amount": -100.00,
                    "source": "account",
                    "category": "common",
                },
                {
                    "user": "Laerke",
                    "month": MONTH,
                    "year": YEAR,
                    "date": "2026-03-02",
                    "description": "Shared refund",
                    "amount": 20.00,
                    "source": refund_source,
                    "category": "common",
                },
                {
                    "user": "Hector",
                    "month": MONTH,
                    "year": YEAR,
                    "date": "2026-03-03",
                    "description": "Shared purchase",
                    "amount": -100.00,
                    "source": "card",
                    "category": "common",
                },
            ]
        )

        result = _run_calculator(r)

        assert result["laerke_common"] == pytest.approx(80.00)
        assert result["hector_common"] == pytest.approx(100.00)
        assert result["fair_share"] == pytest.approx(90.00)
        assert result["balance"] == pytest.approx(-10.00)
        assert result["who_pays_whom"] == "Laerke pays Hector €10.00"

    def test_refund_only_month_is_shared_as_credit(self) -> None:
        r = FakeRepository()
        r.upsert_transactions(
            [
                {
                    "user": "Laerke",
                    "month": MONTH,
                    "year": YEAR,
                    "date": "2026-03-01",
                    "description": "Refund for earlier purchase",
                    "amount": 30.00,
                    "source": "account",
                    "category": "common",
                }
            ]
        )

        result = _run_calculator(r)

        assert result["laerke_common"] == pytest.approx(-30.00)
        assert result["hector_common"] == pytest.approx(0.00)
        assert result["fair_share"] == pytest.approx(-15.00)
        assert result["balance"] == pytest.approx(-15.00)
        assert result["who_pays_whom"] == "Laerke pays Hector €15.00"


# ---------------------------------------------------------------------------
# Tests — ensure_month_exists
# ---------------------------------------------------------------------------


class TestEnsureMonthExists:
    def test_creates_seed_row_when_missing(self, repo: FakeRepository) -> None:
        assert repo.get_monthly_summary(1, 2025) is None
        with (
            patch(
                "budget.calculator.db.get_monthly_summary",
                side_effect=repo.get_monthly_summary,
            ),
            patch(
                "budget.calculator.db.upsert_monthly_summary",
                side_effect=repo.upsert_monthly_summary,
            ),
        ):
            calculator.ensure_month_exists(1, 2025)
        row = repo.get_monthly_summary(1, 2025)
        assert row is not None
        assert row["balance"] == 0

    def test_does_not_overwrite_existing(self, repo: FakeRepository) -> None:
        _run_calculator(repo)  # persists a real summary for MONTH/YEAR
        saved = repo.get_monthly_summary(MONTH, YEAR)
        original_balance = saved["balance"]

        _run_ensure_month(repo)  # should be a no-op
        after = repo.get_monthly_summary(MONTH, YEAR)
        assert after["balance"] == original_balance


# ---------------------------------------------------------------------------
# Tests — get_or_calculate
# ---------------------------------------------------------------------------


class TestGetOrCalculate:
    def test_returns_none_when_no_transactions(self) -> None:
        empty_repo = FakeRepository()
        result = None
        with (
            patch(
                "budget.calculator.db.get_transactions",
                side_effect=empty_repo.get_transactions,
            ),
            patch(
                "budget.calculator.db.get_fixed_expenses",
                side_effect=empty_repo.get_fixed_expenses,
            ),
            patch(
                "budget.calculator.db.get_direct_expenses",
                side_effect=empty_repo.get_direct_expenses,
            ),
            patch(
                "budget.calculator.db.upsert_monthly_summary",
                side_effect=empty_repo.upsert_monthly_summary,
            ),
            patch(
                "budget.calculator.db.get_monthly_summary",
                side_effect=empty_repo.get_monthly_summary,
            ),
        ):
            result = calculator.get_or_calculate(MONTH, YEAR)
        assert result is None

    def test_returns_dict_when_transactions_exist(self, repo: FakeRepository) -> None:
        result = _run_get_or_calculate(repo)
        assert result is not None
        assert "balance" in result


# ---------------------------------------------------------------------------
# Tests — settled edge case
# ---------------------------------------------------------------------------


class TestSettledEdgeCase:
    def test_all_settled_when_equal_contributions(self) -> None:
        r = FakeRepository()
        # Both users contribute exactly the same common amount, no fixed expenses
        for user in ("Hector", "Laerke"):
            r.upsert_transactions(
                [
                    {
                        "user": user,
                        "month": MONTH,
                        "year": YEAR,
                        "date": f"2026-03-0{1 if user == 'Hector' else 2}",
                        "description": "Equal share",
                        "amount": -100.00,
                        "source": "account",
                        "category": "common",
                    }
                ]
            )
        with (
            patch(
                "budget.calculator.db.get_transactions", side_effect=r.get_transactions
            ),
            patch(
                "budget.calculator.db.get_fixed_expenses",
                side_effect=r.get_fixed_expenses,
            ),
            patch(
                "budget.calculator.db.get_direct_expenses",
                side_effect=r.get_direct_expenses,
            ),
            patch(
                "budget.calculator.db.upsert_monthly_summary",
                side_effect=r.upsert_monthly_summary,
            ),
            patch(
                "budget.calculator.db.get_monthly_summary",
                side_effect=r.get_monthly_summary,
            ),
        ):
            result = calculator.calculate_settlement(MONTH, YEAR)
        assert result["who_pays_whom"] == "All settled ✓"
        assert abs(result["balance"]) <= 0.005


# ---------------------------------------------------------------------------
# Tests — fixed expenses year isolation
# ---------------------------------------------------------------------------


class TestFixedExpensesYearIsolation:
    def test_2026_settlement_ignores_2025_expenses(self, repo: FakeRepository) -> None:
        repo._fixed_expenses = [f for f in repo._fixed_expenses if f["year"] != 2026]
        repo.upsert_fixed_expense(
            {
                "user": "Hector",
                "name": "Old loan",
                "amount": 100.00,
                "active": True,
                "year": 2025,
            }
        )
        result = _run_calculator(repo)
        assert result["fixed_hector"] == 0.0
        assert result["fixed_laerke"] == 0.0
