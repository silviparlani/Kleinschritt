# Unit 1 integration and Gemini checks

29 November 2026 · Local implementation and limited live evaluation

## What now works

The first-unit specification compiles into the curriculum record format. Its 18 block templates and 49 sample exercises are included in a versioned local bundle. The bundle retains the appointment-unit seed, giving 61 exercise blueprints in total. It contains 120 targets, 8 skill objectives, 40 outlined units and 28 source records. All 19 first-unit topics now link to targets.

This is a local draft integration, not a Firestore import, released curriculum or running PWA. The original authoring files are preserved. Generated files are in [work/compiled](../work/compiled/Checklist.md); rebuild them with `python3 -m tools.compile_unit`.

Letters, digits, nouns, pronoun uses, verb/person forms and sound targets have separate stable identities. Existing communication and noun IDs are reused where the meaning is the same. The earlier broad `present-ich` target remains for history, but its evidence is never copied to individual verb forms. Untested items remain untested.

The learner-facing serializer excludes answer keys, grading rubrics and listening scripts. Speaking reveals one tutor prompt at a time. Fixed-answer grading keeps leading zeros and email punctuation, distinguishes blank answers from errors, and grades checkpoint slots independently. A misspelled sequence does not automatically fail every letter when the error cannot be attributed confidently.

The coverage report still exposes missing item exercises, checkpoints and substantive task variants. A reference bank or an exercise-family label does not establish full teaching or assessment coverage. No level is marked complete or publishable.

## Live Gemini result

The configured API key successfully listed models. Google listed `gemini-2.5-flash-lite` but rejected generation with HTTP 404 because it is unavailable to new users. Its error recommended `gemini-3.5-flash-lite`, which successfully processed our tests.

