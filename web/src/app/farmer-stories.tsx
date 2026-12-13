import Image from "next/image";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import {
  ArrowLeft,
  ArrowRight,
  ArrowUpRight,
  MapPin,
  Navigation,
  Pause,
  Play,
} from "lucide-react";
import districts from "./west-bengal.json";
import styles from "./stories.module.css";

type Translate = (bn: string, en: string) => string;

const reducedMotion = "(prefers-reduced-motion: reduce)";
const rotationInterval = 4_000;

function subscribeToReducedMotion(onChange: () => void) {
  const preference = window.matchMedia(reducedMotion);
  preference.addEventListener("change", onChange);
  return () => preference.removeEventListener("change", onChange);
}

function getStories(t: Translate) {
  return [
    {
      district: "Bankura",
      label: t("বাঁকুড়া", "Bankura"),
      x: 157,
      y: 279,
      photo: "7415327",
      alt: t("ধানের জমিতে কাজ", "A farmer tending a rice field"),
      title: t("ঢেঁকিছাঁটা চাল ফিরল বাজারে", "A new market for traditional rice"),
      text: t(
        "বাঁকুড়ার পারুল বিশ্বাস ও তাঁর দলের মহিলারা কৃষি বিজ্ঞান কেন্দ্রের সহায়তায় যন্ত্রে ঢেঁকিছাঁটা চাল তৈরি শুরু করেন। গ্রামের বাজার পেরিয়ে সেই চাল পৌঁছেছে কলকাতাতেও।",
        "In Bankura, Parul Biswas and her women’s group used a mechanised mill to revive dheki-chhata rice. With help from the local farm science centre, they found buyers in nearby villages and Kolkata.",
      ),
      source:
        "https://icar.org.in/en/reviving-tradition-empowering-women-inspiring-journey-parul-biswas-bankura",
    },
    {
      district: "Malda",
      label: t("মালদা", "Malda"),
      x: 211,
      y: 157,
      photo: "mango",
      alt: t("গাছের ডালে কাঁচা আম", "Green mangoes on a branch"),
      title: t(
        "মালদার আম পাড়ি দিল বিদেশে",
        "From Malda’s orchards to the Gulf",
      ),
      text: t(
        "মালদার আমচাষিরা বাগানের পরিচর্যা থেকে রপ্তানির জন্য শংসাপত্র নেওয়া পর্যন্ত নানা বিষয়ে প্রশিক্ষণ পান। ২০২৫ সালের জুলাইয়ে চার টন আম পাঠানো হয় সংযুক্ত আরব আমিরশাহিতে।",
        "Malda’s mango growers worked with their local farm science centre on orchard care, branding and export certification. In July 2025, a four-tonne shipment of their mangoes left for the United Arab Emirates.",
      ),
      source:
        "https://icar.org.in/en/empowering-farmers-exporting-dreams-malda-mangoes-go-global",
    },
    {
      district: "South 24 Parganas",
      label: t("দক্ষিণ ২৪ পরগনা", "South 24 Parganas"),
      x: 245,
      y: 354,
      photo: "garden",
      alt: t("বাগানে বেড়ে ওঠা ফুলকপি", "Cauliflower growing in a garden"),
      title: t("নোনা জমিতে সবজির বাগান", "Gardens above the saltwater"),
      text: t(
        "আমফানের পর নামখানার পাটিবুনিয়ায় বাড়ির বাগানে নোনা জল জমে যায়। মহিলারা গোল করে মাটি উঁচু করে মাঝে কম্পোস্টের ঝুড়ি বসিয়ে সবজি চাষ শুরু করেন। ২০২৫ সালের মধ্যে জেলায় ২৫০ জনেরও বেশি মহিলা এই পদ্ধতি নিয়েছেন।",
        "After Cyclone Amphan flooded gardens in Patibunia, women began growing vegetables in raised circular beds with a compost basket in the middle. By 2025, more than 250 women across the district had adopted the design.",
      ),
      source:
        "https://icar.org.in/en/gender-friendly-keyhole-nutrition-gardens-transforming-saline-homesteads-nutri-farms",
    },
    {
      district: "Nadia",
      label: t("নদিয়া", "Nadia"),
      x: 241,
      y: 260,
      photo: "story-nadia",
      alt: t(
        "ছাউনির নিচে চারাগাছে জল দিচ্ছেন একজন চাষি",
        "An Indian farmer watering seedlings under cover",
      ),
      title: t(
        "একসঙ্গে চাষ, একসঙ্গে বাজার",
        "Growing and selling together in Nadia",
      ),
      text: t(
        "নাকাশিপাড়ার চাষিরা কৃষি বিজ্ঞান কেন্দ্রের সাহায্যে ছাউনির নিচে সবজি ও ফুল চাষ শিখেছেন। তাঁদের উৎপাদক সংস্থা একসঙ্গে ফসল বাজারে নিয়ে যাওয়ার ব্যবস্থা করেছে।",
        "Nakashipara growers worked with Nadia’s farm science centre to grow higher-value vegetables and flowers, including crops grown under cover. Their farmer-owned producer company helped them sell their harvests together.",
      ),
      source: "https://icar.org.in/en/node/5252",
    },
    {
      district: "Cooch Behar",
      label: t("কোচবিহার", "Cooch Behar"),
      x: 289,
      y: 76,
      photo: "story-cooch-behar",
      alt: t(
        "চাষের মাধ্যমে বেড়ে ওঠা ঝিনুক মাশরুম",
        "A cluster of cultivated oyster mushrooms",
      ),
      title: t("যাত্রাপুরে মাশরুমের খামার", "A mushroom farm in Jatrapur"),
      text: t(
        "কোচবিহারের কৃষি বিজ্ঞান কেন্দ্রের সহায়তায় বিপ্রজ্যোতি ভৌমিক যাত্রাপুরে মাশরুমের খামার গড়ে তোলেন। সেখানে চাষের জন্য মাশরুমের বীজ তৈরি হয়। খামারের মাশরুম থেকে তৈরি পণ্য দেশের নানা জায়গায় পৌঁছয়।",
        "With guidance from Cooch Behar’s farm science centre, Biprojyoti Bhowmik built a mushroom business in Jatrapur. His team supplies mushroom spawn to growers and sells products made from mushrooms in other parts of India.",
      ),
      source:
        "https://icar.org.in/en/secretary-dare-director-general-icar-visited-entrepreneurial-mushroom-unit-young-engineer-guided",
    },
  ];
}

