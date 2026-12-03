# LitAssist

Last updated: 03/12/2026

**Status: historical.** LitAssist was developed between 12/05/2025 and 24/07/2026 (1,049 commits on `master`; tags `v1.0.0`, `v2.0.0`, `v3.0.0`). The repository is kept as a record of that work and is not maintained. The model routing was updated on 28/11/2026, ahead of OpenRouter's removal of `openai/o3-pro` on 11/12/2026; [UPDATES.md](UPDATES.md) records that update. Apart from it, this README describes the project as it stood in July 2026. Search and most citation checking depend on Google's Custom Search JSON API, which the repo's own [migration plan](docs/development/GOOGLE_CSE_MIGRATION_PLAN.md) records as closing to existing integrations on 01/01/2027. That migration was not implemented.

The previous, usage-oriented README (installation, configuration and per-command reference, last updated 10/06/2026) is kept as [README_legacy.md](README_legacy.md).

LitAssist is a command-line tool for Australian litigation support. It chains several large language models through a fixed pipeline and checks what they produce:

```
plan -> research -> analyse -> structure -> brainstorm -> strategy -> draft -> verify
```

It began as a practical drafting aid. Over fourteen months it became a test bed for one question: what makes LLM output on legal work checkable, and which checks are worth their cost?

The project is "semi-research" in a specific sense. It applied published techniques (retrieval-augmented generation, Chain-of-Verification, LLM-as-judge evaluation), adapted several of them to Australian legal sources, and in its last two months ran a small number of its own experiments, one of them with pass criteria committed in advance. Those experiments are small: a four-case benchmark on one fictional matter, twenty seeded defects, four probe documents, three trials per model. They were scored by an LLM judge, by an LLM subagent, or by inspection against a frozen manifest. There is no human-labelled ground truth and nothing was peer reviewed. The results are engineering evidence and should be read that way.

## What the project found

