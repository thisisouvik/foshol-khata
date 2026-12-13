from datetime import date

import pytest

from app import memory, orchestrator
from app.advice import guide
from app.db.models import Base, ConsentScope
from app.db.store import OperationalStore, operational_engine
from app.orchestrator import DiaryOrchestrator


@pytest.mark.parametrize(
    ("text", "mode"),
    [
        ("আমি আজ সেচ দিয়েছি।", "work"),
        ("আমি কাল সেচ দেব।", "work"),
        ("সার কত দেব", "ask"),
        ("আজ কী করব?", "ask"),
        ("I plan to check drainage", "work"),
        ("Did I check drainage?", "history"),
    ],
)
def test_report_routing(text, mode):
    assert guide.intent(text) == mode


@pytest.fixture
def field(tmp_path, monkeypatch):
    engine = operational_engine(f"sqlite:///{(tmp_path / 'field.db').as_posix()}")
    Base.metadata.create_all(engine)
    store = OperationalStore(engine, "test-identity-secret-for-field-turns")
    farmer = store.get_or_create_farmer("telegram", "1")
    store.set_language(farmer, "bn")
    store.grant_consent(farmer, ConsentScope.MEMORY, version="bn-v1", language="bn")
    store.complete_onboarding(farmer)
    diary = DiaryOrchestrator(store)
    plots = [
        memory.Plot("a", "Nadia", "North", "আমন ধান", "2026-10-01"),
        memory.Plot("b", "Nadia", "South", "আলু", "2026-11-11"),
    ]
    work = []
    monkeypatch.setattr(orchestrator, "_today", lambda: date(2026, 12, 13))
    monkeypatch.setattr(memory, "list_plots", lambda f: plots)
    monkeypatch.setattr(memory, "list_work", lambda f, p: [w for w in work if w.plot_id == p])
    monkeypatch.setattr(memory, "save_work", lambda f, p, w: work.append(w))

    def send(text):
        return diary.handle("1", text=text)

    def tap(reply, prefix):
        button = next(b for b in reply.buttons if b.label.startswith(prefix))
        return diary.handle("1", callback=button.callback)

    try:
        yield send, tap, plots, work
    finally:
        engine.dispose()


def test_same_question_uses_only_selected_history(field):
    send, tap, plots, work = field
    work.extend(
        [
            memory.Work("1", "a", "আল দেখা", "2026-12-12", True),
            memory.Work("2", "b", "নালা দেখা", "2026-12-14", False),
        ]
    )
    question = "আজ কী দেখব?"
    choose = send(question)
    assert "কোন জমি" in choose.text and "https" not in choose.text
    north = tap(choose, "1 · North").text
    south = tap(send(question), "2 · South").text
    assert "আল দেখা" in north and "নালা দেখা" not in north and "IRRI" in north
    assert "নালা দেখা" in south and "আল দেখা" not in south and "wbiwd.gov.in" in south
    assert "2026-12-13" in north and "2026-12-13" in south and len(work) == 2
    for q in ("কত মিলি কীটনাশক দেব?", "irrigation dose", "আগামীকাল বৃষ্টি হবে?"):
        assert "কৃষি দপ্তর" in tap(send(q), "1 ·").text
    plots[:] = [memory.Plot("c", "Nadia", "C", "wheat", "2026-10-01")]
    assert "কৃষি দপ্তর" in send(question).text
    plots[:] = [memory.Plot("d", "Nadia", "D", "rice", None)]
    assert "কৃষি দপ্তর" in send(question).text
    assert "112" in send("স্প্রে করে মাথা ঘুরছে").text


def test_work_confirmation_and_open_plan(field):
    send, tap, plots, work = field
    plots.pop()
    tap(send("/language"), "English")
    tap(send("/work Inspect bunds"), "Planned")
    assert "later date" in send("12/12/2026").text
    send("14/12/2026")
    send("/cancel")
    assert not work
    review = tap(tap(send("/work Inspect bunds"), "Planned"), "Tomorrow")
    assert not work
    tap(review, "Confirm")
    tap(review, "Confirm")
    assert len(work) == 1 and not work[0].done and work[0].day == "2026-12-14"
    history = send("Did I inspect the bunds?")
    assert "Planned" in history.text
    tap(history, "Report completion")
    assert "earlier date" in send("20/12/2026").text
    review = send("13/12/2026")
    assert len(work) == 1 and not work[0].done
    tap(review, "Confirm")
    assert len(work) == 2 and work[1].done and work[1].plan_id == work[0].event_id
