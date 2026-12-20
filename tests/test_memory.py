"""Contract checks for the Geniffy client against a deterministic local transport."""

import json
from contextlib import nullcontext
from types import SimpleNamespace

import httpx
import pytest

from app import memory
from app.config import Settings


def test_revisit_history_roundtrip(monkeypatch):
    records = {}

    def add(**kwargs):
        records[kwargs["external_id"]] = SimpleNamespace(labels=kwargs["labels"])
        return SimpleNamespace(id="one")

    client = SimpleNamespace(
        memories=SimpleNamespace(add=add),
        sources=SimpleNamespace(
            list=lambda **kwargs: SimpleNamespace(sources=list(records.values()), next=None)
        ),
    )
    monkeypatch.setattr(memory, "_client", lambda *args: nullcontext(client))
    plot = memory.Plot("p", "Village", "North", "Rice", "2026-10-01")
    updated = memory.Work(
        "event",
        "p",
        "Check bunds",
        "2026-12-13",
        True,
        planned=True,
        outcome="better",
        reported_on="2026-12-16",
        previous_outcome="notyet",
        previous_reported_on="2026-12-14",
    )
    memory.save_work("farmer", plot, updated)
    memory.save_work("farmer", plot, updated)
    assert len(records) == 1
    assert memory.list_work("farmer", "p") == [updated]
    assert not memory.list_work("farmer", "another")


def test_isolation_retry_and_delete(monkeypatch) -> None:
    spaces: dict[str, dict[str, dict]] = {}
    first_write = True

    def handle(request: httpx.Request) -> httpx.Response:
        nonlocal first_write
        assert request.headers["authorization"] == "Bearer local-test"
        if request.method == "DELETE":
            assert "x-geniffy-space" not in request.headers
            spaces.pop(request.url.path.removeprefix("/v1/spaces/"))
            return httpx.Response(200, json={})

        space = request.headers["x-geniffy-space"]
        records = spaces.get(space, {})
        if request.url.path == "/v1/memories":
            body = json.loads(request.content)
            assert body["said_at"] == "2026-12-12"
            line = body["messages"][0]
            assert line == {"role": "user", "content": "[2026-12-12 | plot: north] আমন ধান"}
            records = spaces.setdefault(space, {})
            source = records.setdefault(
                body["external_id"],
                {"id": "source-1", "status": "learned", "text": line["content"]},
            )
            if first_write:
                first_write = False
                raise httpx.ReadTimeout("Response lost after the provider accepted the note")
            return httpx.Response(201, json={"source": source})
        if request.url.path == "/v1/sources/source-1":
            return httpx.Response(200, json={"source": next(iter(records.values()))})
        if request.url.path == "/v1/briefing":
            assert json.loads(request.content) == {"cue": "ধান", "turn": True}
            return httpx.Response(
                200,
                json={"briefing": "\n".join(record["text"] for record in records.values())},
            )
        if request.url.path == "/v1/context":
            return httpx.Response(200, json={"context": "ধান", "empty": not records})
        if request.url.path == "/v1/search":
            return httpx.Response(
                200,
                json={
                    "memories": [
                        {
                            "id": 42,
                            "text": record["text"],
                            "said_at": "2026-12-12",
                            "source": {"id": record["id"], "kind": "note"},
                        }
                        for record in records.values()
                    ]
                },
            )
        if request.url.path == "/v1/memories/42":
            assert request.method == "PATCH"
            next(iter(records.values()))["text"] = json.loads(request.content)["text"]
            return httpx.Response(200, json={})
        pytest.fail(f"Unexpected request {request.method} {request.url.path}")

    monkeypatch.setattr(memory, "get_settings", lambda: Settings(geniffy_api_key="local-test"))
    monkeypatch.setattr(
        memory,
        "_http_client",
        lambda: httpx.Client(transport=httpx.MockTransport(handle)),
    )
    fact = ("one", "আমন ধান", "north", "2026-12-12")
    with pytest.raises(memory.MemoryProviderError, match="save"):
        memory.remember(*fact, event_id="confirmed-plot-1")
    source_id = memory.remember(*fact, event_id="confirmed-plot-1")
    assert source_id == "source-1"
    memory.wait_for_learning("one", source_id)
    assert len(spaces["user_one"]) == 1
    assert "আমন ধান" in memory.recall("one", "ধান")
    assert memory.context_view("one", "What do you remember?") == "ধান"
    assert memory.recall("two", "ধান") == memory.EMPTY_NOTE
    assert memory.context_view("two", "What do you remember?") == memory.EMPTY_NOTE
    assert memory.search("two", "ধান") == []
    (hit,) = memory.search("one", "ধান")
    assert hit.created_at == "2026-12-12"
    assert hit.metadata["source_id"] == source_id
    memory.correct("one", hit.memory_id, "বোরো ধান")
    assert memory.search("one", "ধান")[0].content == "বোরো ধান"
    memory.forget("one")
    assert memory.search("one", "ধান") == []


