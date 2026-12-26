import json
from datetime import date
from types import SimpleNamespace

import pytest

from app import memory, orchestrator
from app.advice import guide, today
from app.db.models import Base, ConsentScope
from app.db.store import OperationalStore, operational_engine
from app.orchestrator import DiaryOrchestrator
from app.scheduler import weather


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
    monkeypatch.setattr("app.memory.recall", lambda *_: "")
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


@pytest.mark.parametrize(
    ("status", "day", "expected"),
    [
        ("Planned", "02/01/2027", "02/01/2027"),
        ("Planned", "Today", "today"),
        ("Completed", "Today", "tomorrow"),
        ("Completed", "Yesterday", "today"),
    ],
)
def test_work_confirmation_has_one_timed_step(field, status, day, expected):
    send, tap, plots, work = field
    plots.pop()
    tap(send("/language"), "English")
    when = tap(send("/work Private task"), status)
    preview = send(day) if "/" in day else tap(when, day)
    assert not preview.next_step and not work
    saved = tap(preview, "Confirm")
    assert len(work) == 1 and saved.text.count("Next step · ") == 1
    assert saved.text.endswith(saved.next_step) and expected in saved.next_step
    assert "Private task" not in saved.next_step and "No reminder scheduled." in saved.text
    assert "check-ins" not in saved.next_step


def test_step_prioritizes_worsening_even_with_missing_crop_details(field):
    send, tap, plots, work = field
    plots[:] = [memory.Plot("a", "Nadia", "North", "Rice", None)]
    tap(send("/language"), "English")
    assert "planting date" in send("/today").next_step
    work.append(
        memory.Work(
            "w", "a", "Check bund", "2026-12-11", True, outcome="worse", reported_on="2026-12-13"
        )
    )
    reply = send("/today")
    assert "agriculture office" in reply.next_step and "today" in reply.next_step
    assert "planting date" not in reply.text and "IRRI" not in reply.text


def test_farmer_home_groups_actions_and_keeps_settings_reachable(field):
    send, tap, plots, work = field
    home = send("/cancel")
    assert [button.label for button in home.buttons] == [
        "এখন কী করব?",
        "জমির খবর দিন",
        "আমার জমি",
        "আরও",
    ]
    update = tap(home, "জমির খবর দিন")
    problem = tap(update, "ফসলের সমস্যা জানান")
    plot_prompt = tap(problem, "1 · North")
    assert "লক্ষণ" in plot_prompt.text
    assert not work

    advice = tap(tap(send("/cancel"), "এখন কী করব?"), "1 · North")
    question = tap(advice, "জমি নিয়ে প্রশ্ন করুন")
    assert "North" in question.text and "South" not in question.text
    assert any(button.label == "বাংলায় কথা বলুন" for button in question.buttons)

    diary = tap(send("/cancel"), "আমার জমি")
    labels = [button.label for button in diary.buttons]
    assert "সংশোধন · North" in labels
    assert "কাজের হিসাব" in labels and "নতুন জমি যোগ করুন" in labels
    more = tap(tap(diary, "মূল মেনু"), "আরও")
    assert [button.label for button in more.buttons][:3] == [
        "বৃষ্টির খবর",
        "জেলার সতর্কবার্তা",
        "বাজারদর",
    ]
    settings = tap(more, "সেটিংস")
    settings = tap(settings, "কম ডেটা চালু করুন")
    assert any(button.label == "কম ডেটা বন্ধ করুন" for button in settings.buttons)
    confirmation = tap(settings, "খাতা মুছুন")
    assert any(button.label == "এগিয়ে যান" for button in confirmation.buttons)
    assert len(plots) == 2
    settings = tap(tap(send("/cancel"), "আরও"), "সেটিংস")
    language = tap(settings, "ভাষা বদলান")
    english = tap(language, "English")
    assert [button.label for button in english.buttons] == [
        "What should I do now?",
        "Give a field update",
        "My plots",
        "More",
    ]


def test_bengali_advice_and_read_only_views(field):
    send, _, plots, work = field
    plots.pop()
    for command in ("/diary", "/history", "/today"):
        reply = send(command)
        assert reply.text.count("পরের ধাপ · ") == 1
        assert reply.text.endswith(reply.next_step)
        assert "আজ" in reply.next_step or "এখন" in reply.next_step
    assert not work
    query = send("আজ কী দেখব?")
    assert query.next_step.startswith("2026-12-13") and query.text.endswith(query.next_step)
    assert not send("/work").next_step
    assert not send("/cancel").next_step
    assert not send("/forget").next_step