Google lists standard text input/output for the replacement model as free on its free tier. This does not verify the account's billing tier, remaining quota or a complete session's cost. No billing settings were changed. [Google pricing](https://aistudio.google.com/docs/pricing#gemini-3.5-flash-lite)

| Test response | Expected and observed judgment |
| --- | --- |
| Mein Name ist Tara. | Name communicated correctly; conjugating heißen was not observed. |
| Ich heißen Tara. | Name communicated correctly; verb form incorrect. |

Both initial cases passed the structured rubric checks. We then revised the feedback instruction and repeated the same two cases; the judgments still passed.

| Successful test run | Requests | Input tokens | Output tokens | Total tokens | Response times |
| --- | ---: | ---: | ---: | ---: | --- |
| Initial | 2 | 1,164 | 285 | 1,449 | 1.60 s / 1.47 s |
| Revised feedback instruction | 2 | 1,280 | 293 | 1,573 | 3.11 s / 1.35 s |
| Combined | 4 | 2,444 | 578 | 3,022 | Small writing requests only |

These totals cover successful generation responses. Earlier connection attempts and two HTTP 404 generation requests produced no token-usage report; they are not evidence of measured zero usage. Model-list/metadata reads are separate. This is not a per-lesson or daily cost estimate.

## Finding: correct scores can still produce unhelpful feedback

The model credited “Mein Name ist Tara” correctly but suggested that the task had required “Ich heiße.” The learner-facing prompt had not required that form. An explicit prompt revision did not reliably fix this.

The application now uses a fixed success message when all observations are correct or unobserved and at least one is correct: “Your answer works. Nicely done.” Unobserved forms retain their unobserved status. This prevents an unnecessary correction without another model request. The rule was tested against the saved live responses; the final report explicitly records local postprocessing, not a further live test. Other feedback still needs broader evaluation.

Reports: [initial live results](../work/gemini-writing-probe-initial.json), [revised-prompt provider results](../work/gemini-writing-probe-feedback-revision.json), [results with application feedback policy](../work/gemini-writing-probe-live.json).

## Validation and remaining gates

63 local tests pass. They cover stable identities, preservation of authoring inputs, private/public lesson boundaries, scoped grading, rejecting model-supplied progress, deterministic export, provider errors, truncated output and a dry run that makes no API calls. Network access and Python's trusted certificate configuration were resolved without disabling TLS verification.

Still required:

- Broader grading evaluation: remaining cases, varied natural answers, prompt injection, independent language review and repeated reliability checks. Two writing cases do not calibrate a language tutor.
- Actual project quotas and billing-tier verification. The available browser tool could not access the user's AI Studio tab, so account dashboard values were not read.
- Generated listening audio, real audio-input grading and measured usage for complete blocks.
- iPhone microphone permission, recording, interruption, playback/replay, Blob cleanup and PWA checks. None has been tested on a device.
- Additional item variants and independent curriculum review; Firestore import and the app interface/server remain to be implemented.

## Reproducing the checks

Run from the project folder:

```sh
python3 -m tools.compile_unit
python3 -m tools.gemini_probe
python3 -m unittest discover -s tests -v
```

The default probe is offline. To make up to two real writing requests, set `GEMINI_API_KEY` and `GEMINI_MODEL` in the local `.env.local` file, verify the project's free-tier status, then run:

```sh
python3 -m tools.gemini_probe --live
```

The probe has a 45-second request timeout, a 2,048 output-token cap per response, no automatic retries and no model fallback. It stops after the first provider error, invalid assessment or unexpected judgment. Its latest-result file is overwritten on an explicit rerun; preserve prior results before comparisons. Secret values are excluded from reports. The test runner neither saves learner progress nor sends personal learner answers.

The adapter uses Google's documented [generateContent endpoint](https://ai.google.dev/api/generate-content). It is a feasibility helper; authenticated server routes, production quotas and persistence are separate implementation work.


## Reading integration — 30 November 2026

Reading now has a generated passage phase, followed by Practice and five questions. The configured Gemini model was called four times during implementation and diagnosis. Early outputs were too short or mismatched the requested question scope. The final diagnostic response is a 98-word original passage with five evidence records. That actual response was reused locally after updating the validator and server-authored question wording, avoiding another provider call. Residence requires an explicit living statement; language questions ask only the qualifier present in the evidence; pronoun questions cite the relevant excerpt rather than referring incorrectly to the last sentence. This narrows observed failures, but does not establish general semantic accuracy or quota sustainability.

New sessions make one bounded generation request; Practice, answer checks, refresh and resume make none. Exact phrase matches are accepted; unmatched paraphrases are uncertain. There are no automatic model retries. The backend has 29 passing tests (92 including the existing curriculum suite), including passage-first delivery, privacy, idempotency, refresh/resume, five answers, Continue, expiry, failure preservation, concurrent generation and question-scope checks. Internet excerpt retrieval, independent generated-content review and complete adaptive difficulty remain pending.

Browser verification: the saved generated passage opens before any questions, displays Practice beneath the text, and survives reload. Learn and Progress appear in the bottom bar. Screenshot: kleinschritt-reading-passage.jpg. The Google structured-output contract was checked against https://aistudio.google.com/docs/structured-output; app validation remains necessary for semantic correctness.


## Saved introductions and tutor — 30 November 2026

Verified through the local browser with two real Gemini calls: one generated the Greetings introduction, and one answered a contextual question about Hallo versus Guten Tag. The introduction contains usage, examples with translations and explanations, and key notes. Reloading the page reused the saved lesson, and reopening Any questions? restored the saved exchange without another provider call. No learner completion or mastery was fabricated for this browser check.

47 backend tests and 63 curriculum tests pass, plus the frontend production build. New tests cover all topic entries, generation across A1/A2/B1, permanent lesson reuse after restart and elapsed time, explicit/idempotent introduction completion, no assessment credit for viewing/tutoring, bounded chat expiry, generation failures and request concurrency. Tests use isolated temporary databases. Content quality remains model-dependent; these checks establish delivery, persistence and progress boundaries rather than independent pedagogical validation.
