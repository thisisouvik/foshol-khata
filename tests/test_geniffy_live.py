"""Opt-in acceptance test that creates and erases one disposable Geniffy space."""

import os
from time import monotonic, sleep
from uuid import uuid4

import pytest

from app import memory


@pytest.mark.skipif(os.environ.get("RUN_GENIFFY_LIVE") != "1", reason="Live Geniffy test is opt-in")
def test_geniffy_disposable_round_trip() -> None:
    farmer_id = str(uuid4())
    other_farmer_id = str(uuid4())
    plot = f"Lot-{uuid4().hex[:8]}"
    statement = f"My {plot} field was planted with paddy on 12 December 2026."
    replacement = f"My {plot} field was planted with potato on 12 December 2026."
    try:
        args = (farmer_id, statement, plot, "2026-12-12")
        source = memory.remember(*args, event_id="demo-plot")
        assert memory.remember(*args, event_id="demo-plot") == source
        memory.wait_for_learning(farmer_id, source)
        query = f"What crop was planted in {plot}?"
        # Each routine uses a fresh client, just as after a process restart.
        assert "paddy" in memory.recall(farmer_id, query).lower()
        assert "paddy" in memory.context_view(farmer_id, query).lower()
        assert memory.search(other_farmer_id, query) == []
        hits = memory.search(farmer_id, query)
        match = next(hit for hit in hits if "paddy" in hit.content.lower())
        memory.correct(farmer_id, match.memory_id, replacement)
        deadline = monotonic() + 60
        while monotonic() < deadline:
            answer = memory.context_view(farmer_id, query).lower()
            if "potato" in answer and "paddy" not in answer:
                break
            sleep(2)
        else:
            pytest.fail("The corrected plot was not retrieved before the indexing deadline")
    finally:
        memory.forget(farmer_id)
    assert memory.search(farmer_id, plot) == []
