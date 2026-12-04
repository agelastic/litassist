# LitAssist Model Configuration Guide

Last updated: 04/12/2026
**Status**: Technical Reference - See `LLM_MODEL_STRATEGY.md` for strategy overview

## Overview

This document provides **detailed technical configuration** for LitAssist's LLM models. For strategy overview, see `LLM_MODEL_STRATEGY.md`.

LitAssist uses task-based model selection: each command configuration names its own model. Five models serve 32 command configurations. The source of truth is `litassist/llm/model_configs.yaml`; this document explains that file.

All models are accessed through OpenRouter as the primary routing service.

**Related Documentation:**
- **LLM_MODEL_STRATEGY.md** - Strategic overview, improvements, future opportunities
- **ARCHITECTURE_ANALYSIS_2025.md** - Overall architecture including LLM patterns
- **CLAUDE.md** - Development guidelines including model configuration policy

## Current Model Configuration

### Production Models

#### Active Models

**Claude Sonnet 5.5** (12 configurations)
- extractfacts, brainstorm-orthodox, digest-summary, digest-issues, verify-reasoning, caseplan-assessment, cove, cove-questions, cove-verify, cove-final, faithfulness-claims, faithfulness-addendum
- 1M context, $2/$10 per M tokens

**Claude Opus 5.5** (4 configurations)
- strategy, draft, verify-soundness, caseplan

**GPT-6.2 Sol** (11 configurations)
- brainstorm-analysis, counselnotes, barbrief, verification, verification-heavy, verify-reasoning-heavy, verify-soundness-heavy, judge-eval, cove-answers, cove-answers-heavy, faithfulness-align
- Standard and heavy verification, plus barbrief, counselnotes and brainstorm analysis; heavy variants use higher reasoning effort (`max`, sent as `xhigh`)

**Grok 4.7** (1 configuration)
- brainstorm-unorthodox
- High temperature (0.8), sent to the model

**Gemini 4 Hydrogen** (4 configurations)
- updatefacts, lookup, lookup-irac, lookup-broad
- Synthesis over fetched legal research sources; merging material into case facts

#### Historical Notes
- November 2025 added `--heavy` variants for verify-soundness and verify-reasoning.
- November 2025 removed the global token limit system; models use API defaults.
- Current models have moved since the original November 2025 notes. Use `model_configs.yaml`, not historical changelog text, for active assignments.

