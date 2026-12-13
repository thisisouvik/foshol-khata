# ফসল খাতা · Product design

ফসল খাতা is a Bengali voice-first crop diary for smallholder farmers in West Bengal. The website introduces the diary and opens the Telegram bot, where farmers can describe their plots, get one practical next step, and return to record what happened. Build and test the experience in the order set out in the [implementation plan](docs/implementation-phases.md).

## Landing page

The first reference sets the composition. Open blue sky fills the upper part of the hero, soft ivory clouds frame the sides, and a yellow mustard field anchors the lower third. Leave clear sky behind the centered text and keep the flower heads below the main action. The second reference sets the type treatment. Use a large two-line serif headline, deep green on the first line and leaf green on the second. Give the second line a true italic in English. In Bengali, use an upright Bengali serif and give the second line its emphasis through color and weight. Keep the Bengali wordmark and the landscape specific to ফসল খাতা.

| Area | Layout and content |
| --- | --- |
| Header | ফসল খাতা wordmark at the left. One link to **কীভাবে কাজ করে** and one **টেলিগ্রামে খুলুন** action where space permits. On narrow screens, keep the wordmark and one way to start clearly visible. |
| Hero | Headline **জমির কথা বলুন।** followed by **মনে রাখবে ফসল খাতা।** Supporting copy **বাংলায় বলুন। জমির কাজ আর ফসলের খবর এক জায়গায় রাখুন।** Place a dark green pill CTA with a small arrow beneath it. |
| How it works | Three short steps on a cream background with microphone, check, and notebook icons. Use **জমির খবর বলুন**, **ঠিক থাকলে খাতায় রাখুন**, and **পরে কী হলো, জানান**. Pair each icon with text. |
| Getting started | When the bot is ready, use **টেলিগ্রামে খাতা খুলুন** and offer a short **অ্যাপ না থাকলে কী করবেন?** help link. Until the bot is ready, use **খাতার নমুনা দেখুন** and scroll to an on-page example marked **নমুনা**. Use fictitious entries in the example. |
| Consent and footer | Use plain Bengali near the bot handoff. **আপনি রাজি হলে জমির খবর খাতায় রাখা হবে। চাইলে পরে মুছে দিতে পারবেন।** Keep the footer to useful links and any asset credits. |

The desktop hero should fill most of the first screen while keeping the main CTA above the flowers. On phones, give the headline room to wrap naturally and crop the field independently of the text. At 320 px, the wordmark, heading, and CTA must fit without horizontal scrolling. The field may extend below the first screen on short phones.

## Color and type

| Token | Value | Use |
| --- | --- | --- |
| Sky | `#C4E4F1` | Hero background and open space around the heading |
| Cloud | `#FBF7ED` | Soft clouds and transition out of the hero |
| Paper | `#F7F3E9` | Below-the-fold sections, cards, and diary surfaces |
| Ink | `#172820` | Headline, body copy, and icons |
| Leaf | `#3D5735` | Second headline line and selected states |
| Forest | `#233C2B` | Primary CTA with white text |
| Mustard | `#F2C13C` | Flower highlights and small decorative details |

