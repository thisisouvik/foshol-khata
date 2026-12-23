"""Server-side boundary for farmer-confirmed facts stored in Geniffy."""

from __future__ import annotations

import re
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import date as calendar_date
from hashlib import sha256
from typing import Any

import httpx
from geniffy import DEFAULT_BASE_URL, Geniffy, GeniffyError

from app.admin import trace
from app.config import get_settings

EMPTY_NOTE = "Nothing is known about this user yet."


class DiaryMemoryError(RuntimeError):
    """A memory operation could not be completed."""


class MemoryConfigurationError(DiaryMemoryError):
    """The server has no Geniffy credential."""


class MemoryProviderError(DiaryMemoryError):
    """Geniffy rejected a request or could not be reached."""

    def __init__(self, operation: str, *, status: int | None = None) -> None:
        self.status = status
        super().__init__(f"Geniffy could not complete {operation}.")


@dataclass(frozen=True)
class MemoryRecord:
    """A normalized memory result, using the date the farmer supplied when available."""

    memory_id: str
    content: str
    created_at: str | None = None
    metadata: dict[str, Any] | None = None


@dataclass(frozen=True)
class Plot:
    """One confirmed plot, stored as a structured Geniffy source."""

    plot_id: str
    village: str
    name: str
    crop: str
    sowing_date: str | None
    season: str = ""
    source_id: str = field(default="", compare=False, repr=False)


PLOT_SOURCE_LABEL = {"record_type": "foshol_plot"}


REVIEW_DAYS = (10, 3, 7, 14)


@dataclass(frozen=True)
class Observation:
    """Work.note is the symptom. Work.day is the application date if treated."""

    observed_on: str
    crop: str
    treatment: str = ""
    review_days: int = 0

    def __post_init__(self):
        calendar_date.fromisoformat(self.observed_on)
        if (
            not self.crop
            or len(self.treatment) > 100
            or self.review_days
            and (not self.treatment or self.review_days not in REVIEW_DAYS)
        ):
            raise ValueError("Invalid observation")

    def matches(self, plot: Plot) -> bool:
        return self.crop == plot.crop and (
            not plot.sowing_date or self.observed_on >= plot.sowing_date
        )


@dataclass(frozen=True)
class Work:
    event_id: str
    plot_id: str
    note: str
    day: str
    done: bool
    plan_id: str = ""
    outcome: str = ""
    reported_on: str = ""
    planned: bool = False
    previous_outcome: str = ""
    previous_reported_on: str = ""
    observation: Observation | None = None
    season: str = ""

    def matches(self, plot: Plot) -> bool:
        """Legacy work belongs only to the original season of its own plot."""
        return (
            self.plot_id == plot.plot_id
            and self.season == plot.season
            and (not plot.sowing_date or self.day >= plot.sowing_date)
            and (not self.observation or self.observation.matches(plot))
        )


def save_work(farmer_id: str, plot: Plot, work: Work) -> str:
    if not work.matches(plot) or not 1 <= len(work.note) <= 100:
        raise ValueError("Invalid plot or work")
    status = "completed" if work.done else "planned"
    if work.planned:
        status = "planned"
    statement = f"{status} · {work.note}"
    extra = {}
    if obs := work.observation:
        if (
            not work.done
            or calendar_date.fromisoformat(obs.observed_on) > calendar_date.fromisoformat(work.day)
            or (not obs.treatment and work.day != obs.observed_on)
        ):
            raise ValueError("Invalid symptom or treatment")
        statement = f"Farmer observed {obs.observed_on} · {obs.crop} · {work.note}"
        extra = {"observed_on": obs.observed_on, "observed_crop": obs.crop}
        if obs.treatment:
            statement += (
                f" · Farmer reports expert-directed treatment on {work.day} · {obs.treatment}"
            )
            extra.update(treatment=obs.treatment, review_days=str(obs.review_days))
    report = ""
    if work.previous_outcome:
        report = f" · reported {work.previous_reported_on} · {work.previous_outcome}"
    if work.outcome:
        completion = "completed" if work.done else "not completed"
        report += f" · reported {work.reported_on} · {completion} · {work.outcome}"
    return remember(
        farmer_id,
        statement + report,
        plot_label=plot.name,
        date=work.day,
        event_id=f"work:{work.event_id}",
        labels={
            "record_type": "foshol_work",
            **extra,
            **({"season": work.season} if work.season else {}),
            "plot_id": plot.plot_id,
            "event_id": work.event_id,
            "note": work.note,
            "day": work.day,
            "status": status,
            "plan_id": work.plan_id or "none",
            **({"outcome": work.outcome, "reported_on": work.reported_on} if work.outcome else {}),
            **(
                {
                    "previous_outcome": work.previous_outcome,
                    "previous_reported_on": work.previous_reported_on,
                }
                if work.previous_outcome
                else {}
            ),
        },
    )