// Positions use the same 400 × 410 projection as the simplified district boundaries.
function DistrictMap({
  stories,
  active,
  select,
  t,
}: {
  stories: ReturnType<typeof getStories>;
  active: number;
  select: (index: number) => void;
  t: Translate;
}) {
  return (
    <div
      className={styles.map}
      role="group"
      aria-label={t("জেলা বেছে নিন", "Choose a district")}
    >
      <div className={styles.mapTitle}>
        <strong>{t("পশ্চিমবঙ্গ", "West Bengal")}</strong>
        {t("জেলা বেছে নিন", "Select a district")}
      </div>
      <Navigation className={styles.north} aria-hidden />
      <div className={styles.canvas}>
        <svg viewBox="0 0 400 410" aria-hidden>
          {Object.entries(districts).map(([name, path]) => {
            const index = stories.findIndex((story) => story.district === name);
            return (
              <path
                key={name}
                d={path}
                fillRule="evenodd"
                className={
                  index === active
                    ? styles.active
                    : index >= 0
                      ? styles.available
                      : undefined
                }
                onClick={index >= 0 ? () => select(index) : undefined}
              />
            );
          })}
        </svg>
        {stories.map(({ label, x, y, district }, index) => (
          <button
            key={district}
            aria-pressed={active === index}
            className={styles.pin}
            data-side={x < 200 || x > 244 ? "left" : "right"}
            style={{ left: (x / 400) * 100 + "%", top: (y / 410) * 100 + "%" }}
            onClick={() => select(index)}
          >
            <span>{label}</span>
          </button>
        ))}
      </div>
      <a
        className={styles.credit}
        href="https://github.com/datta07/INDIAN-SHAPEFILES"
      >
        {t("মানচিত্র", "Map")} · datta07
      </a>
    </div>
  );
}

