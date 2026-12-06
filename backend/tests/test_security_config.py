import pytest
from pydantic import ValidationError

from app.core.config import Settings


DEFAULT_DEMO_SECRET = "bulk-share-demo-secret-key-2026-milestone1"


def test_production_demo_rejects_repository_default_signing_secret():
    with pytest.raises(ValidationError, match="DEMO_JWT_SECRET"):
        Settings(
            ENVIRONMENT="production",
            DEMO_MODE=True,
            DEMO_JWT_SECRET=DEFAULT_DEMO_SECRET,
        )


def test_production_demo_accepts_overridden_signing_secret():
    config = Settings(
        ENVIRONMENT="production",
        DEMO_MODE=True,
        DEMO_JWT_SECRET="test-only-not-a-real-production-secret-2026",
    )
    assert config.DEMO_MODE is True


def test_real_production_mode_does_not_require_a_demo_signing_secret():
    config = Settings(
        ENVIRONMENT="production",
        DEMO_MODE=False,
        DEMO_JWT_SECRET=DEFAULT_DEMO_SECRET,
    )
    assert config.DEMO_MODE is False
