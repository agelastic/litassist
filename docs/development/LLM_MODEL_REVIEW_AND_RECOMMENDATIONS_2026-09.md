# LitAssist LLM model review and replacement recommendations (September 2026)

Last updated: 25/09/2026

| Field | Value |
|---|---|
| Review as-at date | 25/09/2026 |
| Config reviewed | `litassist/llm/model_configs.yaml` (last updated 13/06/2026), `litassist/llm/model_capabilities.yaml` (regenerated 10/06/2026) |
| Dispatch code reviewed | `litassist/llm/model_profiles.py`, `litassist/llm/parameter_handler.py`, `litassist/llm/client.py`, `litassist/cli.py` |
| Prior reviews superseded | `LitAssist_Model_Replacement_Recommendations_2026-04-21.md` (substance as at 27/06/2026), `docs/development/LLM_USE_REVIEW_AND_MODEL_RECOMMENDATIONS_2026-02.md` |
| Status | Recommendations only. No model identifier in the repository was changed by this review (CLAUDE.md: model identifiers change only on explicit instruction). |

---

## 1. Executive summary

**One change is forced.** `openai/o3-pro` carries five roles (`draft`, `counselnotes`,
`barbrief`, `strategy-analysis`, `brainstorm-analysis`). OpenAI notified deprecation on
11/06/2026 and removes `o3-pro-2025-06-10` from the API on **11/12/2026**. OpenAI's named
replacement is `gpt-5.6-sol` with `reasoning.mode: pro`; the better replacement today is
the newer and cheaper GPT-6 Sol line (`openai/gpt-6-sol`, `openai/gpt-6-sol-pro`) at
USD 2 / 10 per million tokens against o3-pro's USD 20 / 80. o3-pro is also the only
BYOK-only model in the stack; retiring it removes that dependency.

**Every other incumbent has a same-family successor that is cheaper per token and
scores higher on the legal benchmarks that exist.** Sonnet 4.6 -> Sonnet 5 (14 roles),
Opus 4.7 -> Opus 5.5 (3 roles), GPT-5.5 -> GPT-6 Sol (8 roles), Gemini 3.5 Flash ->
Gemini 3.8 Flash (4 roles). None of these is forced: Sonnet 4.6 retires no sooner than
17/02/2027, Opus 4.7 no sooner than 16/04/2027, and Gemini 3.5 Flash and GPT-5.5 have no
announced shutdown. Grok 4.3 (`brainstorm-unorthodox`) should stay until Grok 4.7 passes
the existing refusal harness.

**Two properties of the new generation change how LitAssist must call them.**
(1) Every Anthropic model from Opus 4.7 onward, every GPT-6 model, and Sonnet 5 reject
`temperature` / `top_p` with HTTP 400; the "Anthropic honours sampling" rationale behind
`extractfacts` no longer holds and determinism must come from prompting plus effort.
(2) The repository's family dispatch (`MODEL_PATTERNS`) has no entry for the Claude 5 or
GPT-6 families, so a bare YAML swap would send sampling parameters to models that reject
them and, for GPT-6, drop the `reasoning` object entirely. Section 7 lists the code
prerequisites; none is large.

**Recommended target line-up** (details and alternatives in Section 5):

| Family of roles | Now | Recommended | Class |
|---|---|---|---|
| Drafting and analysis (5 roles) | o3-pro | GPT-6 Sol (drafting), GPT-6 Sol Pro (analysis) | FORCED by 11/12/2026 |
| Workhorse legal reasoning (14 roles) | Sonnet 4.6 | Sonnet 5 | SWAP after smoke eval |
| Strategic reasoning and soundness (3 roles) | Opus 4.7 | Opus 5.5 at effort `high` | SWAP after effort sweep |
| Verification and CoVe answers (8 roles) | GPT-5.5 | GPT-6 Sol (judge-eval last) | SWAP, judge kept until baselines are regenerated |
| Lookup and merge (4 roles) | Gemini 3.5 Flash | Gemini 3.8 Flash | SWAP |
| Unorthodox brainstorm (1 role) | Grok 4.3 | Grok 4.3 | KEEP; TRIAL Grok 4.7 |

Estimated LLM cost per typical matter falls by roughly half, driven almost entirely by
the o3-pro roles (Section 6). The saving is contingent on the evaluation gates in
Section 8; the incumbents win ties.

---

## 2. What this review could and could not verify

Network egress from the review session was blocked for `openrouter.ai`, `openai.com`,
`developers.openai.com`, `ai.google.dev`, `docs.x.ai`, `vals.ai`, `harvey.ai` and
most secondary sites. Consequences:

- **Anthropic facts are primary-source** (`platform.claude.com` model pages, deprecation
  table, migration guides, effort guide, prompting guide).
- **OpenAI, Google and xAI facts are from search-engine summaries of vendor and
  aggregator pages**, cross-checked across at least two sources each. Prices and dates
  are quoted as found; treat them as reliable to the first significant figure and
  confirm on the vendor page before committing budget.
- **OpenRouter model ids were not fetched.** Ids below follow OpenRouter's naming
  convention and were seen in search results for OpenRouter pages
  (`openai/gpt-6-astra`, `openai/gpt-6-sol`, `openai/gpt-6-sol-pro`,
  `openai/gpt-6-luna`, `openai/gpt-5.6-sol`, `anthropic/claude-opus-5.5`,
  `anthropic/claude-sonnet-5`, `anthropic/claude-fable-5.1`,
  `google/gemini-3.6-flash`, `x-ai/grok-4.7`). `google/gemini-3.8-flash` follows the
  pattern but was not seen. **`litassist refresh` is the verification step for every
  id, price, context window and `supported_parameters` list in this document** and must
  run before any swap (the offline tests then enforce sampling compatibility).
