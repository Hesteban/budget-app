"""
Unit tests for budget.db.bulk_update_categories
"""

from __future__ import annotations

from unittest.mock import patch

import pytest

from budget import db
from budget.fake_repository import FakeRepository
from tests.seed_data import (
    HECTOR_TRANSACTIONS,
    LAERKE_TRANSACTIONS,
    MONTH,
    YEAR,
    make_tx,
)


@pytest.fixture()
def repo() -> FakeRepository:
    r = FakeRepository()
    r.upsert_transactions([make_tx("Hector", tx) for tx in HECTOR_TRANSACTIONS])
    r.upsert_transactions([make_tx("Laerke", tx) for tx in LAERKE_TRANSACTIONS])
    return r


class TestFakeRepositoryBulkUpdateCategories:
    def test_updates_multiple_categories(self, repo: FakeRepository) -> None:
        txs = repo.get_transactions(MONTH, YEAR, user="Hector")
        ids = [t["id"] for t in txs[:3]]

        repo.bulk_update_categories(
            [{"id": tx_id, "category": "common"} for tx_id in ids]
        )

        updated = repo.get_transactions(MONTH, YEAR, user="Hector")
        for t in updated:
            if t["id"] in ids:
                assert t["category"] == "common"

    def test_does_not_change_other_fields(self, repo: FakeRepository) -> None:
        txs = repo.get_transactions(MONTH, YEAR, user="Laerke")
        original = {t["id"]: t for t in txs}
        ids = list(original.keys())[:2]

        repo.bulk_update_categories(
            [{"id": tx_id, "category": "personal"} for tx_id in ids]
        )

        updated = repo.get_transactions(MONTH, YEAR, user="Laerke")
        for t in updated:
            if t["id"] in ids:
                assert t["category"] == "personal"
                assert t["description"] == original[t["id"]]["description"]
                assert t["amount"] == original[t["id"]]["amount"]
                assert t["date"] == original[t["id"]]["date"]

    def test_noop_for_nonexistent_id(self, repo: FakeRepository) -> None:
        txs = repo.get_transactions(MONTH, YEAR, user="Hector")
        original = {t["id"]: t["category"] for t in txs}
        ids = [t["id"] for t in txs[:2]]
        repo.bulk_update_categories(
            [{"id": "nonexistent-id", "category": "common"}]
            + [{"id": tx_id, "category": "common"} for tx_id in ids]
        )

        for t in repo.get_transactions(MONTH, YEAR, user="Hector"):
            if t["id"] in ids:
                assert t["category"] == "common"
            else:
                assert t["category"] == original[t["id"]]


class TestModuleLevelBulkUpdateCategories:
    def test_delegates_to_repo(self, repo: FakeRepository) -> None:
        txs = repo.get_transactions(MONTH, YEAR, user="Hector")
        ids = [t["id"] for t in txs[:2]]

        with patch("budget.db.get_repo", return_value=repo):
            db.bulk_update_categories(
                [{"id": tx_id, "category": "common"} for tx_id in ids]
            )

        for t in repo.get_transactions(MONTH, YEAR, user="Hector"):
            if t["id"] in ids:
                assert t["category"] == "common"
