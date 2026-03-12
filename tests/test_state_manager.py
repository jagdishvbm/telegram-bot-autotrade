"""
Tests for StateManager.

Uses pytest's tmp_path fixture so no real data directory is needed.
"""

import json
import os
from pathlib import Path
from typing import Any

import pytest

from utils.state_manager import StateManager


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------
@pytest.fixture
def state_file(tmp_path: Path) -> str:
    """Return a path inside tmp_path for the state JSON file."""
    return str(tmp_path / "test_state.json")


@pytest.fixture
def sm(state_file: str) -> StateManager:
    """Return a fresh StateManager backed by a temp file."""
    return StateManager(persist_path=state_file)


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------
def test_set_and_get_state(sm: StateManager) -> None:
    """Values stored with set_state should be retrievable with get_state."""
    sm.set_state("key1", "value1")
    sm.set_state("key2", 42)
    assert sm.get_state("key1") == "value1"
    assert sm.get_state("key2") == 42


def test_get_state_default(sm: StateManager) -> None:
    """get_state should return the default when the key is absent."""
    assert sm.get_state("nonexistent") is None
    assert sm.get_state("nonexistent", "fallback") == "fallback"


def test_state_persistence(state_file: str) -> None:
    """State persisted by one StateManager instance should be loaded by another."""
    sm1 = StateManager(persist_path=state_file)
    sm1.set_state("persisted_key", {"nested": True})

    sm2 = StateManager(persist_path=state_file)
    assert sm2.get_state("persisted_key") == {"nested": True}


def test_state_json_file_created(sm: StateManager, state_file: str) -> None:
    """Calling set_state should create the backing JSON file."""
    sm.set_state("x", 1)
    assert os.path.exists(state_file), "State file should exist after set_state."
    with open(state_file) as f:
        data = json.load(f)
    assert data.get("x") == 1


def test_update_trade_stats(sm: StateManager) -> None:
    """update_trade_stats should increment the daily trade counter."""
    trade = {"symbol": "NIFTY", "action": "BUY", "pnl": 500.0, "status": "EXECUTED"}
    sm.update_trade_stats(trade)
    stats = sm.get_daily_stats()
    assert stats["total_trades"] == 1
    assert stats["winning_trades"] == 1
    assert stats["total_pnl"] == pytest.approx(500.0)


def test_get_daily_stats_empty(sm: StateManager) -> None:
    """get_daily_stats should return zeroed stats when no trades have occurred."""
    stats = sm.get_daily_stats()
    assert stats["total_trades"] == 0
    assert stats["winning_trades"] == 0
    assert stats["losing_trades"] == 0
    assert stats["total_pnl"] == pytest.approx(0.0)
    assert stats["total_loss"] == pytest.approx(0.0)
    assert isinstance(stats["trades"], list)
    assert len(stats["trades"]) == 0


def test_get_daily_stats_with_trades(sm: StateManager) -> None:
    """get_daily_stats should accumulate PnL across multiple trades."""
    sm.update_trade_stats({"symbol": "NIFTY", "action": "BUY", "pnl": 1000.0, "status": "EXECUTED"})
    sm.update_trade_stats({"symbol": "BANKNIFTY", "action": "SELL", "pnl": -300.0, "status": "EXECUTED"})

    stats = sm.get_daily_stats()
    assert stats["total_trades"] == 2
    assert stats["winning_trades"] == 1
    assert stats["losing_trades"] == 1
    assert stats["total_pnl"] == pytest.approx(700.0)
    assert stats["total_loss"] == pytest.approx(300.0)


def test_delete_state(sm: StateManager) -> None:
    """delete_state should remove the key from the store."""
    sm.set_state("to_delete", "gone")
    sm.delete_state("to_delete")
    assert sm.get_state("to_delete") is None


def test_clear_state(sm: StateManager) -> None:
    """clear() should wipe all keys."""
    sm.set_state("a", 1)
    sm.set_state("b", 2)
    sm.clear()
    assert sm.get_state("a") is None
    assert sm.get_state("b") is None


def test_thread_safety(sm: StateManager) -> None:
    """Multiple threads writing to the state manager should not corrupt state."""
    import threading

    errors = []

    def write(i: int) -> None:
        try:
            sm.set_state(f"key_{i}", i)
        except Exception as e:
            errors.append(e)

    threads = [threading.Thread(target=write, args=(i,)) for i in range(20)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert not errors, f"Thread safety errors: {errors}"
    # All 20 keys should exist
    for i in range(20):
        assert sm.get_state(f"key_{i}") == i
