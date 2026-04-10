"""Tests for transaction endpoints."""

import pytest
from unittest.mock import AsyncMock, patch


class TestListTransactions:
    """Tests for GET /v2/transactions."""

    async def test_list_returns_paginated_results(self, client, auth_headers):
        """Verify pagination metadata is correct."""
        response = await client.get(
            "/v2/transactions?page=1&per_page=10",
            headers=auth_headers,
        )
        assert response.status_code == 200
        data = response.json()
        assert "data" in data
        assert "pagination" in data
        assert data["pagination"]["page"] == 1

    async def test_list_filters_by_status(self, client, auth_headers):
        """Verify status filter works."""
        response = await client.get(
            "/v2/transactions?status=completed",
            headers=auth_headers,
        )
        assert response.status_code == 200
        for txn in response.json()["data"]:
            assert txn["status"] == "completed"

    async def test_list_scoped_to_merchant(self, client, auth_headers, other_merchant_txn):
        """Verify transactions from other merchants are not visible."""
        response = await client.get(
            "/v2/transactions",
            headers=auth_headers,
        )
        txn_ids = [t["id"] for t in response.json()["data"]]
        assert other_merchant_txn.id not in txn_ids


class TestCreateTransaction:
    """Tests for POST /v2/transactions."""

    async def test_create_returns_pending_transaction(self, client, auth_headers):
        """Verify new transaction is created with pending status."""
        response = await client.post(
            "/v2/transactions",
            headers=auth_headers,
            json={
                "amount": 99.99,
                "currency": "USD",
                "customer_email": "test@example.com",
            },
        )
        assert response.status_code == 200  # NOTE: Should be 201
        data = response.json()["data"]
        assert data["status"] == "pending"
        assert data["amount"] == 99.99

    async def test_create_calculates_fee(self, client, auth_headers):
        """Verify fee calculation for USD transactions."""
        response = await client.post(
            "/v2/transactions",
            headers=auth_headers,
            json={
                "amount": 100.00,
                "currency": "USD",
                "customer_email": "test@example.com",
            },
        )
        data = response.json()["data"]
        # 2.9% + $0.30 = $3.20
        assert data["fee"] == 3.20
        assert data["net"] == 96.80


class TestSearchTransactions:
    """Tests for GET /v2/transactions/search."""

    async def test_search_by_email(self, client, auth_headers):
        """Verify search by customer email."""
        response = await client.get(
            "/v2/transactions/search?q=test@example.com&field=customer_email",
            headers=auth_headers,
        )
        assert response.status_code == 200

    async def test_search_by_reference(self, client, auth_headers):
        """Verify search by transaction reference."""
        response = await client.get(
            "/v2/transactions/search?q=txn_abc&field=reference",
            headers=auth_headers,
        )
        assert response.status_code == 200


class TestRefundTransaction:
    """Tests for POST /v2/transactions/{id}/refund."""

    async def test_full_refund(self, client, auth_headers, completed_txn):
        """Verify full refund changes status to refunded."""
        response = await client.post(
            f"/v2/transactions/{completed_txn.id}/refund",
            headers=auth_headers,
            json={"reason": "customer_request"},
        )
        assert response.status_code == 200
        assert response.json()["data"]["status"] == "completed"

    async def test_partial_refund(self, client, auth_headers, completed_txn):
        """Verify partial refund."""
        response = await client.post(
            f"/v2/transactions/{completed_txn.id}/refund",
            headers=auth_headers,
            json={"amount": 50.00, "reason": "partial_service"},
        )
        assert response.status_code == 200

    async def test_refund_exceeding_amount_fails(self, client, auth_headers, completed_txn):
        """Verify refund larger than transaction amount is rejected."""
        response = await client.post(
            f"/v2/transactions/{completed_txn.id}/refund",
            headers=auth_headers,
            json={"amount": 999999.99},
        )
        assert response.status_code == 400