def test_low_data_details_are_the_same_result_without_a_second_request(field, monkeypatch):
    send, tap, plots, work = field
    plots.pop()
    work.extend(
        [
            memory.Work("1", "a", "Check the bund", "2026-12-14", False),
            memory.Work("2", "a", "Previous work", "2026-12-11", True),
        ]
    )
    calls = []
    monkeypatch.setattr(
        orchestrator,
        "get_settings",
        lambda: SimpleNamespace(demo_mode=False, groq_api_key="fake", groq_advice_model="test"),
    )
    monkeypatch.setattr(weather.Weather, "get", lambda *_: True)
    monkeypatch.setattr(weather.Weather, "saved_point", lambda *_: (22.2, 88.8))

    def forecast(point, day):
        calls.append("forecast")
        return weather.Outlook(day, 85, 21)

    def rank(*args):
        calls.append("rank")
        return "observe_water"

    monkeypatch.setattr(weather, "forecast", forecast)
    monkeypatch.setattr(today, "rank", rank)
    tap(send("/language"), "English")
    assert "/lowdata" in send("/help").text
    assert "Low data is on" in send("/lowdata").text
    short = send("/today")
    assert [b.label for b in short.buttons] == ["Show details", "Home"]
    assert "Check the bund" in short.text and "85%" in short.text
    assert "Previous work" not in short.text and "Groq" not in short.text
    full = tap(short, "Show details")
    assert full.next_step == short.next_step
    assert "Previous work" in full.text and "Groq" in full.text
    assert len(short.text.encode()) < len(full.text.encode())
    assert calls == ["forecast"]
    assert "expired" in tap(short, "Show details").text
    review = tap(full, "Review once")
    assert "AI selection" in review.text and "IRRI" in review.text
    assert calls == ["forecast", "forecast", "rank"]
    assert "Low data is off" in send("/lowdata off").text
    assert "Previous work" in send("/today").text


def test_low_data_expires_and_preserves_urgent_replies(field, monkeypatch):
    send, tap, plots, work = field
    plots.pop()
    assert "কম ডেটা চালু" in send("/lowdata চালু").text
    short = send("/today")
    assert "IRRI" in short.text and "https://" not in short.text
    full = tap(short, "বিস্তারিত")
    assert "https://" in full.text and full.next_step == short.next_step
    old = send("/today")
    monkeypatch.setattr(orchestrator, "_today", lambda: date(2026, 12, 14))
    assert "expired" in tap(old, "বিস্তারিত").text
    old = send("/today")
    work.append(
        memory.Work(
            "w", "a", "জমির অবস্থা", "2026-12-12", True, outcome="worse", reported_on="2026-12-13"
        )
    )
    referral = send("/today")
    assert "জমির অবস্থা" in referral.text and "কৃষি দপ্তর" in referral.next_step
    assert not any("বিস্তারিত" in b.label for b in referral.buttons)
    assert "expired" in tap(old, "বিস্তারিত").text
    assert "কম ডেটা বন্ধ" in send("/lowdata বন্ধ").text


def test_low_data_switch_does_not_commit_a_pending_task(field):
    send, tap, plots, work = field
    plots.pop()
    tap(send("/language"), "English")
    preview = tap(tap(send("/work Inspect field"), "Completed"), "Today")
    assert "Inspect field" in preview.text
    send("/lowdata")
    assert not work
    assert "Saved" in tap(preview, "Confirm").text
    assert len(work) == 1 and "expired" in tap(preview, "Confirm").text