export function FarmerStories({ t }: { t: Translate }) {
  const [slide, setSlide] = useState(0);
  const [playback, setPlayback] = useState<boolean | null>(null);
  const [reading, setReading] = useState(false);
  const [visible, setVisible] = useState(false);
  const article = useRef<HTMLElement>(null);
  const stories = getStories(t);
  const story = stories[slide];
  const storyCount = stories.length;
  const digits = new Intl.NumberFormat(t("bn-IN", "en-IN"));
  const prefersReducedMotion = useSyncExternalStore(
    subscribeToReducedMotion,
    () => window.matchMedia(reducedMotion).matches,
    () => true,
  );
  const playing = playback ?? !prefersReducedMotion;
  const rotating = playing && visible && !reading;

  useEffect(() => {
    if (!article.current) return;

    let inView = false;
    const updateVisibility = () => {
      setVisible(inView && document.visibilityState === "visible");
    };
    const observer = new IntersectionObserver(
      ([entry]) => {
        inView = entry.intersectionRatio >= 0.2;
        updateVisibility();
      },
      { threshold: 0.2 },
    );
    observer.observe(article.current);
    document.addEventListener("visibilitychange", updateVisibility);
    return () => {
      observer.disconnect();
      document.removeEventListener("visibilitychange", updateVisibility);
    };
  }, []);

  useEffect(() => {
    if (!rotating) return;

    const timer = window.setInterval(() => {
      setSlide((previous) => (previous + 1) % storyCount);
    }, rotationInterval);
    return () => window.clearInterval(timer);
  }, [rotating, storyCount]);

  function move(by: number) {
    setPlayback(false);
    setSlide((previous) => (previous + by + storyCount) % storyCount);
  }

  return (
    <section
      className={styles.stories}
      id="research"
      aria-labelledby="stories-title"
      onFocusCapture={(event) => {
        if (event.target.matches(":focus-visible")) setPlayback(false);
      }}
    >
      <div className={styles.inner}>
        <div className={styles.heading}>
          <h2 id="stories-title">
            {t("পশ্চিমবঙ্গের চাষিদের গল্প", "Stories from West Bengal")}
          </h2>
          <div className={styles.controls}>
            <button
              type="button"
              aria-label={
                playing
                  ? t("গল্প ঘোরা থামান", "Pause stories")
                  : t("গল্প ঘোরা চালু করুন", "Play stories")
              }
              onClick={() => setPlayback(!playing)}
            >
              {playing ? <Pause aria-hidden /> : <Play aria-hidden />}
            </button>
            <button
              type="button"
              aria-label={t("আগের গল্প", "Previous story")}
              onClick={() => move(-1)}
            >
              <ArrowLeft />
            </button>
            <span>
              {digits.format(slide + 1)} / {digits.format(storyCount)}
            </span>
            <button
              type="button"
              aria-label={t("পরের গল্প", "Next story")}
              onClick={() => move(1)}
            >
              <ArrowRight />
            </button>
          </div>
        </div>
        <div
          className={styles.layout}
          onMouseEnter={() => setReading(true)}
          onMouseLeave={() => setReading(false)}
        >
          <article
            ref={article}
            aria-live={rotating ? "off" : "polite"}
            aria-atomic="true"
          >
            <Image
              src={"/landing/" + story.photo + ".webp"}
              width={900}
              height={720}
              unoptimized
              alt={story.alt}
            />
            <div className={styles.copy}>
              <strong>
                <MapPin size={17} aria-hidden />
                {story.label}
              </strong>
              <h3>{story.title}</h3>
              <p>{story.text}</p>
              <a href={story.source}>
                {t("আইসিএআর-এর প্রতিবেদন পড়ুন", "Read the ICAR report")}{" "}
                <ArrowUpRight size={17} aria-hidden />
              </a>
            </div>
          </article>
          <DistrictMap
            stories={stories}
            active={slide}
            select={(index) => {
              setPlayback(false);
              setSlide(index);
              if (window.matchMedia("(max-width: 850px)").matches) {
                article.current?.scrollIntoView({ block: "nearest" });
              }
            }}
            t={t}
          />
        </div>
        <p className={styles.note}>
          {t(
            "ভারতীয় কৃষি গবেষণা পরিষদের প্রতিবেদন থেকে নেওয়া। ছবি প্রতীকী।",
            "Based on reports from the Indian Council of Agricultural Research. Photos are illustrative.",
          )}
        </p>
      </div>
    </section>
  );
}
