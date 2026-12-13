"""Bilingual diary turns shared by the messaging channel and local acceptance tests."""

from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from secrets import token_urlsafe
from time import monotonic
from uuid import uuid4

from app import memory
from app.advice import guide
from app.db.models import ConsentScope, OnboardingState
from app.db.store import OperationalStore
from app.memory import DiaryMemoryError, Plot

EN_FIELDS = ("Village", "Plot", "Crop", "Sowing or planting date")
EN_QUESTIONS = (
    "What is your village called?",
    "What do you call this plot?",
    "What crop did you plant here?",
    "When did you sow or plant it? Use DD/MM/YYYY, for example 15/11/2024.",
)
FIELD_NAMES = ("গ্রাম", "জমি", "ফসল", "বোনা বা রোপণের তারিখ")
FIELD_QUESTIONS = (
    "আপনার গ্রামের নাম কী?",
    "এই জমিকে কী নামে ডাকেন?",
    "এই জমিতে কোন ফসল লাগিয়েছেন?",
    "কবে বুনেছেন বা রোপণ করেছেন? ১৫/১১/২০২৬-এর মতো করে লিখুন।",
)
DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
IST = timezone(timedelta(hours=5, minutes=30))
PLOTS_PER_PAGE = 4
DRAFT_LIFETIME = 30 * 60
SessionAction = tuple[str, str, int | str | None]


@dataclass(frozen=True)
class Button:
    label: str
    callback: str


@dataclass(frozen=True)
class Reply:
    text: str
    buttons: tuple[Button, ...] = ()


@dataclass
class PlotDraft:
    plot_id: str = field(default_factory=lambda: uuid4().hex)
    values: list[str] = field(default_factory=lambda: ["", "", "", ""])
    question: int = 0
    correction: bool = False

    def as_plot(self) -> Plot:
        village, name, crop, sowing_date = self.values
        return Plot(self.plot_id, village, name, crop, sowing_date or None)


@dataclass
class FieldTurn:
    mode: str
    plot: Plot | None = None
    text: str = ""
    done: bool | None = None
    work: memory.Work | None = None
    plan_id: str = ""
    page: int = 0


@dataclass
class Session:
    turn: FieldTurn | None = None
    language: str | None = None
    seen: float = 0
    draft: PlotDraft | None = None
    actions: dict[str, tuple[str, int | str | None]] = field(default_factory=dict)
    buttons: tuple[Button, ...] = ()

    def t(self, bn: str, en: str) -> str:
        return en if self.language == "en" else bn


def _today() -> date:
    return datetime.now(IST).date()


def _plot_text(plot: Plot, session: Session) -> str:
    sowing = date.fromisoformat(plot.sowing_date).strftime("%d/%m/%Y") if plot.sowing_date else None
    if session.language == "en":
        return f"Village · {plot.village}\nPlot · {plot.name}\nCrop · {plot.crop}\nSown or planted · {sowing or 'Unknown'}"
    date_text = sowing.translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯")) if sowing else "জানা নেই"
    return f"গ্রাম · {plot.village}\nজমি · {plot.name}\nফসল · {plot.crop}\nবোনা বা রোপণ · {date_text}"