- **No legal benchmark measures Australian law.** Every score cited is US-jurisdiction
  (see Section 4.3). The repository's own P-JUDGE harness is the only Australian
  signal and it has four cases.

---

## 3. Current inventory: models, roles and the function each role demands

Source: `model_configs.yaml`. "Demands" is the property that decides model fit for that
role, derived from the config comments, prompts and verification docs.

| Role | Model | Key params | What the role demands |
|---|---|---|---|
| `extractfacts` | Sonnet 4.6 | t=0, top_p 0.15, effort high, enforce_citations | Determinism, faithfulness to source, 10-heading structure, AU citation fidelity. Verified by default downstream. |
| `updatefacts` | Gemini 3.5 Flash | t=0.2, effort low | Mechanical merge of pre-verified text; cheapest model; 1M window for several files. |
| `strategy` | Opus 4.7 | t=0.7, effort max, verbosity medium | Deep strategic reasoning, completeness, probability estimates, AU forum awareness. Verified by default. |
| `strategy-analysis` | o3-pro | effort max | Ranking and selection over candidate strategies; short output; reasoning depth. |
| `brainstorm-orthodox` | Sonnet 4.6 | t=0.7, effort medium | Creative but doctrinally grounded options. |
| `brainstorm-unorthodox` | Grok 4.3 | t=0.8, min_p, rep. penalty | Divergent creativity, low refusal rate on disciplinary/complaint framings (measured: Grok 4.20 refused 2/3, Grok 4.3 15 strategies 3/3). Auto-verified. |
| `brainstorm-analysis` | o3-pro | effort high | Plausibility analysis of generated strategies. |
| `draft` | o3-pro | effort high, verbosity high | Long, citation-rich AU court documents; AGLC; completeness; low hallucination. Verified by default. |
| `digest-summary` | Sonnet 4.6 | t=0.2, effort medium | Faithful condensation; high volume (mass document processing). |
| `digest-issues` | Sonnet 4.6 | t=0.5, effort high | Issue-spotting with AU legal concepts; high volume. |
| `lookup`, `lookup-irac`, `lookup-broad` | Gemini 3.5 Flash | t=0/0.2/0.4, effort low, verbosity low | Synthesis over concatenated full-text judgements (up to 200,000 chars per chunk); grounding; long context; the most citation-heavy command. Not verified. |
| `verification`, `verification-heavy` | GPT-5.5 | t=0.2, effort medium/max | Error detection against sources; false-negative rate is the liability metric. |
| `verify-reasoning` | Sonnet 4.6 | effort high | Reasoning-chain review. |
| `verify-reasoning-heavy` | GPT-5.5 | effort max | As above, high stakes. |
| `verify-soundness` | Opus 4.7 | effort high, verbosity high | Legal soundness review with fetched citation context. |
| `verify-soundness-heavy` | GPT-5.5 | effort max, verbosity high | As above, high stakes. |
| `judge-eval` | GPT-5.5 | t=0, effort max | P-JUDGE scorer; the baseline is calibrated to this judge. |
| `counselnotes` | o3-pro | effort high | Strategic advocate analysis over arbitrary files. |
| `barbrief` | o3-pro | effort high, verbosity high | Very long structured brief; completeness. |
| `caseplan` | Opus 4.7 | t=0.7 (no effort set) | Litigation roadmap; cost/time estimates. |
| `caseplan-assessment` | Sonnet 4.6 | t=0.7 | Rapid scoping. |
| `cove`, `cove-questions`, `cove-verify`, `cove-final` | Sonnet 4.6 | mixed | Chain-of-Verification stages; consistency across the chain matters. |
| `cove-answers`, `cove-answers-heavy` | GPT-5.5 | effort high/max | Independent answering without the document (a different vendor from the questioner by design). |
| `faithfulness-claims`, `faithfulness-addendum` | Sonnet 4.6 | effort low/medium | Atomic claim enumeration; corrective drafting. |
| `faithfulness-align` | GPT-5.5 | effort high | Span-level grounding of each claim in the sources. |

Provider mix today: Anthropic 17 roles, OpenAI 13, Google 4, xAI 1. Verification of
Anthropic-generated content is cross-vendor (GPT-5.5); verification of o3-pro-generated
drafts is same-vendor.

---

## 4. Provider landscape as at 25/09/2026

### 4.1 Model line-up relevant to LitAssist

Prices are USD per million input / output tokens at list rates. "Sampling" means
whether non-default `temperature` / `top_p` are accepted.

**Anthropic** (primary source: platform.claude.com, 25/09/2026)

| Model | Price | Context / max output | Effort tiers | Sampling | Knowledge cutoff | Retirement |
|---|---|---|---|---|---|---|
| Claude Fable 5.1 | 10 / 50 (cache read 0.25) | 1M / 128K | low..max, default high | Rejected | Jun 2026 | Not before 01/09/2027 |
| Claude Opus 5.5 (released 22/09/2026) | 4 / 20 (cache read 0.20) | 1M / 128K | low..max, default **medium** | Rejected | Jun 2026 | Not before 22/09/2027 |
| Claude Opus 5 | 5 / 25 | 1M / 128K | low..max, default high | Rejected | -- | Not before 24/07/2027 |
| Claude Opus 4.8 | 5 / 25 | 1M / 128K | low..max | Rejected | -- | Not before 28/05/2027 |
| Claude Opus 4.7 (in use) | 5 / 25 | 1M / 128K | low..max | Rejected | -- | Not before 16/04/2027 |
| Claude Sonnet 5 (released 30/06/2026) | 2 / 10 | 1M / 128K | low..max, default high | **Rejected (new for Sonnet)** | Jan 2026 | Not before 30/06/2027 |
| Claude Sonnet 4.6 (in use) | 3 / 15 | 1M / 128K | low..max | Honoured | -- | Not before 17/02/2027 |