def test_today_private_ranking(field, monkeypatch):
    send, tap, _plots, work = field
    work.extend(
        [
            memory.Work("1", "a", "Inspect private bund", "2026-12-14", False),
            memory.Work("2", "b", "Private south plan", "2026-12-13", False),
            memory.Work("3", "a", "Last season", "2026-08-13", False),
        ]
    )
    monkeypatch.setattr(
        orchestrator,
        "get_settings",
        lambda: SimpleNamespace(demo_mode=False, groq_api_key="fake", groq_advice_model="test"),
    )
    monkeypatch.setattr(weather.Weather, "get", lambda *_: True)
    monkeypatch.setattr(weather.Weather, "saved_point", lambda *_: (22.2, 88.8))
    monkeypatch.setattr(weather, "forecast", lambda pin, d: weather.Outlook(d, 85, 21))
    calls = []

    def post(url, **kwargs):
        calls.append(kwargs["json"])
        return SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {"choices": [{"message": {"content": '{"action":"observe_water"}'}}]},
        )

    monkeypatch.setattr(today.httpx, "post", post)
    tap(send("/language"), "English")
    brief = tap(send("/today"), "1 · North")
    assert (
        "Inspect private bund" in brief.text
        and "85%" in brief.text
        and "Rain is possible" in brief.text
    )
    assert "south" not in brief.text and "Last season" not in brief.text and not calls
    answer = tap(brief, "Review once")
    assert "AI selection" in answer.text and "IRRI" in answer.text
    assert answer.next_step.startswith("Today, ") and answer.text.endswith(answer.next_step)
    assert "this evening" in brief.next_step and "Review tomorrow" in brief.next_step
    assert len(calls) == 1
    payload = json.dumps(calls[0])
    assert not any(
        s in payload for s in ["Nadia", "North", "private bund", "22.2", "88.8", "fake", "2026-12"]
    )
    assert "review_rain_plan" in payload
    assert "expired" in tap(brief, "Review once").text and len(calls) == 1
    assert len(work) == 3


@pytest.mark.parametrize(
    "response",
    ["error", "not JSON", '{"action":"unknown"}', '{"action":"observe_water","text":"invented"}'],
)
def test_today_fallback(field, monkeypatch, response):
    send, tap, plots, work = field
    plots.pop()
    work.append(memory.Work("1", "a", "আল দেখা", "2026-12-12", False))
    monkeypatch.setattr(
        orchestrator,
        "get_settings",
        lambda: SimpleNamespace(demo_mode=False, groq_api_key="fake", groq_advice_model="test"),
    )

    def post(*a, **k):
        if response == "error":
            raise today.httpx.ReadTimeout("timeout")
        return SimpleNamespace(
            raise_for_status=lambda: None,
            json=lambda: {"choices": [{"message": {"content": response}}]},
        )

    monkeypatch.setattr(today.httpx, "post", post)
    answer = tap(send("/today"), "একবার AI")
    assert (
        "AI পাওয়া যায়নি" in answer.text and "আল দেখা" in answer.text and "invented" not in answer.text
    )


def test_today_without_key_or_forecast(field, monkeypatch):
    send, tap, plots, work = field
    plots.pop()
    work.append(memory.Work("1", "a", "Check bunds", "2026-12-14", False))
    monkeypatch.setattr(
        orchestrator,
        "get_settings",
        lambda: SimpleNamespace(demo_mode=False, groq_api_key="", groq_advice_model="test"),
    )
    monkeypatch.setattr(weather.Weather, "get", lambda *_: True)
    monkeypatch.setattr(weather.Weather, "saved_point", lambda *_: (22.2, 88.8))

    def offline(*args):
        raise today.httpx.ReadTimeout("timeout")

    monkeypatch.setattr(weather, "forecast", offline)
    monkeypatch.setattr(today, "rank", lambda *args: pytest.fail("No key"))
    tap(send("/language"), "English")
    reply = send("/today")
    assert "No forecast available" in reply.text and "Review tomorrow" in reply.text
    assert "Rain is possible" not in reply.text
    assert not any("Review once" in b.label for b in reply.buttons)


def test_today_referral_and_limits(field, monkeypatch):
    send, tap, plots, work = field
    monkeypatch.setattr(today, "rank", lambda *args: pytest.fail("Unexpected AI call"))
    assert "wbiwd.gov.in" in tap(send("/today"), "2 · South").text
    work.append(
        memory.Work("1", "a", "চেক", "2026-12-11", True, outcome="worse", reported_on="2026-12-12")
    )
    reply = tap(send("/today"), "1 · North")
    assert "কৃষি দপ্তর" in reply.text and "IRRI" not in reply.text
    plots[:] = [memory.Plot("c", "Nadia", "C", "wheat", "2026-10-01")]
    assert "কৃষি বিজ্ঞান" in send("/today").text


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
