"""Tests for JD extraction normalization."""

import pytest

from app.services.jd_extraction_service import normalize_extracted_requirements


def test_normalize_extracted_requirements_empty_raises() -> None:
    with pytest.raises(ValueError, match="no requirements"):
        normalize_extracted_requirements({})