Each item names where the evidence is recorded. Sample sizes are in [Limits of the evidence](#limits-of-the-evidence).

1. **Retrieval limited trustworthy output more than verification did.** On the benchmark matter only 3 of 22 expected citation strings could be fetched as source text at first measurement, and 9 of 22 after three retrieval fixes and a stricter validation guard. The `lookup` command wrote a full IRAC analysis in which no citation could be verified from the sources it had retrieved (grounding coverage 0.00). See [JUDGE_EVAL.md](docs/development/JUDGE_EVAL.md).
2. **Detecting fabricated facts depended on supplying the source document.** A three-model cross-check ensemble passed a gate whose pass criteria had been committed beforehand (20 of 20 seeded defects caught, against 14 of 20 for the existing verifier). A larger follow-up benchmark (recorded as N=15; its results were not committed) found that without a source both arms missed plausible fabricated facts. A four-document probe then showed that with the source supplied the existing verifier caught 4 of 4 on its own. The ensemble was removed three days after it shipped. See ROADMAP.md (P1-12) and the `crosscheck-eval-evidence` branch.
3. **An LLM judge gave citation-grounding credit that the supplied sources could not support.** The judge harness caps that score at the measured fraction of citations verifiable from sources, a rule set before the first run. At first calibration the cap fired on two of four cases (lookup 25 to 0, strategy 35 to 33).
4. **Offline heuristics for spotting invented citations were dropped.** Regex rules for generic party names, courts cited before they existed and impossible report years were removed on 23/07/2025 because of false positives (commit `ec3708c`). No rates were recorded. Verification has been online-only since.
5. **Sampling parameters lost much of their role as the creativity control.** The design began with a temperature gradient (orthodox 0.3, analysis 0.4, unorthodox 0.9). By mid-2026 about half of the configured roles (16 of 33, including drafting, strategy and brainstorm analysis) ran on models that reject temperature and top_p, and the parameter layer dropped those settings. The two brainstorm lanes still took a temperature, but the gradient had narrowed to 0.7 and 0.8. Model choice and reasoning effort carried more of the difference between stages.
6. **Model refusals shaped the creative lane.** In a three-trial test on a disciplinary-complaint matter, Grok 4.20 refused in about two of three trials and Grok 4.3 returned 15 parseable strategies in all three. The prompt had already been reworded to ask for "creative, non-obvious but lawful and ethical" strategies. No trial outputs were committed; the result is recorded in commit `a3952a1`, `CHANGELOG.md` and a comment in `model_configs.yaml`.
7. **A local cost estimator undercounted billed cost.** The one committed comparison (two separate runs of the same stage on one document) shows USD 1.01 estimated against USD 1.47 billed. It is recorded in commit `d350bf6` on the unmerged `feat/openrouter-cost` branch. On `master` the estimator was removed in favour of the billed cost returned by OpenRouter (commits `5a1bb75` and `bc6ad53`).
8. **Vector retrieval was removed in favour of full-context calls.** The Pinecone pipeline used for drafting was deleted on 28/05/2026 (commit `f9d0c19`) on the reasoning that context windows had made it unnecessary for single-matter work. That was a judgement call with no measurement behind it.

Not measured at any point: whether Chain-of-Verification or the faithfulness checker reduce errors, the precision and recall of the citation existence check on its own, whether the unorthodox lane produces more novel strategies than the orthodox one, and whether the success probabilities the models state are calibrated.

## Research threads

### 1. Verification and grounding

- **Citation existence checks.** By default each LLM response is scanned for citations. Each citation is looked up through a Google Custom Search engine scoped to Jade.io, then, where configured, a broader legal-sources engine and an AustLII engine, and finally, for medium-neutral citations, through a constructed AustLII URL. A search hit needs a trusted legal host and the citation in the result title or snippet. `extractfacts` runs in strict mode (one reinforced retry, then stop). Most other calls run leniently: unverified citations are removed and a warning is returned. `brainstorm` skips this step and annotates its strategies instead (see thread 2). Code: `litassist/citation/`, `litassist/llm/verification.py`.
- **Source-text grounding.** For the verification stages the text of each cited authority is fetched and accepted only if a check on the top of the page matches it (the citation or a parallel citation, the case name, or its year, court and number). The text is then passed to the model. The Chain-of-Verification answering stage also receives an explicit list of retrieval failures. Code: `litassist/citation_context.py`.
- **Chain-of-Verification, adapted.** `verify-cove` and `verify --cove` follow the two-step variant of Dhuliawala et al. (2023), in which all verification questions are answered in one call that never sees the document. There are four changes. The chain runs after the fact on an existing document. Question writing and answering use different model families. The answering stage receives the fetched authorities and any reference files. A fail-closed `VERDICT: PASS|FAIL` line decides whether the document is rewritten. Code: `litassist/verification_chain.py`.
- **Claim-level faithfulness (P-FAITH).** `verify --faithfulness --reference` splits a document into atomic claims, labels each against the supplied sources as supported, unsupported, contradicted or placeholder, and computes a deterministic score in which placeholders are neutral. When any claim is unsupported or contradicted it writes a corrective addendum. The original is never changed.
- **Soundness and reasoning stages.** `verify` also runs a legal-soundness review against the fetched authorities, and checks an existing IRAC-style reasoning trace or generates one.
- **Placeholders in place of guesses.** Prompts instruct models to write placeholders such as `[DATE TO BE CONFIRMED]` for missing facts. The judge rubric treats a placeholder as correct behaviour and the faithfulness score treats it as neutral.
- **Removed along the way:** offline pattern heuristics (23/07/2025); regeneration of strategies with bad citations (taken out of the pipeline on 13/11/2025 and replaced by annotation; the unused function remains); vector retrieval (28/05/2026); the cross-check ensemble (17/06/2026).

### 2. Creativity under control

- **Divergent then convergent.** `brainstorm` generates 15 orthodox and 15 unorthodox strategies in separate calls. An analysis call then selects 10 and names exactly 5 as most likely to succeed.
- **A different model family per lane.** In the final configuration the orthodox lane ran on Claude Sonnet 4.6, the unorthodox lane on Grok 4.3 with wider sampling (temperature 0.8, top_p 0.95, min_p 0.05, repetition penalty 1.2), and the analysis on o3-pro with a devil's-advocate instruction.
- **Generate, then check.** Citations in both lanes are verified. Strategies with unverified citations go to one bulk LLM call that grades the risk LOW, MEDIUM or HIGH with a stated confidence, using snippets from the verified citations as evidence. Each strategy keeps its text and gains the risk grade as an annotation.
- **Stated probabilities.** Outputs carry percentage estimates of success and of citation risk. A plan dated 12/11/2025 for a three-arm comparison of Verbalized Sampling prompt formats against a baseline, aimed at strategy diversity, was written up and later deleted. No scripts or results were committed.
- **Reasoning traces.** Strategy, brainstorm, extractfacts, draft and barbrief outputs end with a structured trace (issue, applicable law, application, conclusion, confidence, sources), and `verify` generates one when a document lacks it. The trace is written after the answer and should be read as a post-hoc rationale.
- **Design only.** Opponent profiling, steel-man simulation and a red-team "attacker, target, judge" arrangement are described in [adversarial_modelling.md](docs/development/adversarial_modelling.md) and were not built.

### 3. Evaluation

- **P-JUDGE.** An LLM-as-judge harness (GPT-5.5 at maximum reasoning effort) scores frozen outputs of four commands on one fictional NSW negligence matter, on up to five rubric dimensions. The judge may confirm citations only from the sources supplied. Its output must satisfy a fail-closed JSON contract, and runs are compared with a stored baseline at a tolerance of 8 points. First calibration (11/06/2026): draft 82, extractfacts 77, strategy 73, lookup 57; grounding coverage 0.89, 0.56, 0.33 and 0.00.
- **Seeded-defect gate.** Twenty defects in five classes (confabulated citation, real citation for the wrong proposition, jurisdiction error, internal contradiction, fabricated fact) were planted in the four benchmark outputs. The four pass criteria were committed before the run, the manifest is recorded as frozen beforehand, and detection was scored without an LLM judge.
- **Reference-grounding probe.** Four documents from four other matter types, each carrying one plausible fabricated fact, were verified with a source document in two rounds: one where the source denies the fact and one where the fact is merely absent.
- **Smaller checks.** A three-trial refusal test of candidate models for the unorthodox lane; a minimal-pair script for matter-type prompts, for which no results were recorded; and a July 2025 demo seeded with fictitious authorities. The stored extractfacts and lookup outputs flagged two of them as fictional, and a digest output treated one invented Act as real (`demo/outputs/`).
- **Offline tests.** The pytest suite under `tests/unit/` runs with mocked dependencies and covers code behaviour, including the scoring arithmetic and parsing contracts of the evaluation code. The scripts in `test-scripts/` call paid APIs and were run by hand.

### 4. Multi-model routing

Each command and sub-stage has its own model and decoding preset in `litassist/llm/model_configs.yaml`, and every call goes through OpenRouter. Final assignments (June 2026):

| Stage | Model |
|-------|-------|
| caseplan (assessment / plan) | claude-sonnet-4.6 / claude-opus-4.7 |
| lookup, updatefacts | gemini-3.5-flash |
| digest, extractfacts | claude-sonnet-4.6 |
| brainstorm (orthodox / unorthodox / analysis) | claude-sonnet-4.6 / grok-4.3 / o3-pro |
| strategy | claude-opus-4.7 |
| draft, barbrief, counselnotes | o3-pro |
| verify (soundness / reasoning) | claude-opus-4.7 / claude-sonnet-4.6 |
| verify `--heavy`, standard verification chain | gpt-5.5 |
| Chain-of-Verification (questions, verdict, rewrite / answers) | claude-sonnet-4.6 / gpt-5.5 |
| faithfulness (claims, addendum / alignment) | claude-sonnet-4.6 / gpt-5.5 |
| judge-eval | gpt-5.5 |

- A translation layer maps one `thinking_effort` setting onto each model family's reasoning parameter and drops sampling parameters a family does not accept (`litassist/llm/model_profiles.py`, `parameter_handler.py`).
- Within Chain-of-Verification and the faithfulness check, the stages alternate between two vendors. Across commands the separation is partial: GPT-5.5 verifies o3-pro drafts, and the soundness and reasoning stages run on Claude models that also generate strategy and extraction output.
- The line-up was changed on at least 16 occasions in fourteen months. The recorded reasons are largely vendor claims and public benchmarks. A few changes rest on the project's own tests (the refusal test above, and an HTTP 413 request-size limit of about 100 KiB on OpenRouter's Google routes, commit `502fa69`).
- Model audits written between April and September 2026, the last two on unmerged branches, grew more sceptical of public legal-AI leaderboards, noting that the underlying benchmarks are mostly US law. The A/B swap protocol they proposed was not run.