| Command | Model | Purpose | Key Parameters |
|---------|-------|---------|----------------|
| **lookup** | `google/gemini-4-hydrogen` | Rapid case law research synthesis | temperature: 0.2, top_p: 0.4, thinking_effort: low, verbosity: low |
| **lookup-irac** | `google/gemini-4-hydrogen` | Lookup, IRAC mode | temperature: 0, top_p: 0.1, thinking_effort: low, verbosity: low |
| **lookup-broad** | `google/gemini-4-hydrogen` | Lookup, broad mode | temperature: 0.4, top_p: 0.8, thinking_effort: low, verbosity: low |
| **updatefacts** | `google/gemini-4-hydrogen` | Merge condensed material into case facts | temperature: 0.2, top_p: 0.3, thinking_effort: low |
| **digest-summary** | `anthropic/claude-sonnet-5.5` | Document summarisation | temperature: 0.2, top_p: 0.3, thinking_effort: medium |
| **digest-issues** | `anthropic/claude-sonnet-5.5` | Issue identification | temperature: 0.5, top_p: 0.8, thinking_effort: high |
| **caseplan** | `anthropic/claude-opus-5.5` | Workflow planning | temperature: 0.7, top_p: 0.95 (no thinking_effort) |
| **caseplan-assessment** | `anthropic/claude-sonnet-5.5` | Budget assessment | temperature: 0.7, top_p: 0.95, thinking_effort: low |
| **extractfacts** | `anthropic/claude-sonnet-5.5` | Structured fact extraction | temperature: 0, top_p: 0.15, thinking_effort: high |
| **brainstorm-orthodox** | `anthropic/claude-sonnet-5.5` | Conservative legal strategies | temperature: 0.7, top_p: 0.95, thinking_effort: medium |
| **brainstorm-unorthodox** | `x-ai/grok-4.7` | Creative strategy generation | temperature: 0.8, top_p: 0.95, min_p: 0.05, repetition_penalty: 1.2, thinking_effort: low |
| **brainstorm-analysis** | `openai/gpt-6.2-sol` | Strategy analysis & ranking | temperature: 0.7, top_p: 0.9, thinking_effort: high |
| **strategy** | `anthropic/claude-opus-5.5` | Legal strategy planning | temperature: 0.7, top_p: 0.95, thinking_effort: max, verbosity: medium |
| **draft** | `anthropic/claude-opus-5.5` | Legal document drafting | temperature: 0.7, top_p: 0.95, thinking_effort: high, verbosity: high |
| **counselnotes** | `openai/gpt-6.2-sol` | Strategic advocate analysis | temperature: 0.7, top_p: 0.95, thinking_effort: high |
| **barbrief** | `openai/gpt-6.2-sol` | Comprehensive briefs | temperature: 0.7, top_p: 0.95, thinking_effort: high, verbosity: high |
| **verification** | `openai/gpt-6.2-sol` | Standard verification | temperature: 0.2, top_p: 0.3, thinking_effort: medium |
| **verification-heavy** | `openai/gpt-6.2-sol` | Critical verification | temperature: 0.2, top_p: 0.3, thinking_effort: max |
| **verify-soundness** | `anthropic/claude-opus-5.5` | Soundness checking | temperature: 0.2, top_p: 0.3, thinking_effort: high, verbosity: high |
| **verify-soundness-heavy** | `openai/gpt-6.2-sol` | Critical soundness checking | temperature: 0.2, top_p: 0.3, thinking_effort: max, verbosity: high |
| **verify-reasoning** | `anthropic/claude-sonnet-5.5` | Reasoning extraction | temperature: 0.2, top_p: 0.3, thinking_effort: high |
| **verify-reasoning-heavy** | `openai/gpt-6.2-sol` | Critical reasoning check | temperature: 0.2, top_p: 0.3, thinking_effort: max |
| **judge-eval** | `openai/gpt-6.2-sol` | Offline judge-eval harness scoring | temperature: 0, top_p: 0.1, thinking_effort: max |
| **cove** | `anthropic/claude-sonnet-5.5` | Chain of Verification | temperature: 0.7, top_p: 0.95, thinking_effort: medium |
| **cove-questions** | `anthropic/claude-sonnet-5.5` | CoVe question generation | temperature: 0.6, top_p: 0.95, thinking_effort: low |
| **cove-answers** | `openai/gpt-6.2-sol` | CoVe independent answers | temperature: 0.5, top_p: 0.8, thinking_effort: high |
| **cove-answers-heavy** | `openai/gpt-6.2-sol` | CoVe answers (heavy) | temperature: 0.5, top_p: 0.8, thinking_effort: max |
| **cove-verify** | `anthropic/claude-sonnet-5.5` | CoVe inconsistency check | temperature: 0.2, top_p: 0.3, thinking_effort: high |
| **cove-final** | `anthropic/claude-sonnet-5.5` | CoVe final validation | temperature: 0.2, top_p: 0.4, thinking_effort: medium |
| **faithfulness-claims** | `anthropic/claude-sonnet-5.5` | Faithfulness check: claim extraction | temperature: 0.2, top_p: 0.3, thinking_effort: low |
| **faithfulness-align** | `openai/gpt-6.2-sol` | Faithfulness check: grounding claims against sources | temperature: 0.2, top_p: 0.3, thinking_effort: high |
| **faithfulness-addendum** | `anthropic/claude-sonnet-5.5` | Faithfulness check: corrective addendum | temperature: 0.2, top_p: 0.4, thinking_effort: medium |

