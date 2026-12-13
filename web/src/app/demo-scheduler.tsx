import { useEffect, useState, type FormEvent } from "react";
import {
  ArrowUpRight,
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  Clock3,
  Mail,
} from "lucide-react";
import styles from "./demo.module.css";

const times = ["09:00", "10:30", "12:00", "14:00", "16:00", "17:30"];

function todayInIndia() {
  return new Intl.DateTimeFormat("sv-SE", { timeZone: "Asia/Kolkata" }).format(
    new Date(),
  );
}

// Calendar calculations use UTC midnights so the visitor’s timezone never shifts a day.
function calendarDate(month: string, day: number) {
  const date = new Date(month + "-01T00:00:00Z");
  date.setUTCDate(day);
  return date.toISOString().slice(0, 10);
}

function isFuture(day: string, time: string) {
  return Date.parse(day + "T" + time + ":00+05:30") > Date.now();
}

export function DemoScheduler({
  t,
  email,
}: {
  t: (bn: string, en: string) => string;
  email: string;
}) {
  const [today, setToday] = useState("");
  const [month, setMonth] = useState("");
  const [day, setDay] = useState("");
  const [time, setTime] = useState("");
  const [custom, setCustom] = useState(false);
  const [draft, setDraft] = useState(false);
  const [copyStatus, setCopyStatus] = useState<"idle" | "copied" | "manual">(
    "idle",
  );
  const [invalid, setInvalid] = useState(false);

  useEffect(() => {
    const frame = requestAnimationFrame(() => {
      const now = todayInIndia();
      const tomorrow = calendarDate(now.slice(0, 7), Number(now.slice(8)) + 1);
      setToday(now);
      setMonth(tomorrow.slice(0, 7));
      setDay(tomorrow);
    });
    return () => cancelAnimationFrame(frame);
  }, []);

  const locale = t("bn-IN", "en-IN");
  const formatDay = (iso: string, options: Intl.DateTimeFormatOptions) =>
    new Date(iso).toLocaleDateString(locale, { timeZone: "UTC", ...options });
  const fullDate = (iso: string) =>
    formatDay(iso, { day: "numeric", month: "long", year: "numeric" });
  const formatTime = (value: string) =>
    new Date("2000-01-01T" + value + ":00Z").toLocaleTimeString(locale, {
      timeZone: "UTC",
      hour: "numeric",
      minute: "2-digit",
      hour12: true,
    });

  function selectDay(value: string) {
    setDay(value);
    setTime("");
    setDraft(false);
    setInvalid(false);
    setCustom(false);
  }

  function changeMonth(direction: number) {
    setMonth(calendarDate(month, direction > 0 ? 32 : 0).slice(0, 7));
    selectDay("");
  }

  function selectTime(value: string, isCustom = false) {
    setTime(value);
    setCustom(isCustom);
    setDraft(false);
    setInvalid(false);
  }

  const request = t(
    "ফসল খাতার ডেমো দেখতে চাই। আমার পছন্দের সময়",
    "I’d like a Foshol Khata demo. My preferred time is",
  );
  const message = request + " " + day + ", " + time + " IST.";
  const params = new URLSearchParams({
    subject: t("ফসল খাতার ডেমো", "Foshol Khata demo request"),
    body: message,
  });
  const link =
    "mailto:" + email + "?" + params.toString().replaceAll("+", "%20");
  async function copyRequest() {
    try {
      await navigator.clipboard.writeText(message);
      setCopyStatus("copied");
    } catch {
      setCopyStatus("manual");
    }
  }

  function requestDemo(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!isFuture(day, time)) {
      setToday(todayInIndia());
      setInvalid(true);
      setDraft(false);
      return;
    }
    setDraft(true);
    setCopyStatus("idle");
    window.location.href = link;
  }

  const monthStart = month + "-01";
  const monthEnd = new Date(monthStart);
  monthEnd.setUTCMonth(monthEnd.getUTCMonth() + 1, 0);
  const daysInMonth = monthEnd.getUTCDate();
  const weekdays = t(
    "রবি সোম মঙ্গল বুধ বৃহ শুক্র শনি",
    "Sun Mon Tue Wed Thu Fri Sat",
  ).split(" ");

  return (
    <section id="demo" className={styles.demo} aria-labelledby="demo-title">
      <div className={styles.inner}>
        <div className={styles.intro}>
          <span className={styles.icon}>
            <CalendarDays size={28} aria-hidden />
          </span>
          <h2 id="demo-title">{t("ডেমোর সময় বাছুন", "Schedule a demo")}</h2>
          <p>
            {t(
              "বাংলায় বলে কীভাবে জমির কাজ খাতায় রাখবেন আর পরে তা খুঁজে পাবেন, আমরা দেখাব।",
              "See how a Bengali voice note becomes a dated diary entry and how to find it again by plot.",
            )}
          </p>
          <p>
            {t(
              "পছন্দের সময় বেছে ইমেল পাঠান। আমরা উত্তর দিয়ে সময় নিশ্চিত করব।",
              "Choose a time and send the email request. We’ll reply to confirm your appointment.",
            )}
          </p>
          <a href={"mailto:" + email}>
            <Mail size={18} aria-hidden />
            {email}
          </a>
        </div>
        <form onSubmit={requestDemo} className={styles.picker}>
          {month && (
            <div className={styles.fields}>
              <div
                className={styles.calendar}
                role="group"
                aria-label={t("তারিখ বাছুন", "Select a date")}
              >
                <div className={styles.toolbar}>
                  <button
                    type="button"
                    disabled={month <= today.slice(0, 7)}
                    aria-label={t("আগের মাস", "Previous month")}
                    onClick={() => changeMonth(-1)}
                  >
                    <ChevronLeft />
                  </button>
                  <strong aria-live="polite">
                    {formatDay(monthStart, { month: "long", year: "numeric" })}
                  </strong>
                  <button
                    type="button"
                    disabled={month === "9999-12"}
                    aria-label={t("পরের মাস", "Next month")}
                    onClick={() => changeMonth(1)}
                  >
                    <ChevronRight />
                  </button>
                </div>
                <div className={styles.dates}>
                  {weekdays.map((label) => (
                    <span key={label}>{label}</span>
                  ))}
                  {Array.from({ length: daysInMonth }, (_, i) => {
                    const iso = calendarDate(month, i + 1);
                    return (
                      <button
                        type="button"
                        key={iso}
                        aria-label={fullDate(iso)}
                        style={
                          i === 0
                            ? { gridColumnStart: new Date(iso).getUTCDay() + 1 }
                            : undefined
                        }
                        disabled={iso < today}
                        aria-pressed={day === iso}
                        onClick={() => selectDay(iso)}
                      >
                        {(i + 1).toLocaleString(locale)}
                      </button>
                    );
                  })}
                </div>
              </div>
              <div
                className={styles.times}
                role="group"
                aria-label={t("সময় বাছুন", "Choose a time")}
              >
                <strong>
                  <Clock3 size={17} aria-hidden />
                  {t("ভারতীয় সময়", "India time")} · IST
                </strong>
                <div className={styles.slots}>
                  {times.map((slot) => (
                    <button
                      key={slot}
                      type="button"
                      aria-pressed={!custom && slot === time}
                      disabled={!day || !isFuture(day, slot)}
                      onClick={() => selectTime(slot)}
                    >
                      {formatTime(slot)}
                    </button>
                  ))}
                </div>
                <button
                  className={styles.other}
                  type="button"
                  disabled={!day}
                  aria-expanded={custom}
                  onClick={() => selectTime("", !custom)}
                >
                  {t("অন্য সময়", "Custom time")}
                </button>
                {custom && (
                  <input
                    aria-label={t("পছন্দের সময়", "Preferred time")}
                    type="time"
                    required
                    value={time}
                    onChange={(e) => selectTime(e.target.value, true)}
                  />
                )}
              </div>
            </div>
          )}
          <div className={styles.summary}>
            <span aria-live="polite">
              {day ? fullDate(day) : t("তারিখ বাছুন", "Select a date")}
              {time && " · " + formatTime(time) + " IST"}
            </span>
            <button type="submit" disabled={!day || !time}>
              {t("ইমেল খসড়া খুলুন", "Open email draft")}{" "}
              <ArrowUpRight size={18} aria-hidden />
            </button>
          </div>
          {invalid && (
            <p role="alert">
              {t(
                "আগামী কোনো সময় বাছুন।",
                "Please choose a future date and time.",
              )}
            </p>
          )}
          {draft && (
            <div className={styles.fallback}>
              <p role="status">
                {t(
                  "ইমেল অ্যাপে খসড়াটি পাঠান। অ্যাপ না খুললে সরাসরি লিখুন",
                  "Send the draft in your mail app. If it didn’t open, email your preferred time to",
                )}{" "}
                <a href={link}>{email}</a>
              </p>
              <button
                type="button"
                className={styles.other}
                onClick={copyRequest}
              >
                {copyStatus === "copied"
                  ? t("কপি হয়েছে", "Copied")
                  : t("অনুরোধটি কপি করুন", "Copy request")}
              </button>
              {copyStatus === "manual" && (
                <textarea
                  readOnly
                  aria-label={t("অনুরোধ", "Request")}
                  onFocus={(e) => e.target.select()}
                  value={message}
                />
              )}
            </div>
          )}
        </form>
      </div>
    </section>
  );
}
