"""Bilingual diary turns shared by the messaging channel and local acceptance tests."""

from collections import OrderedDict
from dataclasses import dataclass, field, replace
from datetime import date, datetime, timedelta, timezone
from secrets import token_urlsafe
from time import monotonic
from unicodedata import category
from uuid import uuid4

from httpx import HTTPError

from app import memory
from app.admin import trace
from app.advice import guide
from app.advice import today as daily
from app.config import get_settings
from app.db.models import ConsentScope, OnboardingState
from app.db.store import OperationalStore
from app.memory import DiaryMemoryError, Plot
from app.scheduler import drills, markets, weather
from app.scheduler.followups import REVISIT_DAYS, FollowUps, local, morning
from app.scheduler.warnings import DISTRICTS, PORTAL, Warnings
from app.speech.bengali import normalize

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
    next_step: str = ""
    audio_requested: bool = False


@dataclass(frozen=True)
class TodayDetails:
    day: date
    reply: Reply
    actions: dict[str, tuple[str, int | str | None]]


@dataclass
class PlotDraft:
    plot_id: str = field(default_factory=lambda: uuid4().hex)
    values: list[str] = field(default_factory=lambda: ["", "", "", ""])
    question: int = 0
    correction: bool = False
    original: Plot | None = None
    revision: str = field(default_factory=lambda: uuid4().hex)

    def as_plot(self) -> Plot:
        village, name, crop, sowing_date = self.values
        old = self.original
        season = old.season if old else ""
        if old and (crop, sowing_date or None) != (old.crop, old.sowing_date):
            season = self.revision
        return Plot(self.plot_id, village, name, crop, sowing_date or None, season)


@dataclass
class TreatmentDraft:
    event_id: str = field(default_factory=lambda: uuid4().hex)
    observed: date | None = None
    treated: bool | None = None
    treatment: str = ""
    applied: date | None = None


@dataclass
class FieldTurn:
    mode: str
    plot: Plot | None = None
    text: str = ""
    done: bool | None = None
    work: memory.Work | None = None
    plan_id: str = ""
    page: int = 0
    case: TreatmentDraft | None = None