*Key Parameters shows the YAML values; what reaches the API is set per model family (see "Dynamic Parameter System" below). For every Claude and GPT row, `temperature` and `top_p` are recorded intent and are not sent: Claude 5.x ids fall in the `claude_opus_4_8` family and GPT-6.x ids in the `gpt5.5` family, and neither profile allows sampling parameters. Sampling is sent only for the four Gemini rows and the Grok row (which also forwards `min_p` and `repetition_penalty`). `thinking_effort: max` is sent as `xhigh` to Claude 5.x and GPT-6.x. `verbosity` is sent to Claude and GPT where configured and never to Gemini or Grok. `caseplan` sets no `thinking_effort` and runs at the provider default (`high`). For Claude 4.x ids in the `claude4_sampling` family (older Opus 4.x and all Sonnet 4.x; none configured), `temperature` and `top_p` are never sent together (`top_p` is dropped when both are set).*

### Model Capabilities & Restrictions

Context window, maximum output and price are OpenRouter catalogue figures; prices are USD per million tokens, input / output. Reasoning is mandatory on all five models: it cannot be switched off, and `low` is the lowest effort tier that takes effect. The YAML keeps `temperature` and `top_p` on the Claude and GPT keys as recorded intent although they are not sent; do not remove them (see the header of `model_configs.yaml`).

#### Claude Opus 5.5
- **Model ID**: `anthropic/claude-opus-5.5` (4 keys; family `claude_opus_4_8`)
- **Context / max output**: 1,000,000 / 128,000 tokens
- **Price**: $4 / $20
- **Reasoning**: mandatory; default effort `high`; `max` is sent as `xhigh`
- **Sampling**: `temperature` and `top_p` not accepted and not sent
- **Verbosity**: sent where configured (`strategy`, `draft`, `verify-soundness`)

#### Claude Sonnet 5.5
- **Model ID**: `anthropic/claude-sonnet-5.5` (12 keys; family `claude_opus_4_8`)
- **Context / max output**: 1,000,000 / 128,000 tokens
- **Price**: $2 / $10
- **Reasoning**: mandatory; default effort `high`; `max` is sent as `xhigh`
- **Sampling**: `temperature` and `top_p` not accepted and not sent
- **Verbosity**: sent where configured (no Sonnet key sets it)

#### GPT-6.2 Sol
- **Model ID**: `openai/gpt-6.2-sol` (11 keys; family `gpt5.5`)
- **Context / max output**: 1,050,000 / 128,000 tokens
- **Price**: $2 / $10
- **Reasoning**: mandatory; default effort `medium`; `max` is sent as `xhigh`
- **Sampling**: `temperature` and `top_p` not accepted and not sent
- **Verbosity**: sent where configured (`barbrief`, `verify-soundness-heavy`)

#### Gemini 4 Hydrogen
- **Model ID**: `google/gemini-4-hydrogen` (4 keys; family `google`)
- **Context / max output**: 1,048,576 / 943,718 tokens
- **Price**: $1.50 / $7.50
- **Reasoning**: mandatory; default effort `medium`; `max` is sent as `high`
- **Sampling**: `temperature` and `top_p` accepted and sent
- **Verbosity**: never sent (the lookup keys set `low`; it is dropped for the `google` family)

#### Grok 4.7
- **Model ID**: `x-ai/grok-4.7` (1 key; family `xai`)
- **Context / max output**: 500,000 / 450,000 tokens
- **Price**: $2 / $6
- **Reasoning**: mandatory; default effort `high` (`brainstorm-unorthodox` sets `low`); `max` is sent as `high`
- **Sampling**: `temperature` and `top_p` accepted and sent; `min_p` and `repetition_penalty` are forwarded as OpenRouter parameters
- **Verbosity**: never sent

## Configuration Management

### LLMClientFactory Pattern

All model configurations are centralized in `litassist/llm/model_configs.yaml` and loaded through `litassist/llm/factory.py`.