Notes: Sonnet 5 uses a new tokenizer producing approximately 30% more tokens than
Sonnet 4.6 for the same text, so its effective price on equal text is about 2.60 / 13
against 3 / 15 (a 13% saving, not 33%). Opus 5.5 shares the Opus 4.7 tokenizer, so its
20% price cut is real against Opus 4.7. Opus 5.5 "tends to think more per turn" at a
given effort level than Opus 5, most of all at `xhigh` and `max`; Anthropic's own
measurement is that Opus 5.5 at `medium` matches or exceeds Opus 5 at `high`. Opus 5.5,
Sonnet 5 and Fable 5.1 run safety classifiers (cyber, biology, and a
`reasoning_extraction` category for prompts that push the model to reproduce its
internal reasoning). Anthropic announced Sonnet 5.5 and Haiku 5.5 "in the coming weeks"
on 22/09/2026. OpenRouter's reasoning object accepts `low`..`max` for Claude, so the
comment in `parameter_handler.py` that OpenRouter has no `max` tier is now stale.

**OpenAI** (secondary sources; vendor site blocked from this session)

| Model | Price | Context / max output | Effort tiers | Sampling | Knowledge cutoff | Status |
|---|---|---|---|---|---|---|
| GPT-6 Astra (GA 04/09/2026) | 10 / 50 (cache 1); requests over 272K input billed 2x input, 1.5x output | 1.05M (922K max input) / 128K | low..max | Rejected | Apr 2026 | Active |
| GPT-6 Sol (22/09/2026) | 2 / 10 | 1.05M / 128K | none..max | Rejected when reasoning is on | -- | Active |
| GPT-6 Sol Pro (22/09/2026) | listed at 2 / 10; same model with `reasoning.mode: pro`, materially more tokens per task | as Sol | -- | Rejected | -- | Active; BYOK status on OpenRouter unverified |
| GPT-6 Luna (22/09/2026) | 0.10 / 0.50 | 1.05M / 128K | none..max | Rejected | -- | Active |
| GPT-5.6 Sol (09/07/2026) | 4 / 20 promotional (launched 5 / 30; cut 21/08/2026, promo through at least 21/11/2026) | 1.05M | none..max, plus `pro` mode | Rejected | -- | Active; OpenAI's named o3-pro replacement |
| GPT-5.5 (in use) | 5 / 30 | 1.05M | none..xhigh | Rejected | -- | Active; no shutdown announced |
| o3-pro (in use) | 20 / 80 | 200K | high (locked) | Rejected | -- | **Deprecated 11/06/2026, API removal 11/12/2026**; BYOK-only on OpenRouter |

Notes: "Astra for Law" (17/09/2026) is GPT-6 Astra plus a US-only legal search index
(230M URLs); OpenAI describes no coverage of Australian, English, Canadian or EU law, so
it is irrelevant to LitAssist except as a signal of where OpenAI is investing.

**Google** (secondary sources)

| Model | Price | Context / max output | Thinking control | Sampling | Status |
|---|---|---|---|---|---|
| Gemini 3.8 Flash (02/09/2026) | 0.75 / 3.75 through 31/12/2026, then 1.50 / 7.50 | 1M / 64K | `thinking_level` minimal/low/medium/high (default medium) | Honoured | Active; built on 3.7 Flash; an independent evaluator reported over three times as many long-running document-workflow tasks completed as 3.7 Flash |
| Gemini 3.6 Flash (21/07/2026) | same schedule as 3.8 | 1,048,576 / 65,536 | as above | Honoured | Active; GDM-MRCR v2 long-context retrieval 91.8% at 128K |
| Gemini 3.5 Flash (in use) | 1.50 / 9 | 1,048,576 / 65,536 | as above | Honoured | Active; no shutdown date on the Gemini API; removed from one Gemini Enterprise region 04/08/2026 |
| Gemini 3.5 Flash-Lite | 0.30 / 2.50 | -- | -- | Honoured | Active |
| Gemini 3.1 Pro | 2 / 12 | 1M | -- | Honoured | Still the only Pro; Gemini 3.5 Pro never shipped; Google says Gemini 4 is coming "as soon as possible" (reported target October 2026) |

**xAI** (secondary sources)

| Model | Price | Context | Effort tiers | Sampling | Status |
|---|---|---|---|---|---|
| Grok 4.7 (21/09/2026; one aggregator lists 12/08/2026) | 2 / 6 under 200K prompt tokens; 4 / 12 above | 500K | low/medium/high (default)/xhigh | Unverified for 4.7 (4.x honoured) | Active; on OpenRouter per xAI's launch list; knowledge cutoff May 2026 |
| Grok 4.6 | 2 / 6 | -- | -- | -- | Active |
| Grok 4.3 (in use) | 1.25 / 2.50 | 1M | -- | Honoured | Active; not in the 15/05/2026 retirement (retired slugs now redirect to grok-4.3); no retirement announced |
| Grok 4.20 | 1.25 / 2.50 | 1M | -- | Honoured | Active |

### 4.2 Legal-domain evidence

Scores are as published or as reported by the vendor that ran them. "Not yet scored"
means no public figure was found for that model on that benchmark as at 25/09/2026.