def list_work(farmer_id: str, plot_id: str) -> list[Work]:
    filters = {"record_type": "foshol_work", "plot_id": plot_id}
    records = {}
    with _client("work listing", space_for(farmer_id)) as client:
        cursor = 0
        while True:
            page = client.sources.list(labels=filters, cursor=cursor)
            for source in page.sources:
                row = source.labels
                if any(row.get(k) != v for k, v in filters.items()):
                    continue
                if row.get("outcome", "") not in ("", "better", "same", "worse", "notyet"):
                    raise MemoryProviderError("work outcome")
                if row["status"] not in ("completed", "planned"):
                    raise MemoryProviderError("work status")
                if row.get("previous_outcome", "") not in ("", "same", "notyet"):
                    raise MemoryProviderError("previous work outcome")
                trace.source("work:" + row["event_id"])
                records[row["event_id"]] = Work(
                    row["event_id"],
                    plot_id,
                    row["note"],
                    row["day"],
                    row["status"] == "completed"
                    or row.get("outcome") in ("better", "same", "worse"),
                    row["plan_id"] if row["plan_id"] != "none" else "",
                    row.get("outcome", ""),
                    row.get("reported_on", ""),
                    row["status"] == "planned" and bool(row.get("outcome")),
                    row.get("previous_outcome", ""),
                    row.get("previous_reported_on", ""),
                    Observation(
                        row["observed_on"],
                        row["observed_crop"],
                        row.get("treatment", ""),
                        int(row.get("review_days", "0")),
                    )
                    if row.get("observed_on")
                    else None,
                    season=row.get("season", ""),
                )
            if page.next is None:
                break
            cursor = page.next
    closed = {w.plan_id for w in records.values() if w.done and w.plan_id}
    return sorted(
        (w for w in records.values() if w.event_id not in closed), key=lambda w: w.day, reverse=True
    )


def space_for(farmer_id: str) -> str:
    """Build a named space from an internal farmer ID."""
    cleaned = farmer_id.strip()
    if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,122}", cleaned):
        raise ValueError("Invalid internal farmer ID")
    return f"user_{cleaned}"


def _api_key() -> str:
    key = get_settings().geniffy_api_key.get_secret_value().strip()
    if not key:
        raise MemoryConfigurationError("Set GENIFFY_API_KEY on the server to use farmer memory.")
    return key


def _http_client() -> httpx.Client:
    return httpx.Client(timeout=5.0)


@contextmanager
def _provider_request(operation: str) -> Iterator[None]:
    try:
        yield
    except GeniffyError as error:
        # Error bodies may contain farmer notes. Expose only the operation and status.
        raise MemoryProviderError(operation, status=error.status) from None
    except httpx.HTTPStatusError as error:
        raise MemoryProviderError(operation, status=error.response.status_code) from None
    except (httpx.RequestError, KeyError, TypeError, ValueError):
        raise MemoryProviderError(operation) from None


@contextmanager
def _client(operation: str, space: str | None = None) -> Iterator[Geniffy]:
    key = _api_key()
    with trace.stage(operation), _provider_request(operation), _http_client() as http:
        yield Geniffy(
            api_key=key,
            base_url=DEFAULT_BASE_URL,
            http_client=http,
            max_retries=1,
            space=space,
        )


def _text_response(payload: dict[str, Any], key: str) -> str:
    value = payload[key]
    if not isinstance(value, str):
        raise TypeError("Invalid text response")
    return value.strip() or EMPTY_NOTE