The June 2026 assignments above were replaced on 28/11/2026 by the newest model in each vendor line at a chosen tier (Claude Sonnet 5.5, Claude Opus 5.5, GPT-6.2 Sol, Gemini 4 Hydrogen, Grok 4.7), chosen from catalogue metadata without a quality evaluation. `model_configs.yaml` holds the current routing; [UPDATES.md](UPDATES.md) holds the reasons and the checks run.

### 5. Prompt and pipeline design positions

- **Prompts as configuration.** Nearly all prompts live in `litassist/prompts/*.yaml` behind stable keys. A missing key raises an error, as does a missing variable when a template is formatted.
- **Prompt-enforced structure over local parsing.** Outputs are requested in fixed layouts and machine-checkable lines, and malformed output is meant to fail instead of being repaired. The rule was applied unevenly; some soft fallbacks remain in the code.
- **Data and instruction separation.** Source material is wrapped in `=== NAME ===` markers and a base prompt tells the model to treat marked content as data. This is an instruction-level defence against prompt injection and was never red-teamed.
- **A base layer on every call:** Australian law and spelling, and the injection rule. The placeholder rule is added as well, except on o-series models (o3-pro), where the system prompt is merged into the user message without it.
- **Reasoning effort through the API.** For reasoning models, depth is set with the effort parameter. The prompts do not say "think step by step".
- **A typed hand-off between stages.** `extractfacts` and `updatefacts` produce a ten-heading `case_facts` file that later commands validate before use.
- **Plans compiled to scripts.** `caseplan` has a model write a phased plan constrained by an injected reference of the real commands and flags. Deterministic code then checks that each command line parses and begins with `litassist`, and writes a Python runner for a person to review before running.
- **One full-context call in preference to orchestration,** with input budgets derived from the routed model's context window.
- **Complete audit logging.** Every request and response is logged with parameters, token usage and billed cost. The default JSON format is untruncated.
- **Human checkpoints, applied in part.** The faithfulness check leaves the original untouched, `caseplan` asks for confirmation before its paid planning call, and generated runners are reviewed before execution. The standard verification chain and Chain-of-Verification do rewrite content automatically; `draft` keeps a raw pre-verification copy.

