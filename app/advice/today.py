"""Rank locally supported next steps. No provider prose enters a farmer reply."""

import json
from dataclasses import dataclass
from datetime import date, timedelta

import httpx

from app.admin import trace
from app.advice import guide
from app.memory import Plot, Work
from app.scheduler.weather import Outlook


@dataclass(frozen=True)
class Brief:
    text: str
    can_rank: bool = False


def rank(signals: dict, choices: list[str], key: str, model: str) -> str | None:
    """Only a single exact action ID from this plot's candidates is accepted."""
    try:
        response = httpx.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json={
                "model": model,
                "temperature": 0,
                "max_completion_tokens": 512,
                "reasoning_effort": "low",
                "response_format": {
                    "type": "json_schema",
                    "json_schema": {
                        "name": "next_step",
                        "strict": True,
                        "schema": {
                            "type": "object",
                            "properties": {"action": {"type": "string", "enum": choices}},
                            "required": ["action"],
                            "additionalProperties": False,
                        },
                    },
                },
                "messages": [
                    {
                        "role": "system",
                        "content": (
                            "Choose the most useful farm diary next step today. Return JSON only, "
                            'exactly {"action":"one supplied ID"}. Prioritize checking an overdue '
                            "plan or a plan affected by forecast rain. Otherwise weigh following up "
                            "on completed work against a routine water observation. A missing "
                            "forecast is unknown. Never suggest products or treatments."
                        ),
                    },
                    {"role": "user", "content": json.dumps({"facts": signals, "choices": choices})},
                ],
            },
            timeout=6,
        )
        response.raise_for_status()
        result = json.loads(response.json()["choices"][0]["message"]["content"])
        if isinstance(result, dict) and list(result) == ["action"] and result["action"] in choices:
            return result["action"]
    except (httpx.HTTPError, ValueError, KeyError, TypeError, IndexError):
        pass
    trace.flag("AI ranking unavailable")
    return None