```yaml
# Canonical source: litassist/llm/model_configs.yaml (excerpt: one key per model; 32 keys in the file)
# Note: temperature/top_p on Claude and GPT keys are recorded intent and are not sent.

extractfacts:
  model: "anthropic/claude-sonnet-5.5"
  temperature: 0
  top_p: 0.15
  thinking_effort: "high"
  enforce_citations: true
  disable_tools: true

draft:
  model: "anthropic/claude-opus-5.5"
  temperature: 0.7
  top_p: 0.95
  thinking_effort: "high"
  verbosity: "high"
  disable_tools: true

verification-heavy:
  model: "openai/gpt-6.2-sol"
  temperature: 0.2
  top_p: 0.3
  thinking_effort: "max"
  enforce_citations: false
  disable_tools: true

lookup:
  model: "google/gemini-4-hydrogen"
  temperature: 0.2
  top_p: 0.4
  thinking_effort: "low"
  verbosity: "low"
  enforce_citations: false
  disable_tools: true

brainstorm-unorthodox:
  model: "x-ai/grok-4.7"
  temperature: 0.8
  top_p: 0.95
  min_p: 0.05
  repetition_penalty: 1.2
  thinking_effort: "low"
  enforce_citations: false
  disable_tools: true
```

### OpenRouter Configuration

**Primary Routing**: All models route through OpenRouter
- Centralized API management
- Access to premium models
- Enhanced rate limits and capabilities

**API Key Setup**:
```yaml
# config.yaml
openrouter:
  api_key: "your-openrouter-api-key"
```

For BYOK (your own provider keys), add the provider key in the OpenRouter
integrations dashboard: https://openrouter.ai/settings/integrations. This
project carries no direct OpenAI key. OpenRouter's generation records for the
live checks of 28/11/2026 show every call ran on the account's own provider
keys for Anthropic, OpenAI, Google and xAI. Whether any current model requires
BYOK is not known.

Under BYOK, OpenRouter returns `usage.cost` = 0 (or only its own BYOK fee) and
reports the provider's charge as `cost_details.upstream_inference_cost`;
LitAssist adds the two, so the logged cost includes the provider's charge as
OpenRouter reports it.

## Retry Logic Configuration

| Parameter         | Default | Description                                  |
|-------------------|---------|----------------------------------------------|
| retries           | 3       | Maximum connection attempts (1 + retries)    |
| min_retry_delay   | 0.5s    | Initial delay before first retry             |
| max_retry_delay   | 10s     | Maximum delay between attempts               |
| safety_cutoff     | 5       | Circuit breaker disables retries after N failures/hour |

**Safety Guarantees:**
- Original API configuration is always restored after failures
- No retries for authentication errors (4xx)
- Circuit breaker activates after 5 failures/hour

The retry logic is implemented in `litassist/llm/` package using the `tenacity` library. Only transient network errors (connection, timeout) are retried. All retry attempts and failures are logged for audit and debugging.

## Model Selection Philosophy

### Task-Based Model Selection

Each command configuration names its own model. The November 2026 models were
chosen as the newest release in each vendor line at a chosen tier, from OpenRouter catalogue
metadata (release date, tier description, supported parameters, price); no
quality evaluation was run (see `UPDATES.md` section 4.2).

See `LLM_MODEL_STRATEGY.md` for the full strategy description and model groupings.

### Task-Optimized Selection

Temperatures below are the YAML values. They are sent only to Gemini and Grok;
for Claude and GPT keys they are recorded intent.

1. **Factual Tasks** (temperature: 0-0.2)
   - Extraction, summaries, verification, lookup
   - Models: Claude Sonnet 5.5, GPT-6.2 Sol, Gemini 4 Hydrogen

2. **Analytical Tasks** (temperature: 0.5-0.7)
   - Strategy, strategy analysis, issue identification
   - Models: Claude Opus 5.5 (`strategy`), GPT-6.2 Sol (`brainstorm-analysis`), Claude Sonnet 5.5 (`digest-issues`)

