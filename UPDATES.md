# LitAssist updates

Last updated: 28/11/2026

Single record of the November 2026 maintenance work: what was audited, what
was changed, how it was checked, and what is still open. Later work in this
series is added here rather than in new report files.

## 1. Starting point (28/11/2026)

- Last commit on `master` was `fab7282` (24/07/2026). The unit suite passed
  (586 tests, offline).
- `openai/o3-pro` carries `expiration_date: 2026-12-11` (11/12/2026) in
  OpenRouter's `/api/v1/models` catalogue. It was the model for five config
  keys.
- The other five configured models were still listed with no expiry, but each
  had newer releases in the same family.
- `model_profiles.py` did not recognise GPT-5.6+, GPT-6.x or Claude 5.x ids, so
  none of those could be configured safely (details in 2.3).

## 2. Changes

Branch: `chore/model-update-2026-11`. Nothing has been pushed.

### 2.1 Model routing (`litassist/llm/model_configs.yaml`)

| Config key | Before | After |
|---|---|---|
| `draft` | `openai/o3-pro` | `anthropic/claude-opus-4.7` |
| `barbrief` | `openai/o3-pro` | `openai/gpt-5.5` |
| `counselnotes` | `openai/o3-pro` | `openai/gpt-5.5` |
| `brainstorm-analysis` | `openai/o3-pro` | `openai/gpt-5.5` |
| `strategy-analysis` | `openai/o3-pro` | removed (see 2.2) |
| `updatefacts` | `google/gemini-3.5-flash` | `google/gemini-3.6-flash` |
| `lookup` | `google/gemini-3.5-flash` | `google/gemini-3.6-flash` |
| `lookup-irac` | `google/gemini-3.5-flash` | `google/gemini-3.6-flash` |
| `lookup-broad` | `google/gemini-3.5-flash` | `google/gemini-3.6-flash` |

No decoding parameter was added to or removed from a moved key, as the header
of that file requires. Unchanged: `anthropic/claude-sonnet-4.6` (12 keys),
`anthropic/claude-opus-4.7` (`strategy`, `verify-soundness`, `caseplan`),
`openai/gpt-5.5` (8 keys including `judge-eval`), `x-ai/grok-4.3`.

Selection rule for this step: only models that were already configured and
already had a correct parameter profile, so the swap could land before the
cut-off with no Python change. It is a least-change choice, not a quality
ranking; no evaluation was run.

Reasons for the targets:

- Both replacement models already had correct parameter profiles, so the
  o3-pro swap needed no Python change and could land before the cut-off.
- `draft` went to Opus 4.7, not GPT-5.5, because draft output is checked by
  the inline verifier (`verification` / `verification-heavy`,
  `litassist/verification_chain.py:84-86`) and scored by `judge-eval`, and
  both of those run on GPT-5.5. Opus 4.7 is also the `verify-soundness`
  model, so a draft later passed to standard `litassist verify` (without
  `--heavy`) has its soundness checked by the model that wrote it. That
  check is a separate, opt-in command.
- `brainstorm-analysis` on GPT-5.5 is verified by GPT-5.5 when
  `brainstorm --verify` is used. Accepted as a known limit; `--verify` is
  opt-in.
- Gemini 3.6 Flash has the same `supported_parameters`, context window
  (1,048,576) and effort tiers as 3.5 Flash in the catalogue, at
  USD 0.75 / 3.75 per million tokens against 1.50 / 9.00. Google's
  deprecations page, as read on 28/11/2026, says requests to the 3.5 Flash
  endpoint are already routed to 3.6 Flash.

### 2.2 Removed `strategy-analysis`

No code requests this key. `git grep` finds it only in `model_configs.yaml`
and docs; `strategy/core.py` calls `for_command("strategy")` only. It was
removed rather than repointed because `litassist test` and `litassist refresh`
check every configured id against the catalogue and fail if one is missing,
so a dead key holding a retired id would break both commands.

### 2.3 Family dispatch (`litassist/llm/model_profiles.py`)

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
`temperature`, `top_p` and `top_k` are dropped.

The family keys keep their old names, so `claude_opus_4_8` now also means
"Claude 5.x" and `gpt5.5` also means "GPT-5.6+ and GPT-6.x". Renaming them
would touch `parameter_handler.py` and the tests for no change in behaviour.

### 2.4 Tests

- `tests/unit/test_model_config_sampling.py`: the guard now also fails when a
  config sets `thinking_effort` for a model whose capabilities list
  `reasoning` and the filtered request contains no `reasoning`. Previously a
  silently dropped effort passed the suite.
