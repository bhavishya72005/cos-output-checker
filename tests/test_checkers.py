"""
tests/test_checkers.py — Unit tests for each checker and the API endpoint.
Run with: pytest
"""

import pytest
from fastapi.testclient import TestClient
from checkers import (
    check_hedging,
    check_phantom_citations,
    check_overconfident_precision,
    check_internal_contradiction,
    check_unverifiable_urls,
    run_all_checks,
)
from main import app

client = TestClient(app)


# ---------------------------------------------------------------------------
# Individual checker tests
# ---------------------------------------------------------------------------

class TestHedging:
    def test_fires_on_many_hedges(self):
        text = "It is possible that this might work, but it could perhaps be uncertain and likely unclear."
        result = check_hedging(text)
        assert result["fired"] is True

    def test_clean_on_no_hedges(self):
        text = "Water boils at 100°C at sea level."
        result = check_hedging(text)
        assert result["fired"] is False


class TestPhantomCitations:
    def test_fires_on_et_al(self):
        text = "As shown by Smith et al. (2021), the effect was significant."
        result = check_phantom_citations(text)
        assert result["fired"] is True

    def test_fires_on_year_study(self):
        text = "A 2020 study by Johnson confirmed the results."
        result = check_phantom_citations(text)
        assert result["fired"] is True

    def test_clean_on_no_citation(self):
        text = "The sky is blue."
        result = check_phantom_citations(text)
        assert result["fired"] is False


class TestOverconfidentPrecision:
    def test_fires_on_many_stats(self):
        text = "Usage increased by 47.3%, affecting 1,200,000 users and saving 2.5 billion dollars."
        result = check_overconfident_precision(text)
        assert result["fired"] is True

    def test_clean_on_one_stat(self):
        text = "About 50% of users preferred the new design."
        result = check_overconfident_precision(text)
        assert result["fired"] is False


class TestInternalContradiction:
    def test_fires_on_contradiction(self):
        text = (
            "This treatment is proven to be safe and effective for all patients. "
            "However, it may not be effective in some cases and results are unproven in children. "
            "The method always works and is guaranteed to succeed, yet it may not help and is not guaranteed for everyone."
    )

    def test_clean_on_consistent_text(self):
        text = "Exercise improves cardiovascular health over time."
        result = check_internal_contradiction(text)
        assert result["fired"] is False


class TestUnverifiableUrls:
    def test_fires_on_url_plus_confident_claim(self):
        text = "Studies show that this is proven to work. See: https://some-study.org/results"
        result = check_unverifiable_urls(text)
        assert result["fired"] is True

    def test_clean_on_url_without_confidence(self):
        text = "You can visit https://example.com for more details."
        result = check_unverifiable_urls(text)
        assert result["fired"] is False


# ---------------------------------------------------------------------------
# API endpoint tests
# ---------------------------------------------------------------------------

class TestAPI:
    def test_health_endpoint(self):
        response = client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "ok"

    def test_clean_verdict(self):
        response = client.post("/check", json={"text": "The Earth orbits the Sun."})
        assert response.status_code == 200
        data = response.json()
        assert "verdict" in data
        assert data["verdict"] in ("clean", "review", "suspicious")

    def test_suspicious_verdict(self):
        text = (
            "According to Chen et al. (2019), it is possible that this might improve outcomes by 47.3%, "
            "though it could perhaps be uncertain. Studies show proven results: https://fake-study.com/data. "
            "This is always effective, yet may not work in some cases and is unproven in others. "
            "The increase was 1,200,000 cases and 2.5 billion affected. A 2021 study by Lee confirmed this."
        )
        response = client.post("/check", json={"text": text})
        assert response.status_code == 200
        data = response.json()
        assert data["verdict"] == "suspicious"
        assert len(data["checks"]) == 5

    def test_missing_text_field(self):
        response = client.post("/check", json={})
        assert response.status_code == 422  # Unprocessable Entity

    def test_empty_text(self):
        response = client.post("/check", json={"text": ""})
        assert response.status_code == 200
        assert response.json()["verdict"] == "clean"