| Benchmark (what it measures; relevance) | Results |
|---|---|
| **Harvey BigLaw Bench** (rubric, partial credit; US transactional and litigation drafting tasks; closest public proxy for `draft` / `barbrief` / `counselnotes` quality) | Fable 5 93.4; GPT-5.6 Sol 92.7; GPT-5.5 91.7; Sonnet 5 91.3; Opus 4.8 91.1; GPT-5.4 91.0; Opus 4.7 90.9; Opus 4.6 90.2; Sonnet 4.6 87.6. Not yet scored: Opus 5.5, GPT-6 Astra/Sol, Grok 4.7, Gemini 3.x. |
| **Harvey Legal Agent Benchmark, LAB** (1,250 tasks, 24 practice areas, all-pass: one failed criterion fails the task; measures end-to-end reliability, which is what a litigation user experiences) | September 2026 board (13 models): Fable 5 leads at 13.3%. Initial results: Opus 4.7 7.1, Sonnet 4.6 5.4, Opus 4.6 4.2, GPT-5.5 2.1, Gemini 3.5 Flash 0.8. Harvey staff: Opus 5 "inching closer to Fable-level". xAI reports Grok 4.7 at 19.6% (vendor-run, not on the board). Not yet on the board: Opus 5.5, GPT-6. |
| **Vals AI Legal Research Bench** (208 held-out agentic US legal research tasks across eight practice areas; all-pass; LLM-judged; updated 21/09/2026, 63 models; proxy for `lookup` and citation-grounded research) | Muse Spark 1.3 Max, Opus 5 and Fable 5.1 tied at 55.29; Opus 5.5 50.48; GPT-6 Astra 39.42. OpenAI's own run: Astra with web search 38.7, Astra for Law (US index) 54.0. |
| **Vals Index** (general, 65 models) | Opus 5.5 69.69; Fable 5.1 68.83; Opus 5 67.21; GPT-6 Astra 66.61; GPT-6 Sol 62.57 (8th). |
| **HAQQ studies** (a legal-AI vendor; 3,000 graded answers, and a 41-question run on 10/09/2026 at medium effort) | 24% of answers cited or misapplied law that did not support the claim; every model fabricated at least one citation. 41-question run: GPT-6 Astra led legal substance at 17.63/20; composite (with speed) GPT-5.6 Luna Pro 30.93/35, Astra 30.05, Opus 5 28.13. Small sample, vendor-run. |
| **Anthropic knowledge-work claims for Opus 5.5** (vendor) | GDPval-AA v2.1 1846 Elo (Fable 5.1 1735, Opus 5 1708); "much less likely to state an incorrect figure or cite the wrong source"; catches details in large inputs; documents "need less editing". |
| **OpenAI factuality claims for GPT-6 Astra** (vendor) | Internal hallucination benchmark 12.2% -> 4.2%; AA-Omniscience hallucination rate 92% -> 51% at max effort; HealthBench Professional (length-adjusted) Astra 63.4, Sol 60.5, Fable 5 60.9, Fable 5.1 56.6. |

### 4.3 Hallucination, grounding and detection evidence

- **Vectara HHEM leaderboard** (summarisation faithfulness): Sonnet 4.6 10.6%, GPT-5.2
  high 10.8%, Opus 4.6 12.2%. None of the June-September 2026 flagships is listed; the
  board now lags launches by more than three months. Useful only as a floor.
- **AA-Omniscience** (closed-book knowledge and hallucination): Opus 5 index 37 with 61%
  accuracy (August 2026 snapshot). Earlier snapshots put Grok 4.20 at the lowest
  hallucination rate (22%), which is consistent with the repo's choice of Grok for the
  auto-verified unorthodox role.
- **"Who Checks the Citations? Benchmarking Legal Hallucination Detection"** (Liu,
  Stammbach, Henderson, 2026; 1,300 brief excerpts with injected errors): the best
  detector reached 68.8% F1; GPT-5 in an agentic setting reached 84.4% recall at 55.0%
  F1 over 15.3 steps per excerpt; content misrepresentation (a real case cited for a
  proposition it does not support) was the hardest class for every system. Relevance:
  verification quality is bounded by retrieval access more than by which frontier model
  verifies, which vindicates LitAssist's source-grounded design (`verify --reference`,
  P-FAITH, CoVe) and means no model swap in the verification family should be expected
  to close the misrepresentation gap on its own.
- **Stanford RegLab** (2025, still the reference point): Westlaw AI-Assisted Research
  hallucinated on roughly one in three queries, Lexis+ AI on more than one in six.

### 4.4 Ecological validity caveat (unchanged from the July review)

All of the above is US-coded. Bar-exam-strong models project US doctrine onto Australian
questions (Fourth and First Amendment leakage, US federalism mapped onto the
Commonwealth/State split, Bluebook rather than AGLC4 register), and models with thin
Australian corpus coverage invent rather than mis-map. Both failure modes are caught
only by an Australian eval. The benchmark ordering above is a prior, not a result.

---

## 5. Per-role recommendations

Decision classes:

- **FORCED**: the incumbent is being retired; the change must land before the date.
- **SWAP**: same-family successor; low behavioural risk; run the smoke eval in Section 8.
- **TRIAL**: cross-family candidate with a real cost or quality case; run the full eval
  before adopting.
- **KEEP**: the incumbent has a measured or structural reason to stay.

Parameter notes assume the code prerequisites in Section 7 are in place. Per the config
file's own rule, parameters are added, never trimmed, when a model is swapped.

