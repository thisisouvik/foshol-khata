"use client";

import { useEffect, useRef, useState } from "react";
import { DemoScheduler } from "./demo-scheduler";
import { FarmerStories } from "./farmer-stories";
import {
  ArrowDown,
  Mail,
  MapPin,
  Quote,
  ArrowUp,
  ArrowUpRight,
  BookOpen,
  CircleCheck,
  Globe2,
  Leaf,
  PencilLine,
  Play,
  Pause,
  ShieldCheck,
} from "lucide-react";
import { FieldMotion } from "./field-motion";
import styles from "./landing.module.css";

const email = "souvikmandals10@gmail.com";
const telegramUsername = process.env.NEXT_PUBLIC_TELEGRAM_BOT_USERNAME?.trim() ?? "";
const telegramLink = /^[a-z][a-z0-9_]{4,31}$/i.test(telegramUsername)
  ? `https://t.me/${telegramUsername}?start=website`
  : null;

// Peak levels measured from the approved five-second Bengali clip.
const peaks = [4,18,30,16,15,22,20,25,11,25,15,24,17,9,4,4,4,16,31,22,
  26,15,28,19,22,21,4,4,24,26,22,20,13,17,30,17,9,20,17,4];

function VoiceSample({ english }: { english: boolean }) {
  const ref = useRef<HTMLAudioElement>(null);
  const [playing, setPlaying] = useState(false);
  const [elapsed, setElapsed] = useState(0);
  const [failed, setFailed] = useState(false);
  const label = playing ? (english ? "Pause" : "থামান") : (english ? "Listen in Bengali" : "বাংলায় শুনুন");
  return (
    <figure className={styles.sample}>
      <audio ref={ref} src="/diary-bn.mp3" preload="none"
        onPlaying={() => setPlaying(true)} onPause={() => setPlaying(false)}
        onEnded={() => { setPlaying(false); setElapsed(0); }}
        onTimeUpdate={e => setElapsed(e.currentTarget.currentTime)} />
      <button type="button" onClick={() => {
        const audio = ref.current;
        if (!audio) return;
        setFailed(false);
        if (audio.paused) audio.play().catch(() => setFailed(true));
        else audio.pause();
      }}>
        <span>{playing ? <Pause size={17} aria-hidden /> : <Play size={17} aria-hidden />}</span>
        {label}
        <span className={styles.wave} aria-hidden>
          {peaks.map((height, i) => <i key={i} style={{height,opacity: i < elapsed / 5.4 * peaks.length ? 1 : 0.3}} />)}
        </span>
        <small aria-hidden>{new Intl.NumberFormat(english ? "en" : "bn", {minimumIntegerDigits:2}).format(Math.ceil(Math.max(0,5-elapsed)))}s</small>
      </button>
      <figcaption>{english ? "“Welcome to Foshol Khata. What crop did you plant on your plot?”" : "“ফসল খাতায় স্বাগতম। আপনার জমিতে কোন ফসল লাগিয়েছেন?”"}</figcaption>
      {failed && <a href="/diary-bn.mp3">{english ? "Open audio" : "অডিও খুলুন"}</a>}
    </figure>
  );
}

function TestimonialCard({
  quote,
  name,
  detail,
}: {
  quote: string;
  name: string;
  detail: string;
}) {
  return (
    <figure className={styles.testimonial}>
      <Quote aria-hidden size={28} />
      <blockquote>{quote}</blockquote>
      <figcaption>
        <span aria-hidden>{name.split(" ")[0].slice(0, 1)}</span>
        <div>
          <strong>{name}</strong>
          <p>{detail}</p>
        </div>
      </figcaption>
    </figure>
  );
}