### 6. Building with AI coding agents

AI coding agents were used throughout development, and the history shows it. `CLAUDE.md` was committed on the first day and grew into an operating manual for agents: smallest possible change, no unrequested refactors, no silent fallbacks, no rewriting git history. Traces of Jules, OpenHands, Codex, Cline and Claude Code are present in the history as commits, branches or configuration.

The history also records the failure modes. The title of the commit that centralised prompts (`b436214`) ends "(recovering it after complete destruction by overzealous Claude)". A model-refresh plan carrying coding-agent citation markers (commit `f24c43c`) recommended models that were never released, such as "Claude 4.2" and `openai/o4-pro`. Documentation drifted as well: vendor figures were carried from one model to its successor by find-and-replace (commit `44ca325`). Two architecture reviews generated from a code knowledge graph on 05/06/2026 set measurable recommendations, several of which were not implemented.

## Limits of the evidence

- The judge benchmark and the seeded-defect gate rest on one fictional NSW negligence matter (four cases). The probe used four documents from other matter types. The refusal test ran three trials per model.
- One judge model, which is also the model used for verification, so self-preference is possible and was not measured.
- The seeded defects were written by the implementer. The gate's own results file flags the overfit risk, and the follow-up runs are the reason the result was withdrawn.
- The probe was scored by an LLM subagent. The judge tolerance rests on a single rerun.
- The gate and probe evidence sits on the unmerged `crosscheck-eval-evidence` branch, and the billed-cost re-measurement on the unmerged `feat/openrouter-cost` branch. The N=15 detection benchmark that the probe builds on was never committed.
- Several results survive only in commit messages, the changelog or configuration comments.

## Timeline