class DiaryOrchestrator:
    """Process a farmer's turns sequentially within a single bot worker."""

    def __init__(self, store: OperationalStore, *, channel: str = "telegram") -> None:
        self.store = store
        self.channel = channel
        self._sessions: OrderedDict[str, Session] = OrderedDict()

    def _session(self, farmer_id: str) -> Session:
        now = monotonic()
        while self._sessions and next(iter(self._sessions.values())).seen + DRAFT_LIFETIME < now:
            self._sessions.popitem(last=False)
        session = self._sessions.pop(farmer_id, None)
        if session is None:
            session = Session(language=self.store.language(farmer_id))
        session.seen = now
        self._sessions[farmer_id] = session
        if len(self._sessions) > 1024:
            self._sessions.popitem(last=False)
        return session

    def handle(self, channel_user_id: str, *, text: str = "", callback: str | None = None) -> Reply:
        farmer_id = self.store.find_farmer(self.channel, channel_user_id)
        if farmer_id is None:
            if callback is not None:
                return self._expired()
            farmer_id = self.store.get_or_create_farmer(self.channel, channel_user_id)
        session = self._session(farmer_id)
        if text and guide.emergency(text):
            session.turn = None
            session.draft = None
            return self._reply(
                session,
                "এখনই জরুরি চিকিৎসার জন্য ১১২ নম্বরে ফোন করুন।\nCall 112 now for emergency medical help in India.",
            )

        try:
            command = text.split()[0].split("@")[0].lower() if text.strip() else ""
            selection = session.actions.get(callback) if callback else None
            choosing = ("language", "en") in session.actions.values()
            if selection and selection[0] == "language":
                language = str(selection[1])
            elif choosing and callback is None and text.strip().lower() in ("english", "বাংলা"):
                language = "en" if text.strip().lower() == "english" else "bn"
            else:
                language = None
            if language:
                self.store.set_language(farmer_id, language)
                session.language = language
                callback = None
                text = "/help"
            elif callback is None and (
                command in ("/start", "/language")
                or not session.language
                or (choosing and command not in ("/forget", "/cancel"))
            ):
                return self._reply(
                    session,
                    "ফসল খাতা · Foshol Khata\n\nকোন ভাষায় এগিয়ে যেতে চান?\nWhich language would you like to use?",
                    ("বাংলা", "language", "bn"),
                    ("English", "language", "en"),
                )
            if self.store.diary_deletion_pending(farmer_id):
                if callback and session.actions.get(callback, ("", None))[0] == "delete_commit":
                    return self._erase(farmer_id, session)
                return self._reply(
                    session,
                    session.t(
                        "খাতা মোছা বাকি আছে। আবার চেষ্টা করুন।",
                        "Your diary deletion is pending. Please try again.",
                    ),
                    (session.t("আবার মোছার চেষ্টা করুন", "Retry deletion"), "delete_commit", None),
                )
            if callback is not None:
                selected = session.actions.get(callback)
                if selected is None:
                    return self._expired()
                return self._action(farmer_id, session, *selected)
            return self._text(farmer_id, session, text.strip())
        except DiaryMemoryError:
            return Reply(
                session.t(
                    "খাতার সঙ্গে এখন যোগাযোগ হচ্ছে না। একটু পরে আবার চেষ্টা করুন।",
                    "I can’t reach your diary right now. Please try again shortly.",
                ),
                session.buttons,
            )

    @staticmethod
    def _expired() -> Reply:
        return Reply(
            "এই বোতামের মেয়াদ শেষ। নতুন করে খুলতে /start লিখুন।\nThis button expired. Type /start to reopen."
        )

    @staticmethod
    def _reply(session: Session, text: str, *actions: SessionAction) -> Reply:
        session.actions = {}
        buttons = []
        for label, action, value in actions:
            callback = "fk:" + token_urlsafe(12)
            session.actions[callback] = (action, value)
            buttons.append(Button(label, callback))
        session.buttons = tuple(buttons)
        return Reply(text, session.buttons)

    def _consent(self, session: Session) -> Reply:
        return self._reply(
            session,
            session.t(
                "নমস্কার, আমি ফসল খাতা। আপনার সম্মতি পেলে জমির তথ্য, কাজ ও পরিকল্পনা Geniffy-তে রাখব। "
                "খাতা দেখতে /diary আর তথ্য মুছতে /forget লিখতে পারবেন। আপনি কি রাজি?",
                "Welcome to Foshol Khata. May I store your plot details, work and plans in Geniffy? Use /diary to review them or /forget to erase your diary.",
            ),
            (session.t("হ্যাঁ, রাজি", "Yes, I agree"), "consent", None),
            (session.t("না, এখন নয়", "No, not now"), "decline", None),
        )

    def _menu(self, session: Session, text: str | None = None) -> Reply:
        session.draft = None
        session.turn = None
        return self._reply(
            session,
            text or session.t("আপনার ফসল খাতায় কী করতে চান?", "What would you like to do?"),
            (session.t("আমার খাতা", "My Diary"), "diary", 0),
            *self._field_buttons(session),
            (session.t("নতুন জমি যোগ করুন", "Add a plot"), "add", None),
            (session.t("খাতা মুছুন", "Delete diary"), "forget", None),
        )

    def _text(self, farmer_id: str, session: Session, text: str) -> Reply:
        command = text.split(maxsplit=1)[0].split("@", 1)[0].casefold() if text else ""
        has_consent = self.store.has_consent(farmer_id, ConsentScope.MEMORY)
        if command == "/forget" or text == "ভুলে যাও":
            return self._action(farmer_id, session, "forget", None)
        if command == "/help":
            if not has_consent:
                return self._consent(session)
            if session.draft:
                return self._ask_plot(session)
            if session.turn:
                return self._field(farmer_id, session)
            return self._resume(farmer_id, session)
        if not has_consent:
            for word, action in (("হ্যাঁ", "consent"), ("না", "decline")):
                if (
                    text.casefold() in (word, "yes" if action == "consent" else "no")
                    and (action, None) in session.actions.values()
                ):
                    return self._action(farmer_id, session, action, None)
            return self._consent(session)
        if command == "/diary" or text == session.t("আমার খাতা", "My Diary"):
            return self._diary(farmer_id, session)
        if command == "/plot":
            return self._add_plot(session)
        if command == "/cancel":
            return self._menu(session, session.t("বর্তমান কাজটি বাতিল হয়েছে।", "Cancelled."))
        if command in ("/ask", "/work", "/history"):
            parts = text.split(maxsplit=1)
            return self._begin_field(
                farmer_id, session, command[1:], parts[1] if len(parts) > 1 else ""
            )
        if session.draft:
            if session.draft.question < len(FIELD_NAMES):
                return self._capture(session, text)
            if text.casefold() in ("হ্যাঁ", "yes"):
                return self._save(farmer_id, session)
            return self._ask_plot(session)
        if session.turn:
            return self._field(farmer_id, session, "input", text)
        if (
            text
            and not command.startswith("/")
            and self.store.onboarding_state(farmer_id) == OnboardingState.READY
        ):
            return self._begin_field(farmer_id, session, guide.intent(text), text)
        return self._resume(farmer_id, session)

    def _resume(self, farmer_id: str, session: Session) -> Reply:
        if self.store.onboarding_state(farmer_id) == OnboardingState.AWAITING_PLOT:
            if not memory.list_plots(farmer_id):
                return self._add_plot(session)
            self.store.complete_onboarding(farmer_id)
        return self._menu(session)

    def _action(
        self, farmer_id: str, session: Session, action: str, value: int | str | None
    ) -> Reply:
        if action == "forget":
            session.turn = None
            session.draft = None
            return self._reply(
                session,
                session.t(
                    "আপনি কি খাতা মোছার ধাপে যেতে চান?", "Do you want to start deleting your diary?"
                ),
                (session.t("এগিয়ে যান", "Continue"), "delete_review", None),
                (session.t("ফিরে যান", "Go back"), "cancel", None),
            )
        if action == "delete_review":
            return self._reply(
                session,
                session.t(
                    "খাতার সব জমির তথ্য ও সম্মতির রেকর্ড স্থায়ীভাবে মুছে যাবে। নিশ্চিত?",
                    "This permanently erases all plots and your consent record. Are you sure?",
                ),
                (session.t("হ্যাঁ, সব মুছুন", "Yes, erase everything"), "delete_commit", None),
                (session.t("ফিরে যান", "Go back"), "cancel", None),
            )
        if action == "delete_commit":
            self.store.begin_diary_deletion(farmer_id)
            return self._erase(farmer_id, session)
        if action == "consent":
            self.store.grant_consent(
                farmer_id,
                ConsentScope.MEMORY,
                version=f"{session.language}-v2",
                language=session.language or "bn",
            )
            return self._resume(farmer_id, session)
        if action == "decline":
            session.draft = None
            return self._reply(
                session,
                session.t(
                    "ঠিক আছে। জমির তথ্য রাখা হবে না। মত বদলালে /start লিখুন।",
                    "No plot details will be saved. Type /start if you change your mind.",
                ),
            )
        if not self.store.has_consent(farmer_id, ConsentScope.MEMORY):
            return self._consent(session)
        if action == "cancel":
            return self._menu(session, session.t("বর্তমান কাজটি বাতিল হয়েছে।", "Cancelled."))
        if action == "add":
            return self._add_plot(session)
        if action in ("ask", "work", "history"):
            return self._begin_field(farmer_id, session, action)
        if action.startswith("field_") and session.turn:
            return self._field(farmer_id, session, action, value)
        if action == "diary" and isinstance(value, int):
            return self._diary(farmer_id, session, value)
        if action == "edit" and isinstance(value, str):
            return self._edit_plot(farmer_id, session, value)
        if not session.draft:
            return self._expired()
        if action == "save":
            return self._save(farmer_id, session)
        if action == "today":
            return self._capture(session, _today().isoformat())
        if action == "unknown":
            return self._capture(session, None)
        if action == "choose_field":
            return self._choose_field(session)
        if action == "field" and isinstance(value, int):
            session.draft.question = value
            return self._ask_plot(session)
        return self._expired()

    def _erase(self, farmer_id: str, session: Session) -> Reply:
        memory.forget(farmer_id)
        self.store.delete_farmer(farmer_id)
        self._sessions.pop(farmer_id, None)
        return Reply(
            session.t(
                "খাতা মুছে গেছে। নতুন খাতা খুলতে /start লিখুন।",
                "Your diary has been erased. Use /start to open a new one.",
            )
        )

    def _add_plot(self, session: Session) -> Reply:
        session.turn = None
        session.draft = PlotDraft()
        return self._ask_plot(session)

    def _ask_plot(self, session: Session) -> Reply:
        draft = session.draft
        assert draft is not None
        if draft.question == len(FIELD_NAMES):
            return self._reply(
                session,
                _plot_text(draft.as_plot(), session)
                + session.t("\n\nসব ঠিক আছে?", "\n\nIs everything correct?"),
                (session.t("হ্যাঁ, খাতায় রাখুন", "Yes, save to diary"), "save", None),
                (session.t("তথ্য বদলান", "Change details"), "choose_field", None),
                (session.t("বাতিল", "Cancel"), "cancel", None),
            )
        buttons: list[SessionAction] = [(session.t("বাতিল", "Cancel"), "cancel", None)]
        if draft.question == 3:
            buttons[:0] = [
                (session.t("আজ", "Today"), "today", None),
                (session.t("তারিখ জানা নেই", "Date unknown"), "unknown", None),
            ]
        return self._reply(
            session,
            session.t(FIELD_QUESTIONS[draft.question], EN_QUESTIONS[draft.question]),
            *buttons,
        )

    def _capture(self, session: Session, text: str | None) -> Reply:
        draft = session.draft
        assert draft is not None
        question = draft.question
        if question == 3:
            try:
                sowing_date = self._parse_date(text) if text is not None else None
            except ValueError:
                return Reply(
                    session.t(
                        "তারিখটি ১৫/১১/২০২৬-এর মতো করে দিন, অথবা ‘তারিখ জানা নেই’ চাপুন।",
                        "Enter a date up to today in DD/MM/YYYY format, or tap Date unknown.",
                    ),
                    session.buttons,
                )
            draft.values[question] = sowing_date.isoformat() if sowing_date else ""
        else:
            value = " ".join((text or "").split())
            if not 1 <= len(value) <= 60:
                return Reply(
                    session.t(
                        "নামটি ১ থেকে ৬০ অক্ষরের মধ্যে লিখুন।", "Please enter 1 to 60 characters."
                    ),
                    session.buttons,
                )
            draft.values[question] = value
        draft.question = len(FIELD_NAMES) if draft.correction else question + 1
        return self._ask_plot(session)

    @staticmethod
    def _parse_date(text: str) -> date:
        value = text.translate(DIGITS)
        if "/" in value:
            day, month, year = value.split("/")
            if len(year) != 4:
                raise ValueError("Use a four-digit year")
            result = date(int(year), int(month), int(day))
        else:
            result = date.fromisoformat(value)
        if result > _today():
            raise ValueError("Sowing date must not be in the future")
        return result

    def _save(self, farmer_id: str, session: Session) -> Reply:
        draft = session.draft
        assert draft is not None
        if draft.question != len(FIELD_NAMES):
            return self._ask_plot(session)
        memory.save_plot(farmer_id, draft.as_plot())
        self.store.complete_onboarding(farmer_id)
        return self._menu(session, session.t("জমির তথ্য খাতায় রাখা হয়েছে।", "Plot saved to your diary."))

    def _diary(self, farmer_id: str, session: Session, page: int = 0) -> Reply:
        session.turn = None
        plots = memory.list_plots(farmer_id)
        if not plots:
            return self._menu(
                session, session.t("খাতায় এখনও কোনো জমি নেই।", "Your diary has no plots yet.")
            )
        session.draft = None
        start = page * PLOTS_PER_PAGE
        end = start + PLOTS_PER_PAGE
        visible_plots = plots[start:end]
        actions: list[SessionAction] = [
            (session.t("সংশোধন", "Edit") + f" · {plot.name}", "edit", plot.plot_id)
            for plot in visible_plots
        ]
        if page > 0:
            actions.append((session.t("আগের জমিগুলো", "Previous plots"), "diary", page - 1))
        if end < len(plots):
            actions.append((session.t("পরের জমিগুলো", "Next plots"), "diary", page + 1))
        actions.extend(
            [
                *self._field_buttons(session),
                (session.t("নতুন জমি যোগ করুন", "Add a plot"), "add", None),
                (session.t("খাতা মুছুন", "Delete diary"), "forget", None),
            ]
        )
        return self._reply(
            session,
            session.t("আমার খাতা\n\n", "My Diary\n\n")
            + "\n\n".join(_plot_text(plot, session) for plot in visible_plots),
            *actions,
        )

    @staticmethod
    def _field_buttons(session: Session) -> list[SessionAction]:
        return [
            (session.t("জমির পরামর্শ", "Ask about a plot"), "ask", None),
            (session.t("কাজ লিখুন", "Log work"), "work", None),
            (session.t("কাজের হিসাব", "Work history"), "history", None),
        ]

    def _begin_field(self, farmer_id: str, session: Session, mode: str, text: str = "") -> Reply:
        session.draft = None
        session.turn = FieldTurn(mode, text=" ".join(text.split()) if mode != "history" else "")
        return self._field(farmer_id, session)

    def _field(
        self, farmer_id: str, session: Session, action: str = "", value: int | str | None = None
    ) -> Reply:
        turn = session.turn
        assert turn
        t = session.t
        back = (t("বাতিল", "Cancel"), "cancel", None)
        if turn.plot is None:
            plots = memory.list_plots(farmer_id)
            if not plots:
                return self._menu(
                    session, t("আগে /plot দিয়ে জমি যোগ করুন।", "Add a plot first with /plot.")
                )
            if action == "field_plot":
                turn.plot = next((p for p in plots if p.plot_id == value), None)
            elif len(plots) == 1:
                turn.plot = plots[0]
            if not turn.plot:
                if action == "field_page":
                    turn.page = int(value)
                start = turn.page * 5
                buttons = [
                    (
                        f"{i + 1} · {p.name[:22]} · {p.crop[:16]} · {p.village[:14]}",
                        "field_plot",
                        p.plot_id,
                    )
                    for i, p in enumerate(plots[start : start + 5], start)
                ]
                if start:
                    buttons.append((t("আগে", "Previous"), "field_page", turn.page - 1))
                if start + 5 < len(plots):
                    buttons.append((t("পরে", "Next"), "field_page", turn.page + 1))
                return self._reply(session, t("কোন জমি?", "Which plot?"), *buttons, back)
            turn.page = 0
            action = ""
        plot = turn.plot
        heading = f"{plot.name} · {plot.crop} · {plot.village}\n"
        if turn.mode == "ask":
            if action == "input":
                turn.text = str(value)
            if action == "field_water":
                turn.text = "water check"
            if not turn.text:
                return self._reply(
                    session,
                    heading + t("জমি নিয়ে প্রশ্ন লিখুন।", "Type your question about this plot."),
                    (t("আজ কী দেখব?", "What should I check today?"), "field_water", None),
                    back,
                )
            records = memory.list_work(farmer_id, plot.plot_id)
            return self._menu(session, guide.answer(plot, records, turn.text, _today(), t))
        if turn.mode == "history":
            records = memory.list_work(farmer_id, plot.plot_id)
            if action == "field_finish":
                plan = next((w for w in records if not w.done and w.event_id == value), None)
                if not plan:
                    return self._expired()
                turn.mode = "work"
                turn.text = plan.note
                turn.plan_id = plan.event_id
                turn.done = True
            else:
                if action == "field_history":
                    turn.page = int(value)
                start = turn.page * 5
                visible = records[start : start + 5]
                lines = [f"{i}. {guide.line(w, t)}" for i, w in enumerate(visible, 1)]
                buttons = [
                    (t("কাজ শেষ হয়েছে", "Report completion") + f" · {i}", "field_finish", w.event_id)
                    for i, w in enumerate(visible, 1)
                    if not w.done
                ]
                if start:
                    buttons.append((t("আগে", "Previous"), "field_history", turn.page - 1))
                if start + 5 < len(records):
                    buttons.append((t("পরে", "Next"), "field_history", turn.page + 1))
                return self._reply(
                    session,
                    heading + ("\n".join(lines) or t("কোনো কাজ লেখা নেই।", "No work recorded.")),
                    *buttons,
                    (t("ফিরে যান", "Back"), "cancel", None),
                )
        if not turn.text and action == "input":
            turn.text = " ".join(str(value).split())
            action = ""
        if not turn.text or len(turn.text) > 100:
            turn.text = ""
            return self._reply(
                session,
                heading
                + t(
                    "কাজের নাম লিখুন (১–১০০ অক্ষর)। যেমন, আল দেখা।",
                    "Name the task in 1–100 characters, e.g. Check bunds.",
                ),
                back,
            )
        if action == "field_status":
            turn.done = value == "done"
        if turn.done is None:
            return self._reply(
                session,
                heading
                + turn.text
                + "\n"
                + t("কাজটি করেছেন নাকি করবেন?", "Is this completed or planned?"),
                (t("করেছি", "Completed"), "field_status", "done"),
                (t("করব", "Planned"), "field_status", "plan"),
                back,
            )
        today = _today()
        if turn.work is None:
            day = None
            if action == "field_day":
                day = today + timedelta(days=int(value))
            elif action == "input":
                try:
                    raw = str(value).translate(DIGITS)
                    day = (
                        datetime.strptime(raw, "%d/%m/%Y").date()
                        if "/" in raw
                        else date.fromisoformat(raw)
                    )
                except ValueError:
                    pass
            if day is None or (day > today if turn.done else day < today):
                when = (
                    t(
                        "কবে করেছেন? আজ বা আগের তারিখ লিখুন।",
                        "When did you do it? Enter today or an earlier date.",
                    )
                    if turn.done
                    else t(
                        "কবে করবেন? আজ বা পরের তারিখ লিখুন।",
                        "When do you plan to do it? Enter today or a later date.",
                    )
                )
                other = (
                    (t("গতকাল", "Yesterday"), "field_day", -1)
                    if turn.done
                    else (t("আগামীকাল", "Tomorrow"), "field_day", 1)
                )
                return self._reply(
                    session,
                    heading + turn.text + "\n" + when + " (DD/MM/YYYY)",
                    (t("আজ", "Today"), "field_day", 0),
                    other,
                    back,
                )
            turn.work = memory.Work(
                uuid4().hex, plot.plot_id, turn.text, day.isoformat(), turn.done, turn.plan_id
            )
        if action == "field_save":
            memory.save_work(farmer_id, plot, turn.work)
            return self._menu(
                session,
                t("কাজ খাতায় রাখা হয়েছে।", "Saved to your diary.") + "\n" + guide.line(turn.work, t),
            )
        return self._reply(
            session,
            heading
            + guide.line(turn.work, t)
            + "\n"
            + t("Geniffy-তে খাতায় রাখব?", "Save this entry in Geniffy?"),
            (t("হ্যাঁ, রাখুন", "Confirm"), "field_save", None),
            back,
        )

    def _edit_plot(self, farmer_id: str, session: Session, plot_id: str) -> Reply:
        plot = next(
            (item for item in memory.list_plots(farmer_id) if item.plot_id == plot_id), None
        )
        if plot is None:
            return self._menu(
                session,
                session.t("জমিটি খাতায় পাওয়া যায়নি।", "I couldn’t find this plot in your diary."),
            )
        session.draft = PlotDraft(
            plot_id=plot.plot_id,
            values=[plot.village, plot.name, plot.crop, plot.sowing_date or ""],
            correction=True,
        )
        return self._choose_field(session)

    def _choose_field(self, session: Session) -> Reply:
        assert session.draft is not None
        session.draft.correction = True
        session.draft.question = len(FIELD_NAMES)
        return self._reply(
            session,
            session.t("কোন তথ্যটি বদলাবেন?", "Which detail would you like to change?"),
            *(
                (label, "field", i)
                for i, label in enumerate(EN_FIELDS if session.language == "en" else FIELD_NAMES)
            ),
            (session.t("বাতিল", "Cancel"), "cancel", None),
        )