- `tests/unit/test_model_parameters.py`: three tests added and one extended.
  They pin the family for Claude 5.x and GPT-5.6+/6.x ids, check that older
  ids did not move, and check the filtered parameters for
  `anthropic/claude-sonnet-5.5` and `openai/gpt-6.2-sol`.

### 2.5 Regenerated capabilities

`litassist refresh` was run after the YAML change. It rewrote
`litassist/llm/model_capabilities.yaml` from the live catalogue: `o3-pro` and
`gemini-3.5-flash` entries dropped, `gemini-3.6-flash` added, and
`supported_parameters` for the remaining models updated to what OpenRouter
lists now.

### 2.6 Comments corrected

- `litassist/commands/brainstorm/core.py`: the facts-size guard comment said
  the analysis stage is routed to the smallest-window model. That is no longer
  true (GPT-5.5 has 1,050,000 tokens; the orthodox and unorthodox models have
  1,000,000). The comment now states what the guard does and does not cover.
  The code is unchanged.
- `tests/unit/test_brainstorm_internals.py` and
  `tests/unit/test_model_parameters.py`: comments no longer name o3-pro as a
  configured model.
- `litassist/llm/parameter_handler.py` and `litassist/llm/model_profiles.py`:
  comments now mention the widened families, and no longer say OpenRouter
  has no `max` effort tier (the catalogue now lists one; sending it is
  untested, so `max` still maps to `xhigh`).

## 3. Behaviour changes to expect

These follow from leaving the `openai_reasoning` family (o3-pro), read from
source:

- `draft`, `barbrief`, `counselnotes` and the brainstorm analysis stage now
  receive a real system message. For o3-pro the system prompt was merged into
  the first user message with the `base.australian_law` and
  `base.anti_injection` prompts only; other families also get
  `base.anti_hallucination` (`litassist/llm/client.py:100-177`).
- `verbosity: "high"` on `draft` and `barbrief` now reaches the model. It was
  dropped for the `openai_reasoning` family (the verbosity skip set in
  `litassist/llm/parameter_handler.py`).
- Context windows for these commands grow from 200,000 tokens to 1,000,000
  (Opus 4.7) or 1,050,000 (GPT-5.5). Size limits derived from the window grow
  with them: the draft preflight limit (`litassist/commands/draft/core.py`,
  70% of the window)
  and the input budgets from `LLMClientFactory.get_input_budget_for_command`
  (80% of the window).
- Listed price per million tokens (input / output, USD) for the four moved
  commands: 20 / 80 before; 5 / 30 on GPT-5.5 and 5 / 25 on Opus 4.7 after.
  The catalogue lists GPT-5.5 at 10 / 45 for prompts above 272,000 tokens;
  `model_capabilities.yaml` records only the base price.

Any change in output quality should be read with the first two points in
mind: the prompt structure changed as well as the model.

## 4. Verification

- Unit tests: 589 passed (586 existing plus 3 new). 567 were run from a
  scratch working directory so that test artefacts did not land in the repo's
  `outputs/`; the 22 parametrised cases in `test_prompt_validation.py` resolve
  paths against the working directory and were run from the repo root.
- `ruff check` with the repo venv's ruff (0.11.9): clean.
- `yamllint` on both YAML files: clean.
- Routing check: every `openai/`, `anthropic/`, `google/` and `x-ai/` id in
  the catalogue snapshot of 28/11/2026 (121 ids, `:batch` variants excluded)
  was passed through `get_model_parameters` with `temperature`, `top_p`,
  `thinking_effort: max` and `verbosity: high`, and compared with the id's
  `supported_parameters` and `supported_efforts`. Ids with a mismatch
  (sampling sent but not listed, reasoning listed but not sent, or an effort
  tier not listed) fell from 50 to 22. No configured id changed family.
  `verbosity` sent to a model that does not list it was not counted, because
  the parameter layer deliberately does not gate verbosity on the catalogue.

Not done:

- No live LLM call was made. Whether OpenRouter rejects or strips an
  unsupported sampling parameter was not tested.
- `litassist test` was not run.
- The judge-eval harness was not run, so there is no quality comparison
  between o3-pro and its replacements on the Harper fixtures.

## 5. Known limits left in place

- `BYOK_REQUIRED_MODELS` in `litassist/cli.py` still lists `openai/o3-pro`.
  The reminder only fires for configured models, so the entry is inert.
  Removing it means rewriting two tests in `tests/unit/test_cli_command.py`
  that rely on it.
