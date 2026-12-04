# Model Parameter Filtering

Last updated: 03/12/2026

Parameters defined in `model_configs.yaml` are filtered at call time so that only parameters the target model actually supports reach the API, except the OpenRouter-specific sampling params (`min_p`, `top_a`, `repetition_penalty`), which are forwarded for every model and ignored downstream where unsupported. The filtering operates in two tiers: first identifying the model family, then applying a per-family allowlist.

## Data flow

```
model_configs.yaml          model_profiles.py            parameter_handler.py         api_handlers.py
+------------------+        +--------------------+       +---------------------+      +------------------+
| command config   | -----> | MODEL_PATTERNS     | ----> | get_model_family()  |      |                  |
| model + params   |        | PARAMETER_PROFILES |       | get_model_params()  | ---> | extra_body split |
+------------------+        +--------------------+       +---------------------+      | API call         |
                                                                                      +------------------+
```

1. `LLMClientFactory.for_command()` in `litassist/llm/factory.py` loads a command entry from `model_configs.yaml`, extracts the model name and special flags (`enforce_citations`, `disable_tools`), and passes the remaining parameters to `LLMClient`.
2. At call time, `LLMClient.complete()` in `litassist/llm/client.py` calls `get_model_parameters(model_name, params)`.
3. The filtered dict is handed to `execute_api_call_with_retry()` in `litassist/llm/api_handlers.py`, which splits out OpenRouter-specific parameters into `extra_body` before making the OpenAI SDK call.

## Tier 1 -- model family identification

`get_model_family()` in `litassist/llm/parameter_handler.py` iterates `MODEL_PATTERNS` (an ordered dict of regex patterns in `litassist/llm/model_profiles.py`) and returns the key of the first match. Order matters: specific patterns precede general ones.

```
MODEL_PATTERNS = {
    "openai_reasoning":  r"openai/o\d+"                              # o1, o3, o3-pro, o4 ...
    "gpt5.5":            r"openai/gpt-(5\.[5-9]|6)"                  # GPT-5.5, 5.6+ and 6.x
    "gpt5.1":            r"openai/gpt-5\.1"
    "gpt5-pro":          r"openai/gpt-5-pro$"
    "gpt5":              r"openai/gpt-5$"
    "claude_opus_4_8":   r"anthropic/claude-(opus-4\.8$|[a-z]+-5)"   # Opus 4.8 and every Claude 5.x
    "claude_opus_4_7":   r"anthropic/claude-opus-4\.7$"
    "claude4_sampling":  r"anthropic/claude-(opus-4|sonnet-4)(\.\d+)?"  # other Claude 4.x
    "anthropic":         r"anthropic/claude"                          # catch-all Claude
    "google":            r"google/(gemini|palm|bard)"
    "openai_standard":   r"openai/(gpt|chatgpt)"                     # GPT-4, ChatGPT ...
    "xai":               r"x-ai/grok"
    "meta":              r"meta/(llama|codellama)"
    "mistral":           r"mistral/"
    "cohere":            r"cohere/"
    "moonshotai":        r"moonshotai/"
}
```

Examples:
- `anthropic/claude-opus-5.5` and `anthropic/claude-sonnet-5.5` match `claude_opus_4_8` (the family name predates Claude 5.x and was not renamed when the pattern was widened)
- `anthropic/claude-sonnet-4.6` matches `claude4_sampling`
- `anthropic/claude-3-sonnet` matches `anthropic` (the broader catch-all)
- `openai/o3-pro` matches `openai_reasoning`
- `openai/gpt-6.2-sol` matches `gpt5.5` (not `openai_standard`); the family name likewise predates GPT-5.6+ and 6.x
- `google/gemini-4-hydrogen` matches `google`; `x-ai/grok-4.7` matches `xai`

If nothing matches, the family defaults to `"default"`. An id that no specific pattern recognises (for example a later Claude or GPT generation) falls to a generic family such as `anthropic` or `openai_standard`, whose profile may not fit it; see the REMINDER in `model_profiles.py`.

## Tier 2 -- parameter allowlists

Each family key maps to an entry in `PARAMETER_PROFILES` (same file). A profile contains:

