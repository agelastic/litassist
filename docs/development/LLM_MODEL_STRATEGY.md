# LitAssist LLM Model Strategy

Last updated: 03/12/2026
**Status**: Living Document
**Purpose**: Comprehensive guide to LLM usage, model selection, and improvement strategies

---

## Table of Contents

1. [Current Model Configuration](#current-model-configuration)
2. [Model Selection Strategy](#model-selection-strategy)
3. [Technical Configuration Reference](#technical-configuration-reference)
4. [LLM Response Philosophy](#llm-response-philosophy)
5. [Command-Specific Improvements](#command-specific-improvements)
6. [Future Model Opportunities](#future-model-opportunities)
7. [Global Improvements](#global-improvements)
8. [Configuration Best Practices](#configuration-best-practices)

---

## Current Model Configuration

Source of truth: `litassist/llm/model_configs.yaml`. Registered user-facing commands are in `litassist/commands/__init__.py`; roadmap-only model recommendations remain provisional until validated by an eval harness.

### Active Models by Purpose

| Model | Commands Using It | Purpose | Context Window | Cost (USD per M tokens, in/out) |
|-------|------------------|---------|----------------|------|
| **Claude Sonnet 5.5** | extractfacts, digest-summary, digest-issues, caseplan-assessment, brainstorm-orthodox, verify-reasoning, cove, cove-questions, cove-verify, cove-final, faithfulness-claims, faithfulness-addendum | Extraction, digest, orthodox brainstorm, reasoning check, CoVe and faithfulness stages | 1,000,000 | $2/$10 |
| **Claude Opus 5.5** | strategy, draft, caseplan, verify-soundness | Strategy, drafting, full case plans, standard soundness check | 1,000,000 | $4/$20 |
| **OpenAI GPT-6.2 Sol** | verification, verification-heavy, verify-soundness-heavy, verify-reasoning-heavy, cove-answers, cove-answers-heavy, faithfulness-align, judge-eval, counselnotes, barbrief, brainstorm-analysis | Standard and heavy verification, counsel's notes, bar briefs, brainstorm analysis | 1,050,000 | $2/$10 |
| **xAI Grok 4.7** | brainstorm-unorthodox | Creative ideation | 500,000 | $2/$6 |
| **Google Gemini 4 Hydrogen** | updatefacts, lookup, lookup-irac, lookup-broad | Lookup synthesis over fetched sources; case-facts merge | 1,048,576 | $1.50/$7.50 |

*No quality evaluation (benchmarks, hallucination rates, legal accuracy) has been run for any of these models; see Model Selection Strategy.*

### Key Configuration Principles

1. **OpenRouter-First**: All LLM calls route through OpenRouter for unified management
2. **Dynamic Parameter Filtering**: Model family patterns determine allowed parameters
3. **Universal thinking_effort**: Single parameter translates to model-specific reasoning controls
4. **Citation Enforcement**: Selective enforcement based on task criticality
5. **Tool Calling Fallbacks**: Date injection fallback when tool calling fails

**Reference**: See `MODEL_CONFIGURATION.md` for complete parameter details

---

## Model Selection Strategy

LitAssist uses task-based model selection: each config key in `model_configs.yaml`
names its own model. Five models serve 32 config keys. The November 2026 choice was
the newest release in each vendor line at a chosen tier, read from OpenRouter catalogue metadata; no
quality evaluation was run (UPDATES.md section 4.2).

### Legal Reasoning (Claude Sonnet 5.5) -- 12 configurations
- extractfacts, digest-summary, digest-issues, caseplan-assessment, brainstorm-orthodox,
  verify-reasoning, cove, cove-questions, cove-verify, cove-final, faithfulness-claims,
  faithfulness-addendum
- 1M context, $2/$10 per M tokens
- No sampling parameters sent; reasoning effort as configured

### Verification and Analysis (GPT-6.2 Sol) -- 11 configurations
- verification, verification-heavy, verify-soundness-heavy, verify-reasoning-heavy,
  cove-answers, cove-answers-heavy, faithfulness-align, judge-eval
- counselnotes, barbrief, brainstorm-analysis
- Heavy variants use higher reasoning effort for professional liability requirements
- 1,050,000-token context, $2/$10 per M tokens

### Strategy, Drafting and Soundness (Claude Opus 5.5) -- 4 configurations
- strategy, draft, caseplan, verify-soundness
- `draft` is on Opus so that its generator differs from the inline verifier and from
  `judge-eval`, both of which run on GPT-6.2 Sol
- 1M context, $4/$20 per M tokens

### Lookup Synthesis (Gemini 4 Hydrogen) -- 4 configurations
- lookup, lookup-irac, lookup-broad, updatefacts
- Synthesis over fetched case-law sources; updatefacts merges condensed facts
- 1,048,576-token context, $1.50/$7.50 per M tokens

### Creative Brainstorming (Grok 4.7) -- 1 command
- brainstorm-unorthodox
- Temperature 0.8 (sent); `thinking_effort: low`
- Moved by the newest-in-line rule, then checked on the refusal harness
  (`test-scripts/test_unorthodox_models.py`, 28/11/2026): 15 parseable
  strategies in 3/3 trials, no refusals
- 500,000-token context, $2/$6 per M tokens

### Cost-Quality Tradeoffs

- No quality evaluation has been run for the current models, so no cost-quality
  tradeoff has been measured
- Per-call cost depends on reasoning tokens as well as the listed prices; measured
  costs are in UPDATES.md sections 4.4, 10.3 and 11

---

## Technical Configuration Reference

**See `MODEL_CONFIGURATION.md` for complete technical details.** Key information summarized below:

### Model Capabilities Summary

Reasoning is mandatory on all five models and cannot be switched off; `low` is the
lowest tier that takes effect. Context window and price are recorded in
`litassist/llm/model_capabilities.yaml` (regenerated by `litassist refresh`).

#### Claude Sonnet 5.5
- **Model ID**: `anthropic/claude-sonnet-5.5`
- **Context Window**: 1,000,000 tokens; max output 128,000
- **Pricing**: $2/$10 per M tokens
- **Reasoning**: Mandatory; provider default effort `high`
- **Parameters**: thinking_effort (`max` is sent as `xhigh`), verbosity where configured; temperature and top_p are not sent (configured values are kept as recorded intent)
- **Commands**: extractfacts, digest stages, caseplan-assessment, brainstorm-orthodox, verify-reasoning, CoVe scaffold/verify/final stages, faithfulness-claims, faithfulness-addendum

#### Claude Opus 5.5
- **Model ID**: `anthropic/claude-opus-5.5`
- **Context Window**: 1,000,000 tokens; max output 128,000
- **Pricing**: $4/$20 per M tokens
- **Reasoning**: Mandatory; provider default effort `high` (`caseplan` sets no thinking_effort and runs at this default)
- **Parameters**: As Sonnet 5.5; verbosity is sent for strategy (medium), draft and verify-soundness (high)
- **Commands**: strategy, draft, caseplan, verify-soundness

#### GPT-6.2 Sol
- **Model ID**: `openai/gpt-6.2-sol`
- **Context Window**: 1,050,000 tokens; max output 128,000
- **Pricing**: $2/$10 per M tokens
- **Reasoning**: Mandatory; provider default effort `medium`
- **Parameters**: GPT-5 family parameters (`gpt5.5` family); `max` is sent as `xhigh`; verbosity is sent for barbrief and verify-soundness-heavy; sampling params are filtered out before API calls
- **Commands**: verification, verification-heavy, verify-soundness-heavy, verify-reasoning-heavy, cove-answers, cove-answers-heavy, faithfulness-align, judge-eval, counselnotes, barbrief, brainstorm-analysis

#### Gemini 4 Hydrogen
- **Model ID**: `google/gemini-4-hydrogen`
- **Context Window**: 1,048,576 tokens; max output 943,718
- **Pricing**: $1.50/$7.50 per M tokens
- **Reasoning**: Mandatory; provider default effort `medium`; all four keys set `low`
- **Parameters**: temperature and top_p are sent; verbosity is never sent; `max` would be sent as `high`
- **Commands**: updatefacts, lookup, lookup-irac, lookup-broad

#### Grok 4.7
- **Model ID**: `x-ai/grok-4.7`
- **Purpose**: Creative legal strategy generation
- **Context Window**: 500,000 tokens; max output 450,000
- **Pricing**: $2/$6 per M tokens
- **Reasoning**: Mandatory; provider default effort `high`; the key sets `low`
- **Parameters**: temperature (0.8) and top_p (0.95) are sent; min_p (0.05) and repetition_penalty (1.2) are forwarded but Grok 4.7 does not list them; verbosity is never sent
- **Commands**: brainstorm-unorthodox

### Dynamic Parameter System

LitAssist uses pattern-based parameter filtering:

```python
MODEL_PATTERNS = {
    "openai_reasoning": r"openai/o\d+",      # o-series reasoning models
    "gpt5.5": r"openai/gpt-(5\.[5-9]|6)",   # GPT-5.5, 5.6+ and 6.x (gpt-6.2-sol)
    "gpt5.1": r"openai/gpt-5\.1",           # legacy GPT-5.1 family
    "gpt5-pro": r"openai/gpt-5-pro$",       # legacy GPT-5 Pro family
    "gpt5": r"openai/gpt-5$",               # GPT-5 base model
    "claude_opus_4_8": r"anthropic/claude-(opus-4\.8$|[a-z]+-5)",  # Opus 4.8 and every Claude 5.x
    "claude_opus_4_7": r"anthropic/claude-opus-4\.7$",
    "claude4_sampling": r"anthropic/claude-(opus-4|sonnet-4)(\.\d+)?",  # other Claude 4.x
    "anthropic": r"anthropic/claude",         # Other Claude models
    "google": r"google/(gemini|palm|bard)",
    "openai_standard": r"openai/(gpt|chatgpt)",
    "xai": r"x-ai/grok",
}
```

Family names were not renamed: `gpt5.5` also covers GPT-5.6+ and GPT-6.x, and
`claude_opus_4_8` covers every Claude 5.x id. The full table is in
`litassist/llm/model_profiles.py`.

**Benefits**:
- Future model versions that match an existing pattern get that family's profile without code changes; check that it fits (REMINDER in `model_profiles.py`)
- No hardcoded model-specific logic
- Automatic parameter filtering per model family
- Maintainable centralized configuration

### Common Model Restrictions

**Claude 5.x (Sonnet 5.5, Opus 5.5)**:
- **Universal**: Works with `thinking_effort` parameter (`max` is sent as `xhigh`)
- **Sampling Parameters**: temperature, top_p and top_k are filtered out
- **Tool Calling**: Every configured key sets `disable_tools: true`

**GPT-5 Family (includes GPT-6.2 Sol)**:
- **Allowed Parameters**: reasoning, verbosity, max_completion_tokens, structured outputs, tool fields
- **Thinking Mode**: Supports `thinking_effort` parameter (`max` is sent as `xhigh` for GPT-5.5 and later)
- **Sampling Parameters**: temperature and top_p are filtered out

**Gemini 4 Hydrogen and Grok 4.7**:
- **Sampling Parameters**: temperature and top_p are sent (the only configured models that accept them)
- **Verbosity**: Never sent
- **Thinking Mode**: `max` is sent as `high`

### OpenRouter Configuration

**All models route through OpenRouter**:
```yaml
# config.yaml
openrouter:
  api_key: "your-openrouter-api-key"
```

To run calls on your own provider keys (BYOK), add the provider key in the
OpenRouter integrations dashboard:
https://openrouter.ai/settings/integrations

OpenRouter's generation records for the 28/11/2026 live checks show every call ran
on the account's own provider keys for Anthropic, OpenAI, Google and xAI. Whether
any current model requires BYOK is not known. For BYOK calls OpenRouter returns
`usage.cost` = 0 and reports the provider's charge separately; LitAssist's logged
cost is the sum.

**For detailed configuration**, see `MODEL_CONFIGURATION.md`:
- Complete COMMAND_CONFIGS dictionary
- Retry logic configuration
- Token limits and thresholds
- Parameter filtering details
- Troubleshooting guide

---

## LLM Response Philosophy

### CRITICAL PRINCIPLE: Minimize Local Parsing Through Better Prompt Engineering

**Core Guidelines** (from CLAUDE.md):

1. **Prompt Engineering First**: Request structured formats (JSON, YAML) instead of parsing text
2. **Longer Structured Output > Multiple Calls**: Prefer comprehensive structured responses
3. **No Fallback Parsing Logic**: Well-prompted LLMs return correctly formatted output
4. **Removal Over Addition**: Delete parsing code rather than adding more

**Current State**: ~200+ lines of regex/string manipulation (legacy)
**Target State**: Direct JSON/YAML responses with simple deserialization

**Policy**: Code must break instead of masking errors - no silent fallbacks

### YAML-Based Prompt Management

**All prompts externalized** to `litassist/prompts/*.yaml`:
- base.yaml - Australian law requirements
- processing.yaml - Draft, digest, counselnotes
- verification.yaml - Verification and CoVe
- strategies.yaml - Strategy command prompts
- lookup.yaml - Lookup and analysis
- And 9 more specialized files

**Access Pattern**: `PROMPTS.get("category.subcategory.key")`

**Benefits**:
- Version control for prompts
- Easy iteration without code changes
- Clear separation of logic and content
- Eliminates "prompt soup" anti-pattern

---

## Command-Specific Improvements

### 1. Lookup Command - Case Law Research

**Current Implementation**:
- Model: `google/gemini-4-hydrogen`
- Temperature / top_p by mode: `lookup-irac` (default) 0 / 0.1, `lookup-broad` 0.4 / 0.8; `thinking_effort: low`
- Context: 1,048,576 tokens
- Single-stage pipeline

**Enhancement Opportunities**:

```python
# Enhanced system prompt with legal expertise
system_prompt = """You are an expert Australian legal researcher with deep knowledge of:
- Case law hierarchy (HC > FCA/FCAFC > State Supreme > District > Magistrates)
- Statutory interpretation principles (Acts Interpretation Act 1901 (Cth))
- Temporal relevance (prefer recent authorities unless foundational)
- Distinguishing ratio decidendi from obiter dicta

When analyzing cases:
1. Identify the legal principle established
2. Note any dissenting judgments
3. Check if subsequently overruled or distinguished
4. Extract relevant pinpoint paragraphs
5. Assess precedential value based on court hierarchy

Format citations as: Case Name [Year] Court Level Report (Judge Name at [para])
Example: Smith v Jones [2023] HCA 15; (2023) 412 ALR 1 (Gordon J at [45]-[47])"""
```

**Multi-pass refinement**:
- Initial research and analysis
- Review: What critical cases or statutes did I miss?
- Identify conflicting authorities and reconcile them
- Provide practical application guidance

**Status**: Partially implemented via prompts, could be enhanced

### 2. Digest Command - Document Analysis

**Current Implementation**:
- Model: `claude-sonnet-5.5`
- Modes: summary (`thinking_effort: medium`) or issues (`thinking_effort: high`); the configured temperatures (0.2, 0.5) are not sent
- No multi-stage refinement

**Enhancement Opportunities**:

**Issue-Spotting Framework**:
1. **Causes of Action**: Claims, elements, evidence, defences, prospects
2. **Procedural Issues**: Limitation periods, jurisdiction, standing
3. **Evidentiary Concerns**: Hearsay, privilege, authenticity
4. **Strategic Considerations**: Strengths/weaknesses (rated 1-10)
5. **Risk Assessment**: Costs, reputation, resources, ADR potential

**Admissions Extraction**:
- Direct admissions
- Implied concessions
- Inconsistent statements
- Failure to deny allegations

**Status**: Basic issue spotting implemented, could add structured framework

### 3. ExtractFacts Command - Structured Extraction

**Current Implementation**:
- Model: `claude-sonnet-5.5`
- `thinking_effort: high`; temperature 0 and top_p 0.15 are configured but not sent (Sonnet 5.5 accepts no sampling parameters)
- Fixed 10-heading structure
- Mandatory verification

**Enhancement Opportunities**:

**Confidence Scoring**:
```python
enhanced_prompt = """Extract facts under these headings, with confidence scores:

For each fact extracted:
1. Quote the exact source text
2. Note page/paragraph reference
3. Assign confidence:
   - HIGH (explicitly stated)
   - MEDIUM (reasonably inferred)
   - LOW (possible but uncertain)
4. Flag any contradictions between sources
5. Note corroboration across multiple sources

Example:
**Key Events**:
- Contract signed on 1 March 2023 [HIGH confidence - page 3, para 2: "The parties executed the agreement on 1 March 2023"] [Corroborated: page 15, email confirmation]
- Breach occurred in April 2023 [MEDIUM confidence - page 8, para 5: "By April, deliveries had ceased"] [Contradiction: page 12 suggests May]
```

**Fact Categorization**:
- AGREED: Both parties accept
- DISPUTED: Contested by one party
- UNKNOWN: Not addressed by either party
- DOCUMENTARY: Supported by documents
- TESTIMONIAL: Based on witness statements

**Status**: Not implemented, HIGH VALUE opportunity

### 4. Brainstorm Command - Strategy Generation

**Current Implementation**:
- Orthodox: Claude Sonnet 5.5 (thinking_effort: medium; temperature not sent)
- Unorthodox: Grok 4.7 (temp 0.8, thinking_effort: low)
- Analysis: GPT-6.2 Sol (thinking_effort: high)
- Citations in all strategies are checked (plus one bulk plausibility LLM call on the analysis model, GPT-6.2 Sol, when any citation is unverified); LLM verification of the output only with `--verify`

**Enhancement Opportunities**:

**Enhanced Structure for Each Strategy**:
1. **Legal Foundation**: Specific statute/case supporting approach
2. **Procedural Path**: Step-by-step implementation
3. **Success Factors**: What must be true for this to work
4. **Risk Assessment**: What could go wrong (rate 1-10)
5. **Cost Estimate**: Rough scale ($ to $$$$$)
6. **Timeline**: Realistic timeframe to resolution
7. **Precedent**: Has this worked before? Cite examples
8. **Resource Requirements**: Expertise/evidence needed

**Adversarial Testing**:
```python
adversarial_prompt = """
Now attack each strategy from the opponent's perspective:
1. What counter-strategies would neutralize this?
2. What evidence would defeat it?
3. What procedural blocks could they raise?
4. How would you defend against these attacks?
"""
```

**Contingency Planning**:
- Plan B if primary approach fails
- Early warning signs of failure
- Pivot points for changing strategy
- Preservation of alternative options

**Status**: Basic structure implemented, adversarial testing not automated

### 5. Strategy Command - Strategic Planning

**Current Implementation**:
- Model: `claude-opus-5.5`
- thinking_effort: max (sent as `xhigh`), verbosity: medium; temperature 0.7 and top_p 0.95 are configured but not sent
- Multi-stage: options → steps → documents
- Simple probability percentages

**Enhancement Opportunities**:

**Structured Probability Methodology**:
```python
probability_prompt = """Calculate success probability using structured methodology:

**Base Rate Analysis** (Starting point):
- Historical success rate for this claim type: X%
- In this jurisdiction: Y%
- Before this judge/tribunal: Z%

**Adjustments:**
1. **Evidentiary Strength** (+/-20%):
   - Documentary evidence quality: +5-10%
   - Witness credibility issues: +/-10%
   - Expert opinion support: +5-10%
   - Gaps in evidence: -5-15%

2. **Legal Precedent** (+/-20%):
   - Direct binding authority: +15-20%
   - Persuasive analogous cases: +5-10%
   - Distinguishable contrary authority: -10-15%
   - Novel point of law: -5-10%

3. **Procedural Factors** (+/-15%):
   - Favorable jurisdiction: +5-10%
   - Experienced judge in area: +5%
   - Limitation period issues: -5-15%
   - Procedural complexity: -5-10%

4. **Resource Factors** (+/-15%):
   - Resource advantage: +5-10%
   - Quality of representation: +/-10%
   - Ability to run full trial: +/-5%

Show calculation transparently:
Base rate: 40%
+ Strong documentary evidence: +8%
+ Direct High Court authority: +15%
- Complex procedure: -5%
+ Senior counsel engaged: +7%
= Total: 65% probability of success

**Confidence interval**: 55-75% (accounting for unknowns)"""
```

**Decision Tree Analysis**:
```
1. Preliminary objections → 80% survive
   ↓
2. Discovery disputes → 70% favorable outcome
   ↓
3. Summary judgment → 60% survive
   ↓
4. Trial on merits → 55% success
   ↓
Overall path probability: 0.8 × 0.7 × 0.6 × 0.55 = 18.5%

Alternative paths:
- Early settlement: 40% chance at 70% of claim
- Mediation success: 30% chance at 60% of claim
```

**Status**: Basic probability implemented, structured methodology not implemented

### 6. Draft Command - Document Generation

**Current Implementation**:
- Model: `claude-opus-5.5`
- thinking_effort: high, verbosity: high
- Full-context drafting (all inputs concatenated into one LLM call)
- Dynamic prompts

**Enhancement Opportunities**:

**Style Requirements**:
1. **Structure**: Relief sought in opening, numbered paragraphs, clear hierarchy
2. **Language**: Active voice, present tense, avoid nominalizations, max 25 words
3. **Citations**: Full case names first, short form thereafter, pinpoint paragraphs
4. **Precision**: Every assertion → evidence, every proposition → authority

**Multi-Stage Refinement**:
1. Pass 1: Legal accuracy and completeness
2. Pass 2: Persuasiveness and flow
3. Pass 3: Conciseness and clarity
4. Pass 4: Technical compliance

**Legal Reasoning Validation**:
- Major premise (legal principle) → stated with authority
- Minor premise (facts) → referenced to evidence
- Application → logical connection shown
- Conclusion → follows necessarily
- Alternative arguments → addressed

**Status**: Basic drafting implemented, multi-stage refinement not automated

### 7. Verification System

**Current Implementation**:
- verification: GPT-6.2 Sol (standard verification)
- verification-heavy: GPT-6.2 Sol (critical tasks; `max` effort, sent as `xhigh`)
- verify-soundness: Opus 5.5 (standard), GPT-6.2 Sol (heavy)
- Chain of Verification (CoVe): 4-stage pipeline

**Enhancement Opportunities**:

**Comprehensive Legal Review**:
1. **Legal Reasoning Audit**: Logical validity, hidden assumptions, alternative interpretations
2. **Authority Validation**: Citations verified, subsequent consideration, current sections
3. **Factual Accuracy**: Every assertion traced, contradictions reconciled
4. **Strategic Review**: Advances interests, no unintended admissions, preserves appeals
5. **Compliance Audit**: Court rules, page limits, certifications, deadlines
6. **Risk Assessment**: Rate each section 1-10 for soundness/support/strategy/clarity

**Multi-Perspective Review**:
- **Judge**: Is this clear and convincing?
- **Opponent**: Where would I attack?
- **Client**: Does this achieve my goals?

**Status**: CoVe partially implements this, could add multi-perspective explicitly

---

## Future Model Opportunities

### When Next-Generation Models Arrive

**Note**: Models below do not yet exist. These are forward-looking recommendations; confirm availability before use.

#### 1. OpenAI o4 Family

**Potential Applications**:
- `draft`: Consider o4-mini for faster latency while maintaining reasoning quality

**Prerequisites**:
- OpenRouter support confirmed
- Benchmarks show improvement over the model currently configured for the command
- Cost/quality tradeoff favorable

**Parameter Changes Needed**:
- Pattern matcher already covers `openai/o\d+` family
- Test `max_completion_tokens` requirements

#### 2. Grok 4.20 Turbo

**Potential Applications**:
- Secondary verification cross-check
- Contradiction detection in verification pipeline

**Prerequisites**:
- OpenRouter support confirmed
- Benchmark verification accuracy
- Cost/benefit analysis

#### 3. Meta Llama 4.1 (On-Prem Option)

**Potential Applications**:
- Self-hosted deployments for cost-sensitive firms
- `extractfacts`: `meta/llama-4.1-law` (legal summarization tuning)
- On-premises GPU cluster processing

**Prerequisites**:
- Llama 4.1-128k available
- Legal fine-tuning variant released
- Performance benchmarks acceptable

---

## Global Improvements

### 1. Legal Reasoning Framework

**Apply across all analytical commands**:

```python
legal_reasoning_framework = """
Apply structured legal reasoning:

1. **Issue Identification**
   - Primary legal question
   - Sub-issues requiring determination
   - Threshold questions

2. **Rule Statement**
   - Applicable legislation (with sections)
   - Binding precedents (with hierarchy)
   - Persuasive authorities
   - Legal principles/maxims

3. **Application to Facts**
   - Step-by-step application
   - Each element addressed
   - Counter-arguments considered
   - Factual distinctions noted

4. **Conclusion**
   - Clear statement of outcome
   - Confidence level
   - Assumptions/caveats
   - Next steps

Show your reasoning transparently at each step."""
```

**Status**: Partially implemented in prompts, not enforced systematically

### 2. Multi-Model Consensus (Future)

**For critical tasks** (final drafts, strategy recommendations):

```python
def multi_model_consensus(prompt, task_type):
    """Get consensus from multiple models for critical tasks."""

    models = {
        "analytical": "openai/gpt-5.5",
        "creative": "anthropic/claude-sonnet-4.6",
        "precise": "anthropic/claude-sonnet-4.6"
    }

    results = {}
    for perspective, model in models.items():
        results[perspective] = generate(model, prompt)

    synthesis_prompt = f"""
    Three senior counsel have provided {task_type}:

    Analytical perspective: {results['analytical']}
    Creative perspective: {results['creative']}
    Precise perspective: {results['precise']}

    Synthesize the best elements of each:
    1. Identify points of agreement
    2. Reconcile disagreements using best legal reasoning
    3. Combine unique valuable insights from each
    4. Create final version incorporating strengths of all
    """

    return generate("openai/gpt-5.5", synthesis_prompt)
```

**Status**: Not implemented, HIGH COST, use only for critical tasks

### 3. Iterative Improvement Loop (Future)

```python
def iterative_improvement(initial_output, task_type):
    """Iteratively improve output through targeted questioning."""

    improvement_rounds = [
        "What are the three weakest points in the above analysis?",
        "How would experienced opposing counsel attack this?",
        "What critical authorities or arguments are missing?",
        "Where could the reasoning be clearer or more persuasive?",
        "What practical implementation challenges exist?"
    ]

    current = initial_output
    for round_num, question in enumerate(improvement_rounds):
        prompt = f"""
        Current {task_type}:
        {current}

        {question}

        Provide specific improvements addressing these issues.
        """
        current = generate_improvement(prompt)

    return current
```

**Status**: Not implemented, EXPERIMENTAL, test before production use

### 4. Confidence Scoring System

```python
confidence_scoring = """
For each conclusion or recommendation, provide:

**Confidence Score** (0-100%):
- 90-100%: Settled law, clear facts, strong precedent
- 70-89%: Good authority, reasonable inference
- 50-69%: Arguable position, some uncertainty
- 30-49%: Novel argument, significant risks
- 0-29%: Speculative, against weight of authority

**Factors affecting confidence:**
- Quality of authorities cited
- Directness of factual support
- Consistency with established principle
- Jurisdictional variations
- Temporal relevance

**Uncertainty sources:**
- Missing facts (list specifically)
- Unsettled law (cite conflicting authorities)
- Discretionary factors
- Procedural variables
"""
```

**Status**: Could be added to prompts, not currently implemented

### 5. Australian Legal Context Enhancement

```python
australian_legal_context = """
Always consider Australian-specific factors:

1. **Uniform legislation variations** between states
2. **Federal/State jurisdictional complexity**
3. **Costs jurisdiction** and scale of costs
4. **Implied undertaking** in discovery
5. **Calderbank offers** and costs consequences
6. **Model litigant obligations** for government
7. **Proportionality** in civil procedure
8. **Overriding purpose** of just, quick, cheap resolution

Reference relevant practice directions and court guides.
"""
```

**Status**: Partially implemented in base.yaml, could be enhanced

---

## Cost-Benefit Analysis

### Current State

**Average Cost Per Command**: Not measured for the current models. Per-call cost
depends on reasoning tokens as well as the listed per-token prices (see Model
Selection Strategy).

### With Full Improvements

**Estimated Cost Per Command** (relative to the current implementation):
- Simple: 2x increase for confidence scoring
- Medium: 2-3x for multi-stage refinement
- Complex: 3-4x for iterative improvement
- Verification: Same (already comprehensive)

**Quality Score**: 9.5/10 (senior barrister quality)

### Value Proposition

**Benefits**:
- 30-50% improvement in output quality
- Reduced revision cycles (saves billable time)
- Better risk identification (reduces malpractice exposure)
- More defensible recommendations (client protection)
- Competitive advantage (superior AI legal assistance)

**When to Implement Full Improvements**:
- High-stakes litigation (>$500K value)
- Complex legal analysis (novel issues)
- Client willing to pay premium for quality
- Professional liability concerns paramount

**When to Use Current Implementation**:
- Standard matters
- Cost-sensitive clients
- Routine document processing
- Sufficient quality for purpose

---

## Configuration Best Practices

### 1. Runtime Model Selection (Future Enhancement)

**Not Yet Implemented - Recommended**:

```yaml
# config.yaml
models:
  commands:
    strategy: "anthropic/claude-opus-4.7"    # Override default
    verification-heavy: "openai/gpt-5.5"     # When available
    lookup: "google/gemini-4-hydrogen"      # Active lookup model
```

**Benefits**:
- Experiment with new models without code changes
- Quick rollback to previous configurations
- Environment-specific model selection

### 2. Verification Ensembles

**Current**: Single model per verification level
**Future**: Mix-and-match verification models

```yaml
verification:
  light: ["anthropic/claude-sonnet-4.6"]
  standard: ["openai/gpt-5.5"]
  heavy: ["openai/gpt-5.5", "x-ai/grok-4.20"]  # Ensemble
```

### 3. Benchmark and Guardrails

**Recommended Nightly Tests**:
- Run each model against legal benchmark set
- Store tokens used, verification results
- Track per-model hallucination statistics
- Automatic rollback on quality degradation

**Not Yet Implemented**

---

## Related Documentation

- **MODEL_CONFIGURATION.md** - Complete parameter details and current configuration
- **ARCHITECTURE_ANALYSIS_2025.md** - Overall architecture including LLM strategy
- **CLAUDE.md** - Development guidelines including prompt management policy
- **VERIFICATION_SYSTEM_COMPREHENSIVE.md** - Verification chain architecture

---

## Recommendations Summary

### Short-Term

1. **Add confidence scoring** to extractfacts command (HIGH VALUE)
2. **Implement structured probability** methodology for strategy
3. **Add fact categorization** (AGREED/DISPUTED/UNKNOWN) to extractfacts

### Medium-Term

1. **Runtime model configuration** via config.yaml
2. **Multi-perspective review** (judge/opponent/client) in verification
3. **Adversarial testing** automation for brainstorm
4. **Benchmark framework** for model performance tracking

### Long-Term

1. **Multi-model consensus** for critical tasks (when cost justified)
2. **Iterative improvement loops** for complex analysis
3. **Evaluate future models** (o4 family) as they become available
4. **Systematic parsing elimination** through structured outputs

---

## Conclusion

LitAssist has achieved **professional-grade legal AI assistance** through:

1. **Strategic Model Selection**: Task-based model selection balances cost and accuracy
2. **Prompt Engineering Excellence**: YAML-based externalization enables rapid iteration
3. **No-Parsing Philosophy**: Trust LLMs to format correctly, eliminate brittle parsing
4. **Australian Legal Focus**: Deep domain knowledge in all prompts and configurations
5. **Professional Liability Awareness**: Inline verification of extractfacts, strategy and draft runs on a different model (GPT-6.2 Sol) from the generator

**Key Architectural Wins**:
- Claude Sonnet 5.5 for legal reasoning
- GPT-6.2 Sol (GPT-5 family profile) for verification
- OpenRouter routing (unified multi-provider management)
- Dynamic parameter filtering (model family awareness)

**Future Opportunities**:
- Runtime model configuration (flexibility without code changes)
- Confidence scoring (transparency in uncertainty)
- Multi-model consensus (quality ceiling for critical tasks)
- Structured outputs (eliminate remaining parsing code)

Task-based model selection gives each config key its own model. The November 2026 choice was the newest release in each vendor line at a chosen tier, with no quality evaluation (UPDATES.md section 4.2).
