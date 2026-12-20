# ফসল খাতা · Implementation phases

**Status** · Phase 20 adds [low data mode](phase-20-low-data.md) to the Bengali and English diary. [Earlier results and limits](../eval_runs/2026-12-14.md). Phone acceptance and external submission remain open.

This is the build order for the v0.1 demo. It starts with the nature-themed website, then builds the Bengali Telegram diary, its Geniffy memory loop, and the demo tools. See [design.md](../design.md) for the UI spec and [architecture.md](architecture.md) for system boundaries.

## Approval and testing

Start only the phase the project owner explicitly approves. At the end of that phase, provide the working preview or run command, the checks performed and their results, and the manual acceptance steps below. The owner tests the result and approves the next phase in a separate instruction. Fix any failed acceptance checks within the current phase and retest before advancing.

## Starting point

The repository has a Next.js and shadcn scaffold in `web/`, a FastAPI app with `/healthz`, typed settings, and protected admin route stubs in `app/`. The Geniffy memory adapter and the conversation orchestrator are scaffolds. The existing tests cover health, admin access, and basic memory behavior. Phase 1 starts by verifying the installed toolchain and baseline. Keep `app/memory.py` as the Geniffy boundary, use SQLite for operational state, and share one conversation flow across text and voice.

## Phase 1 · Local baseline and public landing page

**Build.** Verify the frontend dependencies and Python environment. Run the existing baseline checks. Replace the scaffold home screen with the Bengali hero in [design.md](../design.md), using the Watermelon layout references, real mustard flower motion, a matching static field, mobile styling, and a labeled example. Use UX Pilot to review the landing layout. The start action takes users to the local example until the Telegram bot is ready. Keep the backend health check available for local verification.

**Test and approve.** Run `npm --prefix web run lint`, `npm --prefix web run build`, and `uv run pytest` from the repository root. Confirm `/healthz` returns `200`. Open the landing page at 320 px, a typical Android width, and desktop. Check Bengali line breaks, keyboard focus, the example link, flower motion, pause and resume, and the static fallback with reduced motion or a failed clip. On a throttled connection, check that the headline and CTA work while the artwork loads. Approve the visual match and mobile behavior before Phase 2.

## Phase 2 · Geniffy and persistent operational state

**Build.** Verify the current Geniffy SDK and operation names, then implement save, briefing, context, search, correction, and space deletion behind `app/memory.py`. Add the first SQLite migration for pseudonymous farmer IDs, consent, and the operational state needed for onboarding. Use a dedicated disposable test space for the provider round trip. Document the required server-side settings using `.env.example` placeholders.

**Test and approve.** Save a dated synthetic plot fact, restart the app, and retrieve it with a related cue. Confirm that a second farmer cannot retrieve it. Correct the fact, verify the update after any provider indexing delay, and erase the disposable space. Check that a retry after a failed write avoids duplicate notes and that a provider outage produces an explicit error. Record evidence from the live Geniffy round trip alongside deterministic local tests.

**Verification.** The live test passed with a fresh synthetic farmer space. It reused the source on a repeated confirmation, retrieved the fact with fresh clients, verified that a second farmer could not retrieve it, corrected it, and confirmed that search returned no memories after deletion. The local suite also checks recovery from a lost save response and explicit errors during a provider outage.

## Phase 3 · Telegram onboarding and diary controls in Bengali

**Build.** Wire the Telegram bot to the shared orchestrator with text and buttons. Implement consent, plot setup with read-back, **আমার খাতা**, correction, and two-step deletion. Save only confirmed plot facts. Connect the website start action to the verified bot and include help for visitors who need Telegram setup.

**Test and approve.** Open the bot from the landing page on a phone. Decline consent and verify that no plot fact or Geniffy space is created. Start again, accept, confirm a paddy plot, and find it later in the diary. Correct the plot and replay a confirmation to check duplicate handling. Delete a disposable farmer and verify that the Geniffy space and related operational data are erased and the bot returns to the welcome flow.

**Verification.** A synthetic Bengali onboarding run passed against live Geniffy. It checked consent, read-back, repeated confirmation, correction, and deletion with a safe retry. The Telegram adapter passed a synthetic update test for private messages and buttons. Telegram verified `@FosholKhatabot`, and both landing page languages link to it. The owner can now verify the conversation on a phone.

## Phase 4 · Plot-aware advice and action logging

**Demo scope.** The bilingual bot uses curated water checks and exact plot-scoped Geniffy records. A guided question button works alongside supported text questions. Wider model-based advice and expert review remain outside this demo. Work entries use explicit status, date and confirmation. A completion references the original plan so the history can resolve it without rewriting the original record.

**Build.** Curate a cited knowledge base for paddy and potato in the demo region. Retrieve relevant source material and the farmer’s plot history before generating a reply. Return one next step and when to do it, or escalate when the source or plot details are insufficient. Treat a plan to act and a report of completed work as distinct statements. Save only what the farmer confirms.

**Test and approve.** Ask the same Bengali question for two synthetic plots and confirm that the answer uses the correct history and a relevant source. Exercise a missing-source case, an ambiguous plot, and a request for a dosage absent from the sources. Verify that skipping confirmation creates no action and confirming once produces one dated entry. Confirm that asking whether a planned action happened leaves its status open until the farmer reports it.

## Phase 5 · Bengali voice notes and replies