def recommend(
    plot: Plot,
    records: list[Work],
    today: date,
    rain: Outlook | None,
    t,
    *,
    key: str = "",
    model: str = "",
) -> Brief:
    heading = f"{plot.name} · {plot.crop} · {today.isoformat()}"
    passage = next(
        (p for p in guide.GUIDE if guide.normalized(plot.crop) in map(guide.normalized, p.crops)),
        None,
    )
    if not plot.sowing_date or plot.sowing_date > today.isoformat() or not passage:
        return Brief(
            heading
            + "\n"
            + t(
                "ধান বা আলুর জমি ও রোপণের তারিখ /diary থেকে যাচাই করুন। অন্য ফসলের জন্য আজ কৃষি বিজ্ঞান কেন্দ্রে যোগাযোগ করুন।",
                "Check the rice or potato crop and planting date in /diary. For other crops, contact your local KVK today.",
            )
        )
    tomorrow = today + timedelta(days=1)
    if rain and rain.day != tomorrow:
        rain = None
    season = [w for w in records if w.plot_id == plot.plot_id and w.day >= plot.sowing_date]
    outcome = max(
        (w for w in season if w.outcome and w.reported_on <= today.isoformat()),
        key=lambda w: w.reported_on,
        default=None,
    )
    if outcome and outcome.outcome == "worse":
        return Brief(
            "\n".join(
                [
                    heading,
                    guide.line(outcome, t),
                    t(
                        "অবস্থা খারাপ হয়েছে। আজই স্থানীয় কৃষি দপ্তর বা কৃষি বিজ্ঞান কেন্দ্রে যোগাযোগ করুন।",
                        "You reported worsening conditions. Contact your local agriculture office or KVK today.",
                    ),
                ]
            )
        )
    done = max(
        (w for w in season if w.done and w.day <= today.isoformat()),
        key=lambda w: w.day,
        default=None,
    )
    plan = min(
        (w for w in season if not w.done and w.day <= tomorrow.isoformat()),
        key=lambda w: w.day,
        default=None,
    )

    steps = {}
    if outcome and outcome.outcome == "same" and outcome.previous_outcome == "same":
        return Brief(
            "\n".join(
                [
                    heading,
                    guide.line(outcome, t),
                    t(
                        "দুবারই পরিবর্তন দেখেননি। আজ স্থানীয় কৃষি দপ্তর বা কৃষি বিজ্ঞান কেন্দ্রে এই দুটি রিপোর্ট দেখান।",
                        "You reported no change twice. Share both observations with your local agriculture office or KVK today.",
                    ),
                ]
            )
        )
    if outcome and outcome.outcome == "same" and outcome == done:
        steps["recheck_unchanged"] = t(
            "আগে পরিবর্তন দেখেননি। আজ একই জায়গায় আবার দেখে আগের অবস্থার সঙ্গে মিলিয়ে নিন।",
            "You saw no change. Compare the same spot today with your earlier observation.",
        )
    if plan:
        if plan.outcome == "notyet":
            steps["check_unfinished_plan"] = t(
                "কাজটি বাকি ছিল। শেষ হয়ে থাকলে আজ /history থেকে নিশ্চিত করুন।",
                "You reported this task unfinished. If it is now done, confirm it in /history today.",
            )
        elif plan.day < today.isoformat():
            steps["check_overdue_plan"] = t(
                "আজ /history খুলে দেখুন নির্ধারিত কাজটি শেষ হয়েছে কি না।",
                "Check /history today and confirm whether the overdue task was completed.",
            )
        elif plan.day == today.isoformat():
            steps["review_today_plan"] = t(
                "আজকের কাজটি /history থেকে দেখে নিন।", "Review today’s pending task in /history."
            )
        elif rain and rain.wet:
            steps["review_rain_plan"] = t(
                "বৃষ্টির সম্ভাবনা আছে। আজ সন্ধ্যায় /history থেকে আগামীকালের পরিকল্পনা দেখে নিন।",
                "Rain is possible. Review tomorrow’s planned work in /history this evening.",
            )
        else:
            steps["review_tomorrow_plan"] = t(
                "আজ সন্ধ্যায় /history থেকে আগামীকালের কাজ দেখে নিন।",
                "Review tomorrow’s task in /history this evening.",
            )
    if done and not done.outcome and done.day < today.isoformat():
        steps["check_recent_result"] = t(
            "শেষ কাজটির পর কী বদলেছে আজ জমিতে দেখে নিন।",
            "Check the field today for changes since your last completed task.",
        )
    steps["observe_water"] = t(passage.bn, passage.en)

    selected = None
    if key and len(steps) > 1:
        facts = {
            "crop": next(c for c in passage.crops if c.isascii()),
            "days_since_planting": (today - date.fromisoformat(plot.sowing_date)).days,
            "days_until_plan": (date.fromisoformat(plan.day) - today).days if plan else None,
            "days_since_work": (today - date.fromisoformat(done.day)).days if done else None,
            "tomorrow": {"peak_percent": rain.chance, "mm": rain.mm} if rain else None,
        }
        with trace.stage("Groq action ranking"):
            selected = rank(facts, list(steps), key, model)
    action = selected or next(iter(steps))
    lines = [heading, t("রোপণ", "Planted") + " · " + plot.sowing_date]
    if done:
        lines.append(guide.line(done, t))
    if plan:
        lines.append(guide.line(plan, t))
    if rain:
        trace.source("https://open-meteo.com/")
        lines.append(
            t("আগামীকাল · ঘণ্টাভিত্তিক সর্বোচ্চ বৃষ্টির সম্ভাবনা", "Tomorrow · Peak hourly rain chance")
            + f" {rain.chance}% · {rain.mm:g} mm · https://open-meteo.com/"
        )
    else:
        lines.append(t("পূর্বাভাস পাওয়া যায়নি। /weather দেখুন।", "No forecast available. Check /weather."))
    if action == "observe_water":
        trace.source(passage.url)
        lines.append(f"{passage.publisher} · {passage.url}")
    if selected:
        lines.append(t("AI বেছে নিয়েছে", "AI selection"))
    elif key and len(steps) > 1:
        lines.append(
            t("AI পাওয়া যায়নি। খাতা অনুযায়ী পরামর্শ", "AI unavailable. Showing the diary recommendation.")
        )
    else:
        lines.append(t("আজকের পরামর্শ", "Today’s next step"))
    lines.append(steps[action])
    return Brief("\n".join(lines), len(steps) > 1 and not key)