def recall(farmer_id: str, cue: str) -> str:
    """Get a turn briefing from the farmer's space."""
    space = space_for(farmer_id)
    key = _api_key()
    # Post directly to /v1/briefing so turn=True stays explicit until the SDK parameterizes it.
    with _provider_request("briefing"), _http_client() as http:
        response = http.post(
            f"{DEFAULT_BASE_URL}/v1/briefing",
            headers={"Authorization": f"Bearer {key}", "X-Geniffy-Space": space},
            json={"cue": cue[:4000], "turn": True},
        )
        if (
            response.status_code == 404
            and response.json().get("error", {}).get("code") == "not_switched_on"
        ):
            return context_view(farmer_id, cue)
        response.raise_for_status()
        return _text_response(response.json(), "briefing")


def remember(
    farmer_id: str,
    statement: str,
    plot_label: str | None = None,
    date: str | None = None,
    *,
    event_id: str | None = None,
    labels: dict[str, str] | None = None,
) -> str:
    """Save one confirmed fact and return its Geniffy source ID.

    Reuse the event ID when retrying a confirmation. Without an ID, the same
    dated statement and plot use the same source.
    """
    space = space_for(farmer_id)
    statement = statement.strip()
    if not statement:
        raise ValueError("A confirmed statement is required")
    if date is not None:
        date = calendar_date.fromisoformat(date).isoformat()
    parts = [date or "undated"]
    if plot_label and plot_label.strip():
        parts.append(f"plot: {plot_label.strip()}")
    line = f"[{' | '.join(parts)}] {statement}"
    id_basis = f"event:{event_id}" if event_id is not None else f"statement:{line}"
    external_id = f"foshol-{sha256(id_basis.encode()).hexdigest()}"
    with _client("save", space) as client:
        source = client.memories.add(
            messages=[{"role": "user", "content": line}],
            said_at=date,
            external_id=external_id,
            labels=labels,
        )
        trace.source(event_id or str(source.id))
        return source.id


def _plot_statement(plot: Plot) -> str:
    return (
        f"গ্রাম · {plot.village}\nজমি · {plot.name}\nফসল · {plot.crop}\n"
        f"বোনা বা রোপণের তারিখ · {plot.sowing_date or 'জানা নেই'}"
    )


def save_plot(farmer_id: str, plot: Plot) -> str:
    """Save or replace a confirmed plot under its stable source ID."""
    return remember(
        farmer_id,
        _plot_statement(plot),
        plot_label=plot.name,
        date=plot.sowing_date,
        event_id=f"plot:{plot.plot_id}",
        labels={
            **PLOT_SOURCE_LABEL,
            **({"season": plot.season} if plot.season else {}),
            "plot_id": plot.plot_id,
            "village": plot.village,
            "plot_name": plot.name,
            "crop": plot.crop,
            "sowing_date": plot.sowing_date or "unknown",
        },
    )


def correct_plot(farmer_id: str, old: Plot, new: Plot) -> bool:
    """Update the authoritative source even if learning is still pending."""
    if old.plot_id != new.plot_id:
        raise ValueError("Cannot correct a different plot")
    ids = []
    if old.source_id:
        filters = {**PLOT_SOURCE_LABEL, "plot_id": old.plot_id}
        try:
            with _client("plot memory lookup", space_for(farmer_id)) as client:
                ids = [
                    str(item.id)
                    for item in client.memories.iter(labels=filters)
                    if item.source
                    and item.source.id == old.source_id
                    and all(item.source.labels.get(k) == v for k, v in filters.items())
                    and item.status in ("current", "clash")
                ]
        except DiaryMemoryError:
            trace.flag("Plot memory lookup unavailable")
    save_plot(farmer_id, new)
    if not ids:
        trace.flag("Plot source updated without a learned match")
        return False
    try:
        for item_id in ids:
            correct(farmer_id, item_id, _plot_statement(new))
    except DiaryMemoryError:
        trace.flag("Plot source updated, learned correction unconfirmed")
        return False
    trace.flag("Plot memory corrected")
    return True


