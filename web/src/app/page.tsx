"use client";

import { useEffect, useState } from "react";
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
  Mic,
  ShieldCheck,
  Sprout,
} from "lucide-react";
import { FieldMotion } from "./field-motion";
import styles from "./landing.module.css";

const email = "souvikmandals10@gmail.com";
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
  const t = (bn: string, en: string) => (english ? en : bn);
  const brand = t("ফসল খাতা", "Foshol Khata");
  const how = t("কীভাবে কাজ করে", "How it works");
  const research = t("চাষিদের গল্প", "Farmer stories");
  const demo = t("ডেমোর সময় বাছুন", "Schedule a demo");
  const contact = t("যোগাযোগ", "Contact");
  const example = t("খাতার নমুনা দেখুন", "View sample diary");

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
      ? "Foshol Khata · Voice crop diary"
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
      t("জমির খবর বলুন", "Speak in Bengali"),
      t(
        "জমির নাম আর কী চাষ করছেন, মুখে বলুন।",
        "Name your plot and say what you planted in a voice note.",
      ),
    ],
    [
      t("মিলিয়ে খাতায় রাখুন", "Check the details"),
      t(
        "খাতায় তোলার আগে শুনে নিন। ভুল থাকলে শুধরে দিন।",
        "Listen to the entry and correct anything you need to before saving.",
      ),
    ],
    [
      t("পরে কী হলো, জানান", "Follow the crop"),
      t(
        "আগের কাজের তারিখ দেখে আজকের খবর যোগ করুন।",
        "Look up the last visit and add what changed today.",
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
      t("আজই কি আমার জমির খবর রাখা যাবে?", "Can I record my own plots today?"),
      t(
        "এখন নমুনা খাতা দেখতে ও ডেমো চাইতে পারেন। এখানে ব্যক্তিগত জমির তথ্য নেওয়া হয় না।",
        "For now you can explore a sample and request a demo. This preview collects no plot records.",
      ),
    ],
    [
      t(
        "কোন ভাষায় কথা বলা যাবে?",
        "Which languages will the diary understand?",
      ),
      t(
        "প্রথম সংস্করণে টেলিগ্রামে বাংলায় কথা বলে বা লিখে খবর দেওয়া যাবে।",
        "The first Telegram version is designed for Bengali voice notes and text. This website is available in English and Bengali.",
      ),
    ],
    [
      t("খাতায় ভুল হলে কী করব?", "What if a note is wrong?"),
      t(
        "প্রতিটি খবর রাখার আগে শুনে মিলিয়ে নেওয়া আর পরে বদলানো বা মুছে দেওয়ার সুবিধা থাকবে।",
        "The diary is designed to read entries back for confirmation and let you correct or delete them later.",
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
          <span className={styles.brandMark}>
            <Sprout size={22} aria-hidden />
          </span>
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
                "বাংলায় বলুন। জমির কাজ আর ফসলের খবর এক জায়গায় রাখুন।",
                "A voice diary for Bengal’s farmers. Keep planting dates, fieldwork and crop updates together, plot by plot.",
              )}
            </p>
            <a className={styles.heroAction} href="#diary-example">
              {example}
              <span className={styles.actionIcon}>
                <ArrowDown size={20} aria-hidden />
              </span>
            </a>
          </div>
          <FieldMotion english={english} />
        </section>

        <section className={styles.howItWorks} id="how-it-works">
          <h2>{how}</h2>
          <ol className={styles.steps}>
            {steps.map(([title, text], index) => {
              const Icon = [Mic, CircleCheck, BookOpen][index];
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
                "জমির কাজ আর তারিখ কীভাবে খাতায় থাকে, উদাহরণে দেখুন।",
                "See the season unfold one entry at a time, from planting to the first signs of growth.",
              )}
            </p>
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
                    "জমি ঘুরে দেখেছি, চারা ভালো আছে।",
                    "Walked the plot. The seedlings are doing well.",
                  )}
                </p>
              </li>
            </ul>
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
        </section>
        <DemoScheduler t={t} email={email} />
      </main>
      <footer className={styles.footer} id="contact">
        <div className={styles.footerInner}>
          <div className={styles.footerGrid}>
            <div className={styles.identity}>
              <a className={styles.wordmark} href="#top">
                <span className={styles.brandMark}>
                  <Sprout size={23} aria-hidden />
                </span>
                {brand}
              </a>
              <p>
                {t(
                  "বাংলায় বলে রাখুন জমির কাজ, ফসলের খবর আর প্রতিটি মরসুমের অভিজ্ঞতা।",
                  "A Bengali voice diary for the work, observations and harvests of each season.",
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