3. **Creative Tasks** (temperature: 0.8)
   - Unorthodox strategies
   - Models: Grok 4.7

4. **Verification Tasks** (temperature: 0-0.2)
   - Heavy: GPT-6.2 Sol (`thinking_effort: max`, sent as `xhigh`)
   - Standard: GPT-6.2 Sol (`verification`), Claude Opus 5.5 (`verify-soundness`), Claude Sonnet 5.5 (`verify-reasoning`)

### Cost-Performance Balance

- Sonnet 5.5 and GPT-6.2 Sol share the same listed price and carry 23 of the 32 configurations
- Opus 5.5, the highest listed price, is used for `draft`, `strategy`, `caseplan` and `verify-soundness`
- Per-call cost also depends on reasoning tokens; reasoning is mandatory on all five models
- The logged cost includes the provider's charge under BYOK (see "OpenRouter Configuration")

**Model Cost Tiers** (listed price, USD per million tokens, input / output):
- Claude Opus 5.5: $4 / $20
- Claude Sonnet 5.5, GPT-6.2 Sol: $2 / $10
- Grok 4.7: $2 / $6
- Gemini 4 Hydrogen: $1.50 / $7.50

## Output Control Parameters

### Understanding thinking_effort vs max_tokens

**IMPORTANT**: LitAssist uses two SEPARATE parameter systems for controlling model behavior:

#### 1. thinking_effort (Reasoning Budget)
**Purpose**: Controls how much computational effort the model spends reasoning BEFORE generating output
**Applies to**: Claude, GPT-5/6 and o-series, Gemini and Grok families, sent as OpenRouter's `reasoning` object; families with no effort mapping (for example `openai_standard` and `default`) get none
**NOT an output limit**: Does not restrict response length
**Values**: `"none"`, `"minimal"`, `"low"`, `"medium"`, `"high"`, `"xhigh"`, `"max"`

**Effort Mapping** (an effort tier is sent, not a token budget; see `convert_thinking_effort()` in `litassist/llm/parameter_handler.py`):
- `"low"`, `"medium"`, `"high"`: sent as given
- `"xhigh"` / `"max"`: sent as `xhigh` for Claude 5.x and GPT-6.x; as `high` for Gemini and Grok
- `"minimal"`: sent as `low` (except GPT-5 and o4 ids, neither configured)
- `"none"`: nothing sent; the model uses its default effort

Reasoning is mandatory on all five configured models, so it cannot be switched off; `low` is the lowest tier that takes effect. `caseplan` sets no `thinking_effort` and runs at the provider default (`high`).

**Example**:
```yaml
strategy:
  model: "anthropic/claude-opus-5.5"
  thinking_effort: "max"  # Sent as reasoning effort xhigh
  # NO output length restriction - can generate as much as needed
```

#### 2. reasoning_effort (o-series Models)
**Not sent by LitAssist.** OpenAI reasoning models (o1, o3, o4 and their -pro variants; the `openai_reasoning` family) take `thinking_effort` like the other families, sent as `reasoning.effort` (`low`, `medium`, `high`; `xhigh` and `max` sent as `high`). A `reasoning_effort` key in the YAML is removed when `thinking_effort` is set and is otherwise dropped by the parameter filter. No o-series model is configured.
**NOT related to output length**

#### 3. max_tokens / max_completion_tokens (Output Length)
**Purpose**: Explicitly limits OUTPUT response length (when needed for cost control)
**Applies to**: All models (parameter name varies by model family)
**Use cases**: Cost-sensitive commands that need brief responses

**Example** (hypothetical: no current key sets an output limit):
```yaml
# Brief response for cost control
lookup:
  model: "google/gemini-4-hydrogen"
  max_tokens: 4096  # Explicit output limit

# Large limit for comprehensive briefs
barbrief:
  model: "openai/gpt-6.2-sol"
  max_tokens: 32768  # Sent as max_completion_tokens for the gpt5.5 family
  thinking_effort: "high"
```