| Role | Now | Recommended | Alternative | Class | Reasoning tied to the role's function |
|---|---|---|---|---|---|
| `draft` | o3-pro (20/80) | **GPT-6 Sol**, effort `xhigh`, verbosity high | Opus 5.5, effort `high` | FORCED | Long citation-rich drafting. Same vendor lineage as o3-pro minimises behavioural drift; supports `verbosity`; 128K output; GPT-5.6 Sol scored 92.7 on BigLaw Bench and GPT-6 Sol is its successor. Opus 5.5 is the cross-vendor alternative (writing quality; "documents need less editing") and pairs cross-vendor with a GPT-6 verifier. Choose by the P-JUDGE `draft` case. |
| `barbrief` | o3-pro | **GPT-6 Sol**, effort `xhigh`, verbosity high | Opus 5.5 | FORCED | Very long structured output; completeness. As `draft`. |
| `counselnotes` | o3-pro | **GPT-6 Sol**, effort `high` | Opus 5.5 | FORCED | Strategic analysis over arbitrary files; medium output. |
| `strategy-analysis` | o3-pro, effort max | **GPT-6 Sol Pro**, effort `max` | GPT-6 Astra, effort `high` | FORCED | Short output, deep reasoning: the `pro` mode's extra tokens are contained. Astra (10/50) only if the eval shows headroom. |
| `brainstorm-analysis` | o3-pro, effort high | **GPT-6 Sol Pro**, effort `high` | Opus 5.5 | FORCED | Plausibility ranking; as above. |
| `extractfacts` | Sonnet 4.6, t=0 | **Sonnet 5**, effort `high` | Opus 5.5, effort `medium` | SWAP | Deterministic structured extraction. Sonnet 5 rejects sampling, so determinism now rests on the prompt and `effort`; Anthropic notes temperature 0 "never guaranteed identical outputs" anyway. BigLaw Bench 91.3 vs 87.6. Recount token budgets (new tokenizer). Opus 5.5 is the fallback if the P-JUDGE `extractfacts` faithfulness or citation-grounding score drops: Anthropic's specific claim for it is fewer wrong figures and wrong sources. |
| `updatefacts` | Gemini 3.5 Flash | **Gemini 3.8 Flash**, `thinking_level` low | GPT-6 Luna (0.10/0.50) | SWAP; Luna TRIAL | Mechanical merge; cheapest 1M-window model wins. Gemini keeps sampling and the 1M window; Luna is 7x cheaper again but rejects sampling. |
| `strategy` | Opus 4.7, effort max | **Opus 5.5**, effort `high` | Fable 5.1, effort `high` (heavy tier only) | SWAP | Deep strategic reasoning. Opus 5.5 leads the Vals Index and GDPval; 20% cheaper on the same tokenizer. Do not carry `max` over: Opus 5.5 thinks more per level and Anthropic reserves `max` for frontier problems. Fable 5.1 ties the top of Legal Research Bench but costs 2.5x and is slower. |
| `verify-soundness` | Opus 4.7, effort high | **Opus 5.5**, effort `high` | Fable 5.1 | SWAP | Soundness review with fetched context; the "cite the wrong source" claim is directly on point. |
| `caseplan` | Opus 4.7 (no effort set) | **Opus 5.5**, effort `medium` set explicitly | Sonnet 5 | SWAP | Roadmap generation. Set effort explicitly: the model default changed to `medium`. |
| `brainstorm-orthodox` | Sonnet 4.6, t=0.7 | **Sonnet 5**, effort `medium` | Opus 5.5 | SWAP | Creative but grounded. Creativity can no longer be dialled by temperature; the prompt already asks for divergent options. Sonnet 5 `medium` is comparable to Sonnet 4.6 `high` per Anthropic. |
| `brainstorm-unorthodox` | Grok 4.3, t=0.8 | **Grok 4.3** | Grok 4.7 | KEEP; Grok 4.7 TRIAL | The only role tuned on measured refusal behaviour. Grok 4.3 is not deprecated. Run `test-scripts/test_unorthodox_models.py --models x-ai/grok-4.7 --trials 3` before moving; 4.7 costs 1.6x on input, 2.4x on output, and its 500K window is smaller than 4.3's 1M. |
| `digest-summary` | Sonnet 4.6, t=0.2 | **Sonnet 5**, effort `medium` | Gemini 3.8 Flash | SWAP; Gemini TRIAL | Faithful condensation at volume; the largest input-token consumer after lookup. Gemini 3.8 Flash is 2.7x cheaper on input than Sonnet 5 (until 01/01/2027) and is a defensible cheap path for summaries because citation density is low. |
| `digest-issues` | Sonnet 4.6 | **Sonnet 5**, effort `high` | -- | SWAP | Issue-spotting touches AU legal concepts; stay on the workhorse. |
| `lookup`, `lookup-irac`, `lookup-broad` | Gemini 3.5 Flash | **Gemini 3.8 Flash**, `thinking_level` low | Sonnet 5, effort `low` | SWAP; Sonnet TRIAL | Grounded synthesis over full-text judgements; long context; highest citation density. Same-family successor with improved long-document task completion and lower price until 2027. Gemini 3.5 Flash's 0.8% on Harvey LAB is the strongest argument for trialling Sonnet 5 (2.7x input cost) on the P-JUDGE `lookup` IRAC case. |
| `verification` | GPT-5.5, effort medium | **GPT-6 Sol**, effort `medium` | Opus 5.5 | SWAP | Error detection against sources. OpenAI positions Sol as "approaching Astra-level factual reliability"; 60% cheaper on input, 67% on output. Keep cross-vendor pairing: content generated on GPT-6 should be soundness-checked by Opus 5.5 (already the case via `verify-soundness`). |
| `verification-heavy` | GPT-5.5, effort max | **GPT-6 Sol**, effort `max` | GPT-6 Sol Pro | SWAP | High-stakes; `max` is native on GPT-6. |
| `verify-reasoning` | Sonnet 4.6 | **Sonnet 5**, effort `high` | -- | SWAP | |
| `verify-reasoning-heavy` | GPT-5.5, effort max | **GPT-6 Sol**, effort `max` | -- | SWAP | |
| `verify-soundness-heavy` | GPT-5.5, effort max | **GPT-6 Sol Pro**, effort `max` | GPT-6 Astra | SWAP; Astra TRIAL | The one role where Astra's price (10/50, half of o3-pro) could be justified if the eval shows a false-negative improvement. |
| `judge-eval` | GPT-5.5, effort max | **GPT-5.5** during the migration, then GPT-6 Sol `max` with `--update-baseline` | -- | KEEP, then SWAP | Changing the judge changes the rubric calibration; every before/after comparison in this migration depends on a fixed judge. Migrate it last. |
| `cove`, `cove-questions`, `cove-verify`, `cove-final` | Sonnet 4.6 | **Sonnet 5** (as a set) | -- | SWAP | Keep the chain on one family; effort tiers unchanged. |
| `cove-answers`, `cove-answers-heavy` | GPT-5.5 | **GPT-6 Sol**, effort `high` / `max` | Opus 5.5 | SWAP | Independent answering; different vendor from the questioner by design, which GPT-6 preserves. |
| `caseplan-assessment` | Sonnet 4.6 | **Sonnet 5**, effort `low` | Gemini 3.8 Flash | SWAP | Rapid scoping. |
| `faithfulness-claims` | Sonnet 4.6, effort low | **Sonnet 5**, effort `low` | -- | SWAP | Literal enumeration. |
| `faithfulness-align` | GPT-5.5, effort high | **GPT-6 Sol**, effort `high` | Opus 5.5 | SWAP | Span-level grounding; either candidate's factuality claim applies. |
| `faithfulness-addendum` | Sonnet 4.6 | **Sonnet 5**, effort `medium` | -- | SWAP | |