- 22 catalogue ids are still handled incorrectly by the parameter layer and
  none is configured: `openai/gpt-5.2*`, `gpt-5.3-codex`, `gpt-5.4*`,
  `gpt-5-mini`, `gpt-5-nano`, `gpt-5-image*`, `gpt-chat-latest`, `gpt-oss-*`
  and `google/gemma-4-*`. Check with `litassist refresh` and the sampling
  guard test before configuring any of them.
- The brainstorm facts guard is sized against the analysis model only
  (see 2.6). Its cap is 2,940,000 characters, about 84% of the
  1,000,000-token windows of the orthodox and unorthodox models.
- `:batch` variants of Opus 4.7/4.8 and of `gpt-5` / `gpt-5-pro` fall through
  to sampling families. They are batch-endpoint ids and are never configured.
- The widened patterns are prefix matches (`re.match`), so a future id such
  as a reasoning-less `gpt-6` chat variant would be given the `gpt5.5`
  profile. No such id exists in the catalogue.
- Two source comments still mention o3-pro and were left as they are: the
  rationale for the 70% draft preflight in
  `litassist/commands/draft/core.py`, and the BYOK example in
  `litassist/prompts/capabilities.yaml`.
- `max` effort is sent as `xhigh` for the `gpt5.5` and Opus families although
  the catalogue now lists a native `max` tier for several of them.
- Documentation still names `o3-pro` and `gemini-3.5-flash` as current. About
  160 references across some 20 files under `README.md`, `INSTALLATION.md`,
  `CLAUDE.md`, `docs/user/` and `docs/development/` were left untouched;
  `model_configs.yaml` is the source of truth. `README.md` line 144 (BYOK
  note listing the o3-pro commands) and the model tables in
  `docs/development/MODEL_CONFIGURATION.md` and
  `docs/user/LitAssist_Reference_Manual.md` are the most visible ones. The
  cleaner fix is to replace those tables with a pointer to the YAML, which is
  a separate piece of work. `CLAUDE.md` requires that documentation pass
  before a pull request is opened.
- `CHANGELOG.md` and `TODO.md` were not edited; this file is the record.
- Pull requests #97 and #98 (model reviews from July and September 2026)
  recommend replacement ids that have since been superseded and can be
  closed.

## 6. Open items from the audit, not started

In priority order.

1. Google Custom Search JSON API stops for existing customers on 01/01/2027.
   Four modules call it: `litassist/cli.py` (`litassist test`),
   `litassist/citation/google_cse.py` (citation verification for every
   command), `litassist/citation_context.py` and
   `litassist/commands/lookup/search.py`. `lookup` has no other search
   backend; citation verification falls back only to direct AustLII URLs.
   The migration plan in `docs/development/GOOGLE_CSE_MIGRATION_PLAN.md` has
   not been started.
2. `litassist/citation/google_cse.py` catches every exception and returns
   "not found", which `verify.py` then caches. A quota error or the shutdown
   in item 1 will be reported as an unverifiable citation.
3. AustLII fetches were challenged by Cloudflare (HTTP 403) on 28/11/2026 for
   plain `requests` and for `curl_cffi` with both `chrome136` and `chrome`.
   Not yet known whether that is specific to this network.
4. As observed on 28/11/2026, a fresh install resolves `openai` 3.60, under
   which five tests in
   `tests/unit/test_llm_retry_logic.py` fail because they build SDK
   exceptions from bare `Mock()` objects. Runtime code is not affected.
5. The local `.git/hooks/pre-commit` calls whatever `ruff` and `pytest` are
   first on `PATH`, and skips pytest for YAML-only commits. There is no ruff
   configuration, so a current ruff reports about 1,188 findings that ruff
   0.11.9 does not.
6. Unit tests write command outputs into `outputs/` under the working
   directory, mixing test artefacts with real outputs.
7. `litassist test` and `litassist refresh` check that configured ids exist
   but do not report `expiration_date`.
8. Further model moves, each needing an evaluation run first:
   `openai/gpt-5.5` to `openai/gpt-6.2-sol` for the verification keys, with
   `judge-eval` moved last and re-baselined; Sonnet 4.6 and Opus 4.7 to their
   5.5 successors. `extractfacts` would lose `temperature: 0` on any Claude
   newer than Sonnet 4.6. Grok 4.3 stays unless the refusal harness passes on
   a newer release.
9. Smaller items: unused `aiohttp` and `reportlab` in `requirements.txt`;
   `pytz` replaceable by `zoneinfo`; CI runs only on pull requests with
   action versions three majors old; neutral-citation patterns cannot match
   court codes containing digits (`FedCFamC*`); `docs/legislation/FOIA.md` is
   a superseded compilation; `ROADMAP.md` and `TODO.md` carry items for
   features that were removed.