| Field | Purpose |
|-------|---------|
| `allowed` | Whitelist of parameter names the model accepts |
| `transforms` | Renames applied before sending (e.g. `max_tokens` -> `max_completion_tokens`) |
| `system_message_support` | Whether the model accepts system role messages (defaults to `True`) |

Key differences between families:

- **openai_reasoning / gpt5 / gpt5.1 / gpt5.5 / gpt5-pro** -- no `temperature` or `top_p` in the allowlist; `max_tokens` is transformed to `max_completion_tokens`.
- **claude_opus_4_8 / claude_opus_4_7** (Opus 4.7, Opus 4.8 and every Claude 5.x) -- no `temperature`, `top_p` or `top_k` in the allowlist; `max_tokens` is kept as is.
- **anthropic / claude4_sampling** -- allow `temperature`, `top_p`, `max_tokens`, `top_k`, `min_p`, `top_a`, `repetition_penalty`.
- **xai** -- allows `temperature` and `top_p`; OpenRouter-specific sampling params (`min_p`, `top_a`, `repetition_penalty`) are not in the allowlist but pass through as OpenRouter params (see below).
- **cohere** -- transforms `top_k` -> `k`, `top_p` -> `p`, `stop` -> `stop_sequences`.
- **mistral** -- transforms `seed` -> `random_seed`.
- **default** -- only `temperature`, `top_p`, `max_tokens`, `stop`.

## Filtering algorithm

`get_model_parameters()` in `litassist/llm/parameter_handler.py` processes parameters in this order:

### 1. thinking_effort (handled first)

Popped from the dict and converted by `convert_thinking_effort()` into a `reasoning` object (`{"reasoning": {"effort": "<level>"}}`). The mapping varies by family:

- **any family**: `none` sends no `reasoning` object.
- **openai_reasoning / gpt5 / gpt5.1 / gpt5-pro / xai**: effort values `minimal`, `low`, `medium`, `high` (with `xhigh` and `max` mapped to `high`; `minimal` is kept only for `gpt5` and o4 ids, otherwise mapped to `low`). o4 models additionally get `"summary": "auto"`.
- **gpt5.5** (GPT-5.5, 5.6+ and 6.x): as above, except `xhigh` and `max` are mapped to `xhigh`.
- **claude_opus_4_8 / claude_opus_4_7** (Opus 4.7, Opus 4.8 and every Claude 5.x): effort values `low`, `medium`, `high`, `xhigh` (with `minimal` mapped to `low`, `max` mapped to `xhigh`).
- **anthropic / claude4_sampling**: effort values `low`, `medium`, `high` (with `minimal` mapped to `low`, `xhigh` and `max` mapped to `high`).
- **google**: same mapping as anthropic / claude4_sampling.
- **all other families** (`openai_standard`, `meta`, `mistral`, `cohere`, `moonshotai`, `default`): no `reasoning` object; the effort is dropped.

After conversion, conflicting keys (`reasoning_effort`, `reasoning`, `thinking`, `thinking_config`) are removed to prevent API errors.

If there is no `thinking_effort` and a `reasoning` object with an `effort` is supplied directly, that effort is normalised through the same per-family mapping; the object is dropped if the effort is `none` or the family has no mapping.

### 2. verbosity (handled second)

Popped and converted by `convert_verbosity()` into `{"verbosity": "<level>"}` (only `low`, `medium` and `high` are kept). Skipped entirely for `openai_reasoning`, `xai` and `google` (o-series, Grok and Gemini models do not accept it); sent for every other family, including Claude and the GPT-5/6 families.

### 3. Remaining parameters

Each remaining parameter is evaluated in order:

1. If the value is `None` -- skip.
2. If the key is in `transforms` -- rename and keep.
3. If the key is in `allowed` -- keep as-is.
4. If the key is in the OpenRouter params set (`reasoning`, `min_p`, `top_a`, `repetition_penalty`, `provider`, `verbosity`) -- keep (will be split into `extra_body` later).
5. Otherwise -- silently dropped.

Finally, for the `claude4_sampling` family only, if both `temperature` and `top_p` survive, `top_p` is dropped (Anthropic rejects both together on Claude 4.x since 4.1).

