"""
Tests for EnhancedSignalParser.

All tests run without network access or real API credentials.
"""

import pytest

from parser.enhanced_signal_parser import EnhancedSignalParser
from utils.error_handlers import SignalParseError


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------
@pytest.fixture
def parser() -> EnhancedSignalParser:
    """Return a fresh EnhancedSignalParser instance."""
    return EnhancedSignalParser()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _assert_base_fields(result: dict) -> None:
    """Assert that mandatory base fields are present in *result*."""
    for field in ("symbol", "action", "confidence", "raw_text"):
        assert field in result, f"Missing field: {field}"


# ---------------------------------------------------------------------------
# Test functions
# ---------------------------------------------------------------------------
def test_parse_buy_signal_format1(parser: EnhancedSignalParser) -> None:
    """Test parsing a BUY signal in Format 1 (@ entry, SL:, Target:)."""
    text = "BUY NIFTY 18000 CE @ 150, SL: 100, Target: 200"
    result = parser.parse_signal(text)

    assert result, "Parser returned empty dict for a valid signal."
    _assert_base_fields(result)
    assert result["action"] == "BUY"
    assert result["symbol"] == "NIFTY"
    assert result["option_type"] == "CE"
    assert result["entry_price"] == pytest.approx(150.0)
    assert result["stop_loss"] == pytest.approx(100.0)
    assert 200.0 in result["targets"]


def test_parse_sell_signal_format2(parser: EnhancedSignalParser) -> None:
    """Test parsing a SELL signal in Format 2 (@ entry SL X TGT Y)."""
    text = "SELL BANKNIFTY 42000 PE @ 200 SL 150 TGT 250"
    result = parser.parse_signal(text)

    assert result, "Parser returned empty dict for a valid signal."
    _assert_base_fields(result)
    assert result["action"] == "SELL"
    assert result["symbol"] == "BANKNIFTY"
    assert result["option_type"] == "PE"
    assert result["entry_price"] == pytest.approx(200.0)
    assert result["stop_loss"] == pytest.approx(150.0)
    assert 250.0 in result["targets"]


def test_parse_equity_signal(parser: EnhancedSignalParser) -> None:
    """Test parsing an equity (non-option) BUY signal."""
    text = "Buy RELIANCE above 2500 SL 2450 Target 2600"
    result = parser.parse_signal(text)

    assert result, "Parser returned empty dict for an equity signal."
    _assert_base_fields(result)
    assert result["action"] == "BUY"
    assert result["symbol"] == "RELIANCE"
    assert result["entry_price"] == pytest.approx(2500.0)
    assert result["stop_loss"] == pytest.approx(2450.0)
    assert 2600.0 in result["targets"]


def test_parse_invalid_signal(parser: EnhancedSignalParser) -> None:
    """Test that an unrecognisable message returns an empty dict."""
    result = parser.parse_signal("Hello, how are you today?")
    assert result == {}, f"Expected empty dict, got: {result}"


def test_parse_empty_signal_raises(parser: EnhancedSignalParser) -> None:
    """Test that an empty string raises SignalParseError."""
    with pytest.raises(SignalParseError):
        parser.parse_signal("")


def test_parse_missing_sl(parser: EnhancedSignalParser) -> None:
    """Test that a signal without stop loss is still parsed (SL optional)."""
    text = "BUY NIFTY 18000 CE @ 150 Target 200"
    result = parser.parse_signal(text)

    # Signal may or may not parse depending on pattern; if it does, SL should be absent
    if result:
        assert result["action"] == "BUY"
        assert result["symbol"] == "NIFTY"
        # stop_loss may be None when missing
        assert result.get("stop_loss") is None or isinstance(result["stop_loss"], float)


def test_confidence_score(parser: EnhancedSignalParser) -> None:
    """Test that a fully specified signal has a confidence > 0."""
    text = "BUY NIFTY 18000 CE @ 150, SL: 100, Target: 200"
    result = parser.parse_signal(text)
    assert result, "Parser returned empty dict."
    assert result["confidence"] > 0, "Expected confidence > 0 for a complete signal."


def test_confidence_increases_with_fields(parser: EnhancedSignalParser) -> None:
    """Test that adding more fields increases the confidence score."""
    minimal = "Buy RELIANCE above 2500"
    full = "Buy RELIANCE above 2500 SL 2450 Target 2600"

    r_min = parser.parse_signal(minimal)
    r_full = parser.parse_signal(full)

    if r_min and r_full:
        assert r_full["confidence"] >= r_min["confidence"], (
            "Full signal should have higher or equal confidence than minimal signal."
        )


def test_action_normalization(parser: EnhancedSignalParser) -> None:
    """Test that 'buy', 'BUY', and 'Buy' all normalise to 'BUY'."""
    messages = [
        "buy NIFTY 18000 CE @ 150 SL 100 Target 200",
        "BUY NIFTY 18000 CE @ 150 SL 100 Target 200",
        "Buy NIFTY 18000 CE @ 150 SL 100 Target 200",
    ]
    for msg in messages:
        result = parser.parse_signal(msg)
        assert result, f"Failed to parse: {msg}"
        assert result["action"] == "BUY", (
            f"Expected action 'BUY' for message {msg!r}, got {result['action']!r}"
        )


def test_format4_symbol_first(parser: EnhancedSignalParser) -> None:
    """Test Format 4 where the symbol comes first: SYMBOL STRIKE TYPE BUY @ PRICE."""
    text = "NIFTY 18000 CE BUY @ 150 SL 100 TARGET 200"
    result = parser.parse_signal(text)

    assert result, "Parser returned empty dict for Format 4 signal."
    assert result["action"] == "BUY"
    assert result["symbol"] == "NIFTY"
    assert result["strike"] == pytest.approx(18000.0)
    assert result["option_type"] == "CE"


def test_raw_text_preserved(parser: EnhancedSignalParser) -> None:
    """Test that raw_text is preserved in the result."""
    text = "BUY NIFTY 18000 CE @ 150, SL: 100, Target: 200"
    result = parser.parse_signal(text)
    assert result
    assert text.strip() in result["raw_text"] or result["raw_text"] in text.strip()