**Build.** Add speech-to-text, normalization with the existing Bengali farm glossary, and short Bengali text-to-speech replies. Route the transcript through the same conversation flow. Read back uncertain crop, plot, date, or action details before saving. Clean up temporary audio, keep the text fallback available, and add a short tap-to-play sample to the landing page once an approved Bengali voice is available.

**Test and approve.** Use consented or synthetic clips to complete onboarding and an advice turn by voice. Check a noisy clip, low confidence, speech-provider failure, and text fallback. Verify that audio is cleaned up after both success and failure. Check the v0.1 targets of up to 25 seconds and 50 KB for a reply audio file, plus a caption of up to two lines.

## Phase 6 · Follow-ups and outcome memory

**Implemented.** Opt in through `/reminders`. The single Telegram worker checks SQLite every minute. Jobs use the confirmed work ID and plot ID to retrieve the exact record from Geniffy. An answer changes the record only after confirmation. A worsening report directs the farmer to local support. The scheduler stores encrypted destinations until closure or cancellation. [Operations and failure handling](delivery.md)

**Build.** Schedule a follow-up from a confirmed action. On return, recall the action, ask whether it happened and what changed, then record the farmer’s outcome. Persist delivery state across restarts. Apply quiet hours, a single unanswered reminder, and cancellation when a farmer deletes their diary.

**Test and approve.** Confirm an action, restart the service, and advance the test clock to the due time. Check that one message arrives with the correct date and plot. Replay the job and check duplicate protection. Exercise the no-reply path, quiet hours, and deletion before delivery. Return in a new session and verify that the recorded outcome informs the next turn.

## Phase 7 · Simulated cyclone and damage flow

**Implemented.** The bilingual Gosaba practice exercise runs through `/drill`.
Private practice is self-initiated. Hosted injection requires a protected demo API
and one-time enrollment. A single simulated event anchors the 48-hour follow-up
and the report date. Exercise messages stay in text so the simulation label
and sources remain visible. No live warning feed is connected.

**Build.** Inject an explicitly simulated alert for the demo region, provide a plot-aware next step from appropriate source material, and follow up after the event to record a dated, farmer-confirmed damage report by plot.

**Test and approve.** Inject the same alert twice and verify one delivery per eligible test farmer. Check a farmer outside the targeted region. Record damage for one plot and verify that the correct plot and date appear in the diary. Check that every alert surface identifies the simulation.

## Phase 8 · Inspector and demo controls

**Build.** Wire the existing protected FastAPI endpoints into a Next.js inspector. Show the selected test farmer’s memory timeline, search, briefing, and turn trace with source references and stage timings. Add scoped demo controls for reset, due follow-up, and simulated alert. Use the server-side admin boundary so the credential stays out of browser code.

**Test and approve.** Verify that unauthorized requests fail and that demo routes are disabled outside demo mode. Walk through the inspector with two synthetic farmers to verify that selecting one shows only that farmer’s data. Confirm that the forced follow-up and simulated alert call the implemented flows and that reset targets the intended disposable farmer.

## Phase 9 · End-to-end validation and demo package

**Build.** Run the golden Bengali utterance and advice sets and fix failures. Rehearse the landing-to-Telegram journey and the save → return → retrieve → continue sequence with a fresh test farmer. Finish the local setup instructions and prepare the Buildathon demo materials. Document any seeded history or compressed demo time in the walkthrough.

**Test and approve.** Run frontend lint and build, backend lint and tests, and the golden evaluation. Check the documented targets of at least 24 of 30 correctly understood Bengali test utterances and a voice-reply p90 of 20 seconds or less on demo hardware. Rehearse consent, restart and recall, correction, deletion, simulated alert and damage, and the inspector on the demo device. Use the detailed [test cases](testing-and-eval.md) for final acceptance.

## Phases 10–15 · Proactive Telegram features

The worker supports plot rain forecasts, optional repeat check-ins, a ranked next step, one-time AI review, West Bengal district notices and mandi price targets. See the [command guide](../README.md#try-a-sample-diary) for data sources, opt-ins and cancellation.

## Phase 16 · Interactive demonstration and release checks

Try all three outcomes in Bengali and English. Check that the selection can be changed or cleared without writing a diary entry. Run backend lint, formatting, tests, disposable Geniffy checks, speech checks, frontend lint and the production build. Verify the hosted sample after rollout. Keep phone acceptance separate from automated results.

## Phase 17 · Treatment memory and follow-ups

Record a dated symptom on the selected plot. Add a farmer-reported treatment immediately or later through `/history`. Confirm a review date, then check recall, response confirmation and the timed next step. See the [Bengali rehearsal and test guide](phase-17-treatment.md).

## Phase 18 · Session briefings and plot corrections

Check that consent comes before retrieval. Confirm a crop or sowing date change in `/diary`, then verify that earlier work stays visible in `/history` and stops affecting advice and reminders. Inspect the demo trace and repeat after a restart. See the [Phase 18 test guide](phase-18-memory.md).

## Phase 19 · One timed next step

After a diary action, check the final line for one action and a time. Confirm that a long entry still gives a short Bengali voice response, and that the full entry remains readable if audio fails. Use the [Phase 19 test guide](phase-19-next-step.md).

## Phase 20 · Low data mode

Check compact daily advice, optional audio and the full details button in Telegram. Verify that switching modes preserves a pending confirmation and that expanding advice never triggers an AI review. Follow the [low data test guide](phase-20-low-data.md).