@dataclass
class Session:
    briefed: bool = False
    recalled_plot_id: str | None = None
    price_series: str = ""
    weather_plot: Plot | None = None
    point: weather.Point | None = None
    destination: str = ""
    voice: bool = False
    low_data: bool = False
    details: TodayDetails | None = field(default=None, repr=False)
    heard: str | None = None
    turn: FieldTurn | None = None
    language: str | None = None
    seen: float = 0
    draft: PlotDraft | None = None
    actions: dict[str, tuple[str, int | str | None]] = field(default_factory=dict, repr=False)
    listen_day: date | None = None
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
        self.followups = FollowUps(store)
        self.drills = drills.Drills(store)
        self.weather = weather.Weather(store)
        self.warnings = Warnings(store)
        self.markets = markets.Markets(store)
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

    def voice_enabled(self, user: str, *, reply: Reply | None = None) -> bool:
        """Input consent stays separate from the decision to send a voice reply."""
        farmer = self.store.find_farmer(self.channel, user)
        if not farmer:
            return False
        session = self._session(farmer)
        return (
            session.voice
            and session.language == "bn"
            and (reply is None or not session.low_data or reply.audio_requested)
            and self.store.has_consent(farmer, ConsentScope.MEMORY)
            and not self.store.diary_deletion_pending(farmer)
        )

    def hear(self, user: str, text: str, uncertain: bool) -> Reply:
        """Stage speech separately. A transcript cannot directly save or erase data."""
        if not self.voice_enabled(user):
            return Reply("বাংলা বেছে নিয়ে /voice লিখুন। Choose Bengali and type /voice.")
        farmer = self.store.find_farmer(self.channel, user)
        assert farmer
        session = self._session(farmer)
        if guide.emergency(text):
            return self.handle(user, text=text)
        context = "question"
        if session.draft:
            context = {2: "crop", 3: "date"}.get(session.draft.question, "name")
        elif session.turn and session.turn.mode == "work":
            context = "date" if session.turn.done is not None else "work"
        elif session.turn and session.turn.mode == "treatment":
            turn = session.turn
            context = (
                "date"
                if turn.case
                and turn.text
                and (not turn.case.observed or (turn.case.treatment and not turn.case.applied))
                else "work"
            )
        value = normalize(text, context)
        if not value or value.startswith("/") or value in ("ভুলে যাও", "আমার খাতা", "হ্যাঁ", "না"):
            return Reply("এই কাজের জন্য বোতাম চাপুন বা লিখুন।", session.buttons)
        prefix = "ঠিক শুনেছি কি?" if uncertain else "আমি শুনেছি"
        review = f"{prefix} · {value}\nএই কথাটি ব্যবহার করব?"
        reply = self._reply(
            session,
            review,
            ("হ্যাঁ, ব্যবহার করুন", "heard", None),
            ("আবার বলব", "repeat", None),
            listen=review if len(review) <= 200 else "",
        )
        session.heard = value
        return reply

    def handle(self, channel_user_id: str, *, text: str = "", callback: str | None = None) -> Reply:
        settings = get_settings()
        if settings.demo_mode:
            farmer = self.store.find_farmer(self.channel, channel_user_id)
            if farmer and (farmer in settings.demo_farmer_ids or self.channel == "inspector"):
                kind = "Button" if callback else "Command" if text.startswith("/") else "Text"
                with trace.capture(self.store, farmer, kind):
                    return self._handle(channel_user_id, text, callback)
        return self._handle(channel_user_id, text, callback)

    def _handle(self, channel_user_id: str, text: str, callback: str | None) -> Reply:
        farmer_id = self.store.find_farmer(self.channel, channel_user_id)
        if farmer_id is None:
            if callback is not None:
                return self._expired()
            farmer_id = self.store.get_or_create_farmer(self.channel, channel_user_id)
        session = self._session(farmer_id)
        if text and guide.emergency(text):
            trace.flag("Emergency referral")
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
                if language != "bn":
                    session.voice = False
                self.store.set_language(farmer_id, language)
                session.language = language
                callback = None
            elif callback is None and (
                command in ("/start", "/language")
                or not session.language
                or (choosing and command not in ("/forget", "/cancel"))
            ):
                if command == "/start":
                    session.briefed = False
                session.voice = False
                return self._reply(
                    session,
                    "🌱 ফসল খাতা · Foshol Khata\n"
                    "📈 ধান, চাল ও আলুর বাজারদর দেখুন। পছন্দের দামে খবর পান।\n"
                    "Compare mandi prices and set price alerts with /market.\n\n"
                    "🌱 জমির কাজের হিসাব রাখুন। বৃষ্টির খবর পান।\n"
                    "Track farm work and get rain forecasts.\n\n"
                    "কোন ভাষায় এগিয়ে যেতে চান?\nWhich language would you like to use?",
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
            welcome = ""
            if (
                not session.briefed
                and command != "/forget"
                and text.strip() != "ভুলে যাও"
                and (
                    not selection
                    or selection[0] not in ("forget", "delete_review", "delete_commit")
                )
                and self.store.has_consent(farmer_id, ConsentScope.MEMORY)
            ):
                welcome = self._brief(farmer_id, session, show=bool(language))
            if language:
                next_step = self._continue_diary(farmer_id, session)
                guide_text = (
                    session.t(
                        "কম ডেটা চালু। সব সুবিধা দেখতে /help লিখুন।",
                        "Low data is on. See /help for all features.",
                    )
                    if session.low_data
                    else self._guide(session)
                )
                return replace(next_step, text=welcome + guide_text + "\n\n" + next_step.text)
            if callback is not None:
                if callback.startswith("fk:drill:"):
                    return self._drill(
                        farmer_id,
                        channel_user_id,
                        session,
                        "open",
                        callback.removeprefix("fk:drill:"),
                    )
                if callback.startswith("fk:check:"):
                    return self._check(farmer_id, session, callback.removeprefix("fk:check:"))
                if callback.startswith("fk:revisit:"):
                    return self._check(
                        farmer_id, session, callback.removeprefix("fk:revisit:"), "check_revisit"
                    )
                selected = session.actions.get(callback)
                if selected is None:
                    return self._expired()
                if selected[0] == "choose_language":
                    return self._handle(channel_user_id, "/language", None)
                if selected[0].startswith("weather"):
                    return self._weather(farmer_id, channel_user_id, session, *selected)
                if selected[0].startswith("alerts"):
                    return self._alerts(farmer_id, channel_user_id, session, *selected)
                if selected[0].startswith("market"):
                    return self._market(farmer_id, channel_user_id, session, *selected)
                if selected[0].startswith("sim_"):
                    return self._drill(
                        farmer_id, channel_user_id, session, selected[0][4:], str(selected[1] or "")
                    )
                if (
                    selected[0] == "field_save"
                    and self.channel == "telegram"
                    and self.followups.allowed(farmer_id)
                ):
                    session.destination = self.store.delivery_cipher.encrypt(
                        channel_user_id.encode()
                    ).decode()
                return self._action(farmer_id, session, *selected)
            if command == "/market" and self.markets.allowed(farmer_id):
                stop = text.casefold().split()[1:] in (["off"], ["বন্ধ"])
                return self._market(
                    farmer_id, channel_user_id, session, "market_off" if stop else "market"
                )
            if session.price_series and not command.startswith("/"):
                return self._market(
                    farmer_id, channel_user_id, session, "market_target", text.strip()
                )
            if command == "/alerts" and self.warnings.allowed(farmer_id):
                stop = text.casefold().split()[1:] in (["off"], ["বন্ধ"])
                return self._alerts(
                    farmer_id, channel_user_id, session, "alerts_off" if stop else "alerts"
                )
            if command == "/weather" and self.weather.allowed(farmer_id):
                stop = text.casefold().split()[1:] in (["off"], ["বন্ধ"])
                return self._weather(
                    farmer_id, channel_user_id, session, "weather_stop" if stop else "weather"
                )
            if command == "/drill":
                return self._drill(farmer_id, channel_user_id, session)
            return self._text(farmer_id, session, text.strip())
        except DiaryMemoryError:
            trace.flag("Memory unavailable")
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
    def _reply(
        session: Session, text: str, *actions: SessionAction, step: str = "", listen: str = ""
    ) -> Reply:
        session.price_series = ""
        session.weather_plot = session.point = None
        session.heard = None
        session.details = None
        session.listen_day = None
        session.actions = {}
        buttons = []
        if (
            session.low_data
            and session.voice
            and session.language == "bn"
            and (step or listen)
            and "SIMULATED" not in text
            and "112" not in text
            and get_settings().tts_backend == "piper"
        ):
            session.listen_day = _today()
            actions = (("🔊 শুনুন", "listen", step or listen), *actions)
        for label, action, value in actions:
            callback = "fk:" + token_urlsafe(12)
            session.actions[callback] = (action, value)
            buttons.append(Button(label, callback))
        session.buttons = tuple(buttons)
        if step:
            text += "\n\n" + session.t("পরের ধাপ", "Next step") + " · " + step
        return Reply(text, session.buttons, step)

    def _market(self, farmer, user, s, action, value=None):
        t = s.t
        if self.channel != "telegram" or not self.markets.allowed(farmer):
            return self._expired()
        s.turn = s.draft = None
        if action == "market_off":
            self.markets.stop(farmer)
            return self._reply(s, t("দরের খবর বন্ধ হয়েছে।", "Price alerts are off."))
        quotes = self.markets.latest()
        back = (t("বাজারদর", "Market prices"), "market", None)
        if action == "market":
            watch = self.markets.get(farmer)
            buttons = [
                (t(*labels), "market_list", key + "|0")
                for key, labels in markets.CROPS.items()
                if any(markets.crop_group(q.crop) == key for q in quotes.values())
            ]
            title = t(
                "পশ্চিমবঙ্গ · ফসল বাছুন। দর প্রতি কুইন্টালে।",
                "West Bengal · Choose a crop. Prices per quintal.",
            )
            if not buttons:
                title = (
                    t("আজ বা গতকালের দর পাওয়া যায়নি।", "No quotes for today or yesterday.")
                    + "\n"
                    + markets.SOURCE
                )
            if watch:
                active = quotes.get(watch.series)
                title += "\n" + t("লক্ষ্য", "Target") + " · " + markets.money(watch.target, t)
                if active:
                    title += f" · {markets.label(active.market, t)} · {markets.lot(active, t)}"
                buttons.append((t("দরের খবর বন্ধ করুন", "Stop price alerts"), "market_off", None))
            return self._reply(s, title, *buttons)
        if action == "market_list":
            crop, number = value.split("|")
            page = int(number)
            rows = sorted(
                (q for q in quotes.values() if markets.crop_group(q.crop) == crop),
                key=lambda q: (q.district, q.market, q.variety, q.grade),
            )
            if page * 5 >= len(rows):
                return self._reply(
                    s,
                    t("দরের তালিকা বদলেছে। আবার ফসল বাছুন।", "This page expired. Choose a crop again."),
                    back,
                )
            lines = [
                t(
                    "জেলা ও বাজার · প্রচলিত দর প্রতি কুইন্টালে",
                    "District and market · Modal price per quintal",
                )
            ]
            buttons = []
            for i, q in enumerate(rows[page * 5 : page * 5 + 5], 1):
                index = markets.number(i, t)
                name = markets.label(q.market, t)
                price = markets.money(q.modal, t)
                date_label = markets.number(q.day.strftime("%d/%m"), t)
                lines.append(
                    f"{index}. {markets.label(q.district, t)} · {name}\n"
                    f"{markets.lot(q, t)} · {price} ({date_label})"
                )
                buttons.append((f"{index} · {name[:30]} · {price}", "market_view", q.series))
            if page:
                buttons.append((t("আগে", "Previous"), "market_list", f"{crop}|{page - 1}"))
            if (page + 1) * 5 < len(rows):
                buttons.append((t("পরে", "Next"), "market_list", f"{crop}|{page + 1}"))
            return self._reply(s, "\n".join(lines), *buttons, back)
        if action == "market_target":
            series = s.price_series
            digits = value.translate(DIGITS)
            if (
                not digits.isascii()
                or not digits.isdecimal()
                or len(digits) > 7
                or not 1 <= int(digits) <= 1_000_000
            ):
                return Reply(
                    t("১ থেকে ১০০০০০০ পর্যন্ত পূর্ণ টাকা লিখুন।", "Enter whole rupees from 1 to 1000000."),
                    s.buttons,
                )
            target = int(digits) * 100
        elif action == "market_enable":
            series, amount = value.split("|")
            target = int(amount)
        else:
            series = value
        q = quotes.get(series)
        if not q:
            return self._reply(
                s, t("দরটি পুরোনো। আবার বাজার বাছুন।", "Quote expired. Choose a market again."), back
            )
        if action == "market_enable":
            self.markets.enable(farmer, user, series, target)
            return self._reply(
                s,
                t("দরের খবর চালু হয়েছে।", "Price alerts enabled.")
                + f" {markets.label(q.market, t)} · {markets.label(q.crop, t)} · {markets.money(target, t)}\n/market off",
                step=t("এখন বাজার ও লক্ষ্যমাত্রা মিলিয়ে নিন।", "Check the market and target price now."),
            )
        summary = markets.describe(q, self.markets.previous(q), t)
        if action == "market_target":
            return self._reply(
                s,
                summary
                + "\n\n"
                + markets.money(target, t)
                + t(
                    " বা বেশি হলে খবর দেব? সকাল ৮টা থেকে রাত ৮টা পর্যন্ত প্রতি তারিখের দরের জন্য একবার। আগের লক্ষ্য বদলে যাবে। চ্যাট আইডি এনক্রিপ্ট করে রাখব।",
                    " or higher? Get one alert per quote date between 8 am and 8 pm IST. This replaces your current target and stores your encrypted chat ID.",
                ),
                (t("চালু করুন", "Enable price alerts"), "market_enable", f"{series}|{target}"),
                back,
            )
        reply = self._reply(
            s,
            summary
            + "\n\n"
            + t(
                "লক্ষ্য ঠিক করতে প্রতি কুইন্টালের দর পূর্ণ টাকায় লিখুন। যেমন ২০০০।",
                "To set a target, type whole rupees per quintal, for example 2000.",
            ),
            back,
        )
        s.price_series = series
        return reply

    def _alerts(self, farmer, user, s, action, value=None):
        t = s.t
        if self.channel != "telegram" or not self.warnings.allowed(farmer):
            return self._expired()
        s.turn = s.draft = None
        if action == "alerts_off":
            self.warnings.stop(farmer)
            return self._reply(s, t("জেলার সতর্কবার্তা বন্ধ হয়েছে।", "District alerts are off."))
        if action == "alerts_enable" and value in DISTRICTS:
            self.warnings.enable(farmer, user, value)
            return self._reply(
                s,
                t(*DISTRICTS[value])
                + t(" · সতর্কবার্তা চালু।", " · Alerts on.")
                + " /alerts off\n"
                + PORTAL,
                step=t(
                    "এখন আপনার জেলার সরকারি সতর্কবার্তা দেখুন।",
                    "Check your district’s official notices now.",
                ),
            )
        if action == "alerts_confirm" and value in DISTRICTS:
            return self._reply(
                s,
                t(*DISTRICTS[value])
                + "\n"
                + t(
                    "এই জেলার জন্য NDMA Sachet-এর সরকারি সতর্কবার্তা দিনরাত পাঠাব। জেলা ও এনক্রিপ্ট করা চ্যাট আইডি রাখব। আগের জেলা বদলে যাবে। সব বার্তা নাও পৌঁছাতে পারে। সরকারি নির্দেশ দেখুন।",
                    "Receive NDMA Sachet notices for this district at any hour? I’ll store the district and encrypted chat ID, replacing your previous district. Delivery can be delayed or incomplete. Check official channels too.",
                )
                + "\n"
                + PORTAL,
                (t("চালু করুন", "Enable alerts"), "alerts_enable", value),
                (t("ফিরে যান", "Back"), "alerts", 0),
            )
        watch = self.warnings.get(farmer)
        status = t("বন্ধ", "Off") if not watch else t(*DISTRICTS[watch.district])
        page = int(value or 0)
        options = [
            (t(*DISTRICTS[k]), "alerts_confirm", k)
            for k in list(DISTRICTS)[page * 6 : page * 6 + 6]
        ]
        if page:
            options.append((t("আগে", "Previous"), "alerts", page - 1))
        if (page + 1) * 6 < len(DISTRICTS):
            options.append((t("পরে", "Next"), "alerts", page + 1))
        if watch:
            options.append((t("বন্ধ করুন", "Turn off"), "alerts_off", None))
        return self._reply(
            s,
            "NDMA Sachet · "
            + status
            + "\n"
            + t(
                "পশ্চিমবঙ্গের একটি জেলা বাছুন। সরকারি সতর্কবার্তা দেখুন",
                "Choose one West Bengal district. Check current official notices at",
            )
            + " "
            + PORTAL
            + "\n/alerts off",
            *options,
        )

    def weather_pin(self, user: str, latitude: float, longitude: float) -> Reply:
        farmer = self.store.find_farmer(self.channel, user)
        if not farmer or self.channel != "telegram" or not self.weather.allowed(farmer):
            return self._expired()
        s = self._session(farmer)
        plot = s.weather_plot
        if not plot or s.point:
            return Reply(s.t("আগে /weather থেকে জমি বাছুন।", "Choose a plot in /weather first."))
        try:
            point = weather.regional_point(latitude, longitude)
        except ValueError:
            return Reply(s.t("পশ্চিমবঙ্গের কাছে একটি পিন পাঠান।", "Please send a pin near West Bengal."))
        try:
            rain = weather.forecast(point, local(self.weather.clock()).date() + timedelta(days=1))
            preview = weather.message(
                plot, memory.list_work(farmer, plot.plot_id), rain, s.language == "en"
            )
        except (HTTPError, ValueError, DiaryMemoryError):
            return Reply(
                s.t(
                    "এখন পূর্বাভাস পাওয়া যাচ্ছে না। পরে আবার পিন পাঠান।",
                    "Forecast unavailable. Send the pin again later.",
                )
            )
        reply = self._reply(
            s,
            preview
            + f"\n📍 {point[0]}, {point[1]}\n\n"
            + s.t(
                "আগামীকাল বৃষ্টির সম্ভাবনা কোনো ঘণ্টায় ৬০% বা মোট বৃষ্টি ১০ মিমি হলে বিকেল ৪–৮টার মধ্যে একবার জানাব। আনুমানিক অবস্থান ও চ্যাট আইডি এনক্রিপ্ট করে রাখব। /weather off দিয়ে সব বন্ধ করুন।",
                "Get one alert from 4–8 pm IST if tomorrow’s peak chance reaches 60% or total reaches 10 mm. I’ll store the approximate pin and chat ID encrypted. /weather off stops all alerts.",
            ),
            (s.t("বৃষ্টির খবর চালু করুন", "Enable rain alerts"), "weather_enable", plot.plot_id),
            (s.t("শুধু পূর্বাভাস", "Forecast only"), "weather_cancel", None),
        )
        s.weather_plot, s.point = plot, point
        return reply

    def _weather(self, farmer, user, s, action="weather", value=None):
        t = s.t
        if self.channel != "telegram" or not self.weather.allowed(farmer):
            return self._expired()
        s.turn = s.draft = None
        if action == "weather_stop":
            self.weather.stop(farmer, value)
            return self._reply(
                s, t("বৃষ্টির খবর বন্ধ হয়েছে। /weather", "Rain alerts turned off. /weather")
            )
        if action == "weather_cancel":
            return self._reply(s, t("সেটিংস বদলায়নি। /weather", "Settings unchanged. /weather"))
        plots = memory.list_plots(farmer)
        if action == "weather":
            page = int(value or 0)
            start = page * PLOTS_PER_PAGE
            buttons = [
                (f"{p.name} · {p.crop} · {p.village}", "weather_select", p.plot_id)
                for p in plots[start : start + PLOTS_PER_PAGE]
            ]
            if page:
                buttons.append((t("আগের জমিগুলো", "Previous plots"), "weather", page - 1))
            if len(plots) > start + PLOTS_PER_PAGE:
                buttons.append((t("পরের জমিগুলো", "Next plots"), "weather", page + 1))
            return self._reply(
                s,
                t(
                    "আগামীকালের বৃষ্টির পূর্বাভাস দেখতে জমি বাছুন। জমি যোগ করতে /plot। সব বন্ধ করতে /weather off।",
                    "Choose a plot for tomorrow’s rain forecast. Add one with /plot. Stop all with /weather off.",
                ),
                *buttons,
            )
        plot = next((p for p in plots if p.plot_id == value), None)
        if not plot:
            return self._expired()
        if action == "weather_enable":
            if not s.point or s.weather_plot != plot:
                return self._reply(s, t("আবার /weather খুলুন।", "Please reopen /weather."))
            self.weather.enable(farmer, user, plot, s.point)
            return self._reply(
                s,
                plot.name
                + " · "
                + t(
                    "বৃষ্টির খবর চালু হয়েছে। /weather",
                    "Rain alerts enabled. /weather",
                ),
                step=t(
                    "আজ সন্ধ্যায় আগামীকালের কাজের পরিকল্পনা মিলিয়ে নিন।",
                    "Review tomorrow’s work plan this evening.",
                ),
            )
        buttons = []
        status = ""
        watch = self.weather.get(farmer, plot.plot_id)
        if watch:
            point = self.weather.saved_point(watch, plot.village)
            if point:
                buttons.append(
                    (t("পূর্বাভাস দেখুন", "Check saved location"), "weather_preview", plot.plot_id)
                )
                status = (
                    t("বৃষ্টির খবর চালু আছে।", "Rain alerts are on.") + f" 📍 {point[0]}, {point[1]}\n"
                )
                if action == "weather_preview":
                    s.weather_plot = plot
                    s.point = None
                    return self.weather_pin(user, *point)
            else:
                status = t("নতুন পিন দিন। খবর আপাতত বন্ধ।\n", "Alerts paused. Choose a new pin.\n")
            buttons.append(
                (
                    t("এই জমির খবর বন্ধ করুন", "Stop alerts for this plot"),
                    "weather_stop",
                    plot.plot_id,
                )
            )
        reply = self._reply(
            s,
            plot.name
            + " · "
            + plot.village
            + "\n"
            + status
            + t(
                "📎 → Location থেকে জমির কাছের একটি পিন পাঠান। লাইভ লোকেশন নয়। আনুমানিক স্থান (০.১°) Open-Meteo-তে পাঠিয়ে পূর্বাভাস দেখাব। /cancel",
                "Use 📎 → Location to send a nearby static pin. I’ll send only coordinates rounded to 0.1° to Open-Meteo for a preview. /cancel",
            ),
            *buttons,
        )
        s.weather_plot = plot
        return reply

    @staticmethod
    def _guide(session: Session) -> str:
        return session.t(
            "🌾 ফসল খাতা কীভাবে ব্যবহার করবেন\n\n"
            "🌱 /plot — জমির নাম, ফসল আর বোনার তারিখ লিখুন।\n"
            "📖 /diary — জমির তথ্য দেখুন বা ভুল শুধরে নিন।\n"
            "📝 /work — কী করেছেন বা কী করবেন, তারিখসহ লিখুন।\n"
            "🍃 /treatment — লক্ষণ ও বিশেষজ্ঞের পরামর্শে নেওয়া ব্যবস্থা লিখুন।\n"
            "✅ /history — আগের কাজ দেখুন বা পরিকল্পিত কাজ শেষ হলে জানান।\n"
            "🔔 /reminders — কাজ ও চিকিৎসার খোঁজ নেওয়া চালু বা বন্ধ করুন।\n"
            "🌦️ /weather — জমির বৃষ্টির পূর্বাভাস ও খবর।\n"
            "⚠️ /alerts — জেলার সরকারি সতর্কবার্তা।\n"
            "📈 /market — ধান, চাল ও আলুর দর তুলনা করুন। পছন্দের দামে খবর পান।\n"
            "🌱 /today — আজকের পরামর্শ ও ঐচ্ছিক AI পর্যালোচনা।\n"
            "🌀 /drill — গোসাবার কাল্পনিক ঘূর্ণিঝড় মহড়া। আসল সতর্কতা নয়।\n"
            "💧 /ask — ধান বা আলুর জমিতে জল নিয়ে কী দেখবেন জানুন। যেমন, “আজ কী দেখব?”\n\n"
            "🎙 /voice — বাংলায় কথা বলুন। কী শুনেছি মিলিয়ে নিন। শুধু লিখতে /text চাপুন।\n\n"
            "📶 /lowdata — ছোট উত্তর পান। অডিওর জন্য 🔊 শুনুন চাপুন। বন্ধ করতে /lowdata off লিখুন।\n\n"
            "ভাষা বদলাতে /language · চলতি কাজ বাতিল করতে /cancel\n"
            "খাতা মুছতে /forget · এই নির্দেশিকা আবার দেখতে /help",
            "🌾 Your guide to Foshol Khata\n\n"
            "🌱 /plot — Add a plot, crop and planting date.\n"
            "📖 /diary — Review or correct your plot details.\n"
            "📝 /work — Record a task you finished or plan to do, with its date.\n"
            "🍃 /treatment — Record symptoms and an expert-directed treatment. Choose when to check back.\n"
            "✅ /history — Review past work or mark a plan complete.\n"
            "🔔 /reminders — Manage task and treatment check-ins.\n"
            "🌦️ /weather — Preview rain and manage plot alerts.\n"
            "⚠️ /alerts — Official West Bengal district notices.\n"
            "📈 /market — Compare paddy, rice and potato prices. Set a target per quintal.\n"
            "🌱 /today — Get one next step with optional AI review.\n"
            "🌀 /drill — Practice a simulated Gosaba cyclone and record sample damage.\n"
            "💧 /ask — Get a water check for rice or potatoes. Try “What should I check today?”\n\n"
            "🎙 For Bengali voice notes, choose বাংলা with /language, then tap /voice. "
            "Use /text to return to typing.\n\n"
            "📶 /lowdata — Shorter replies, with Bengali audio on request. /lowdata off restores normal replies.\n\n"
            "/cancel stops the current task. /forget erases your diary after confirmation.\n"
            "Tap /help anytime to see this guide again.",
        )

    @staticmethod
    def _brief(farmer_id: str, session: Session, *, show: bool = False) -> str:
        """Use a briefing as a hint only. Display current confirmed facts."""
        session.briefed = True
        session.recalled_plot_id = None
        try:
            with trace.stage("Geniffy briefing"):
                hint = memory.recall(
                    farmer_id, "Current plots, crops and recent field observations"
                )
            if not hint or hint == memory.EMPTY_NOTE:
                return ""
            matches = [
                p for p in memory.list_plots(farmer_id) if p.name.casefold() in hint.casefold()
            ]
            if len(matches) == 1:
                plot = matches[0]
                session.recalled_plot_id = plot.plot_id
                if not show:
                    return ""
                return session.t("খাতায় আছে", "In your diary") + f" · {plot.name} · {plot.crop}\n\n"
        except memory.DiaryMemoryError:
            trace.flag("Briefing unavailable")
        return ""

    def _continue_diary(self, farmer_id: str, session: Session) -> Reply:
        if not self.store.has_consent(farmer_id, ConsentScope.MEMORY):
            return self._consent(session)
        if session.draft:
            return self._ask_plot(session)
        if session.turn:
            return self._field(farmer_id, session)
        return self._resume(farmer_id, session)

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

    def _menu(
        self, session: Session, text: str | None = None, *, step: str = "", listen: str = ""
    ) -> Reply:
        session.draft = None
        session.turn = None
        return self._reply(
            session,
            text or session.t("আপনার ফসল খাতায় কী করতে চান?", "What would you like to do?"),
            (session.t("এখন কী করব?", "What should I do now?"), "today", None),
            (session.t("জমির খবর দিন", "Give a field update"), "field_update_menu", None),
            (session.t("আমার জমি", "My plots"), "diary", 0),
            (session.t("আরও", "More"), "more_menu", None),
            step=step,
            listen=listen,
        )

    @staticmethod
    def _home_button(session: Session) -> SessionAction:
        return (session.t("মূল মেনু", "Home"), "resume", None)

    def _settings_menu(self, session: Session) -> Reply:
        t = session.t
        return self._reply(
            session,
            t("সেটিংস", "Settings"),
            *self._voice_buttons(session),
            (t("খোঁজ নেওয়ার সেটিংস", "Check-in settings"), "reminders", None),
            (
                t("কম ডেটা বন্ধ করুন", "Turn off low data")
                if session.low_data
                else t("কম ডেটা চালু করুন", "Turn on low data"),
                "toggle_low_data",
                None,
            ),
            (t("ভাষা বদলান", "Change language"), "choose_language", None),
            (t("খাতা মুছুন", "Delete diary"), "forget", None),
            (t("ফিরে যান", "Back"), "more_menu", None),
        )

    @staticmethod
    def _voice_buttons(session: Session) -> list[SessionAction]:
        if session.language != "bn":
            return []
        if session.voice:
            return [("ভয়েস বন্ধ করুন", "voice_off", None)]
        return [("বাংলায় কথা বলুন", "voice_prompt", None)]

    def _text(self, farmer_id: str, session: Session, text: str) -> Reply:
        command = text.split(maxsplit=1)[0].split("@", 1)[0].casefold() if text else ""
        has_consent = self.store.has_consent(farmer_id, ConsentScope.MEMORY)
        if command == "/forget" or text == "ভুলে যাও":
            return self._action(farmer_id, session, "forget", None)
        if command == "/help":
            # Leave active read-backs and their confirmation buttons intact.
            return Reply(self._guide(session))
        if command == "/lowdata":
            # Changing delivery preferences must not consume a pending confirmation.
            args = text.casefold().split()[1:]
            if args in ([], ["on"], ["চালু"]):
                session.low_data = True
                return Reply(
                    session.t(
                        "এই সেশনে কম ডেটা চালু। /today থেকে ছোট উত্তর পাবেন। ভয়েস চালু থাকলে অডিও পেতে 🔊 শুনুন চাপুন। বন্ধ করতে /lowdata off লিখুন।",
                        "Low data is on for this session. /today shows a short answer. Use /lowdata off to restore normal replies.",
                    )
                )
            if args in (["off"], ["বন্ধ"]):
                session.low_data = False
                return Reply(session.t("কম ডেটা বন্ধ হয়েছে।", "Low data is off."))
            return Reply(
                session.t(
                    "চালু করতে /lowdata বা বন্ধ করতে /lowdata off লিখুন।",
                    "Use /lowdata or /lowdata off.",
                )
            )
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
        if command == "/reminders":
            return self._action(farmer_id, session, "reminders", None)
        if command in ("/voice", "/text"):
            if session.language != "bn":
                return Reply(
                    "Voice notes are available in Bengali. Use /language to switch.",
                    session.buttons,
                )
            return self._action(
                farmer_id, session, "voice_prompt" if command == "/voice" else "voice_off", None
            )
        if command == "/plot":
            return self._add_plot(session)
        if command == "/cancel":
            return self._menu(session, session.t("বর্তমান কাজটি বাতিল হয়েছে।", "Cancelled."))
        if command in ("/ask", "/work", "/history", "/today", "/treatment"):
            parts = text.split(maxsplit=1)
            return self._begin_field(
                farmer_id, session, command[1:], parts[1] if len(parts) > 1 else ""
            )
        if command.startswith("/"):
            return Reply(
                session.t("কমান্ডটি চিনি না। /help দেখুন।", "Unknown command. See /help."),
                session.buttons,
            )
        if session.draft:
            if session.draft.question < len(FIELD_NAMES):
                return self._capture(session, text)
            if text.casefold() in ("হ্যাঁ", "yes"):
                return self._save(farmer_id, session)
            return self._ask_plot(session)
        if session.turn and session.turn.mode == "history" and session.turn.plot:
            session.turn = None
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
            self._brief(farmer_id, session)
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
        t = session.t
        if action == "field_update_menu":
            return self._reply(
                session,
                t("জমিতে কী দেখেছেন বা কী কাজ করেছেন?", "What did you notice or do in the field?"),
                (t("ফসলের সমস্যা জানান", "Report a crop problem"), "treatment", None),
                (t("কাজ লিখুন", "Log work"), "work", None),
                self._home_button(session),
            )
        if action == "more_menu":
            return self._reply(
                session,
                t("আরও কী দেখতে চান?", "What else would you like to check?"),
                (t("বৃষ্টির খবর", "Rain alerts"), "weather", None),
                (t("জেলার সতর্কবার্তা", "District alerts"), "alerts", None),
                (t("বাজারদর", "Market prices"), "market", None),
                (t("সেটিংস", "Settings"), "settings_menu", None),
                self._home_button(session),
            )
        if action in ("settings_menu", "toggle_low_data"):
            if action == "toggle_low_data":
                session.low_data = not session.low_data
            return self._settings_menu(session)
        if action == "listen":
            if not (
                session.low_data
                and session.voice
                and session.language == "bn"
                and session.listen_day == _today()
                and isinstance(value, str)
            ):
                return self._expired()
            # One play per button. Preserve the original transcript and all its decisions.
            session.actions = {k: v for k, v in session.actions.items() if v[0] != "listen"}
            session.buttons = tuple(b for b in session.buttons if b.callback in session.actions)
            return Reply(value, next_step=value, audio_requested=True)
        if action == "today_details":
            details = session.details
            if not details or details.day != _today():
                return self._expired()
            session.details = None
            session.buttons = details.reply.buttons
            session.actions = details.actions
            return details.reply
        if action == "reminders":
            enabled = self.followups.allowed(farmer_id)
            return self._reply(
                session,
                session.t(
                    "কাজের পরদিন বা চিকিৎসার জন্য আপনার বেছে নেওয়া দিনে সকাল ৯টায় (ভারতীয় সময়) এই চ্যাটে জমি ও কাজের বিবরণসহ খোঁজ নেব। উত্তর না পেলে পরদিন আর একবার। চ্যাট আইডি এনক্রিপ্ট করে রাখব। /reminders দিয়ে বন্ধ করতে পারবেন।",
                    "I’ll ask here at 9 am IST the day after new work or on your selected treatment date. Messages include the plot, symptoms and work details. If unanswered, I’ll ask once more the following day. Your chat ID is encrypted. Use /reminders to stop and cancel pending messages.",
                ),
                (
                    session.t("বন্ধ করুন", "Turn off") if enabled else session.t("চালু করুন", "Turn on"),
                    "reminders_off" if enabled else "reminders_on",
                    None,
                ),
                (session.t("ফিরে যান", "Back"), "resume", None),
            )
        if action == "resume":
            return self._continue_diary(farmer_id, session)
        if action in ("reminders_on", "reminders_off"):
            if action == "reminders_on":
                self.store.grant_consent(
                    farmer_id,
                    ConsentScope.REMINDERS,
                    version="check-v1",
                    language=session.language or "bn",
                )
                message = session.t("নতুন কাজের খোঁজ নেওয়া চালু হয়েছে।", "Check-ins are on for new work.")
            else:
                self.store.revoke_consent(farmer_id, ConsentScope.REMINDERS)
                session.destination = ""
                message = session.t(
                    "আর খোঁজ নেব না।", "Check-ins are off. Pending messages cancelled."
                )
            prompt = self._continue_diary(farmer_id, session)
            return replace(prompt, text=message + "\n\n" + prompt.text)
        if action.startswith("check_") and isinstance(value, str):
            return self._check(farmer_id, session, value, action)
        if action == "voice_prompt":
            session.voice = False
            return self._reply(
                session,
                "কথা লিখে নিতে আপনার অডিও Groq-এ পাঠানো হবে। আমাদের সার্ভারে অডিও ফাইল রাখা হবে না। "
                "এই সেশনে রাজি? বন্ধ করতে /text লিখুন।",
                ("হ্যাঁ, ভয়েস চালু করুন", "voice_on", None),
                ("শুধু লিখব", "voice_off", None),
            )
        if action in ("voice_on", "voice_off", "repeat"):
            if action != "repeat":
                session.voice = action == "voice_on" and session.language == "bn"
            return self._continue_diary(farmer_id, session)
        if action == "heard":
            value = session.heard
            if not value or not session.voice:
                return self._expired()
            if (
                session.draft
                and session.draft.question == 3
                and value in ("আজ", "আজকে", "তারিখ জানা নেই")
            ):
                return self._capture(
                    session, None if value == "তারিখ জানা নেই" else _today().isoformat()
                )
            turn = session.turn
            if turn and turn.mode == "work" and turn.done is not None and not turn.work:
                offset = {"আজ": 0, "আজকে": 0, "গতকাল": -1, "আগামীকাল": 1}.get(value)
                if offset is not None:
                    value = (_today() + timedelta(days=offset)).isoformat()
            return self._text(farmer_id, session, value)
        if action == "cancel":
            return self._menu(session, session.t("বর্তমান কাজটি বাতিল হয়েছে।", "Cancelled."))
        if action == "add":
            return self._add_plot(session)
        if action in ("today_rank", "today_history", "today_ask"):
            plot = next((p for p in memory.list_plots(farmer_id) if p.plot_id == value), None)
            if not plot:
                return self._expired()
            if action in ("today_history", "today_ask"):
                mode = "history" if action == "today_history" else "ask"
                session.turn = FieldTurn(mode, plot=plot)
                return self._field(farmer_id, session)
            return self._today_brief(farmer_id, session, plot, True)
        if action in ("ask", "work", "history", "today", "treatment"):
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
        if action == "sown_today":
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
        if self.drills.has_records(farmer_id):
            memory.forget("drill_" + farmer_id)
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
            plot = draft.as_plot()
            warning = ""
            if draft.original and draft.original.season != plot.season:
                warning = session.t(
                    "\nআগের কাজ /history-তে থাকবে। নতুন পরামর্শ বা অনুস্মারকে তা ব্যবহার হবে না।",
                    "\nPrevious work will stay in /history and stop affecting advice and reminders.",
                )
            return self._reply(
                session,
                _plot_text(plot, session)
                + warning
                + session.t("\n\nসব ঠিক আছে?", "\n\nIs everything correct?"),
                (session.t("হ্যাঁ, খাতায় রাখুন", "Yes, save to diary"), "save", None),
                (session.t("তথ্য বদলান", "Change details"), "choose_field", None),
                (session.t("বাতিল", "Cancel"), "cancel", None),
            )
        buttons: list[SessionAction] = [(session.t("বাতিল", "Cancel"), "cancel", None)]
        if draft.question == 0:
            buttons[:0] = self._voice_buttons(session)
        if draft.question == 3:
            buttons[:0] = [
                (session.t("আজ", "Today"), "sown_today", None),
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
            # Preserve Bengali joiners inside words, but reject invisible-only names.
            if (
                not 1 <= len(value) <= 60
                or not any(c.isalnum() for c in value)
                or any(category(c) in ("Cc", "Cf") and c not in "\u200c\u200d" for c in value)
            ):
                return Reply(
                    session.t(
                        "১ থেকে ৬০ অক্ষরের নাম লিখুন। বর্ণ বা সংখ্যা রাখুন।",
                        "Use 1 to 60 characters including a letter or number.",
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
        plot = draft.as_plot()
        status = session.t("জমির তথ্য খাতায় রাখা হয়েছে।", "Plot saved to your diary.")
        if draft.original and draft.original != plot:
            if not memory.correct_plot(farmer_id, draft.original, plot):
                status += session.t(
                    " স্মৃতি হালনাগাদ হয়েছে কি না যাচাই করা যায়নি।", " Memory sync could not be verified."
                )
        else:
            memory.save_plot(farmer_id, plot)
        self.store.complete_onboarding(farmer_id)
        if draft.correction:
            watch = self.weather.get(farmer_id, draft.plot_id)
            if watch and not self.weather.saved_point(watch, draft.values[0]):
                self.weather.stop(farmer_id, draft.plot_id)
                return self._menu(
                    session,
                    status
                    + session.t(
                        " এই জমির বৃষ্টির খবর বন্ধ হয়েছে।",
                        " Rain alerts stopped for this plot.",
                    ),
                    step=session.t(
                        "আজ বৃষ্টির খবর থেকে নতুন গ্রামের পিন দিন।", "Set a new pin in /weather today."
                    ),
                )
        return self._menu(
            session,
            status,
            step=session.t(
                "পরামর্শ পেতে ‘এখন কী করব?’ চাপুন।", "Tap “What should I do now?” for this plot."
            )
            if plot.sowing_date
            else guide.planting_step(session.t),
        )

    def _empty_diary(self, session: Session) -> Reply:
        """Ask for the missing plot without losing answers already given."""
        session.turn = None
        if session.draft is None:
            session.draft = PlotDraft()
        prompt = self._ask_plot(session)
        intro = session.t("আগে জমির তথ্য খাতায় রাখুন।", "Save your first plot to continue.")
        return replace(prompt, text=f"{intro}\n\n{prompt.text}")

    def _diary(self, farmer_id: str, session: Session, page: int = 0) -> Reply:
        session.turn = None
        plots = memory.list_plots(farmer_id)
        if not plots:
            return self._empty_diary(session)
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
                (session.t("কাজের হিসাব", "Work history"), "history", None),
                (session.t("নতুন জমি যোগ করুন", "Add a plot"), "add", None),
                self._home_button(session),
            ]
        )
        try:
            damage = memory.list_damage(farmer_id) if self.drills.has_records(farmer_id) else []
            warning = ""
        except DiaryMemoryError:
            damage = []
            warning = (
                drills.banner(session.t)
                + "\n"
                + session.t(
                    "মহড়ার তথ্য এখন পাওয়া যাচ্ছে না।", "Practice reports are temporarily unavailable."
                )
                + "\n\n"
            )
        entries = []
        for plot in visible_plots:
            line = _plot_text(plot, session)
            reports = [r for r in damage if r.plot_id == plot.plot_id]
            if reports:
                line += "\n" + drills.banner(session.t)
                for r in reports[:3]:
                    line += f"\n{r.day} · {r.crop} · " + drills.severity(r.level, session.t)
            entries.append(line)
        return self._reply(
            session,
            session.t("আমার খাতা\n\n", "My Diary\n\n") + warning + "\n\n".join(entries),
            *actions,
            step=session.t("এখন জমির তথ্য মিলিয়ে দেখুন।", "Check the plot details now."),
        )

    def _drill(
        self, farmer: str, user: str, session: Session, step: str = "start", data: str = ""
    ) -> Reply:
        t = session.t
        prefix = drills.banner(t) + "\n"
        if not self.drills.allowed(farmer):
            return Reply(
                prefix + t("আগে /start দিয়ে খাতা খুলুন।", "Open your diary with /start first.")
            )
        if session.draft or session.heard or (session.turn and session.turn.mode != "history"):
            return Reply(
                prefix
                + t(
                    "আগে চলতি কাজ শেষ করুন অথবা /cancel লিখুন।",
                    "Finish the current entry or use /cancel first.",
                ),
                session.buttons,
            )
        session.turn = None
        try:
            return self._drill_screen(farmer, user, session, step, data)
        except DiaryMemoryError:
            return Reply(
                prefix
                + t(
                    "খাতা খুলতে পারছি না। পরে /drill লিখুন।", "Diary unavailable. Try /drill again later."
                ),
                session.buttons,
            )

    def _drill_screen(
        self, farmer: str, user: str, session: Session, step: str, data: str
    ) -> Reply:
        t = session.t
        prefix = drills.banner(t) + "\n"
        job = self.drills.active(farmer)
        expired = Reply(prefix + t("মহড়া আবার খুলতে /drill লিখুন।", "Open /drill to continue."))
        if step == "start" and not job:
            options = [(t("এখন মহড়া শুরু করুন", "Start private drill"), "sim_run", None)]
            if get_settings().demo_mode:
                options.append((t("আয়োজকের মহড়ায় যোগ দিন", "Join hosted drill"), "sim_join", None))
            return self._reply(
                session,
                prefix
                + t(
                    "গোসাবার নমুনা জমি ব্যবহার করুন। ধান বা আলুর জন্য মহড়ার নির্দেশনা ও ৪৮ ঘণ্টা পরে একটি প্রশ্ন পাবেন। চ্যাট আইডি এনক্রিপ্ট করে রাখব। উত্তর নিশ্চিত করলে আলাদা মহড়ার খাতায় রাখব। বন্ধ করতে /drill লিখুন।",
                    "Use a sample plot in Gosaba. You’ll receive one practice message and a damage check 48 hours later. Your chat ID is encrypted. Confirmed results go in a separate practice record. Use /drill to stop.",
                ),
                *options,
                (t("এখন নয়", "Not now"), "sim_exit", None),
            )
        if step == "exit":
            return self._reply(session, prefix + t("মহড়া শুরু হয়নি।", "No exercise started."))
        if step in ("run", "join"):
            if job or (step == "join" and not get_settings().demo_mode):
                return expired
            enrolled = self.drills.enroll(farmer, user, step == "join")
            if not enrolled:
                return self._reply(
                    session,
                    prefix
                    + t(
                        "গোসাবায় কোনো জমি নেই। /plot দিয়ে গ্রামের নাম গোসাবা লিখে নমুনা জমি যোগ করুন।",
                        "No matching plot. Use /plot to add a sample plot with Gosaba as the village.",
                    ),
                )
            job, plots = enrolled
            if step == "run":
                return self._reply(
                    session,
                    drills.notice(job.issued_at, plots, t),
                    (t("মহড়ায় ৪৮ ঘণ্টা এগোন", "Simulate 48 hours later"), "sim_skip", job.id),
                    (t("মহড়া বন্ধ করুন", "Stop drill"), "sim_stop", job.id),
                )
        if not job or (data and data.split("|")[0] != job.id):
            return expired
        stop = (t("মহড়া বন্ধ করুন", "Stop drill"), "sim_stop", job.id)
        if step == "stop":
            self.drills.advance(job, "cancelled")
            return self._reply(session, prefix + t("মহড়া বন্ধ হয়েছে।", "Drill cancelled."))
        if job.state in ("waiting", "queued"):
            return self._reply(
                session,
                prefix
                + t(
                    "আয়োজকের মহড়ার অপেক্ষায়। আমন্ত্রণ ২৪ ঘণ্টার জন্য।",
                    "Waiting for the hosted exercise. Enrolment lasts 24 hours.",
                ),
                stop,
            )
        if job.state == "issued":
            if step != "skip":
                return self._reply(
                    session,
                    prefix
                    + t(
                        "ক্ষতির প্রশ্নের জন্য অপেক্ষা করুন বা সময় এগিয়ে নিন।",
                        "Wait for the damage check or fast-forward the exercise.",
                    ),
                    (t("মহড়ায় ৪৮ ঘণ্টা এগোন", "Simulate 48 hours later"), "sim_skip", job.id),
                    stop,
                )
            if not self.drills.advance(job, "review"):
                return expired
            job.state = "review"
        if self.drills.clock() < job.issued_at + drills.WINDOW:
            prefix += t("মহড়ায় ৪৮ ঘণ্টা এগিয়ে · ", "Simulated time +48h · ")
        plots = self.drills.plots(farmer, job)
        recorded = {r.plot_id for r in memory.list_damage(farmer) if r.drill_id == job.id}
        pending = [p for p in plots if p.plot_id not in recorded]
        if not pending:
            self.drills.advance(job, "complete")
            return self._reply(
                session,
                prefix + t("আর কোনো জমি বাকি নেই।", "No plots left."),
                step=t("এখন আমার খাতায় মহড়ার তথ্য দেখুন।", "Review the practice reports in /diary now."),
            )
        if step in ("skip", "open", "start", "choose"):
            return self._reply(
                session,
                prefix + t("কাল্পনিক ক্ষতির জন্য জমি বাছুন।", "Choose a plot for simulated damage."),
                *(
                    (f"{i} · {p.name[:36]} · {p.crop[:18]}", "sim_plot", f"{job.id}|{p.plot_id}")
                    for i, p in enumerate(pending[:8], 1)
                ),
                stop,
            )
        parts = data.split("|")
        plot = next((p for p in pending if p.plot_id == parts[1]), None)
        if not plot:
            return expired
        key = job.id + "|" + plot.plot_id
        day = local(job.issued_at).date().isoformat()
        heading = prefix + f"{day} · {plot.name} · {plot.crop}\n"
        if step == "plot":
            return self._reply(
                session,
                heading + t("মহড়ায় কতটা ক্ষতি হয়েছে?", "How much damage in this drill?"),
                *(
                    (drills.severity(k, t), "sim_review", key + "|" + k)
                    for k in ("none", "some", "severe")
                ),
                (t("জমি বদলান", "Change plot"), "sim_choose", job.id),
            )
        level = parts[2]
        description = heading + drills.severity(level, t)
        if step == "review":
            return self._reply(
                session,
                description + "\n" + t("মহড়ার খাতায় রাখব?", "Save this practice report?"),
                (t("হ্যাঁ, রাখুন", "Confirm"), "sim_save", data),
                (t("বদলান", "Change"), "sim_plot", key),
                stop,
            )
        if step != "save":
            return expired
        memory.save_damage(farmer, self.drills.report(job, plot, level))
        options = []
        if len(pending) == 1:
            self.drills.advance(job, "complete")
        else:
            options.append((t("পরের জমি", "Next plot"), "sim_choose", job.id))
        return self._reply(
            session,
            description + "\n" + t("মহড়ার তথ্য রাখা হয়েছে।", "Practice report saved."),
            *options,
            step=t("এখন পরের জমি বাছুন।", "Choose the next plot now.")
            if options
            else t("এখন আমার খাতায় মহড়ার তথ্য দেখুন।", "Review the practice reports in /diary now."),
        )

    def _today_brief(self, farmer_id: str, session: Session, plot: Plot, use_ai: bool) -> Reply:
        t = session.t
        day = _today()
        records = memory.list_work(farmer_id, plot.plot_id)
        watch = self.weather.get(farmer_id, plot.plot_id)
        point = self.weather.saved_point(watch, plot.village) if watch else None
        rain = None
        if point:
            try:
                rain = weather.forecast(point, day + timedelta(days=1))
            except (HTTPError, ValueError):
                trace.flag("Forecast unavailable")
        settings = get_settings()
        brief = daily.recommend(
            plot,
            records,
            day,
            rain,
            t,
            key=settings.groq_api_key if use_ai else "",
            model=settings.groq_advice_model,
        )
        session.turn = None
        ask = (t("জমি নিয়ে প্রশ্ন করুন", "Ask about this plot"), "today_ask", plot.plot_id)
        if not brief.can_rank or not settings.groq_api_key:
            full = self._reply(
                session, brief.context, ask, self._home_button(session), step=brief.step
            )
        else:
            full = self._reply(
                session,
                t(
                    "একবার AI দিয়ে বাছাই করবেন? Groq-এ শুধু ফসলের ধরন, রোপণ ও কাজের সময়ের ব্যবধান, কাজের অবস্থা আর পূর্বাভাসের সংখ্যা যাবে। নাম, ঠিকানা বা কাজের বিবরণ যাবে না।",
                    "Optional AI review sends Groq crop type, relative timing, task status and forecast numbers once. Names, locations and notes stay private.",
                )
                + "\n\n"
                + brief.context,
                (t("একবার AI দিয়ে দেখুন", "Review once with AI"), "today_rank", plot.plot_id),
                (t("কাজের হিসাব", "Work history"), "today_history", plot.plot_id),
                ask,
                self._home_button(session),
                step=brief.step,
            )
        if not session.low_data or not brief.compact:
            return full
        # Reveal the exact result on demand, including consent before any AI call.
        details = TodayDetails(day, full, session.actions)
        short = self._reply(
            session,
            brief.compact,
            (t("বিস্তারিত দেখুন", "Show details"), "today_details", None),
            self._home_button(session),
            step=brief.step,
        )
        session.details = details
        return short

    def _begin_field(self, farmer_id: str, session: Session, mode: str, text: str = "") -> Reply:
        if (
            session.draft
            and self.store.onboarding_state(farmer_id) == OnboardingState.AWAITING_PLOT
        ):
            return self._empty_diary(session)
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
                return self._empty_diary(session)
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
                question = t("কোন জমি?", "Which plot?")
                match = next((p for p in plots if p.plot_id == session.recalled_plot_id), None)
                if match:
                    question += (
                        "\n" + t("খাতায় আছে", "In your diary") + f" · {match.name} · {match.crop}"
                    )
                return self._reply(session, question, *buttons, back)
            turn.page = 0
            action = ""
        plot = turn.plot
        heading = f"{plot.name} · {plot.crop} · {plot.village}\n"
        if turn.mode == "treatment":
            return self._treatment(farmer_id, session, turn, plot, action, value)
        if turn.mode == "today":
            return self._today_brief(farmer_id, session, plot, False)
        if turn.mode == "ask":
            if action == "input":
                turn.text = str(value)
            if action == "field_water":
                turn.text = "water check"
            if not turn.text:
                return self._reply(
                    session,
                    heading
                    + t(
                        "জমি নিয়ে প্রশ্ন বলুন বা লিখুন।" if session.voice else "জমি নিয়ে প্রশ্ন লিখুন।",
                        "Type your question about this plot.",
                    ),
                    (t("আজ কী দেখব?", "What should I check today?"), "field_water", None),
                    *([] if session.voice else self._voice_buttons(session)),
                    back,
                )
            records = memory.list_work(farmer_id, plot.plot_id)
            with trace.stage("Field guide"):
                answer = guide.answer(plot, records, turn.text, _today(), t)
            step = answer.splitlines()[-1]
            if guide.mentions_symptoms(turn.text):
                turn.mode = "treatment"
                # Statements can be reviewed directly. Don't store a request for advice as a symptom.
                if any(
                    word in turn.text.casefold() for word in ("?", "কী ", "কি ", "what ", "how ")
                ):
                    turn.text = ""
                reply = self._reply(
                    session,
                    answer,
                    (t("লক্ষণ লিখুন", "Record symptoms"), "field_observe", None),
                    back,
                    listen=step,
                )
            else:
                reply = self._menu(session, answer, listen=step)
            # The field guide already ends with a dated, source-backed step or referral.
            return replace(reply, next_step=step)
        if turn.mode == "history":
            records = memory.list_work(farmer_id, plot.plot_id)
            if action == "field_treat":
                entry = next((w for w in records if w.event_id == value), None)
                if not entry or not entry.observation or entry.observation.treatment:
                    return self._expired()
                obs = entry.observation
                if not entry.matches(plot):
                    return self._expired()
                turn.mode = "treatment"
                turn.text = entry.note
                turn.case = TreatmentDraft(
                    entry.event_id, date.fromisoformat(obs.observed_on), True
                )
                return self._field(farmer_id, session)
            if action == "field_finish":
                plan = next(
                    (w for w in records if not w.done and w.matches(plot) and w.event_id == value),
                    None,
                )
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
                archived = t("আগের মরসুম", "Archived")
                lines = [
                    f"{i}. " + ("" if w.matches(plot) else archived + " · ") + guide.line(w, t)
                    for i, w in enumerate(visible, 1)
                ]
                buttons = [
                    (t("কাজ শেষ হয়েছে", "Report completion") + f" · {i}", "field_finish", w.event_id)
                    for i, w in enumerate(visible, 1)
                    if not w.done and w.matches(plot)
                ]
                buttons.extend(
                    (t("ব্যবস্থা যোগ করুন", "Add treatment") + f" · {i}", "field_treat", w.event_id)
                    for i, w in enumerate(visible, 1)
                    if w.observation and not w.observation.treatment and w.matches(plot)
                )
                if start:
                    buttons.append((t("আগে", "Previous"), "field_history", turn.page - 1))
                if start + 5 < len(records):
                    buttons.append((t("পরে", "Next"), "field_history", turn.page + 1))
                return self._reply(
                    session,
                    heading + ("\n".join(lines) or t("কোনো কাজ লেখা নেই।", "No work recorded.")),
                    *buttons,
                    (t("ফিরে যান", "Back"), "cancel", None),
                    step=t(
                        "আজ এই জমির কাজের হিসাব মিলিয়ে নিন।", "Check this plot’s work records today."
                    )
                    if records
                    else t("আজকের প্রথম কাজটি এখন লিখুন।", "Log your first task with /work today."),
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
            if day and plot.sowing_date and day.isoformat() < plot.sowing_date:
                return self._reply(
                    session,
                    heading
                    + t("বোনার দিন বা তার পরের তারিখ লিখুন।", "Enter a date on or after planting.")
                    + f" ({plot.sowing_date})",
                    back,
                )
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
                uuid4().hex,
                plot.plot_id,
                turn.text,
                day.isoformat(),
                turn.done,
                turn.plan_id,
                season=plot.season,
            )
        if action == "field_save":
            memory.save_work(farmer_id, plot, turn.work)
            due = self.followups.schedule(farmer_id, session.destination, turn.work)
            session.destination = ""
            hint = t("কোনো বার্তা নির্ধারিত নেই।", "No reminder scheduled.")
            if due:
                hint = t("পরের বার খোঁজ নেব", "Next check-in") + f" · {local(due):%Y-%m-%d %H:%M} IST"
            return self._menu(
                session,
                t("কাজ খাতায় রাখা হয়েছে।", "Saved to your diary.")
                + "\n"
                + guide.line(turn.work, t)
                + "\n"
                + hint,
                step=guide.work_step(turn.work, today, t),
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

    def _treatment(
        self,
        farmer: str,
        session: Session,
        turn: FieldTurn,
        plot: Plot,
        action: str,
        value: int | str | None,
    ) -> Reply:
        t = session.t
        if not turn.case:
            turn.case = TreatmentDraft()
        case = turn.case
        today = _today()
        back = (t("বাতিল", "Cancel"), "cancel", None)
        heading = f"{plot.name} · {plot.crop}\n"
        raw = " ".join(str(value).split()) if action == "input" else ""

        def prompt(message, *buttons):
            return self._reply(session, heading + message, *buttons, back)

        def valid(text):
            return (
                1 <= len(text) <= 100
                and any(c.isalnum() for c in text)
                and all(c.isprintable() or c in "\u200c\u200d" for c in text)
            )

        def date_input(earliest):
            if action == "field_day":
                chosen = today + timedelta(days=int(value))
            elif raw in ("আজ", "আজকে", "Today"):
                chosen = today
            elif raw in ("গতকাল", "Yesterday"):
                chosen = today - timedelta(days=1)
            else:
                try:
                    chosen = self._parse_date(raw)
                except (ValueError, OverflowError):
                    return None
            return chosen if not earliest or chosen >= earliest else None

        days = [(t("আজ", "Today"), "field_day", 0), (t("গতকাল", "Yesterday"), "field_day", -1)]
        if not turn.text:
            turn.text = raw
            raw = ""
        if not valid(turn.text):
            turn.text = ""
            return prompt(
                t(
                    "কী লক্ষণ দেখেছেন? ১–১০০ অক্ষরে বলুন বা লিখুন। যেমন, পাতায় বাদামি দাগ।",
                    "Describe the symptom in 1–100 characters, e.g. brown spots on leaves.",
                )
            )
        if not case.observed:
            case.observed = date_input(
                date.fromisoformat(plot.sowing_date) if plot.sowing_date else None
            )
            if not case.observed:
                return prompt(
                    turn.text
                    + "\n"
                    + t(
                        "কবে দেখেছেন? রোপণের দিন থেকে আজ পর্যন্ত তারিখ দিন (DD/MM/YYYY)।",
                        "When did you see it? Enter a date from planting through today (DD/MM/YYYY).",
                    ),
                    *days,
                )
            raw = ""
        if case.treated is None:
            if action != "field_care":
                return prompt(
                    turn.text
                    + "\n"
                    + t(
                        "আজই কৃষি বিশেষজ্ঞকে লক্ষণ দেখান। বিশেষজ্ঞের পরামর্শে ইতিমধ্যে কোনো ব্যবস্থা নিয়েছেন?",
                        "Show the symptom to an agricultural expert today. Have you already acted on expert advice?",
                    ),
                    (t("হ্যাঁ, ব্যবস্থা লিখব", "Yes, record treatment"), "field_care", 1),
                    (t("শুধু লক্ষণ রাখব", "Symptom only"), "field_care", 0),
                )
            case.treated = bool(value)
        if case.treated and not case.treatment:
            if not valid(raw):
                return prompt(
                    turn.text
                    + "\n"
                    + t(
                        "বিশেষজ্ঞের পরামর্শে কী করেছেন? ১–১০০ অক্ষরে বলুন বা লিখুন।",
                        "What did you do on the expert’s advice? Use 1–100 characters.",
                    )
                )
            case.treatment = raw
            raw = ""
        if case.treated and not case.applied:
            case.applied = date_input(case.observed)
            if not case.applied:
                return prompt(
                    case.treatment
                    + "\n"
                    + t(
                        "কবে করেছেন? লক্ষণ দেখার দিন থেকে আজ পর্যন্ত তারিখ দিন (DD/MM/YYYY)।",
                        "When did you do it? Enter a date from observation through today (DD/MM/YYYY).",
                    ),
                    *days,
                )

        if not turn.work:
            interval = 0
            if case.applied and not (action == "field_interval" and value == 0):
                enabled = self.channel == "telegram" and self.followups.allowed(farmer)
                available = [
                    n
                    for n in memory.REVIEW_DAYS
                    if morning(case.applied + timedelta(days=n)) > self.followups.clock()
                ]
                if not enabled or action != "field_interval" or value not in available:
                    options = []
                    if not available:
                        question = t("খোঁজ নেওয়ার সময় পেরিয়েছে।", "All check-in dates have passed.")
                    elif not enabled:
                        question = t(
                            "খোঁজ নেওয়া বন্ধ আছে। চালু করতে এখন /reminders লিখুন।",
                            "Check-ins are off. Use /reminders now to enable them.",
                        )
                        options.append(
                            (t("খোঁজ নেওয়ার সেটিংস", "Check-in settings"), "reminders", None)
                        )
                    else:
                        question = t(
                            "ব্যবস্থা নেওয়ার কত দিন পরে সকাল ৯টায় খোঁজ নেব?",
                            "How many days after treatment should I check back at 9 am IST?",
                        )
                        options.extend(
                            (
                                t(
                                    str(n).translate(str.maketrans("0123456789", "০১২৩৪৫৬৭৮৯"))
                                    + " দিন",
                                    f"{n} days",
                                ),
                                "field_interval",
                                n,
                            )
                            for n in available
                        )
                    return prompt(
                        question,
                        *options,
                        (t("খোঁজ নেবেন না", "No reminder"), "field_interval", 0),
                    )
                else:
                    interval = int(value)
            turn.work = memory.Work(
                case.event_id,
                plot.plot_id,
                turn.text,
                (case.applied or case.observed).isoformat(),
                True,
                season=plot.season,
                observation=memory.Observation(
                    case.observed.isoformat(), plot.crop, case.treatment, interval
                ),
            )
        work = turn.work
        assert work.observation
        delay = work.observation.review_days
        due = morning(date.fromisoformat(work.day) + timedelta(days=delay)) if delay else None
        if due and (due <= self.followups.clock() or not self.followups.allowed(farmer)):
            turn.work = None
            return self._field(farmer, session)
        reminder = (
            t("খোঁজ নেব", "Check-in") + f" · {local(due):%d/%m/%Y %H:%M} IST"
            if due
            else t("কোনো বার্তা নির্ধারিত নেই।", "No reminder scheduled.")
        )
        if action != "field_save":
            return prompt(
                guide.line(work, t)
                + "\n"
                + reminder
                + "\n"
                + t("Geniffy-তে খাতায় রাখব?", "Save this entry in Geniffy?"),
                (t("হ্যাঁ, রাখুন", "Confirm"), "field_save", None),
            )
        memory.save_work(farmer, plot, work)
        scheduled = self.followups.schedule(farmer, session.destination, work)
        session.destination = ""
        if scheduled:
            review = local(scheduled)
            reminder = t("খোঁজ নেব", "Check-in") + f" · {review:%d/%m/%Y %H:%M} IST"
            step = t(
                f"{review:%d/%m/%Y} সকালে একই গাছের অবস্থা জানান।",
                f"Report how the same plants look on the morning of {review:%d/%m/%Y}.",
            )
        elif case.treated:
            reminder = t("কোনো বার্তা নির্ধারিত নেই।", "No reminder scheduled.")
            step = t(
                "আজই বিশেষজ্ঞের সঙ্গে পরবর্তী পর্যবেক্ষণের তারিখ মিলিয়ে নিন।",
                "Confirm the next review date with your expert today.",
            )
        else:
            step = t(
                "আজই স্থানীয় কৃষি দপ্তরে লক্ষণ দেখান।",
                "Show the symptom to your local agriculture office today.",
            )
        return self._menu(
            session,
            t("খাতায় রাখা হয়েছে।", "Saved to your diary.")
            + "\n"
            + guide.line(work, t)
            + "\n"
            + reminder,
            step=step,
        )

    def _check(
        self, farmer_id: str, session: Session, event_id: str, action: str = "check_open"
    ) -> Reply:
        t = session.t
        job = self.followups.get(event_id, farmer_id)
        if not job or not job.attempts:
            return self._expired()
        if action in ("check_open", "check_revisit"):
            if (action == "check_revisit") != (job.state == "revisit"):
                return self._expired()
            action = "check_open"
        if session.turn and session.turn.mode == "history":
            session.turn = None
        if session.turn or session.draft or session.heard:
            return Reply(
                t(
                    "চলতি কাজ শেষ করে বা /cancel দিয়ে আবার চাপুন।",
                    "Finish your current entry or use /cancel, then tap the check-in again.",
                ),
                session.buttons,
            )
        pair = self.followups.retrieve(job)
        if not pair:
            return self._expired()
        plot, work = pair
        heading = f"{plot.name} · {plot.crop}\n{guide.line(work, t)}\n"
        back = (t("পরে বলব", "Answer later"), "resume", None)
        if action == "check_open" and not work.done:
            return self._reply(
                session,
                heading + t("কাজটি করেছেন?", "Did you do this work?"),
                (t("হ্যাঁ", "Yes"), "check_result", event_id),
                (t("এখনও হয়নি", "Not yet"), "check_notyet", event_id),
                back,
            )
        if action in ("check_open", "check_result"):
            return self._reply(
                session,
                heading
                + (
                    t("লক্ষণ এখন কেমন?", "How have the symptoms changed?")
                    if work.observation
                    else t("কাজের পরে কী পরিবর্তন হয়েছে?", "What changed after the work?")
                ),
                *(
                    (guide.outcome_label(k, t), "check_" + k, event_id)
                    for k in ("better", "same", "worse")
                ),
                back,
            )
        result = action.split("_")[-1]
        if result not in ("better", "same", "worse", "notyet"):
            return self._expired()
        again = action.startswith("check_again_")
        if not again and not action.startswith("check_save_"):
            options = []
            if not work.observation and job.state == "pending" and result in REVISIT_DAYS:
                day = local(self.followups.clock()).date() + timedelta(days=REVISIT_DAYS[result])
                options.append(
                    (
                        t("রাখুন ও আবার জিজ্ঞাসা করুন", "Save and ask again")
                        + f" · {day:%d/%m} 09:00 IST",
                        "check_again_" + result,
                        event_id,
                    )
                )
            return self._reply(
                session,
                heading
                + guide.outcome_label(result, t)
                + "\n"
                + t("এই উত্তর রাখব?", "Save this report?"),
                (t("হ্যাঁ, রাখুন", "Confirm"), "check_save_" + result, event_id),
                *options,
                back,
            )
        updated = replace(
            work,
            outcome=result,
            reported_on=local(self.followups.clock()).date().isoformat(),
            planned=work.planned or not work.done,
            done=result != "notyet",
            previous_outcome=work.outcome,
            previous_reported_on=work.reported_on,
        )
        memory.save_work(farmer_id, plot, updated)
        due = self.followups.revisit(job, result) if again else None
        if not due:
            self.followups.finish(job, "answered")
        message = t("উত্তর রাখা হয়েছে।", "Report saved.") + "\n" + guide.line(updated, t)
        if due:
            message += (
                "\n"
                + t("আর একবার খোঁজ নেব", "One more check-in")
                + f" · {local(due):%Y-%m-%d %H:%M} IST"
            )
        return self._reply(
            session,
            message,
            (t("কাজের হিসাব", "Work history"), "today_history", plot.plot_id),
            self._home_button(session),
            step=guide.outcome_step(updated, t),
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
            original=plot,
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