### November 2025 Update: Output Limits Removed

**Previous behavior** (July-October 2025):
- Global `use_token_limits` flag automatically applied 16K-32K output limits
- All commands received automatic output restrictions

**Current behavior** (November 2025+):
- NO automatic output limits applied
- Models use API defaults (typically unlimited or very high limits)
- Commands that need output limits specify them explicitly in model_configs.yaml
- Quality prioritized over cost savings

**Rationale**:
- Modern models (Claude Sonnet 4.6, GPT-5, o3-pro) handle large outputs efficiently
- Legal work requires comprehensive responses - artificial truncation reduces quality
- thinking_effort provides reasoning control without limiting output length

## Dynamic Parameter System

LitAssist uses a pattern-based parameter filtering system: each model id is matched against regex patterns to pick a model family, and each family has its own parameter profile. Some patterns name specific releases (for example Opus 4.8), and an id that no specific pattern recognises falls to a generic family.

### How It Works

1. **Model Family Detection**: Models are matched against regex patterns to identify their family
2. **Parameter Filtering**: Each model family has an allowed parameter list
3. **Parameter Transformation**: Some parameters are automatically transformed (e.g., `max_tokens` -> `max_completion_tokens`)
4. **System Message Handling**: Automatic detection of system message support

### Model Patterns

```python
MODEL_PATTERNS = {
    "openai_reasoning": r"openai/o\d+",                            # o1, o3, o4 and -pro variants
    "gpt5.5": r"openai/gpt-(5\.[5-9]|6)",                          # GPT-5.5, 5.6+ and 6.x (GPT-6.2 Sol)
    "gpt5.1": r"openai/gpt-5\.1",
    "gpt5-pro": r"openai/gpt-5-pro$",
    "gpt5": r"openai/gpt-5$",
    "claude_opus_4_8": r"anthropic/claude-(opus-4\.8$|[a-z]+-5)",  # Opus 4.8 and every Claude 5.x
    "claude_opus_4_7": r"anthropic/claude-opus-4\.7$",
    "claude4_sampling": r"anthropic/claude-(opus-4|sonnet-4)(\.\d+)?",  # other Claude 4.x
    "anthropic": r"anthropic/claude",                               # any other Claude id
    "google": r"google/(gemini|palm|bard)",                         # Gemini 4 Hydrogen
    "openai_standard": r"openai/(gpt|chatgpt)",
    "xai": r"x-ai/grok",                                            # Grok 4.7
    "meta": r"meta/(llama|codellama)",
    "mistral": r"mistral/",
    "cohere": r"cohere/",
    "moonshotai": r"moonshotai/",
}
```

Patterns are tried in order with `re.match` and the first match wins. Family names were not renamed when the `gpt5.5` and `claude_opus_4_8` patterns were widened, so `gpt5.5` also means GPT-5.6+ and 6.x, and `claude_opus_4_8` also means Claude 5.x (both Opus 5.5 and Sonnet 5.5).

### Adding New Models

To add a new model:

1. **Update the `model:` value in `litassist/llm/model_configs.yaml`** (only add parameters; do not remove existing ones):
```yaml
new-command:
  model: "provider/new-model-name"
```

2. **Check which family the id falls into.** If it is a new provider, or its accepted parameters differ from the family it matches, add a pattern and profile (and, if it takes reasoning effort, an effort mapping in `convert_thinking_effort()` in `litassist/llm/parameter_handler.py`):
```python
# Add to MODEL_PATTERNS
"new_provider": r"new-provider/",

# Add to PARAMETER_PROFILES
"new_provider": {
    "allowed": ["temperature", "max_tokens", ...],
    "transforms": {"old_param": "new_param"},
    "system_message_support": True,
}
```