export default function Home() {
  const [english, setEnglish] = useState(false);
  const [outcome, setOutcome] = useState<"better" | "same" | "worse" | null>(null);
  const t = (bn: string, en: string) => (english ? en : bn);
  const brand = t("ফসল খাতা", "Foshol Khata");
  const how = t("কীভাবে কাজ করে", "How it works");
  const research = t("চাষিদের গল্প", "Farmer stories");
  const demo = t("ডেমোর সময় বাছুন", "Schedule a demo");
  const contact = t("যোগাযোগ", "Contact");
  const example = t("খাতার নমুনা দেখুন", "View sample diary");
  const start = t("টেলিগ্রামে খাতা খুলুন", "Open diary in Telegram");

  useEffect(() => {
    function restoreLanguage() {
      setEnglish(new URLSearchParams(location.search).get("lang") === "en");
    }
    const frame = requestAnimationFrame(restoreLanguage);
    window.addEventListener("popstate", restoreLanguage);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("popstate", restoreLanguage);
    };
  }, []);

  useEffect(() => {
    document.documentElement.lang = english ? "en" : "bn";
    document.title = english
      ? "Foshol Khata · Crop diary"
      : "ফসল খাতা · Foshol Khata";
  }, [english]);

  function switchLanguage() {
    const url = new URL(location.href);
    if (english) url.searchParams.delete("lang");
    else url.searchParams.set("lang", "en");
    history.replaceState(null, "", url);
    setEnglish(!english);
  }

  const steps = [
    [
      t("নিজের ভাষায় জমির খবর দিন", "Enter your plot details"),
      t(
        "গ্রাম, জমির নাম, ফসল আর বোনা বা রোপণের তারিখ লিখুন।",
        "Enter your village, plot name, crop, and sowing or planting date.",
      ),
    ],
    [
      t("মিলিয়ে খাতায় রাখুন", "Check the details"),
      t(
        "খাতায় তোলার আগে পড়ে নিন। ভুল থাকলে শুধরে দিন।",
        "Review the details and correct anything before saving.",
      ),
    ],
    [
      t("পরে খাতা খুলে দেখুন", "Find your plots later"),
      t(
        "আমার খাতা খুলে জমির খবর দেখুন বা সংশোধন করুন।",
        "Open My Diary to see or correct a saved plot.",
      ),
    ],
  ];
  const quotes = [
    {
      name: t("মালা দাস", "Mala Das"),
      detail: t("ধানচাষি · নদিয়া", "Rice farmer · Nadia"),
      quote: t(
        "উত্তরের জমিতে কবে চারা লাগিয়েছি, এখন তারিখটা খাতাতেই পাই।",
        "When did I plant the north plot? I can look up the date while I’m standing in the field.",
      ),
    },
    {
      name: t("রবিন পাল", "Robin Pal"),
      detail: t("আলুচাষি · হুগলি", "Potato grower · Hooghly"),
      quote: t(
        "দুই জমির খবর আলাদা থাকলে বোঝা যায় কোথায় কী কাজ বাকি।",
        "I grow potatoes on two plots. Separate notes help me see which one still needs a visit.",
      ),
    },
    {
      name: t("সাবিনা খাতুন", "Sabina Khatun"),
      detail: t("আমচাষি · মালদা", "Mango grower · Malda"),
      quote: t(
        "বাগানে মুকুল দেখলেই তারিখটা বলে রাখি। গতবারের সঙ্গে মেলাতে সুবিধে হয়।",
        "I record the first blossoms in the orchard. Next season I’ll know just when they came.",
      ),
    },
    {
      name: t("তাপস মণ্ডল", "Tapas Mondal"),
      detail: t("সবজিচাষি · বাঁকুড়া", "Vegetable grower · Bankura"),
      quote: t(
        "বৃষ্টির পর কোন জমিতে জল দাঁড়াল, বাড়ি ফেরার পথেই বলে রাখি।",
        "After heavy rain I can say which plots were waterlogged on my walk home.",
      ),
    },
  ];
  const questions = [
    [
      t("কথা বলে কীভাবে লিখব?", "How do I use voice notes?"),
      t("টেলিগ্রামে বাংলা বেছে নিয়ে /voice লিখুন। অনুমতি দিয়ে ৩০ সেকেন্ডের মধ্যে বলুন। কথাটি মিলিয়ে নিন। শুধু লিখতে /text দিন।",
        "Choose Bengali in Telegram and type /voice. After opting in, send a voice note of up to 30 seconds and check the transcript. Type /text to switch back."),
    ],
    [
      t("আজই কি আমার জমির খবর রাখা যাবে?", "Can I record my own plots today?"),
      telegramLink
        ? t(
            "টেলিগ্রামে ফসল খাতা খুলুন। বাংলা বা ইংরেজি বেছে নিয়ে অনুমতি দেওয়ার পরে জমির তথ্য লিখে রাখতে পারবেন।",
            "Open the Telegram bot, choose Bengali or English and give consent to save your plot details.",
          )
        : t("এখানে খাতার নমুনা দেখতে পারবেন।", "You can explore a sample diary on this page."),
    ],
    [
      t(
        "কোন ভাষায় কথা বলা যাবে?",
        "Which languages will the diary understand?",
      ),
      t(
        "টেলিগ্রামে প্রথমেই বাংলা বা ইংরেজি বেছে নিন। পরে ভাষা বদলাতে /language লিখুন।",
        "Choose Bengali or English when you start the bot. Type /language to switch at any time.",
      ),
    ],
    [
      t("খাতায় ভুল হলে কী করব?", "What if a note is wrong?"),
      t(
        "তথ্য রাখার আগে দেখে নিন। পরে আমার খাতা থেকে সংশোধন করতে পারবেন।",
        "Review each entry before saving. Open My Diary to correct it later.",
      ),
    ],
  ];

  return (
    <div id="top" className={styles.landing} lang={t("bn", "en")}>
      <a className={styles.skipLink} href="#main">
        {t("মূল বিষয়বস্তুতে যান", "Skip to content")}
      </a>
      <header className={styles.header}>
        <a className={styles.wordmark} href="#top">
          <span className={styles.brandMark} aria-hidden />
          {brand}
        </a>
        <nav
          className={styles.navigation}
          aria-label={t("মূল নেভিগেশন", "Main")}
        >
          <a href="#how-it-works">{how}</a>
          <a href="#research">{research}</a>
          <a href="#faq">{t("প্রশ্নোত্তর", "FAQ")}</a>
        </nav>
        <div className={styles.actions}>
          <a className={styles.headerAction} href="#demo">
            {demo}
            <ArrowUpRight size={17} aria-hidden />
          </a>
          <button onClick={switchLanguage} lang={t("en", "bn")}>
            <Globe2 size={18} aria-hidden />
            {t("English", "বাংলা")}
          </button>
        </div>
      </header>
      <main id="main" tabIndex={-1}>
        <section className={styles.hero} aria-labelledby="hero-title">
          <div className={styles.landscape} aria-hidden />
          <div className={styles.heroContent}>
            <h1 className={styles.heroTitle} id="hero-title">
              <span>{t("জমির কথা বলুন।", "Tell your field’s story.")}</span>
              <span>{t("মনে রাখবে ফসল খাতা।", "Remember every season.")}</span>
            </h1>
            <p className={styles.heroDescription}>
              {t(
                "টেলিগ্রামে বাংলা বা ইংরেজিতে জমির তথ্য লিখে রাখুন। ফসল আর রোপণের তারিখ পরে খুঁজে পাবেন।",
                "Keep a crop diary in Bengali or English on Telegram. Save your plots, crops and planting dates for later.",
              )}
            </p>
            <div className={styles.heroLinks}>
              <a className={styles.heroAction} href={telegramLink ?? "#diary-example"}>
                {telegramLink ? start : example}
                <span className={styles.actionIcon}>
                  {telegramLink ? <ArrowUpRight size={20} aria-hidden /> : <ArrowDown size={20} aria-hidden />}
                </span>
              </a>
              {telegramLink && <a className={styles.heroSecondary} href="#diary-example">{example}</a>}
            </div>
          </div>
          <FieldMotion english={english} />
        </section>

        <section className={styles.howItWorks} id="how-it-works">
          <h2>{how}</h2>
          <ol className={styles.steps}>
            {steps.map(([title, text], index) => {
              const Icon = [PencilLine, CircleCheck, BookOpen][index];
              return (
                <li key={title}>
                  <span className={styles.stepIcon}>
                    <Icon aria-hidden />
                  </span>
                  <h3>{title}</h3>
                  <p>{text}</p>
                </li>
              );
            })}
          </ol>
        </section>
        <section className={styles.example} id="diary-example">
          <div className={styles.exampleIntro}>
            <h2>{t("খাতার নমুনা", "Inside a sample diary")}</h2>
            <p>
              {t(
                "এই কাল্পনিক জমির অবস্থা বেছে দেখুন, খাতা কী পরামর্শ দেয়। এখানে আপনার উত্তর সংরক্ষণ করা হয় না।",
                "Try a follow-up on this fictional plot. Choose an outcome to see what the bot suggests next. Your choice stays on this page.",
              )}
            </p>
            <VoiceSample english={english} />
            <p className={styles.consent}>
              <ShieldCheck size={21} aria-hidden />
              {t(
                "আপনি রাজি হলে জমির খবর খাতায় রাখা হবে। চাইলে পরে মুছে দিতে পারবেন।",
                "You choose what goes into your diary. You’ll be able to correct or delete entries later.",
              )}
            </p>
          </div>
          <article className={styles.diary}>
            <div className={styles.diaryHeader}>
              <span className={styles.stepIcon}>
                <Leaf aria-hidden />
              </span>
              <div>
                <h3>{t("উত্তরের জমি", "North plot")}</h3>
                <p>{t("আমন ধান", "Aman rice")}</p>
              </div>
            </div>
            <ul className={styles.entries}>
              <li>
                <time dateTime="2026-08-12">{t("১২ আগস্ট", "12 Aug")}</time>
                <p>
                  {t(
                    "ধানের চারা লাগিয়েছি।",
                    "Transplanted the rice seedlings.",
                  )}
                </p>
              </li>
              <li>
                <time dateTime="2026-08-19">{t("১৯ আগস্ট", "19 Aug")}</time>
                <p>
                  {t(
                    "জমির আল পরীক্ষা করেছি।",
                    "Checked the bunds around the field.",
                  )}
                </p>
              </li>
            </ul>
            <div className={styles.followUp}>
              <strong id="follow-up-question">
                {t("২০ আগস্ট · জমির অবস্থা এখন কেমন?", "20 Aug · How is the field now?")}
              </strong>
              <div role="group" aria-labelledby="follow-up-question">
                {(["better", "same", "worse"] as const).map((value) => (
                  <button
                    key={value}
                    type="button"
                    aria-pressed={outcome === value}
                    onClick={() => setOutcome(outcome === value ? null : value)}
                  >
                    {{
                      better: t("ভালো", "Better"),
                      same: t("একই আছে", "No change"),
                      worse: t("খারাপ", "Worse"),
                    }[value]}
                  </button>
                ))}
              </div>
              <p role="status">
                {outcome ? {
                  better: t("নিশ্চিত করলে উন্নতির কথা খাতায় থাকবে। এই কাজের জন্য আর মনে করানো হবে না।", "Confirm to add the improvement to your history and close this check-in."),
                  same: t("চাইলে উত্তরটি রেখে ২৭ আগস্ট আবার খোঁজ নেওয়ার অনুরোধ করতে পারেন।", "Save this update and ask for one more check-in on 27 Aug, seven days from now."),
                  worse: t("স্থানীয় কৃষি দপ্তর বা কৃষি বিজ্ঞান কেন্দ্রের সঙ্গে যোগাযোগ করুন। জমির খাতা সঙ্গে রাখুন।", "Contact your local agriculture office or Krishi Vigyan Kendra. Bring the plot history with you."),
                }[outcome] : t("একটি উত্তর বেছে নিন।", "Choose an outcome to preview the next step.")}
              </p>
            </div>
          </article>
        </section>

        <FarmerStories t={t} />
        <section className={styles.voices} id="voices">
          <h2>{t("চাষির চোখে খাতা", "Through a farmer’s eyes")}</h2>
          <p>
            {t(
              "ব্যবহারের উদাহরণ দিতে তৈরি কাল্পনিক অভিজ্ঞতা",
              "Fictional testimonials illustrating everyday use",
            )}
          </p>
          <div>
            {quotes.map((quote) => (
              <TestimonialCard key={quote.name} {...quote} />
            ))}
          </div>
        </section>
        <section className={styles.faq} id="faq">
          <h2>{t("সাধারণ প্রশ্ন", "Common questions")}</h2>
          {questions.map(([question, answer], index) => (
            <details key={index}>
              <summary>{question}</summary>
              <p>{answer}</p>
            </details>
          ))}
          {telegramLink && (
            <details>
              <summary>{t("টেলিগ্রাম অ্যাপ না থাকলে কী করব?", "How do I get Telegram?")}</summary>
              <p>
                {t("টেলিগ্রাম ইনস্টল করে ফোন নম্বর দিয়ে অ্যাকাউন্ট খুলুন। তারপর ফসল খাতা খুলে Start চাপুন।", "Install Telegram and sign in with your phone number. Then open the diary and tap Start.")}
                {" "}
                <a href="https://telegram.org/apps">{t("টেলিগ্রাম ডাউনলোড", "Download Telegram")}</a>
                {" · "}
                <a href={telegramLink}>{start}</a>
              </p>
            </details>
          )}
        </section>
        <DemoScheduler t={t} email={email} />
      </main>
      <footer className={styles.footer} id="contact">
        <div className={styles.footerInner}>
          <div className={styles.footerGrid}>
            <div className={styles.identity}>
              <a className={styles.wordmark} href="#top">
                <span className={styles.brandMark} aria-hidden />
                {brand}
              </a>
              <p>
                {t(
                  "বাংলা বা ইংরেজিতে রাখুন জমি, ফসল আর রোপণের তারিখের হিসাব।",
                  "A diary for your plots, crops and planting dates in Bengali and English.",
                )}
              </p>
            </div>
            <nav aria-label={t("খাতা সম্পর্কে", "Explore")}>
              <h3>{t("খাতা সম্পর্কে", "Explore")}</h3>
              <a href="#how-it-works">{how}</a>
              <a href="#diary-example">{example}</a>
              <a href="#research">{research}</a>
            </nav>
            <nav aria-label={t("সহায়তা", "Help")}>
              <h3>{t("সহায়তা", "Help")}</h3>
              <a href="#faq">{t("প্রশ্নোত্তর", "FAQ")}</a>
              <a href="#demo">
                {demo}
                <ArrowUpRight size={16} aria-hidden />
              </a>
            </nav>
            <div>
              <h3>{contact}</h3>
              <a href={"mailto:" + email}>
                <Mail size={17} aria-hidden />
                {email}
              </a>
              <p>
                <MapPin size={17} aria-hidden />
                {t("পশ্চিমবঙ্গ, ভারত", "West Bengal, India")}
              </p>
            </div>
          </div>
          <div className={styles.legal}>
            <span>
              © {t("২০২৬", "2026")} {brand}
            </span>
            <a href="#top">
              {t("উপরে যান", "Back to top")} <ArrowUp size={17} aria-hidden />
            </a>
          </div>
        </div>
      </footer>
    </div>
  );
}