def list_plots(farmer_id: str) -> list[Plot]:
    """Read confirmed plot details directly from the farmer's Geniffy sources."""
    plots = []
    with _client("plot listing", space_for(farmer_id)) as client:
        cursor = 0
        while True:
            page = client.sources.list(labels=PLOT_SOURCE_LABEL, cursor=cursor)
            for source in page.sources:
                labels = source.labels
                if labels.get("record_type") != PLOT_SOURCE_LABEL["record_type"]:
                    continue
                trace.source("plot:" + labels["plot_id"])
                plots.append(
                    Plot(
                        plot_id=labels["plot_id"],
                        source_id=getattr(source, "id", ""),
                        season=labels.get("season", ""),
                        village=labels["village"],
                        name=labels["plot_name"],
                        crop=labels["crop"],
                        sowing_date=None
                        if labels["sowing_date"] == "unknown"
                        else labels["sowing_date"],
                    )
                )
            if page.next is None:
                return plots
            cursor = page.next


@dataclass(frozen=True)
class DamageReport:
    drill_id: str
    plot_id: str
    plot_name: str
    crop: str
    day: str
    level: str


def save_damage(farmer_id: str, report: DamageReport) -> str:
    """Simulation records never enter the operational advice space."""
    if report.level not in ("none", "some", "severe"):
        raise ValueError("Unknown damage level")
    return remember(
        "drill_" + farmer_id,
        f"SIMULATED · Gosaba cyclone exercise · {report.crop} · damage {report.level}",
        plot_label=report.plot_name,
        date=report.day,
        event_id=f"drill:{report.drill_id}:{report.plot_id}",
        labels={
            "record_type": "simulated_damage",
            "drill_id": report.drill_id,
            "plot_id": report.plot_id,
            "plot_name": report.plot_name,
            "crop": report.crop,
            "day": report.day,
            "level": report.level,
        },
    )


def list_damage(farmer_id: str) -> list[DamageReport]:
    reports = {}
    with _client("simulation reports", space_for("drill_" + farmer_id)) as client:
        cursor = 0
        while True:
            page = client.sources.list(labels={"record_type": "simulated_damage"}, cursor=cursor)
            for source in page.sources:
                row = source.labels
                if row.get("record_type") != "simulated_damage":
                    continue
                item = DamageReport(
                    row["drill_id"],
                    row["plot_id"],
                    row["plot_name"],
                    row["crop"],
                    row["day"],
                    row["level"],
                )
                reports[item.drill_id, item.plot_id] = item
            if page.next is None:
                return sorted(reports.values(), key=lambda r: r.day, reverse=True)
            cursor = page.next


def wait_for_learning(farmer_id: str, source_id: str, *, timeout: float = 60.0) -> None:
    """Wait for a saved source to become searchable during a test or a demo."""
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", source_id):
        raise ValueError("Invalid Geniffy source ID")
    with _client("indexing", space_for(farmer_id)) as client:
        source = client.sources.wait(source_id, timeout=timeout)
    if source.status != "learned":
        raise MemoryProviderError("indexing")


def context_view(farmer_id: str, question: str) -> str:
    """Return the Geniffy context for a farmer's question."""
    with _client("context", space_for(farmer_id)) as client:
        result = client.context_full(question)
        return EMPTY_NOTE if result.get("empty") else _text_response(result, "context")


def search(farmer_id: str, query: str, *, limit: int = 10) -> list[MemoryRecord]:
    """Find the closest memories in the farmer's space."""
    if not 1 <= limit <= 50:
        raise ValueError("Search limit must be between 1 and 50")
    with _client("search", space_for(farmer_id)) as client:
        return [
            MemoryRecord(
                memory_id=str(item.id),
                content=item.text,
                created_at=item.said_at or item.learned_at,
                metadata={
                    "status": item.status,
                    "kind": item.kind,
                    "source_id": item.source.id if item.source else None,
                },
            )
            for item in client.search(query, limit=limit)
        ]


def correct(farmer_id: str, memory_id: str, new_text: str) -> None:
    """Retire an incorrect memory with a farmer-confirmed replacement."""
    replacement = new_text.strip()
    if not replacement:
        raise ValueError("A confirmed replacement is required")
    item_id = int(memory_id)
    if item_id < 1:
        raise ValueError("Invalid Geniffy memory ID")
    with _client("correction", space_for(farmer_id)) as client:
        client.memories.correct(item_id, replacement)


def forget(farmer_id: str) -> None:
    """Erase the named Geniffy space and all of its sources."""
    space = space_for(farmer_id)
    with _client("space deletion") as client:
        client.forget_space(space)