- Use **Noto Serif Bengali** for Bengali display text and the existing **Noto Sans Bengali** for navigation, body text, buttons, and forms. Use Bengali-friendly line heights around `1.25` for display text and `1.6` for body text. Start with a fluid `32–76 px` hero heading and `17–19 px` supporting copy, then check actual Bengali line breaks. [Noto Serif Bengali](https://fonts.google.com/specimen/Noto+Serif+Bengali)
- The top-right language switch opens the English landing page with **Instrument Serif** regular and italic. An example pairing is “Tell us about your field.” followed by “Your diary remembers.” Bengali is the primary language in v0.1. [Instrument Serif](https://fonts.google.com/specimen/Instrument+Serif)
- Use 48 px touch targets, visible keyboard focus, and WCAG AA contrast for controls and text. Test the leaf headline against the actual sky and cloud colors. Keep meaning in the label as well as the icon or color.

## Mustard field motion

1. The hero loads an original illustrated landscape with a pale blue sky, ivory clouds, and a mustard field. It has a [desktop WebP](web/public/landing/mustard-field.webp) at 110 KB and a [phone crop](web/public/landing/mustard-field-mobile.webp) at 43 KB.
2. A [864 KB full-width muted loop](web/public/landing/mustard-breeze.mp4) of Masum Bin Zafar’s footage blends into the lower foreground and loads after the still landscape. The entire foreground moves, with a slower drift in the distant landscape. One control pauses both layers. [Source footage](https://www.pexels.com/video/golden-mustard-fields-swaying-in-the-breeze-34659902/), [Pexels license](https://www.pexels.com/license/)
3. The still remains visible with reduced motion, data saving, a 2G connection, or a failed clip. The decorative video sits outside the accessibility tree, and its Bengali pause and resume control supports keyboard use and visible focus. [MDN reduced motion](https://developer.mozilla.org/en-US/docs/Web/CSS/Reference/At-rules/@media/prefers-reduced-motion), [W3C Pause, Stop, Hide](https://www.w3.org/WAI/WCAG22/Understanding/pause-stop-hide.html)

The built-in image generator used this prompt for the illustration.

> Use case: illustration-story. Create an original full-bleed landscape background for a Bengali smallholder crop diary web landing page. Wide horizontal composition around 16:10. An expansive, clear, pale powder-blue winter sky occupies the upper 72% of the image, centered with generous even-toned negative space for live web typography. Airy ivory cumulus clouds, with subtle hand-painted feathered edges, rise along the far left and right starting midway down and sweep toward a low quiet horizon. Along the bottom 26–30%, show an immersive West Bengal mustard field from flower height. Abundant small bright golden yellow four-petal mustard blossoms on fine leafy stems of several heights, close enough to clearly recognize separate blooms and weeds in the foreground, distant dense luminous flowers at the horizon, nuanced olive and fern green foliage along the bottom. Warm winter daylight, lyrical painterly realism with fine natural details, editorial, subtle paper-grain brush texture, soft and lively, crisp natural yellow near the bottom. Keep the top center completely open and pale blue. Frame the lower edge with flowers that naturally continue out of view. Pure scenery without words, people, buildings, logos, or graphic frames. Make it its own rural Bengal landscape composition.

## Watermelon UI and UX Pilot

- **Watermelon UI** was used to compose and compare landing-page blocks. Use the centered, full-bleed composition and responsive header pattern from Hero 6 and the two-part serif treatment from Hero 22. Adapt them into the existing Next.js, Tailwind, and shadcn setup using the local button and Lucide icons. The mustard landscape and brand treatment are specific to this project. [Watermelon Hero 6](https://ui.watermelon.sh/block/hero-6), [Watermelon Hero 22](https://ui.watermelon.sh/block/hero-22)
- **UX Pilot** reviewed both the Bengali landing sketch and the implemented layout from the perspective of a first-time farmer on a shared Android phone. The reviews informed the icon-led steps, clearer example copy, and distinct consent note. The browser checks measured touch targets and checked Bengali line breaks at desktop and phone widths.

## Product screens

| Surface | Design direction |
| --- | --- |
| Telegram diary, v0.1 | Bengali voice notes and short captions, one question at a time, tap or voice confirmation before saving, and clear actions for checking, correcting, and deleting memory. Introduce a short tap-to-play sample on the web once the voice flow works. |
| Inspector, v0.1 | Protected Next.js view for the demo. Use the same paper, ink, and forest colors for the memory timeline, turn trace, and demo controls. Keep simulated alerts and forced follow-ups clearly labeled. |
| Extension-worker dashboard, v0.2 | Reuse the web tokens for a readable village overview and dated damage reports. Show plot history only after sharing consent. |

See the existing [UI screens](docs/ui-screens.md) and [conversation design](docs/conversation-ux.md) for the detailed flows.


## Public landing page preview

The Bengali homepage and English version at `/?lang=en` share a sample diary, a West Bengal story map, four fictional testimonial cards, FAQs, and a demo scheduler. Visitors select a date and a suggested or custom time in India. They can send a draft through their email app or copy the request into webmail. The team confirms by email. The footer groups product links, help, and contact details.

The story carousel follows five independent ICAR reports. While the story card is in view, the photo, text, report link and map highlight advance together every four seconds. The pause button, arrows and district pins let visitors read at their own pace. Automatic rotation starts paused for visitors who prefer reduced motion. The photographs illustrate the stories. [Bankura](https://icar.org.in/en/reviving-tradition-empowering-women-inspiring-journey-parul-biswas-bankura) · [Malda](https://icar.org.in/en/empowering-farmers-exporting-dreams-malda-mangoes-go-global) · [South 24 Parganas](https://icar.org.in/en/gender-friendly-keyhole-nutrition-gardens-transforming-saline-homesteads-nutri-farms) · [Nadia](https://icar.org.in/en/node/5252) · [Cooch Behar](https://icar.org.in/en/secretary-dare-director-general-icar-visited-entrepreneurial-mushroom-unit-young-engineer-guided)

The local map uses simplified district boundaries projected into a 400 × 410 view. [District data](https://github.com/datta07/INDIAN-SHAPEFILES/blob/master/STATES/WEST%20BENGAL/WEST%20BENGAL_DISTRICTS.geojson) · [MIT license](web/public/landing/map-license.txt) · [Paddy field](https://www.pexels.com/photo/a-farmer-in-a-paddy-field-7415327/) · [Mangoes](https://www.pexels.com/photo/fresh-green-mangoes-hanging-from-a-tree-branch-37469751/) · [Garden](https://www.pexels.com/photo/close-up-of-cauliflower-and-cabbage-in-garden-34594516/) · [Greenhouse](https://www.pexels.com/photo/farmers-in-india-27722058/) · [Mushrooms](https://unsplash.com/photos/oyster-mushrooms-growing-on-substrate-block-G1L2uXk1UuY)

Watermelon Calendar 10, Testimonials 1 and Footer 10 informed the responsive date grid, quote cards and navigation columns. UX Pilot’s farmer persona review prompted clearer India time labels and a copyable email request.