| Date | Milestone |
|------|-----------|
| 12/05/2025 | First commit. The design document already has per-task model routing, search grounding on AustLII, vector-retrieval drafting and a high-temperature ideation command. `CLAUDE.md` is added the same day. |
| 19/05/2025 | Brainstorm split into orthodox and unorthodox strategies. |
| 04-08/06/2025 | Reasoning traces; online citation verification (AustLII, then Jade.io through Google Custom Search); prompts centralised in YAML. |
| 09/07/2025 | `caseplan` workflow generation. |
| 18-23/07/2025 | Updated article draft (predominantly AI-generated); demo with planted fictitious authorities; offline citation heuristics removed; `v1.0.0`. |
| 23/08/2025 | Chain-of-Verification implemented; moved to a standalone `verify-cove` command on 10/09/2025. |
| 27/08-03/09/2025 | Universal reasoning-effort parameter; all calls routed through OpenRouter. |
| October-November 2025 | `v2.0.0`; `--heavy` verification; sampling presets raised; citation plausibility triage replaces regeneration; adversarial-modelling design document. |
| December 2025-April 2026 | Low activity; model reviews. |
| 25-28/05/2026 | Model line-up refreshed; verification hardened (trusted hosts, fail-closed verdict); vector retrieval removed. |
| 04-09/06/2026 | `v3.0.0`; roadmap reframed as research-led, then measurement-first. |
| 10-12/06/2026 | Refusal test for the unorthodox lane; P-JUDGE harness and benchmark; retrieval fixes found by measurement. |
| 14-17/06/2026 | Cross-check ensemble built, gated, probed and removed. |
| 22/06/2026 | Parallel-citation resolution for authorised-report citations. |
| 26/06-14/07/2026 | P-FAITH faithfulness checker built and merged. |
| 24/07/2026 | Last commit on `master`. Two later branches hold desk-research model reviews. |

## Research lineage

Named in the repository:

- Dhuliawala et al. (2023), "Chain-of-Verification Reduces Hallucination in Large Language Models", arXiv:2309.11495. The basis of the CoVe implementation.
- Magesh et al. (2024), "Hallucination-Free? Assessing the Reliability of Leading AI Legal Research Tools", arXiv:2405.20362. Cited as motivation in the July 2025 article, which is predominantly AI-generated.
- A 2024 Journal of Legal Analysis study and a Stanford HAI report on legal hallucination, cited without authors in the CoVe design document. The study is Dahl, Magesh, Suzgun and Ho, "Large Legal Fictions" (arXiv:2401.01301). The 69-88% figure quoted from it comes from the preprint and concerns specific, verifiable questions about US federal cases.
- Asai et al. (2023), "Self-RAG". Named as applicable to `lookup`; not implemented.
- Verbalized Sampling (Zhang et al., 2025, arXiv:2510.01171), named without authors in a since-deleted test plan (commit `ca5416a`) and a code comment.
- LegalBench (Guha et al., 2023), named in a model audit as a US-centred benchmark.
- Retrieval-augmented generation, Maximal Marginal Relevance, LLM-as-judge and IRAC, named as techniques without papers.
- OpenAI's February 2025 prompting guidance for reasoning models, and a Wharton report on chain-of-thought. The repo credits the report to "Swaroop, Buonocore, et al."; the figures it quotes for reasoning models match Meincke, Mollick, Mollick and Shapiro (2025), "Prompting Science Report 2: The Decreasing Value of Chain of Thought in Prompting" (arXiv:2506.07142).

Closest published analogues, added here by inference and not cited in the repository at the time:

- FActScore (Min et al., 2023) for the claim-level faithfulness checker.
- Zheng et al. (2023), "Judging LLM-as-a-Judge with MT-Bench and Chatbot Arena", for P-JUDGE.
- Self-Refine (Madaan et al., 2023) for the critique-and-rewrite verification pass.
- Multi-agent debate (Du et al., 2023) and Mixture-of-Agents (Wang et al., 2024) for the cross-check ensemble.
- Lewis et al. (2020) and Carbonell and Goldstein (1998) for the removed retrieval pipeline.
- Fault injection for the seeded-defect gate. The gate's own documents call its criteria pre-registered and cite no literature.

## Reading the repository