3. **Run `litassist refresh` and pytest** (see the header of `model_configs.yaml`). Filtering is not automatic for a new model: check it against its OpenRouter page before assuming the family profile is correct (see the REMINDER in `litassist/llm/model_profiles.py`).

### Examples

**Changing to a future model**:
```yaml
# Changing this:
strategy:
  model: "anthropic/claude-opus-5.5"
# To a hypothetical later id:
strategy:
  model: "anthropic/claude-opus-6"  # Matches no Claude 4.x/5.x pattern, so it falls to
                                    # the generic "anthropic" family: temperature and top_p
                                    # are sent, and max effort is capped at high.
```

**Adding a model from a new provider**:
```yaml
# Usable without a code change (still run litassist refresh and pytest):
digest-summary:
  model: "zai/glm-4.7"  # Falls to the "default" profile (safe sampling params)
                        # until a zai/ pattern is added to MODEL_PATTERNS in
                        # litassist/llm/model_profiles.py for richer routing.
```

### Properties and limits

- **Zero hardcoding**: No `if model == "specific-model"` checks
- **New model versions are not automatic**: an id that matches an existing pattern gets that family's profile whether or not it fits, and an id that no specific pattern recognises falls to a generic family (`anthropic`, `openai_standard` or `default`)
- **Pattern-based**: All `openai/o*` models are treated as reasoning models
- **Maintainable**: All parameter logic in one place

## Common Issues & Solutions

### Issue: Model Not Found
- Verify exact model identifier (case-sensitive)
- Check OpenRouter model availability
- Ensure API keys are configured

### Issue: Parameter Restrictions
- Claude 5.x and GPT-6.x: no temperature/top_p; the filter drops them, and they stay in the YAML as recorded intent
- `openai_reasoning` (o-series) and the `gpt5`, `gpt5-pro`, `gpt5.1` and `gpt5.5` families (the last includes GPT-6.x): `max_tokens` is sent as `max_completion_tokens`
- Check model-specific restrictions in litassist/llm/model_profiles.py and litassist/llm/parameter_handler.py

### Issue: BYOK Required
- Ensure `openrouter.api_key` is configured locally
- Add the provider key in OpenRouter integrations if a provider requires it
- Check provider-specific requirements

## Best Practices

1. **Never Change Model Identifiers**: They are exact API endpoints
2. **Use OpenRouter**: Primary routing for all models
3. **Respect Restrictions**: Model-specific parameter limitations
4. **Monitor Costs**: The logged cost is OpenRouter's charge plus, under BYOK, the provider's charge
5. **Test Thoroughly**: Verify model behavior before production use

## Verification Optimization (2025 Enhancement)

### Problem: Redundant LLM Verification Calls

Commands with explicit verification (e.g., `barbrief --verify`) were making unnecessary duplicate verification calls:

1. **Explicit verification**: Google CSE API for accurate citation validation
2. **Auto-verification**: Additional LLM-based validation (redundant)

### Solution: Smart Verification Deduplication

```python
def verify_content_if_needed(
    client, content, command_name, verify_flag=False,
    citation_already_verified=False  # Added parameter
):
    # Skip redundant LLM citation validation when Google CSE already verified
```

### Benefits

- **50% reduction** in LLM calls for verified commands
- **Preserved accuracy**: Google CSE verification is more reliable
- **Cost savings**: Fewer premium model API calls
- **Backward compatible**: No breaking changes to existing workflows

### Implementation

Commands implementing verification optimization:
- `barbrief`: Passes `citation_already_verified=verify` to avoid double citation checking

## Future Considerations

See `LLM_MODEL_STRATEGY.md` -> "Future Model Opportunities".

**Additional Technical Considerations:**
- Regular model version updates as providers release new versions
- Cost optimization through intelligent model selection
- Fallback strategies for model unavailability
- Performance monitoring and adaptive selection
- Extension of verification optimization to other commands with dual verification paths

---

**Document Purpose**: Technical reference for model configuration and parameters
**Strategic Guidance**: See `LLM_MODEL_STRATEGY.md`
