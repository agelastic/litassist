# LitAssist updates

Last updated: 13/12/2026

Single record of the November 2026 maintenance work: what was audited, what
was changed, how it was checked, and what is still open. Later work in this
series is added here rather than in new report files.

Branch: `chore/model-update-2026-11` (pull request #99). Model work was done
on 28/11/2026; the documentation pass on 03/12/2026 (see 9); the judge
baseline and the BYOK cost-logging fix on 04/12/2026 (see 10, 11); a final
review before merge on 05/12/2026 (see 12).

## 1. Starting point (28/11/2026)

- Last commit on `master` was `fab7282` (24/07/2026). The unit suite passed
  (586 tests, offline).
- `openai/o3-pro` carries `expiration_date: 2026-12-11` (11/12/2026) in
  OpenRouter's `/api/v1/models` catalogue. It was the model for five config
  keys.
- The other five configured models were still listed with no expiry, but each
  had newer releases in the same family.
- `model_profiles.py` did not recognise GPT-5.6+, GPT-6.x or Claude 5.x ids, so
  none of those could be configured safely (details in 3.3).

## 2. Model routing now

`litassist/llm/model_configs.yaml` is the source of truth; this table is a
snapshot of it after step 3. Context and price are from
`litassist/llm/model_capabilities.yaml` (USD per million tokens, input /
output).

| Model | Keys | Context | Price |
|---|---|---|---|
| `anthropic/claude-sonnet-5.5` | 12: `extractfacts`, `brainstorm-orthodox`, `digest-summary`, `digest-issues`, `verify-reasoning`, `caseplan-assessment`, `cove`, `cove-questions`, `cove-verify`, `cove-final`, `faithfulness-claims`, `faithfulness-addendum` | 1,000,000 | 2 / 10 |
| `openai/gpt-6.2-sol` | 11: `brainstorm-analysis`, `counselnotes`, `barbrief`, `verification`, `verification-heavy`, `verify-reasoning-heavy`, `verify-soundness-heavy`, `judge-eval`, `cove-answers`, `cove-answers-heavy`, `faithfulness-align` | 1,050,000 | 2 / 10 |
| `anthropic/claude-opus-5.5` | 4: `strategy`, `draft`, `verify-soundness`, `caseplan` | 1,000,000 | 4 / 20 |
| `google/gemini-4-hydrogen` | 4: `updatefacts`, `lookup`, `lookup-irac`, `lookup-broad` | 1,048,576 | 1.50 / 7.50 |
| `x-ai/grok-4.7` | 1: `brainstorm-unorthodox` | 500,000 | 2 / 6 |

None of these ids carried an `expiration_date` in the catalogue on
28/11/2026.

## 3. Step 1: retire o3-pro on models that already worked (commit `b137111`)

### 3.1 Routing

| Config key | Before | After step 1 |
|---|---|---|
| `draft` | `openai/o3-pro` | `anthropic/claude-opus-4.7` |
| `barbrief` | `openai/o3-pro` | `openai/gpt-5.5` |
| `counselnotes` | `openai/o3-pro` | `openai/gpt-5.5` |
| `brainstorm-analysis` | `openai/o3-pro` | `openai/gpt-5.5` |
| `strategy-analysis` | `openai/o3-pro` | removed (see 3.2) |
| `updatefacts`, `lookup`, `lookup-irac`, `lookup-broad` | `google/gemini-3.5-flash` | `google/gemini-3.6-flash` |

Selection rule for this step: only models that were already configured and
already had a correct parameter profile, so the swap could land before the
cut-off with no Python change. It was a least-change choice, not a quality
ranking, and it is the configuration to fall back to if step 2 misbehaves.
To fall back, restore the two YAML files without reverting this document
(`git checkout b137111 -- litassist/llm/model_configs.yaml
litassist/llm/model_capabilities.yaml`), then run pytest and
`litassist refresh`. The step 1 configuration was not exercised on live
calls.

`draft` went to Opus, not GPT, because draft output is checked by the inline
verifier (`verification` / `verification-heavy`,
`litassist/verification_chain.py:84-86`) and scored by `judge-eval`, and both
of those run on the GPT model. That separation is kept in step 2.

No decoding parameter was added to or removed from a moved key, as the header
of `model_configs.yaml` requires.

### 3.2 Removed `strategy-analysis`

No code requests this key. `git grep` finds it only in `model_configs.yaml`
and docs; `strategy/core.py` calls `for_command("strategy")` only. It was
removed rather than repointed because `litassist test` and `litassist refresh`
check every configured id against the catalogue and fail if one is missing,
so a dead key holding a retired id would break both commands.

### 3.3 Family dispatch (`litassist/llm/model_profiles.py`)

Two patterns were widened. No profile, family name or effort map was added.

| Family key | Before | After |
|---|---|---|
| `gpt5.5` | `openai/gpt-5\.5` | `openai/gpt-(5\.[5-9]\|6)` |
| `claude_opus_4_8` | `anthropic/claude-opus-4\.8$` | `anthropic/claude-(opus-4\.8$\|[a-z]+-5)` |

Before the change:

- `openai/gpt-5.6-*` and `openai/gpt-6*` matched `openai_standard`.
  `convert_thinking_effort` has no branch for that family, so a configured
  `thinking_effort` was dropped and the model ran at its default tier, while
  `temperature` and `top_p` were forwarded although the catalogue lists
  neither for these models.
- `anthropic/claude-{opus,sonnet,haiku,fable}-5*` matched the generic
  `anthropic` family, which forwards `temperature` and `top_p` together and
  caps effort at `high`. The catalogue lists no sampling parameter for any
  Claude 5.x id.

After the change both groups reuse an existing profile: reasoning effort is
sent (`max` and `xhigh` map to `xhigh`), `verbosity` is sent, and
`temperature`, `top_p` and `top_k` are dropped. Step 2 depends on this.

The family keys keep their old names, so `claude_opus_4_8` now also means
"Claude 5.x" and `gpt5.5` also means "GPT-5.6+ and GPT-6.x". Renaming them
would touch `parameter_handler.py` and the tests for no change in behaviour.

### 3.4 Tests

- `tests/unit/test_model_config_sampling.py`: the guard now also fails when a
  config sets `thinking_effort` for a model whose capabilities list
  `reasoning` and the filtered request contains no `reasoning`. Previously a
  silently dropped effort passed the suite.
- `tests/unit/test_model_parameters.py`: three tests added and one extended.
  They pin the family for Claude 5.x and GPT-5.6+/6.x ids, check that older
  ids did not move, and check the filtered parameters for
  `anthropic/claude-sonnet-5.5` and `openai/gpt-6.2-sol`.

### 3.5 Comments corrected

- `litassist/commands/brainstorm/core.py`: the facts-size guard comment said
  the analysis stage is routed to the smallest-window model, which stopped
  being true. The step 1 comment stated what the guard did and did not
  cover; step 3 replaced both the comment and the code (see 4.4).
- `tests/unit/test_brainstorm_internals.py` and
  `tests/unit/test_model_parameters.py`: comments no longer name o3-pro as a
  configured model.
- `litassist/llm/parameter_handler.py` and `litassist/llm/model_profiles.py`:
  comments now mention the widened families, and no longer say OpenRouter
  has no `max` effort tier (the catalogue now lists one; sending it is
  untested, so `max` still maps to `xhigh`).

## 4. Steps 2 and 3: newest model in each line

### 4.1 Routing

| Before | After | Keys | Commit |
|---|---|---|---|
| `openai/gpt-5.5` | `openai/gpt-6.2-sol` | 11 | step 2, `e308fba` |
| `anthropic/claude-sonnet-4.6` | `anthropic/claude-sonnet-5.5` | 12 | step 2 |
| `anthropic/claude-opus-4.7` | `anthropic/claude-opus-5.5` | 4 | step 2 |
| `google/gemini-3.6-flash` | `google/gemini-4-hydrogen` | 4 | step 2 |
| `x-ai/grok-4.3` | `x-ai/grok-4.7` | 1 | step 3 |

The Grok move is step 3 and has its own commit so that it can be undone
alone (see 4.4). Step 2 changed no Python;
`model_capabilities.yaml` was regenerated with `litassist refresh`. No
decoding parameter was removed. Two were added: `thinking_effort: "low"` on
`caseplan-assessment` (see 5) and, after the live check, on
`brainstorm-unorthodox` (see 4.4). Comments in `model_configs.yaml` that named
the old models were updated; the `extractfacts` comment now says that its
`temperature` and `top_p` are not sent, and the `updatefacts` comment no
longer calls its model the cheapest configured one.

### 4.2 How the targets were chosen

The rule was "the newest release in the same vendor line", read from the
OpenRouter catalogue on 28/11/2026 (release dates below are the catalogue
`created` date in UTC). Where a line has several tiers, the tier was chosen
as follows.

- OpenAI: `gpt-6.2-sol`, released 17/11/2026. The catalogue describes Sol as
  positioned below the 6.2 flagship, `gpt-6.2-astra` (8 / 40). Sol was chosen
  for all eleven keys on price; Astra was not evaluated. The `-pro` ids are
  the same model served in a mode the catalogue says "spends far more", and
  were not used.
- Anthropic: `claude-sonnet-5.5` (28/09/2026) and `claude-opus-5.5`
  (22/09/2026) are the newest Sonnet and Opus. The Fable ids are a separate,
  dearer tier (8 / 40 and up) and were not used.
- Google: the newest text model named Flash is `gemini-3.8-flash`
  (0.825 / 4.125). The Gemini 4 family (October and November 2026) does not
  use the Flash name; the catalogue describes `gemini-4-hydrogen`
  (12/11/2026) as that family's high-efficiency workhorse, so it was taken
  as the successor to the Flash role. `gemini-4-neon` (18/11/2026, 3 / 15,
  described as fast and mid-priced) is six days newer and was passed over on
  tier, not on date. `gemini-3.8-flash` is the cheaper alternative if
  Hydrogen disappoints.
- xAI: `grok-4.7` (21/09/2026) is the newest Grok.

No quality evaluation was run for any of these; Grok 4.7 was checked
afterwards for refusals only (see 4.4). The choices rest on catalogue
metadata (release date, tier description, supported parameters, price), not
on measured quality for Australian legal work.

### 4.3 Request shape per key

Every config key was passed through `get_model_parameters` and compared with
the regenerated capabilities. All 32 keys send only parameters their model
lists, except that `brainstorm-unorthodox` also forwards `min_p` and
`repetition_penalty`, which Grok does not list (deliberate and unchanged;
see the `model_configs.yaml` header). Every configured `thinking_effort`
reaches the model.

- Claude 5.5 keys (16): reasoning effort as configured (`max` sent as
  `xhigh`), `verbosity` where configured, no sampling parameters.
- GPT-6.2 Sol keys (11): the same.
- Gemini 4 Hydrogen keys (4): reasoning effort, `temperature` and `top_p` as
  configured; `verbosity` is not sent (dropped for the `google` family;
  Hydrogen does not list it either).
- Grok 4.7 key (1): `temperature`, `top_p`, `min_p` and `repetition_penalty`
  as before, plus reasoning effort `low`.

### 4.4 Grok 4.7 (step 3)

`brainstorm-unorthodox` is the one key whose model was chosen on measured
behaviour: on the disciplinary/complaint fixture `grok-4.20` refused about
two thirds of trials and `grok-4.3` produced 15 parseable strategies in 3 of
3. `grok-4.7` and, for comparison, `grok-4.3` were run on that fixture on
28/11/2026 with
`test-scripts/test_unorthodox_models.py`, three trials per row. Time is per
call; cost is the provider cost OpenRouter recorded per call.

| Model and effort | Refused | Strategies | Time | Output tokens | Cost (USD) |
|---|---|---|---|---|---|
| `grok-4.7`, no effort set (default `high`) | 0 of 3 | 15, 15, 15 | 316 to 413 s | 19,314 to 23,563 | 0.117 to 0.143 |
| `grok-4.7`, `thinking_effort: "low"` | 0 of 3 | 15, 15, 15 | 101 to 116 s | 5,689 to 6,910 | 0.038 to 0.043 |
| `grok-4.3`, no effort set (default `low`) | 0 of 3 | 15, 15, 15 | 39 to 68 s | 2,672 to 2,982 | 0.007 to 0.009 |

Grok 4.7 does not refuse this prompt. Left at its default effort it was
about eight times slower and about seventeen times dearer than Grok 4.3, so
the key now sets `thinking_effort: "low"`. At `low` it is still two to three
times as slow and about five times as dear per call as Grok 4.3. To go back,
set the
`brainstorm-unorthodox` model to `x-ai/grok-4.3`, then run
`litassist refresh` and pytest. The widened guard is correct for either
model.

What differs from Grok 4.3, from the catalogue:

- Context window 500,000 tokens (was 1,000,000).
- Price 2 / 6 (was 1.25 / 2.50); above 200,000 prompt tokens 4 / 12 (was
  2.50 / 5).
- Reasoning is mandatory with default tier `high` (optional, default `low`,
  on 4.3).

Because the unorthodox model now has the smallest window in the brainstorm
pipeline, the facts-size guard in `litassist/commands/brainstorm/core.py`
was changed to cap the facts at the smallest of the three stage budgets
instead of the analysis stage's alone. The cap is now 1,400,000 characters
(500,000 x 3.5 x 0.80); it was 2,940,000 after step 2 and 560,000 on
`master`. The matching assertion in
`tests/unit/test_brainstorm_internals.py` checks all three stages are
consulted. The default candidate list in
`test-scripts/test_unorthodox_models.py` now names the current and previous
Grok plus three other configured models.

## 5. Behaviour changes to expect

Relative to `master` at `fab7282`. Read from source and the catalogue; only
the Grok timing in the reasoning bullet (see 4.4) and the judge-eval
scoring (see 10) were observed on live calls.

- Sampling. `temperature` and `top_p` are no longer sent for any Claude or GPT
  key, 27 of the 32. On `master` the twelve Sonnet 4.6 keys still had
  `temperature` sent (`top_p` was dropped by the not-both rule). That
  includes `extractfacts` at `temperature: 0` and `brainstorm-orthodox` at
  0.7. Only the four Gemini keys and the Grok key still have sampling sent.
  No Claude model newer than Sonnet 4.6 lists a sampling parameter, so this
  is the price of moving Sonnet at all.
- Reasoning is mandatory on Sonnet 5.5 and Opus 5.5 (catalogue default tier
  `high`) and cannot be switched off: `low` is the lowest tier that takes
  effect, and `thinking_effort: "none"` sends nothing, which leaves the
  default. On `master`, `caseplan` and `caseplan-assessment` set no
  `thinking_effort` and ran on models where reasoning was optional.
  `caseplan-assessment` now sets `low` to stay a rapid scoping call.
  `caseplan` still sets none and so reasons at the provider default; expect
  it to be slower and dearer per call. `brainstorm-unorthodox` on Grok 4.7
  was in the same position and took five to seven minutes per call, so it
  now sets `low` as well (see 4.4).
- System message. `draft`, `barbrief`, `counselnotes` and the brainstorm
  analysis stage now receive a real system message. For o3-pro the system
  prompt was merged into the first user message with the
  `base.australian_law` and `base.anti_injection` prompts only; other
  families also get `base.anti_hallucination`
  (`litassist/llm/client.py:100-177`).
- `verbosity: "high"` on `draft` and `barbrief` now reaches the model. It was
  dropped for the `openai_reasoning` family (the verbosity skip set in
  `litassist/llm/parameter_handler.py`).
- Context windows for the four ex-o3-pro commands grow from 200,000 tokens to
  1,000,000 (Opus 5.5) or 1,050,000 (GPT-6.2 Sol). Size limits derived from
  the window grow with them: the draft preflight limit in
  `litassist/commands/draft/core.py` (70% of the window) and the input
  budgets from `LLMClientFactory.get_input_budget_for_command` (80%).
- `judge-eval` now runs on GPT-6.2 Sol, which scores the same fixtures very
  differently from the GPT-5.5 judge. The baseline in
  `test-scripts/judge_eval/baseline/baseline_scores.yaml` was regenerated on
  04/12/2026 (see 10).
- Separation between generator and checker is kept: `draft` (Opus 5.5) is
  verified and judged by GPT-6.2 Sol; the CoVe answer stage (GPT-6.2 Sol)
  differs from the question, verify and final stages (Sonnet 5.5);
  `faithfulness-align` (GPT-6.2 Sol) differs from `faithfulness-claims`
  (Sonnet 5.5). Two overlaps involving the moved commands remain and are
  accepted because both checks are opt-in: `brainstorm --verify` checks the
  analysis stage with the model that wrote it, and standard
  `litassist verify` (without `--heavy`) runs soundness on Opus 5.5, the
  draft, strategy and caseplan model. Checks of Sonnet output by Sonnet
  stages existed before and are unchanged.

Listed prices, USD per million tokens (input / output):

| Role | On `master` | Now |
|---|---|---|
| ex-o3-pro commands | 20 / 80 | 2 / 10 (GPT-6.2 Sol) or 4 / 20 (Opus 5.5, `draft`) |
| GPT keys | 5 / 30 | 2 / 10 |
| Sonnet keys | 3 / 15 | 2 / 10 |
| Opus keys | 5 / 25 | 4 / 20 |
| Gemini keys | 1.50 / 9.00 | 1.50 / 7.50 |
| Grok key | 1.25 / 2.50 | 2 / 6 |

Against step 1 (`gemini-3.6-flash`, 0.75 / 3.75) the Gemini keys cost twice
as much. The catalogue lists GPT-6.2 Sol at 4 / 15 for prompts above 272,000
tokens;
`model_capabilities.yaml` records only the base price. Per-call cost also
depends on reasoning tokens; the only per-call measurements on a real prompt
are the Grok figures in 4.4, and 10.3 gives a total for the 11 judge-eval
and P-FAITH calls.

## 6. Verification

- Unit tests: 589 passed (586 existing plus 3 new) after each step. 567 were
  run from a scratch working directory so that test artefacts did not land in
  the repo's `outputs/`; the 22 parametrised cases in
  `test_prompt_validation.py` resolve paths against the working directory and
  were run from the repo root.
- `ruff check` with the repo venv's ruff (0.11.9): clean.
- `yamllint` on both YAML files: clean.
- Per-key request check after steps 2 and 3: see 4.3.
- Routing check after step 1: every `openai/`, `anthropic/`, `google/` and
  `x-ai/` id in the catalogue snapshot of 28/11/2026 (121 ids, `:batch`
  variants excluded) was passed through `get_model_parameters` with
  `temperature`, `top_p`, `thinking_effort: max` and `verbosity: high`, and
  compared with the id's `supported_parameters` and `supported_efforts`. Ids
  with a mismatch (sampling sent but not listed, reasoning listed but not
  sent, or an effort tier not listed) fell from 50 to 22. `verbosity` sent to
  a model that does not list it was not counted, because the parameter layer
  deliberately does not gate verbosity on the catalogue.
- Each step was reviewed before commit: steps 1 and 2 by two independent
  reviewers (routing and runtime impact; this document against the source),
  step 3 by one. Their findings were all low severity and are folded in.

Live checks, run on 28/11/2026 after the three steps were committed:

- One trivial call per configured key below went through the production
  client (`LLMClientFactory.for_command(...).complete(...)`) and returned
  the expected reply with no error: `digest-issues` and
  `caseplan-assessment` (Sonnet 5.5), `strategy` and `caseplan` (Opus 5.5),
  `verify-soundness-heavy` and `verification` (GPT-6.2 Sol), `lookup-irac`
  (Gemini 4 Hydrogen). Between them these send `xhigh` effort, `verbosity`,
  no effort at all, and Gemini sampling, so those request shapes are
  accepted. A trivial prompt says nothing about output quality.
- Grok 4.7 and Grok 4.3 were run on the refusal harness (see 4.4).
- OpenRouter's generation records show every one of these calls ran on the
  account's own provider keys (BYOK) for Anthropic, OpenAI, Google and xAI.
- Total provider cost of the live checks was about USD 0.56, almost all of
  it the six Grok 4.7 trials.

Not done:

- `litassist test` was not run.
- No full command (`draft`, `lookup`, `brainstorm` and so on) was run end to
  end on a real matter.
- No quality comparison between any old model and its replacement. The
  judge-eval run of 04/12/2026 (see 10) scored frozen outputs of the old
  models, so it compares judges, not generators.

## 7. Known limits left in place

- `BYOK_REQUIRED_MODELS` in `litassist/cli.py` still lists `openai/o3-pro`.
  The reminder only fires for configured models, so the entry is inert.
  Removing it means rewriting two tests in `tests/unit/test_cli_command.py`
  that rely on it.
- 22 catalogue ids are still handled incorrectly by the parameter layer and
  none is configured: `openai/gpt-5.2*`, `gpt-5.3-codex`, `gpt-5.4*`,
  `gpt-5-mini`, `gpt-5-nano`, `gpt-5-image*`, `gpt-chat-latest`, `gpt-oss-*`
  and `google/gemma-4-*`. Check with `litassist refresh` and the sampling
  guard test before configuring any of them.
- Several `:batch` variants (for example of Opus 4.7/4.8 and of `gpt-5` /
  `gpt-5-pro`) fall through to the wrong family. They are batch-endpoint ids
  and are never configured.
- The widened patterns are prefix matches (`re.match`), so a future id such
  as a reasoning-less `gpt-6` chat variant would be given the `gpt5.5`
  profile. No such id exists in the catalogue.
- LLM calls are non-streaming with a 120-second client timeout
  (`litassist/llm/api_handlers.py`). In the live checks single calls of up
  to 413 seconds completed in one attempt, so that value did not cap total
  call time. Long reasoning calls simply take that long.
- Cost logging read zero for BYOK calls until 04/12/2026 (fixed, see 11).
  LLM logs written before that, including those from the live checks,
  show a cost of 0.
- `max` effort is sent as `xhigh` for the `gpt5.5` and Opus families although
  the catalogue now lists a native `max` tier for the configured models.
- One source comment still mentions o3-pro and was left as it is: the
  rationale for the 70% draft preflight in
  `litassist/commands/draft/core.py`.
- Documentation describing the current configuration was updated on
  03/12/2026 (see 9). Dated reports, design documents, `ROADMAP.md` and
  `README_legacy.md` still name the old models by design. The model tables
  in the user and developer documents still repeat `model_configs.yaml`, so
  the next model change will need the same pass.
- `CHANGELOG.md` has a short entry under `[Unreleased]` and `TODO.md` a
  pointer to section 8; this file remains the full record.
- Pull requests #97 and #98 (model reviews from July and September 2026)
  recommend replacement ids that have since been superseded and can be
  closed. Keep their branches: `README.md` refers to those audits as
  sitting on unmerged branches.

## 8. Open items

In priority order.

1. Run each main command once on a real matter, and regenerate the four
   judge fixtures with the new models to compare quality against the frozen
   ones. Both cost real API credits.
2. Google Custom Search JSON API stops for existing customers on 01/01/2027.
   Four modules call it: `litassist/cli.py` (`litassist test`),
   `litassist/citation/google_cse.py` (citation verification for every
   command), `litassist/citation_context.py` and
   `litassist/commands/lookup/search.py`. `lookup` has no other search
   backend; citation verification falls back only to direct AustLII URLs.
   The migration plan in `docs/development/GOOGLE_CSE_MIGRATION_PLAN.md` has
   not been started.
3. Fixed 13/12/2026: `litassist/citation/google_cse.py` caught every
   exception and returned "not found", which `verify.py` then cached. It now
   logs and re-raises, so `verify.py` reports a transient failure and caches
   nothing.
4. AustLII fetches were challenged by Cloudflare (HTTP 403) on 28/11/2026 for
   plain `requests` and for `curl_cffi` with both `chrome136` and `chrome`.
   Not yet known whether that is specific to this network.
5. Done 03/12/2026 (see 9): five tests in
   `tests/unit/test_llm_retry_logic.py` failed on a fresh install, which
   resolves `openai` 3.x, because they built SDK exceptions from bare
   `Mock()` objects. Runtime code was not affected.
6. The local `.git/hooks/pre-commit` calls whatever `ruff` and `pytest` are
   first on `PATH`, and skips pytest for YAML-only commits. There is no ruff
   configuration, so a current ruff reports about 1,188 findings that ruff
   0.11.9 does not.
7. Unit tests write command outputs into `outputs/` under the working
   directory, mixing test artefacts with real outputs.
8. `litassist test` and `litassist refresh` check that configured ids exist
   but do not report `expiration_date`.
9. Model tuning left open: an explicit `thinking_effort` for `caseplan`;
   `gpt-6.2-astra` for the `-heavy` keys; whether
   `extractfacts` needs a prompt change now that `temperature: 0` is not
   applied.
10. Smaller items: unused `aiohttp` and `reportlab` in `requirements.txt`;
    `pytz` replaceable by `zoneinfo`; CI runs only on pull requests with
    action versions three majors old; neutral-citation patterns cannot match
    court codes containing digits (`FedCFamC*`); `docs/legislation/FOIA.md`
    is a superseded compilation; `ROADMAP.md` and `TODO.md` carry items for
    features that were removed; Click 8.5 deprecates
    `CliRunner.isolated_filesystem`, which about 39 tests use, for removal
    in Click 9, and `requirements.txt` does not bound `click`.
11. Calibrate P-JUDGE and P-FAITH against labelled examples. Neither has
    human-labelled ground truth, so their false-positive and false-negative
    rates are unknown, and the judge's `faithfulness` dimension is not
    stable enough to gate on at the current tolerance (see 10). Also
    recorded under Pending Tasks in `TODO.md`.

## 9. Documentation pass (03/12/2026)

Before the pass, `master` gained a commit that rewrote `README.md` as a
historical record of the project and kept the previous README, verbatim, as
`README_legacy.md`. It was merged into this branch with a merge commit (no
rebase). The catalogue was checked again on 03/12/2026: all five configured
ids were listed with no `expiration_date`, and no newer release had appeared
in any of the four vendor lines since 25/11/2026.

Updated to describe the current configuration:

- `docs/user/LitAssist_User_Guide.md`, `docs/user/LitAssist_Reference_Manual.md`
  and `docs/user/COUNSELNOTES_GUIDE.md`: per-command model lines, model
  tables, `--heavy` wording (`xhigh` effort, configured `max`), BYOK sections
  (no longer tied to o3-pro; no claim either way that a current model needs
  BYOK), and the cost-logging caveat.
- `docs/development/MODEL_CONFIGURATION.md`, `PARAMETER_FILTERING.md`,
  `LLM_MODEL_STRATEGY.md` (model sections only), `VERIFICATION_SYSTEM_SUMMARY.md`,
  `VERIFICATION_SYSTEM_COMPREHENSIVE.md`, `architecture.md`,
  `COUNSELNOTES_IMPLEMENTATION.md`, `LOOKUP_USE_CASES.md`,
  `LOOKUP_ENHANCEMENT_DESIGN.md` and `docs/testing/test_README.md`: model
  names, config excerpts, the current `MODEL_PATTERNS`, effort mapping, and
  which model runs which verification stage. Vendor benchmark,
  hallucination-rate and cost-saving figures attached to the old models were
  removed; none was added for the new ones.
- `README.md`: the status sentence, a paragraph after the June 2026 routing
  section, an `UPDATES.md` row in the repository table and the "Running the
  code" sentence. The historical narrative and the June 2026 table are
  unchanged.
- `INSTALLATION.md`, `CLAUDE.md`, `litassist/README.md`,
  `litassist/prompts/capabilities.yaml` (BYOK example), the `caseplan` help
  text in `litassist/commands/caseplan/core.py`, two comments in
  `test-scripts/`, a pointer in `TODO.md`, and an `[Unreleased]` entry in
  `CHANGELOG.md`.

Left as written: `README_legacy.md`, `ROADMAP.md`, dated reports (the root
`LitAssist_*` and `architecture-review*` files,
`docs/development/LLM_USE_REVIEW_AND_MODEL_RECOMMENDATIONS_2026-02.md`,
`architecture-report.md`, `system_prompts_report.md`), design and plan
documents (`adversarial_modelling.md`, `enhancement-citation-summaries.md`,
`brainstorm-bulk-plausibility-plan.md`), `Prompting techiques.txt`,
`article/`, the future-feature sketches in `LLM_MODEL_STRATEGY.md`, and
completed-item history in `TODO.md` and `CHANGELOG.md`.

Statements that were already wrong before this branch were corrected where
they sat in edited passages, each checked against the source:

- `verify`'s citation stage makes no LLM call.
- The `draft` preflight limit is 70% of the model's window, and `digest`
  chunks at 35% of the window; neither reads `max_chars`. `counselnotes`
  chunks at its input budget (80% of the window).
- Grok output is not auto-verified: `should_auto_verify` is reached only
  through `verify_content_if_needed`, whose three callers (`extractfacts`,
  `strategy`, `draft`) take the verification-chain branch first.
- `brainstorm` has no `--heavy` option, and `strategy` has no separate
  analysis model; its second call is the inline verification.
- A thinking-effort token-budget table described in the developer documents
  never existed in the code, and `extra_body` is always sent (with the usage
  flag).

Left, because they predate this branch and are not about models: the
"10 orthodox, 10 unorthodox" count in `litassist/prompts/capabilities.yaml`
(brainstorm produces 15 and 15), the inline `--cove` flag still described in
the verification documents, American spellings on lines that were not
otherwise edited, and the statements in the Reference Manual (sections 6.7
and 10.3), the config examples in both user documents and
`config.yaml.template` that `max_chars` sets chunk sizes (no command reads
`general.max_chars`; chunk sizes come from each command's input budget).

The pass was checked by one independent reviewer against the source. Its
findings were folded in except one: it read `COUNSELNOTES_GUIDE.md`'s
"automatic citation verification" as wrong, but `LLMClient.complete` runs the
citation check in lenient mode on every call unless told to skip it
(`litassist/llm/client.py`, `litassist/llm/citation_handler.py`), so that line
stays.

CI on the pull request failed on `tests/unit/test_llm_retry_logic.py`: CI
installs dependencies
fresh, and `openai` 3.x exceptions check `name in request.headers`, which a
bare `Mock()` does not support. The six exception constructions in
`tests/unit/test_llm_retry_logic.py` now use `MagicMock()`. The full unit
suite passes with `openai` 2.33 (the repo venv) and 3.63 on Python 3.12 (a
fresh install of `requirements.txt` and `requirements-test.txt`, as CI does).

## 10. Judge baseline and faithfulness check (04/12/2026)

### 10.1 P-JUDGE baseline regenerated

`test-scripts/test_judge_eval.py` was run twice on the four frozen Harper
fixtures with the new judge (GPT-6.2 Sol, `max` sent as `xhigh`). The
fixtures are unchanged outputs of the old models, so every difference below
is the judge, not the output. Run B was written as the new baseline with
`--update-baseline`; the tolerance stays 8.

| Case | Dimension | GPT-5.5 baseline | Run A | Run B (new baseline) |
|---|---|---|---|---|
| draft | overall | 82 | 61 | 61 |
| draft | faithfulness | 72 | 10 | 23 |
| draft | citation_grounding | 70 | 48 | 43 |
| draft | aglc_format | 84 | 85 | 79 |
| extractfacts | overall | 77 | 62 | 61 |
| extractfacts | faithfulness | 72 | 18 | 18 |
| extractfacts | citation_grounding | 45 | 28 | 26 |
| lookup | overall | 57 | 63 | 56 |
| lookup | faithfulness | 45 | 58 | 28 |
| lookup | aglc_format | 62 | 76 | 72 |
| strategy | overall | 73 | 67 | 65 |
| strategy | faithfulness | 84 | 71 | 63 |
| strategy | citation_grounding | 33 | 31 | 24 |
| strategy | aglc_format | 76 | 67 | 74 |

Dimensions not shown moved by 7 points or fewer between all three columns.

What this shows:

- The new judge is much harsher on `faithfulness` and `citation_grounding`
  for the draft and extractfacts cases. Its stated reasons are specific
  additions in the outputs that the source brief does not support (for
  example "no verbal warnings were given" where the brief says the client
  "does not recall any"). The rubric deducts 15 to 30 points per such item,
  so the score depends heavily on how many the judge lists.
- Between the two runs, every dimension agreed within the tolerance of 8
  except `faithfulness`: 13 points apart on the draft case and 30 on the
  lookup case. `overall` differed by at most 7.
- So the baseline is usable for `overall` and the other dimensions, and a
  single-run `faithfulness` regression or improvement should be treated as
  unconfirmed until it repeats. The tolerance was not changed on the
  strength of two runs.

### 10.2 P-FAITH check

`litassist verify --faithfulness --reference` was run once on the Harper
draft fixture against its source brief. All three stages ran on their new
models (claims and addendum on Sonnet 5.5, classification on GPT-6.2 Sol),
the output parsed, and a separate addendum was written. Result: 45 claims,
17 supported, 23 unsupported, 0 contradicted, 5 placeholders, score 42/100.
The unsupported claims include the same kind of addition the judge flagged,
and also the letter's own content (its date, addressee and demands), which
no source could support. There is no run on the old models to compare with,
so this shows the checker works on the new models, not whether it changed.

### 10.3 Cost and what stays open

The three runs made 11 LLM calls, about USD 0.88 at list prices from the
logged token counts. Calibrating either tool against labelled examples was
not attempted; it is open item 11 in section 8.

## 11. Cost logging under BYOK (04/12/2026)

LitAssist records the cost OpenRouter returns with each response
(`usage.cost`, read in `litassist/llm/response_parser.py` and summed across
the calls of one completion in `litassist/llm/usage.py`). The calls on this
account ran on its own provider keys, for which OpenRouter charged nothing
itself, so that field was 0 and every logged cost read 0.

The same response carries the provider's charge. A raw usage object from one
call on 04/12/2026 contained `"cost": 0`, `"is_byok": true` and
`"cost_details": {"upstream_inference_cost": ...}`. The user and developer
documents updated in section 9 said the provider cost appeared only on
OpenRouter's generation record; that was wrong and is corrected.

`extract_usage_data` now adds `cost_details.upstream_inference_cost` to
`cost` when `is_byok` is true. Calls that are not BYOK are unchanged. Five
unit tests in `tests/unit/test_cost_capture.py` cover the BYOK case, a BYOK
call that also carries an OpenRouter fee, a non-BYOK call with
`cost_details` present, a BYOK call without it, and the sum across two
calls; three of them fail without the change.

Checked live with two trivial calls through the production client: the
returned and logged costs were USD 0.0005775 (Gemini 4 Hydrogen, 375 prompt
and 2 completion tokens) and USD 0.000724 (GPT-6.2 Sol), where both would
have read 0 before.

Not checked: the shape of the usage object for a call that is not BYOK,
since every call observed on this account was BYOK; nor a BYOK call on
which OpenRouter also charges a fee in `cost` (the fee test assumes that
shape). The change only acts when `is_byok` is true.

## 12. Final review before merge (05/12/2026)

The whole pull request was reviewed along five lines (Python changes,
configuration against the live catalogue, tests including a fresh install
as CI does, documentation, and merge readiness), and each finding was
re-checked against the source by a second reviewer. No finding was rated
above low severity for the repository; the pull request description had
gone stale and was rewritten.

Checked and found correct: every one of the 32 keys sends only parameters
its model lists and keeps its configured effort; all five configured ids
were in the live catalogue with no `expiration_date`; the widened patterns
move exactly the GPT-5.6+/6.x and Claude 5.x ids and no others; the BYOK
cost adjustment is applied once per response; the unit suite passes on the
repo venv and on a fresh install.

Changed as a result:

- Developer documents said brainstorm's citation check makes no LLM call. It
  makes one bulk plausibility call on the analysis model when any citation
  is unverified. Corrected.
- A test now checks that the brainstorm facts cap is the smallest of the
  three stage budgets (it fails if `min` is replaced by `max`); the earlier
  assertion only showed that all three were consulted.
- Comments that still described the old effort ceiling, `usage.cost` as the
  whole cost, and o3-pro as the BYOK example were brought into line; the
  `lookup` comment no longer claims a low hallucination rate for a model
  that was never evaluated; the P-FAITH keys note that their sampling values
  are not sent.
- Stale statements in this file were corrected (sections 4.4, 5, 7, 8, 9
  and the table in 10.1).

Left as known limits: the `max_chars` statements and the Click deprecation
recorded above. The repository's automated Codex review last ran on commit
`cb11960`; the commits after it were covered by the reviews recorded in
sections 10 to 12 only.

Merge with a merge commit, not a squash or rebase: section 3.1 gives the
fallback by commit hash (`b137111`), which must stay reachable from
`master`.
