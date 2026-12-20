"""Phase 3 regressions exercised through the same turn handler used by Telegram."""

from types import SimpleNamespace

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import memory
from app.db.models import Base, Identity, OnboardingState
from app.db.store import OperationalStore, operational_engine
from app.orchestrator import DiaryOrchestrator, Reply


def choose(diary: DiaryOrchestrator, farmer: str, reply: Reply, label: str) -> Reply:
    button = next(button for button in reply.buttons if button.label == label)
    return diary.handle(farmer, callback=button.callback)


def test_english_and_language_switch(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(memory, "recall", lambda farmer, cue: calls.append(farmer) or "")
    engine = operational_engine(f"sqlite:///{(tmp_path / 'english.db').as_posix()}")
    Base.metadata.create_all(engine)
    store = OperationalStore(engine, "fake-identity-secret-for-local-tests")
    plots = {}
    monkeypatch.setattr(memory, "list_plots", lambda _: list(plots.values()))
    monkeypatch.setattr(memory, "save_plot", lambda _, p: plots.update({p.plot_id: p}))
    monkeypatch.setattr(memory, "forget", lambda _: plots.clear())
    diary = DiaryOrchestrator(store)
    user = "12345"

    def say(text):
        return diary.handle(user, text=text)

    def tap(reply, label):
        return choose(diary, user, reply, label)

    try:
        first = say("/start website")
        assert [b.label for b in first.buttons] == ["বাংলা", "English"]
        consent = tap(first, "English")
        assert "/work" in consent.text and "What should I check today?" in consent.text
        assert "Geniffy" in consent.text
        assert not calls
        assert "village" in tap(consent, "Yes, I agree").text
        assert calls == [store.find_farmer("telegram", user)]
        say("Gosaba")
        assert "জমি" in tap(say("/language"), "বাংলা").text
        assert "plot" in tap(say("/language"), "English").text
        say("North")
        say("Rice")
        assert "DD/MM/YYYY" in say("31/02/2024").text
        preview = say("01/03/2024")
        assert "/history" in say("/help").text
        assert "Gosaba" in preview.text and "01/03/2024" in preview.text
        assert not plots
        tap(preview, "Yes, save to diary")
        diary = DiaryOrchestrator(store)
        returning = tap(say("/start"), "English")
        assert "/help" in returning.text and "Geniffy" not in returning.text
        book = say("/diary")
        assert "My Diary" in book.text
        tap(tap(book, "Edit · North"), "Crop")
        tap(say("Potato"), "Yes, save to diary")
        assert "Potato" in say("/diary").text
        assert "erased" in tap(tap(say("/forget"), "Continue"), "Yes, erase everything").text
        assert not plots and store.find_farmer("telegram", user) is None
    finally:
        engine.dispose()


def fill_plot(diary: DiaryOrchestrator, farmer: str) -> Reply:
    for text in ("নমুনা গ্রাম", "উত্তরের জমি", "আমন ধান"):
        diary.handle(farmer, text=text)
    invalid = diary.handle(farmer, text="৩১/০২/২০২৪")
    assert "তারিখটি" in invalid.text
    return diary.handle(farmer, text="১২/১১/২০২৪")


def test_diary_consent_confirmation_correction_and_forgetting(tmp_path, monkeypatch):
    monkeypatch.setattr("app.memory.recall", lambda *_: "")
    engine = operational_engine(f"sqlite:///{(tmp_path / 'bot.db').as_posix()}")
    Base.metadata.create_all(engine)
    store = OperationalStore(engine, "fake-identity-secret-for-local-tests")
    saved = {}
    attempts = []
    fail_next = SimpleNamespace(save=True, erase=True)

    def list_plots(farmer_id):
        return list(saved.get(farmer_id, {}).values())

    def save_plot(farmer_id, plot):
        attempts.append(plot.plot_id)
        saved.setdefault(farmer_id, {})[plot.plot_id] = plot
        if fail_next.save:
            fail_next.save = False
            raise memory.MemoryProviderError("save")
        return plot.plot_id

    def forget(farmer_id):
        if fail_next.erase:
            fail_next.erase = False
            raise memory.MemoryProviderError("space deletion")
        saved.pop(farmer_id, None)

    monkeypatch.setattr(memory, "list_plots", list_plots)
    monkeypatch.setattr(memory, "save_plot", save_plot)
    monkeypatch.setattr(memory, "forget", forget)

    try:
        diary = DiaryOrchestrator(store)
        user = "123456"
        start = diary.handle(user, text="/start website")
        start = choose(diary, user, start, "বাংলা")
        assert "আজ কী দেখব?" in start.text and "/voice" in start.text
        assert "সম্মতি" in start.text
        declined = choose(diary, user, start, "না, এখন নয়")
        assert "তথ্য রাখা হবে না" in declined.text
        assert not attempts and not saved
        assert "সম্মতি" in diary.handle(user, text="ধান").text

        start = diary.handle(user, text="/start")
        choose(diary, user, choose(diary, user, start, "বাংলা"), "হ্যাঁ, রাজি")
        confirmation = fill_plot(diary, user)
        assert all(word in confirmation.text for word in ("উত্তরের জমি", "আমন ধান", "১২/১১/২০২৪"))
        assert not attempts and not saved
        foreign_button = confirmation.buttons[0].callback
        assert "মেয়াদ শেষ" in diary.handle("654321", callback=foreign_button).text
        assert store.find_farmer("telegram", "654321") is None
        interrupted = choose(diary, user, confirmation, "হ্যাঁ, খাতায় রাখুন")
        assert "আবার চেষ্টা" in interrupted.text
        done = choose(diary, user, interrupted, "হ্যাঁ, খাতায় রাখুন")
        assert "খাতায় রাখা" in done.text
        assert len(set(attempts)) == 1
        assert "মেয়াদ শেষ" in diary.handle(user, callback=foreign_button).text
        assert len(attempts) == 2

        farmer_id = store.find_farmer("telegram", user)
        assert store.onboarding_state(farmer_id) == OnboardingState.READY
        diary = DiaryOrchestrator(store)
        book = diary.handle(user, text="/diary")
        assert "আমন ধান" in book.text
        fields = choose(diary, user, book, "সংশোধন · উত্তরের জমি")
        choose(diary, user, fields, "ফসল")
        revised = diary.handle(user, text="বোরো ধান")
        assert "বোরো ধান" in revised.text and len(attempts) == 2
        choose(diary, user, revised, "হ্যাঁ, খাতায় রাখুন")
        assert len(saved[farmer_id]) == 1
        assert "বোরো ধান" in diary.handle(user, text="আমার খাতা").text

        first = diary.handle(user, text="/forget")
        page = choose(diary, user, first, "এগিয়ে যান")
        assert saved[farmer_id]
        choose(diary, user, page, "ফিরে যান")
        assert saved[farmer_id]
        first = diary.handle(user, text="/forget")
        page = choose(diary, user, first, "এগিয়ে যান")
        failure = choose(diary, user, page, "হ্যাঁ, সব মুছুন")
        assert "আবার চেষ্টা" in failure.text
        assert store.diary_deletion_pending(farmer_id)
        diary = DiaryOrchestrator(store)
        pending = diary.handle(user, text="/plot")
        assert "মোছা বাকি" in pending.text
        assert "মুছে গেছে" in choose(diary, user, pending, "আবার মোছার চেষ্টা করুন").text
        assert store.find_farmer("telegram", user) is None
        assert farmer_id not in saved and not store.diary_deletion_pending(farmer_id)
        with Session(engine) as session:
            assert session.scalars(select(Identity)).all() == []
        assert "English" in [b.label for b in diary.handle(user, text="/start").buttons]
    finally:
        engine.dispose()