## OpenRouter extra_body split

`execute_api_call_with_retry()` in `litassist/llm/api_handlers.py` performs a final split before the API call. Parameters in the OpenRouter set (returned by `get_openrouter_params()`) are moved from the filtered dict into an `extra_body` dict, because the OpenAI SDK does not recognise them as standard parameters. The call then looks like:

```python
client.chat.completions.create(
    model=model_name,
    messages=messages,
    extra_body=extra_body,   # reasoning, verbosity, min_p, etc., plus usage
    **filtered_params,       # temperature, top_p, max_tokens, etc.
)
```

`extra_body` is always sent: `execute_api_call_with_retry()` also adds `usage: {"include": true}`, which asks OpenRouter to return the call's cost in the response usage. For calls that run on the account's own provider keys (BYOK), OpenRouter returns a cost of 0 and reports the provider's charge as `cost_details.upstream_inference_cost`; `extract_usage_data()` adds it to the cost.

## Worked example

Command `brainstorm-unorthodox` with model `x-ai/grok-4.7`:

```yaml
# model_configs.yaml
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

1. `factory.py` pops `model`, `enforce_citations`, `disable_tools`. Remaining params: `{temperature: 0.8, top_p: 0.95, min_p: 0.05, repetition_penalty: 1.2, thinking_effort: "low"}`.
2. `get_model_family("x-ai/grok-4.7")` matches `"xai"`.
3. `thinking_effort: "low"` is converted to `{"reasoning": {"effort": "low"}}`. No `verbosity` to handle.
4. Per-parameter filtering against the xai profile:
   - `temperature` -- in `allowed` -- kept.
   - `top_p` -- in `allowed` -- kept.
   - `min_p` -- not in `allowed`, but is in OpenRouter params set -- kept.
   - `repetition_penalty` -- not in `allowed`, but is in OpenRouter params set -- kept.
5. Filtered result: `{reasoning: {effort: "low"}, temperature: 0.8, top_p: 0.95, min_p: 0.05, repetition_penalty: 1.2}`.
6. In `api_handlers.py`, `reasoning`, `min_p` and `repetition_penalty` move to `extra_body`, and `usage: {include: true}` is added.
7. Final API call: `create(model="x-ai/grok-4.7", messages=[...], extra_body={reasoning: {effort: "low"}, min_p: 0.05, repetition_penalty: 1.2, usage: {include: true}}, temperature=0.8, top_p=0.95)`.

If the same config were used with `openai/gpt-6.2-sol` (family `gpt5.5`), step 4 would drop `temperature` and `top_p` (neither is in the gpt5.5 allowlist or transforms); `min_p` and `repetition_penalty` would still be forwarded in `extra_body` as OpenRouter params, for OpenRouter or the provider to ignore, and `reasoning` would be sent as before.

## Files

| File | Role |
|------|------|
| `litassist/llm/model_configs.yaml` | Command-to-model+params mapping (source of truth) |
| `litassist/llm/model_profiles.py` | `MODEL_PATTERNS` and `PARAMETER_PROFILES` definitions |
| `litassist/llm/parameter_handler.py` | `get_model_family()`, `get_model_parameters()`, conversion functions |
| `litassist/llm/factory.py` | `LLMClientFactory.for_command()` loads config, creates client |
| `litassist/llm/client.py` | `LLMClient.complete()` calls `get_model_parameters()` at call time |
| `litassist/llm/api_handlers.py` | Splits OpenRouter params into `extra_body`, executes API call |

## Adding a new provider

1. Add a regex pattern to `MODEL_PATTERNS` in `model_profiles.py`. Place it before any broader pattern that would match the same model names.
2. Add a corresponding entry to `PARAMETER_PROFILES` with `allowed`, `transforms`, and optionally `system_message_support`.
3. If the family takes reasoning effort, add it to `convert_thinking_effort()` in `parameter_handler.py` (a family with no branch there gets no `reasoning` object). If it does not accept `verbosity`, add it to the verbosity skip set in `get_model_parameters()`.
4. Add command entries referencing the new model in `model_configs.yaml`, then run `litassist refresh` and pytest.

No other code changes are needed in the filtering or API layers.
