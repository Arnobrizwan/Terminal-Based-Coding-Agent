"""
Tests for security guardrails.
"""

import json
import os
import tempfile
from pathlib import Path

import pytest

from codeagent.guardrails import (
    GuardrailViolation,
    InputGuardrails,
    OutputGuardrails,
    RateLimiter,
    render_secret_warnings,
    scan_for_secrets,
    _secret_patterns_cache,
)


def reset_secret_cache():
    from codeagent import guardrails

    guardrails._secret_patterns_cache = None  # type: ignore[attr-defined]


class TestInputGuardrails:
    def teardown_method(self):
        reset_secret_cache()

    def test_safe_input(self):
        is_safe, warnings = InputGuardrails.validate("Add logging", strict=False)
        assert is_safe and not warnings

    def test_dangerous_pattern_strict(self):
        with pytest.raises(GuardrailViolation):
            InputGuardrails.validate("os.system('rm -rf /')", strict=True)


class TestOutputGuardrails:
    def teardown_method(self):
        reset_secret_cache()

    def test_hardcoded_secret_detection(self):
        code = "api_key = 'sk-1234567890ABCDEFGHIJKLMNOPQRSTUVWXYZ'"
        is_safe, warnings = OutputGuardrails.validate_code(code)
        assert not is_safe
        assert any("OpenAI" in msg for msg in warnings)


class TestRateLimiter:
    def test_rate_limit(self):
        limiter = RateLimiter(max_requests=2, window_hours=1)
        assert limiter.check_limit()[0]
        assert limiter.check_limit()[0]
        allowed, _ = limiter.check_limit()
        assert not allowed


class TestSecretScanning:
    def teardown_method(self):
        reset_secret_cache()
        os.environ.pop("CODEAGENT_SECRET_PATTERNS", None)
        os.environ.pop("CODEAGENT_SECRET_CONFIG", None)

    def test_default_patterns(self):
        warnings = scan_for_secrets("token ghp_1234567890abcdefghijklmnopqrstuvwxyzAB")
        assert warnings and any("GitHub" in msg for msg in warnings)

    def test_env_custom_pattern(self, monkeypatch):
        monkeypatch.setenv(
            "CODEAGENT_SECRET_PATTERNS",
            json.dumps({r"custom-secret-[0-9]+": "Custom Token"}),
        )
        reset_secret_cache()
        warnings = scan_for_secrets("here is custom-secret-999")
        assert warnings and any("Custom Token" in msg for msg in warnings)

    def test_file_custom_pattern(self, monkeypatch):
        with tempfile.TemporaryDirectory() as tmpdir:
            config_path = Path(tmpdir) / "secrets.json"
            config_path.write_text(json.dumps({"foo-[0-9]+": "Foo Secret"}), encoding="utf-8")
            monkeypatch.setenv("CODEAGENT_SECRET_CONFIG", str(config_path))
            reset_secret_cache()

            warnings = scan_for_secrets("value foo-123 appears")
            assert warnings and any("Foo Secret" in msg for msg in warnings)

    def test_render_secret_warnings_plain(self, monkeypatch):
        monkeypatch.setitem(os.environ, "TERM", "dumb")
        output = render_secret_warnings(["Potential secret detected"])
        assert "Potential secret detected" in output

    def test_invalid_custom_pattern_is_ignored(self, monkeypatch):
        monkeypatch.setenv("CODEAGENT_SECRET_PATTERNS", json.dumps({"[": "Broken"}))
        reset_secret_cache()
        warnings = scan_for_secrets("no secrets here")
        assert warnings == []