Resulting provider mix: Anthropic 17 roles (Sonnet 5, Opus 5.5), OpenAI 12 (GPT-6 Sol,
GPT-6 Sol Pro, GPT-5.5 as judge), Google 4 (Gemini 3.8 Flash), xAI 1 (Grok 4.3).

**Heavy tier.** Fable 5.1 (10/50) and GPT-6 Astra (10/50) are not recommended for any
default role. Both are the strongest published models on legal agentic benchmarks
(Fable 5 leads Harvey LAB; Fable 5.1 ties the top of Legal Research Bench; Astra leads
HAQQ's substance score but trails badly on Legal Research Bench at 39.42). Their case is
the `*-heavy` verification roles and `strategy` on high-value matters, and only after
the eval shows headroom over Opus 5.5 / GPT-6 Sol Pro at `max`. The July review's
"verify the Fable model card before paying" flag is now closed: Fable 5.1 is documented
on platform.claude.com with a retirement commitment.

---

## 6. Cost impact

List-price deltas per role family, output tokens dominating for drafting roles:

| Family | Now (in/out) | Recommended (in/out) | Delta |
|---|---|---|---|
| o3-pro roles (5) | 20 / 80 | GPT-6 Sol 2 / 10 (Sol Pro nominally the same, more tokens) | -90% per token; Sol Pro perhaps -70% to -85% per task |
| GPT-5.5 roles (8) | 5 / 30 | GPT-6 Sol 2 / 10 | -60% / -67% |
| Sonnet 4.6 roles (14) | 3 / 15 | Sonnet 5 2 / 10 | -33% per token; about -13% on equal text after the tokenizer change |
| Opus 4.7 roles (3) | 5 / 25 | Opus 5.5 4 / 20 | -20% (same tokenizer); can be eaten by `xhigh`/`max` thinking, so use `high` |
| Gemini 3.5 Flash roles (4) | 1.50 / 9 | Gemini 3.8 Flash 0.75 / 3.75 to 31/12/2026, then 1.50 / 7.50 | -50% / -58% now; 0% / -17% from 01/01/2027 |
| Grok role (1) | 1.25 / 2.50 | unchanged | 0 |

On a typical matter the o3-pro roles (draft, barbrief, counselnotes) are the largest
single line, so the plausible net saving is 45% to 60% of LLM spend at equal token
volumes. Two effects cut the other way: Opus 5.5 and GPT-6 at high effort emit more
reasoning tokens than their predecessors, and Sonnet 5's tokenizer inflates input
counts. The actual per-call `cost` field from OpenRouter (captured since the P-TOK
work) is the number to compare, not list prices.

---

## 7. Repository prerequisites before any swap (verified against the code)

1. **Family dispatch has no Claude 5 or GPT-6 entries** (`litassist/llm/model_profiles.py`).
   `anthropic/claude-sonnet-5`, `anthropic/claude-opus-5.5` and `anthropic/claude-fable-5.1`
   fall through to the generic `anthropic` profile, which forwards `temperature`/`top_p`
   (400 on every Claude 5 model) and caps effort at `high`. `openai/gpt-6-*` and
   `openai/gpt-5.6-*` match `openai_standard`, whose profile omits `reasoning` and
   `verbosity` entirely and forwards sampling. Add, ahead of the general patterns, a
   `claude5` pattern with the Opus 4.7-style no-sampling profile and a `gpt6` pattern
   with the `gpt5.5` profile, plus effort maps in `parameter_handler.convert_thinking_effort`.
   Both families accept `max` natively through OpenRouter; decide whether `max` passes
   through or continues to map to `xhigh` (Anthropic warns `max` can over-think on
   structured-output tasks such as `extractfacts`).
2. **The offline guards only bite after `litassist refresh`.**
   `tests/unit/test_model_config_sampling.py` asserts that no role sends a sampling
   parameter its model does not list in `model_capabilities.yaml`, so the refresh must
   run before pytest, not after. `test_model_config_integrity.py` only fails on the
   `default` family, so it will not notice a Claude 5 id landing in the generic
   `anthropic` family; check `get_model_family()` by hand or add an assertion.
3. **BYOK set** (`litassist/cli.py` `BYOK_REQUIRED_MODELS`): confirm on the OpenRouter
   model pages whether `openai/gpt-6-astra` and `openai/gpt-6-sol-pro` are BYOK-only
   the way o3-pro is; remove the o3-pro entry when it retires. OpenRouter's BYOK fee
   terms also appear to have changed (reported as 5% only above USD 25,000 per month
   of list-price usage); confirm before quoting.
4. **Refusal handling.** `client.py` inspects `finish_reason` for `error` and `length`
   only. Claude 5-generation models return HTTP 200 with a refusal stop reason and a
   category; through OpenRouter's OpenAI-compatible surface this can arrive as an empty
   completion with a non-standard finish reason. LitAssist's reasoning-trace prompt
   asks for a visible structured legal-reasoning section (issue, law, application,
   conclusion), not the model's hidden chain of thought, so the `reasoning_extraction`
   classifier should not fire, but this is an inference. Count refusals on the P-JUDGE
   fixtures and on the disciplinary fixture in the unorthodox harness before relying
   on Sonnet 5 / Opus 5.5 for complaint matters.
5. **Token budgets.** `general.max_chars` (200,000 chars, about 50K tokens on Sonnet 4.6)
   becomes about 65K tokens per chunk on Sonnet 5. Within limits, but any hard-coded
   token expectations in tests or docs need recounting.
6. **Effort recalibration.** Opus 5.5 defaults to `medium`; `caseplan` sets no
   `thinking_effort`, so it would silently run one level lower than on Opus 4.7. Set
   effort explicitly on every Opus 5.5 role and run an effort sweep per role rather
   than carrying values over.
7. **Judge stability.** Keep `judge-eval` on GPT-5.5 for the whole migration; move it
   last with `--update-baseline` as a deliberate, separately reviewed step.
8. **Unorthodox harness.** Add `x-ai/grok-4.7`, `openai/gpt-6-sol` and
   `anthropic/claude-sonnet-5` to `DEFAULT_CANDIDATES` in
   `test-scripts/test_unorthodox_models.py`; the harness already reports refusals,
   parseable strategy counts, latency and cost.
9. **Documentation to update on adoption** (CLAUDE.md requires it before a PR):
   `model_configs.yaml` comments (several rationales become false, notably
   "Anthropic family chosen because temperature/top_p are honoured"),
   `docs/development/LLM_MODEL_STRATEGY.md`, `docs/development/MODEL_CONFIGURATION.md`,
   `docs/development/VERIFICATION_SYSTEM_SUMMARY.md`, `README.md` command list,
   `CHANGELOG.md`, and the stale "no `max` tier" comment in `parameter_handler.py`.

---

## 8. Migration sequence and evaluation gates

The evaluation protocol in Section E of
`LitAssist_Model_Replacement_Recommendations_2026-04-21.md` (20 AU fact patterns, five
prompts per command, citation precision as the hard constraint, incumbent wins ties)
still applies and is not repeated here. The gates below are the minimum per phase.

**Phase 0, forced, complete by 30/11/2026 (two weeks' margin before 11/12/2026).**
Add the `gpt6` dispatch entry; move the five o3-pro roles to GPT-6 Sol / Sol Pro; run
`litassist refresh` and pytest; run P-JUDGE on the `draft` and `strategy` fixtures
against the frozen GPT-5.5 judge; run three real drafts through `verify --citations`.
Gate: citation precision not below the o3-pro baseline; structure and AGLC scores within
tolerance (8) of baseline. If GPT-6 Sol fails the gate, Opus 5.5 is the fallback for the
drafting roles and GPT-5.6 Sol `pro` (OpenAI's documented successor) for the analysis
roles.

**Phase 1, same-family successors, October to November 2026.** In this order, one
family per evening: Gemini 3.5 Flash -> 3.8 Flash (4 roles; promotional price expires
31/12/2026, which makes the trial free of price risk until then); Sonnet 4.6 -> Sonnet 5
(14 roles, after adding the `claude5` dispatch entry); Opus 4.7 -> Opus 5.5 (3 roles,
with the effort sweep); GPT-5.5 -> GPT-6 Sol (8 roles, judge excluded). Gate per family:
P-JUDGE regression check plus parse-success on 30 outputs for the structured roles
(`extractfacts`, `lookup-irac`, `cove-questions`, `faithfulness-claims`). If Sonnet 5.5
ships before the Sonnet phase runs, evaluate 5.5 directly and skip 5.

**Phase 2, cost trials, December 2026.** GPT-6 Luna on `updatefacts`; Gemini 3.8 Flash
on `digest-summary`; Grok 4.7 on `brainstorm-unorthodox` via the harness; Sonnet 5 at
`low` on `lookup-irac`. Adopt only where the July protocol's decision rule is met.

**Phase 3, heavy tier, when a matter justifies it.** Fable 5.1 and GPT-6 Astra on the
`*-heavy` roles, decided by false-negative rate on seeded errors.

**Watch list.** Sonnet 5.5 and Haiku 5.5 (weeks); Gemini 4 (reported October 2026;
would be the first Google Pro-class candidate since 3.1 Pro); Harvey LAB and Vals scores
for Opus 5.5 and GPT-6 (currently unpublished); GPT-5.6 Sol promotional price ends
21/11/2026; Gemini 3.8 Flash price doubles 01/01/2027; Sonnet 4.6 retirement not before
17/02/2027; Opus 4.7 not before 16/04/2027.

---

## 9. Contrary readings and the strongest objection

**Alternative 1: change only what is forced (o3-pro) and leave everything else until
the retirement notices arrive.** Confidence that this is the better strategy: 0.35.
For it: the incumbents are the only models with a P-JUDGE baseline and a measured
refusal profile; Opus 5.5 and GPT-6 have no published BigLaw Bench or Harvey LAB scores
yet; Sonnet 4.6 and Opus 4.7 have at least five months of runway. Against it: every
successor is cheaper per token, the sampling-parameter change has to be absorbed
eventually, and Anthropic's own migration guidance is that Sonnet 5 is a drop-in.

**Alternative 2: consolidate on Anthropic (Sonnet 5, Opus 5.5, Fable 5.1) for every
role.** Confidence: 0.30. For it: one tokenizer, one prompt-caching namespace, the
strongest published legal-agent results, and simpler dispatch. Against it: it abandons
cross-vendor verification (the CoVe design deliberately answers on a different vendor
from the questioner), Grok's measured non-refusal on complaint matters, and it
concentrates classifier-refusal risk in one vendor.

**Alternative 3: go cheap on every non-drafting role (Gemini 3.8 Flash, GPT-6 Luna).**
Confidence: 0.20. For it: the largest saving, and lookup and digest are volume roles.
Against it: Gemini 3.5 Flash's 0.8% on Harvey LAB, and the July review's finding that
lookup is the highest-risk place to economise because it is the most citation-dense.

**Strongest devil's-advocate objection.** Every benchmark in Section 4 is US-coded and
none measures Australian citation fidelity, AGLC4 register or the Commonwealth/State
split; the only Australian evidence is a four-case P-JUDGE benchmark that cannot resolve
the two-to-five point gaps between these models. On that view the honest recommendation
is narrower than Section 5: make the forced o3-pro change, take the same-family
successors because their vendors call them drop-ins, and treat every cross-family row as
unproven until the AU benchmark is at least twenty cases. This review accepts that
objection for the TRIAL rows and rejects it for the SWAP rows, where the risk is
parameter handling rather than model quality.

---

## 10. Confidence

- Forced o3-pro replacement and its date: 0.9 (three independent reports of the
  11/06/2026 notice and 11/12/2026 removal; vendor page not reachable from this session).
- Same-family successor recommendations (SWAP rows): 0.75. Anthropic facts are primary
  source; the OpenAI and Google facts rest on consistent secondary reports.
- Cross-family choices (GPT-6 Sol over Opus 5.5 for `draft`, Sonnet 5 over Gemini for
  `lookup` trials): 0.5. These are the rows the eval exists to decide.
- Cost estimate: 0.6; sensitive to reasoning-token volume at high effort.

Top uncertainty drivers, in order: no Australian-jurisdiction eval of adequate size;
OpenRouter ids, `supported_parameters` and BYOK status unverified from this session;
Opus 5.5 and GPT-6 legal benchmark scores not yet published; the imminent Sonnet 5.5 /
Haiku 5.5 and Gemini 4 releases.

---

## 11. Sources consulted

Primary (fetched 25/09/2026):
- https://platform.claude.com/docs/en/models/overview
- https://platform.claude.com/docs/en/models/sonnet-5/overview and
  https://platform.claude.com/docs/en/models/sonnet-5/whats-new-sonnet-5
- https://platform.claude.com/docs/en/models/opus-5-5/whats-new-opus-5-5 and
  https://platform.claude.com/docs/en/models/opus-5-5/migration-guide
- https://platform.claude.com/docs/en/about-claude/model-deprecations
- https://platform.claude.com/docs/en/build-with-claude/effort
- https://platform.claude.com/docs/en/build-with-claude/prompt-engineering/prompting-claude-opus-5-5
- https://www.anthropic.com/claude-opus-5-5

Secondary (search-engine summaries; vendor pages blocked from this session):
- OpenAI: https://openai.com/index/gpt-6-astra/ ; https://openai.com/index/introducing-gpt-6-sol-and-luna/ ;
  https://openai.com/index/gpt-5-6/ ; https://openai.com/index/astra-for-law/ ;
  https://developers.openai.com/api/docs/deprecations ; https://openrouter.ai/openai/gpt-6-sol ;
  https://openrouter.ai/openai/gpt-6-sol-pro ; https://openrouter.ai/openai/gpt-6-luna ;
  https://openrouter.ai/openai/gpt-5.6-sol ; https://therouter.ai/news/openai-gpt5-o3-snapshot-deprecation-december-2026/
- Google: https://blog.google/innovation-and-ai/models-and-research/gemini-models/3-8-flash-and-3-8-flash-cyber/ ;
  https://techcrunch.com/2026/07/21/google-releases-three-new-gemini-models-but-no-3-5-pro/ ;
  https://9to5google.com/2026/09/24/google-says-gemini-4-release-is-coming-as-soon-as-possible/ ;
  https://openrouter.ai/google/gemini-3.6-flash
- xAI: https://docs.x.ai/developers/models ; https://www.marktechpost.com/2026/09/21/spacexai-releases-grok-4-7/ ;
  https://docs.x.ai/developers/migration/may-15-retirement ; https://openrouter.ai/compare/openai/gpt-6-sol/x-ai/grok-4.7
- Legal benchmarks: https://www.harvey.ai/blog/expanding-big-law-bench ;
  https://www.harvey.ai/blog/legal-agent-benchmark-initial-results ; https://www.harvey.ai/blog/sonnet-5-in-harvey ;
  https://www.harvey.ai/blog/gpt-5-6-sol-in-harvey ; https://www.harvey.ai/blog/fable-5-now-available-in-harvey ;
  https://llm-stats.com/benchmarks/legal-agent-benchmark ; https://www.vals.ai/benchmarks/legal_research ;
  https://benchlm.ai/benchmarks/legalresearchbench ; https://www.beri.net/article/openai-astra-for-law-legal-research-bench-54-percent-vs-general-models-bake-off ;
  https://www.haqq.ai/blog/best-ai-for-legal-work-benchmark ; https://www.haqq.ai/blog/gpt-6-astra-legal-work
- Hallucination and detection: https://arxiv.org/abs/2606.21155 ;
  https://artificialanalysis.ai/articles/aa-omniscience-knowledge-hallucination-benchmark ;
  https://github.com/vectara/hallucination-leaderboard/ ; https://artificialanalysis.ai/articles/benchmarking-gpt-6-astra
- OpenRouter parameter surface: https://openrouter.ai/docs/guides/best-practices/reasoning-tokens