def test_unavailable_provider_and_missing_key_are_explicit(monkeypatch) -> None:
    monkeypatch.setattr(memory, "get_settings", lambda: Settings(geniffy_api_key=""))
    with pytest.raises(memory.MemoryConfigurationError, match="GENIFFY_API_KEY"):
        memory.recall("one", "paddy")

    monkeypatch.setattr(memory, "get_settings", lambda: Settings(geniffy_api_key="local-test"))

    def unavailable(_request: httpx.Request) -> httpx.Response:
        return httpx.Response(503, json={"error": {"message": "sensitive provider message"}})

    monkeypatch.setattr(
        memory,
        "_http_client",
        lambda: httpx.Client(transport=httpx.MockTransport(unavailable)),
    )
    with pytest.raises(memory.MemoryProviderError, match="complete briefing") as error:
        memory.recall("one", "paddy")
    assert error.value.status == 503


def test_briefing_uses_scoped_context_if_provider_has_disabled_it(monkeypatch) -> None:
    def handle(request: httpx.Request) -> httpx.Response:
        assert request.headers["x-geniffy-space"] == "user_one"
        if request.url.path == "/v1/briefing":
            return httpx.Response(404, json={"error": {"code": "not_switched_on"}})
        assert request.url.path == "/v1/context"
        return httpx.Response(200, json={"context": "Paddy on the north plot", "empty": False})

    monkeypatch.setattr(memory, "get_settings", lambda: Settings(geniffy_api_key="local-test"))
    monkeypatch.setattr(
        memory,
        "_http_client",
        lambda: httpx.Client(transport=httpx.MockTransport(handle)),
    )
    assert memory.recall("one", "paddy") == "Paddy on the north plot"


def test_correction_targets_only_confirmed_source(monkeypatch):
    old = memory.Plot("p", "Demo", "North", "Rice", "2026-01-01", source_id="source")
    new = memory.Plot("p", "Demo", "North", "Potato", "2026-01-01", season="next")
    applied = []
    saved = []

    def entry(number, source, plot):
        ref = SimpleNamespace(id=source, labels={**memory.PLOT_SOURCE_LABEL, "plot_id": plot})
        return SimpleNamespace(id=number, source=ref, status="current")

    def listing(*, labels):
        assert labels == {**memory.PLOT_SOURCE_LABEL, "plot_id": "p"}
        return [entry(1, "source", "p"), entry(2, "other", "p"), entry(3, "source", "q")]

    client = SimpleNamespace(memories=SimpleNamespace(iter=listing))
    monkeypatch.setattr(memory, "_client", lambda operation, space: nullcontext(client))
    monkeypatch.setattr(memory, "save_plot", lambda farmer, plot: saved.append((farmer, plot)))
    monkeypatch.setattr(memory, "correct", lambda *args: applied.append(args))
    assert memory.correct_plot("farmer", old, new)
    assert saved == [("farmer", new)]
    assert len(applied) == 1 and applied[0][:2] == ("farmer", "1") and "Potato" in applied[0][2]

    def fail(*args):
        raise memory.MemoryProviderError("correction")

    monkeypatch.setattr(memory, "correct", fail)
    assert not memory.correct_plot("farmer", old, new)
    assert len(saved) == 2
    with pytest.raises(ValueError):
        memory.save_work("farmer", new, memory.Work("w", "p", "old", "2026-01-02", True))
