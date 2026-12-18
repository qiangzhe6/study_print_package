import pytest
from pydantic import ValidationError

from app.core.config import Settings


def test_production_settings_reject_default_or_short_jwt_secret():
    with pytest.raises(ValidationError):
        Settings(environment="production", admin_jwt_secret="development-only-change-before-production")
    with pytest.raises(ValidationError):
        Settings(environment="production", admin_jwt_secret="too-short")
    with pytest.raises(ValidationError):
        Settings(environment="production", admin_jwt_secret="replace-with-a-long-random-production-secret")


def test_production_settings_accept_long_random_secret():
    settings = Settings(environment="production", admin_jwt_secret="x" * 48)
    assert settings.environment == "production"