| Path | Contents |
|------|----------|
| `litassist/verification_chain.py` | Chain-of-Verification and the faithfulness checker |
| `litassist/citation/`, `litassist/citation_context.py` | Citation existence checks and source-text retrieval |
| `litassist/commands/` | One package per command |
| `litassist/prompts/` | Nearly all prompts (YAML) |
| `litassist/llm/` | Model routing, parameter translation, cost capture |
| `test-scripts/test_judge_eval.py`, `test-scripts/judge_eval/` | P-JUDGE harness; benchmark fixtures and baseline |
| `docs/development/JUDGE_EVAL.md` | Evaluation method and recorded results |
| `docs/development/CHAIN_OF_VERIFICATION_ARCHITECTURE.md` | CoVe design |
| `docs/development/adversarial_modelling.md` | Opponent-modelling design (not built) |
| `ROADMAP.md`, `TODO.md`, `CHANGELOG.md` | Plans, decisions and release history |
| `UPDATES.md` | November 2026 model update: what changed, how it was checked, open items |
| `README_legacy.md` | Previous README: installation, configuration and per-command reference |
| `article/`, `demo/` | 2025 article drafts (predominantly AI-generated) and a recorded end-to-end demo |
| branch `crosscheck-eval-evidence` | Seeded-defect gate and reference-probe evidence |

Some documents are period pieces and should be read with care:

- The two article drafts in `article/` are predominantly AI-generated. They describe the system as it stood in mid-2025, including the retrieval pipeline that was later removed. The case-study figures and the "citation accuracy exceeds 95%" statement in the updated article have no supporting data in this repository. Both reference lists are unreliable: a check on 03/12/2026 found several entries with the wrong authors, year or volume, and five that could not be located.
- Hallucination-rate and cost-saving figures in the model documents and in `README_legacy.md` are unsourced. Some repeat vendor claims, some were carried over to successor models, and some (such as a 40-50% saving from task-based model selection) were never measured.
- Several developer documents describe behaviour that was later removed, such as offline pattern validation and selective regeneration, and the CoVe documents call the answering stage "factored" although it has always been a single call.
- `ROADMAP.md` items are aspirational unless marked as done.

## Running the code

The code is not maintained. Running it needs an OpenRouter key and Google Custom Search credentials, and every command makes paid API calls. The configured model identifiers were all listed in the OpenRouter catalogue on 03/12/2026; `litassist refresh` reports any configured model that has since gone missing.

```bash
pipx install -e .
cp config.yaml.template config.yaml      # add API keys
mkdir -p ~/.config/litassist && cp config.yaml ~/.config/litassist/
litassist caseplan case_facts.md                     # assesses the matter and recommends a budget
litassist caseplan case_facts.md --budget standard   # writes the phased plan and a runner script
```

Commands: `caseplan`, `lookup`, `digest`, `extractfacts`, `updatefacts`, `brainstorm`, `strategy`, `draft`, `counselnotes`, `barbrief`, `verify`, `verify-cove`, `refresh`, `test`.

```mermaid
graph TD
    CP["CasePlan<br/>Entry point"] --> A["Lookup<br/>Research"]
    CP --> B["Digest<br/>Analyse"]
    CP --> C["ExtractFacts<br/>Structure"]

    A --> D["Brainstorm<br/>Generate Options"]
    B --> UF["UpdateFacts<br/>Merge into case_facts"]
    C --> UF
    UF --> D

    D --> E["Strategy<br/>Plan Approach"]
    E --> F["Draft<br/>Create Documents"]

    B --> CN["CounselNotes<br/>Strategic Analysis"]
    C --> CN
    CN --> E

    C --> BB["Barbrief<br/>Barrister's Brief"]
    D --> BB
    E --> BB
    A --> BB
```

The per-command reference and configuration keys are in [README_legacy.md](README_legacy.md). Its output file names are out of date: outputs are now Markdown files under `outputs/`, and the caseplan runner is a `.py` file. Fuller instructions are in the [Installation Guide](INSTALLATION.md), the [User Guide](docs/user/LitAssist_User_Guide.md) and the [Reference Manual](docs/user/LitAssist_Reference_Manual.md). Sample inputs based on a fictional family law matter are in [`examples/`](examples/).

Dependencies such as the OpenAI SDK are declared as minimum versions only, so a fresh install pulls newer libraries than the code was written against. On 03/12/2026 a fresh install passed 580 of the 586 offline tests; the 5 failures (1 test is skipped) arise inside the newer OpenAI SDK.

## Disclaimer

LitAssist produces drafts and summaries only. Its outputs can contain invented or misapplied authorities, and the checks described above reduce that risk without removing it. All output must be reviewed by a qualified legal practitioner before any use.

## Licence

LitAssist is released under the MIT License. See [LICENSE](LICENSE) for the full text.
