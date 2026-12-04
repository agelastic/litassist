# LitAssist Verification System - Comprehensive Documentation

Last updated: 03/12/2026

## Table of Contents
1. [Executive Summary](#executive-summary)
2. [System Architecture](#system-architecture)
3. [Standard Verification Pipeline (Non-CoVe)](#standard-verification-pipeline-non-cove)
4. [Chain of Verification (CoVe) System](#chain-of-verification-cove-system)
5. [Citation Verification System](#citation-verification-system)
6. [Command-Specific Verification Usage](#command-specific-verification-usage)
7. [Model Configuration and Parameters](#model-configuration-and-parameters)
8. [Verification Flow Diagrams](#verification-flow-diagrams)
9. [Logging and Accountability](#logging-and-accountability)
10. [AI Critique Capture System](#ai-critique-capture-system-added-2025-01-25)

## Executive Summary

The LitAssist verification system is a multi-layered legal document verification architecture designed specifically for Australian legal practice. It consists of two primary verification pathways:

1. **Standard Verification**: A three-stage pipeline including pattern validation, database verification, and LLM-based correction
2. **Chain of Verification (CoVe)**: A four-stage Meta-inspired verification system that generates questions, answers them independently, detects inconsistencies, and regenerates content when issues are found

The system ensures legal accuracy, citation validity, and Australian law compliance across all generated content.

## System Architecture

### Core Components

1. **`verification_chain.py`**: Orchestrates verification flows
   - `run_verification_chain()`: Standard verification pipeline
   - `run_cove_verification()`: Chain of Verification implementation
   - `format_cove_report()`: Reporting utilities

2. **`llm/` package**: LLM client with verification methods
   - `verify()`: Self-critique verification
   - `validate_and_verify_citations()`: Citation validation

3. **`citation/` package**: Real-time citation verification
   - Jade.io database checking via Google Custom Search
   - Citation caching and pattern validation
   
4. **`citation_patterns.py`**: Offline citation pattern validation
   - Australian legal citation format checking
   - International citation recognition

## Standard Verification Pipeline (Non-CoVe)

### Overview
The standard verification pipeline is a three-stage process that runs automatically on high-risk commands unless explicitly disabled or replaced by CoVe.

### Stage 1: Pattern Validation (Offline)
```python
# Fast, offline validation using regex patterns
pattern_issues = validate_citation_patterns(content, enable_online=False)
```
- **Purpose**: Quick syntactic validation of citation formats
- **Speed**: <100ms
- **Coverage**: Australian and international citation patterns
- **Early Exit**: For high-risk commands (extractfacts, strategy, draft) if issues found

### Stage 2: Database Verification (Online)
```python
# Real-time Jade.io verification via Google CSE
verified, unverified = verify_all_citations(content)
```
- **Purpose**: Confirm citations exist in legal databases
- **Method**: Google Custom Search API → Jade.io
- **Caching**: 15-minute cache to avoid redundant API calls
- **Rate Limiting**: Respects API quotas with exponential backoff
- **Early Exit**: For strict commands (extractfacts, strategy) if unverified citations found

### Stage 3: LLM Verification (Self-Critique)
```python
# LLM-based comprehensive verification
client = LLMClientFactory.for_command("verification")
corrected_content, _ = client.verify(content, citation_context, reasoning_context)
```
- **Purpose**: Semantic verification and correction
- **Model**: GPT-6.2 Sol (`openai/gpt-6.2-sol`) for both `verification` and `verification-heavy`; heavy sends reasoning effort `xhigh` (configured `max`) instead of `medium`
- **Parameters**: Temperature=0.2, top_p=0.3 are configured but not sent (GPT-6.2 Sol accepts no sampling parameters); reasoning effort is the operative setting
- **Context**: Can include citation and reasoning reports
- **Output**: Corrected document with issues fixed

### Verification Depth

#### Standard Verification (default)
- **Focus**: Legal-accuracy self-critique
- **Config**: `verification` (with `verify-soundness` / `verify-reasoning` for the soundness and reasoning stages)

#### Heavy Verification (`--heavy` flag)
- **Focus**: Maximum-effort verification for premium runs
- **Mechanism**: `run_verification_chain(..., heavy=True)` selects the `verification-heavy` config (max thinking effort)
- **Available on**: verify, draft, strategy, extractfacts
- **Checks**:
  - All citations verified
  - Legal reasoning validated
  - Procedural errors identified
  - Australian English compliance

## Chain of Verification (CoVe) System

### Concept Origin
Based on Meta's "Chain-of-Verification Reduces Hallucination in Large Language Models" paper, adapted for legal document verification.

### Implementation Philosophy
- **No Local Parsing**: Trust LLM outputs completely
- **Four Stages**: Questions → Answers → Verification → Regeneration
- **Separate Models**: Each stage uses its own LLM client; the answers stage runs on GPT-6.2 Sol and the question, verification and regeneration stages on Claude Sonnet 5.5
- **Complete Regeneration**: Step 4 regenerates entire document when issues found

### CoVe Stages

#### Stage 1: Question Generation
```python
client_questions = LLMClientFactory.for_command("cove-questions")
questions = client_questions.complete(questions_prompt)
```
- **Purpose**: Generate 10 verification questions
- **Focus Areas**:
  - Citations accuracy
  - Dates consistency
  - Party names
  - Legal principles
  - Potential inconsistencies
- **Model**: Claude Sonnet 5.5 (`cove-questions`); often a different model from the one that generated the content

#### Stage 2: Independent Answering
```python
client_answers = LLMClientFactory.for_command("cove-answers")
answers = client_answers.complete(answers_prompt)
```
- **Purpose**: Answer questions using legal knowledge only
- **Method**: Questions answered WITHOUT seeing original document
- **Format**: Yes/No/Uncertain with explanations
- **Independence**: Prevents confirmation bias

#### Stage 3: Inconsistency Detection
```python
client_verify = LLMClientFactory.for_command("cove-verify")
issues = client_verify.complete(verify_prompt)
```
- **Purpose**: Compare Q&A against original document
- **Output**: Specific issues or "No issues found"
- **Decision Point**: Determines if regeneration needed

#### Stage 4: Content Regeneration (When Issues Found)
```python
client_final = LLMClientFactory.for_command("cove-final")
final_content = client_final.complete(regenerate_prompt)
```
- **Purpose**: Fix all identified issues
- **Method**: Complete document regeneration
- **Context**: Uses issues list and Q&A for guidance
- **Output**: Corrected, legally accurate document

### CoVe vs Standard Verification

| Aspect | Standard Verification | CoVe |
|--------|----------------------|------|
| **Stages** | 3 (Pattern, Database, LLM) | 4 (Questions, Answers, Verify, Regenerate) |
| **Models Used** | 1 (verification model, GPT-6.2 Sol) | 2 (Sonnet 5.5 for questions, verify, regenerate; GPT-6.2 Sol for answers) |
| **Citation Check** | Yes (Stage 2) | Indirect (through questions) |
| **Regeneration** | Inline corrections | Complete regeneration |
| **Use Trigger** | Default for high-risk commands | --cove flag |
| **Processing Time** | ~5-10 seconds | ~15-30 seconds |
| **Token Usage** | ~5-10K tokens | ~20-40K tokens |

## Fabrication Detection Requires a Source

Fabricated-fact detection is a function of HAVING A SOURCE, not of any ensemble. A
plausible, internally-consistent fabricated fact (an invented expert report, email
admission, or finding) in a standalone document is undetectable - there is no ground
truth to check it against. When the document's factual basis is supplied via
`--reference` (or case_facts), the baseline soundness and reasoning stages - which
receive `reference_context` - flag assertions that are unsupported by, or absent
from, the source; `verify` then reports the unsupported assertion (and the soundness
stage can emit a corrected document).

A reference-grounding probe (17/06/2026) re-ran four fabricated-fact probes with the
source supplied, across an explicit-negative and a harder absence-only round:
baseline caught 4/4 in both rounds. WITHOUT a source, both baseline and the
(now-removed) multi-model cross-check missed plausible fabrications. This is why the
cross-check (`verify --cross-check`, ROADMAP P1-12) was removed - it added no unique
detection value over a plain `verify --reference`, at 3-4x cost; the evaluation
evidence is preserved on the `crosscheck-eval-evidence` branch and in git history.
Practical rule: always supply `--reference` when verifying a document that asserts
source-dependent facts.

## Citation Verification System

### Multi-Layer Citation Verification

#### Layer 1: Pattern Validation (Offline)
```python
# citation_patterns.py
MODERN_NEUTRAL = r'\[(\d{4})\]\s+([A-Z]+(?:CA|FC|CFamC\dA)?)\s+(\d+)'
TRADITIONAL = r'.*?\s*\((\d{4})\)\s*(\d+)\s*([A-Z]+)\s*(\d+)'
```
- **Australian Formats**: HCA, FCA, NSWSC, VSC, etc.
- **International**: UK, NZ, Canadian citations
- **Speed**: Instant pattern matching

#### Layer 2: Database Verification (Online)
```python
# litassist/citation/verify.py
def verify_single_citation(citation: str) -> tuple:
    # Google CSE -> Jade.io lookup (AustLII fallback)
    # returns (is_valid, reason, url, source)
    ...
```
- **Primary Source**: Jade.io legal database
- **Fallback**: AustLII for older cases
- **Caching**: 15-minute result cache
- **Rate Limiting**: Automatic with backoff

#### Layer 3: Selective Regeneration
```python
# For failed citations - real helpers:
from litassist.citation.verify import remove_citation_from_text
# remove_citation_from_text(content, citation) strips an unverified citation;
# affected sections are then regenerated (e.g. brainstorm.regenerate_bad_strategies).
```
- **Strategy**: Remove unverified citations
- **Regeneration**: Only affected paragraphs
- **Preservation**: Keep verified content intact

### Citation Verification Configuration

```python
# From config.yaml
citation_verification:
  enabled: true
  strict_mode: true  # Fail on unverified
  cache_duration: 900  # 15 minutes
  max_retries: 3
  backoff_factor: 2
```

## Command-Specific Verification Usage

### High-Risk Commands (Always Verify)

#### extractfacts
```python
def extractfacts(file, heavy, noverify, output):
    # Standard verification runs automatically unless --noverify.
    if not noverify:
        content, _ = verify_content_if_needed(
            client, content, "extractfacts", verify_flag=True, heavy=heavy
        )
```
- **Default**: Standard 3-stage verification (`--heavy` raises thinking effort)
- **--noverify**: Skip verification
- **CoVe**: now the standalone `litassist verify-cove` command; the inline `--cove` flag was removed

#### strategy
```python
def strategy(..., noverify):
    # Standard verification runs automatically unless --noverify.
    if not noverify:
        strategy_content, _ = verify_content_if_needed(
            llm_client, strategy_content, "strategy", verify_flag=True
        )
```
- **Focus**: Legal strategy accuracy
- **Reasoning**: Creates consolidated reasoning trace
- **CoVe**: now the standalone `litassist verify-cove` command; the inline `--cove` flag was removed

#### draft
```python
def draft(..., noverify):
    # Standard verification runs via verify_content_if_needed unless --noverify.
    if not noverify:
        content, _ = verify_content_if_needed(client, content, "draft", verify_flag=True)
```
- **CoVe**: now the standalone `litassist verify-cove` command; the inline `--cove` flag was removed
- **Document Types**: Affidavits, claims, applications
- **Hallucination Detection**: `detect_factual_hallucinations()`
- **Placeholders**: [AGE TO BE PROVIDED], [ADDRESS TO BE CONFIRMED]

### Verification-Optional Commands

#### brainstorm
```python
# Always verifies unorthodox strategies
unorthodox_content, _ = unorthodox_client.complete(unorthodox_messages)
# Standard verification runs automatically in complete()
```
- **Orthodox**: Optional verification
- **Unorthodox**: Always verified (creative strategies need validation)

#### verify (Dedicated Verification Command)
```python
@click.option("--citations", is_flag=True)
@click.option("--soundness", is_flag=True)
@click.option("--reasoning", is_flag=True)
@click.option("--cove", is_flag=True)
def verify(file, citations, soundness, reasoning, cove):
```
- **Modular**: Can verify specific aspects
- **Default**: All three types if no flags
- **CoVe**: Adds as final stage after other verifications

### Commands with Optional Verification

These commands expose a functional `--verify` flag (citation/content verification).
They do not have an inline `--cove` flag; run CoVe separately via `litassist verify-cove`.

#### barbrief
```python
@click.option("--verify", is_flag=True, help="Enable citation/content verification")
```
- **Purpose**: Barrister brief preparation
- **CoVe**: separate `litassist verify-cove` command

#### counselnotes
```python
@click.option("--verify", is_flag=True, help="Enable citation/content verification")
```
- **Purpose**: Counsel advice notes
- **CoVe**: separate `litassist verify-cove` command

## Model Configuration and Parameters

### Verification Model Selection (November 2026)

```yaml
# Current values from litassist/llm/model_configs.yaml.
# Historical upgrade notes may mention earlier GPT-5 or Claude model versions;
# the table below is the active configuration.
# temperature/top_p are kept as recorded intent but not sent: neither
# Claude Sonnet 5.5 nor GPT-6.2 Sol accepts them. thinking_effort max is sent as xhigh.
commands:
  verification:
    model: openai/gpt-6.2-sol  # Standard verification
    temperature: 0.2
    top_p: 0.3
    thinking_effort: medium

  verification-heavy:
    model: openai/gpt-6.2-sol  # Critical verification
    temperature: 0.2
    top_p: 0.3
    thinking_effort: max

  cove-questions:
    model: anthropic/claude-sonnet-5.5
    temperature: 0.6  # Creative question generation
    top_p: 0.95
    thinking_effort: low

  cove-answers:
    model: openai/gpt-6.2-sol  # Accurate independent answers
    temperature: 0.5
    top_p: 0.8
    thinking_effort: high

  cove-verify:
    model: anthropic/claude-sonnet-5.5
    temperature: 0.2  # Deterministic comparison
    top_p: 0.3
    thinking_effort: high

  cove-final:
    model: anthropic/claude-sonnet-5.5
    temperature: 0.2
    top_p: 0.4
    thinking_effort: medium
```

### Model-Specific Parameter Restrictions

#### Claude 5.x and GPT-6.x (every verification key)
```python
# Sent: reasoning effort from thinking_effort ("max" is sent as "xhigh"),
#       verbosity where configured
# Dropped before the call: temperature, top_p (and top_k for Claude)
```

#### Standard Models
Sampling-capable models. In the current configuration only Gemini 4 Hydrogen
(updatefacts, lookup, lookup-irac, lookup-broad) and Grok 4.7
(brainstorm-unorthodox) have temperature and top_p sent; no verification key uses
either model.

### Verification Parameter Strategy

| Verification Type | Config key (standard / heavy) | Reasoning effort sent | Purpose |
|------------------|-------------|-------|---------|
| LLM Verification | `verification` / `verification-heavy` | medium / xhigh | Citation and legal-accuracy correction |
| Legal Soundness | `verify-soundness` / `verify-soundness-heavy` | high / xhigh | Soundness analysis |
| CoVe Questions | `cove-questions` | low | Question generation |
| CoVe Answers | `cove-answers` / `cove-answers-heavy` | high / xhigh | Independent factual answers |
| CoVe Regeneration | `cove-final` | medium | Corrected document |

Temperature and top_p are set for these keys in `model_configs.yaml` but not sent:
every verification key runs on Claude Sonnet 5.5, Claude Opus 5.5 or GPT-6.2 Sol,
none of which accepts them.

## Verification Flow Diagrams

### Standard Verification Flow
```
Content Input
    ↓
[Stage 1: Pattern Validation]
    ↓ (pass)
[Stage 2: Database Verification]
    ↓ (pass)
[Stage 3: LLM Self-Critique]
    ↓
Verified Content Output
```

### CoVe Flow
```
Content Input
    ↓
[Stage 1: Generate 10 Questions]
    ↓
[Stage 2: Answer Independently]
    ↓
[Stage 3: Detect Inconsistencies]
    ↓
Issues Found? → Yes → [Stage 4: Regenerate]
    ↓ No              ↓
Original Content    Regenerated Content
```

### Command Decision Flow
```
Command Execution
    ↓
Has --cove flag? → Yes → Run CoVe Only
    ↓ No
High-risk command? → Yes → Run Standard Verification
    ↓ No
Skip Verification
```

## Logging and Accountability

### Comprehensive Logging Structure

#### Standard Verification Logs
```json
{
  "verification_summary": {
    "command": "extractfacts",
    "stages": {
      "patterns": {"passed": true, "issues": []},
      "database": {"verified": 15, "unverified": 2},
      "llm": {"corrections_made": true}
    },
    "timestamp": "2024-11-13 10:30:00"
  }
}
```

#### CoVe Stage Logs
```json
{
  "cove_extractfacts_summary": {
    "stages": {
      "questions": {
        "prompt": "[FULL PROMPT]",
        "prompt_truncated": "[FIRST 500 CHARS]",
        "response": "[QUESTIONS]",
        "model": "anthropic/claude-sonnet-5.5",
        "usage": {"total_tokens": 2500}
      },
      "answers": {...},
      "verification": {...},
      "regeneration": {
        "response": "[FULL REGENERATED CONTENT]",
        "content_changed": true
      }
    },
    "result": {
      "passed": false,
      "issues_found": "Citation inconsistencies..."
    }
  }
}
```

### Legal Accountability Features

1. **Full Prompt Storage**: Every prompt saved in full for CoVe
2. **Response Preservation**: Complete regenerated content logged
3. **Model Attribution**: Which model made each decision
4. **Token Tracking**: Cost accountability
5. **Timestamp Chain**: Audit trail of all operations
6. **Context Preservation**: Prior verification results included

### Output File Metadata

```python
# Added to all output files
metadata = {
    "Verification": "Chain of Verification (CoVe)" if cove else "Standard verification",
    "CoVe Status": "REGENERATED" if regenerated else "PASSED",
    "Model": client.model,
    "Issues Fixed": cove_results['cove']['issues'] if regenerated else None
}
```

## Best Practices and Guidelines

### When to Use CoVe

**Recommended:**
- Final document review before filing
- High-stakes legal documents
- Complex multi-party litigation
- Novel legal arguments
- When standard verification finds issues

**Not Recommended:**
- Quick drafts or iterations
- Simple correspondence
- Internal notes
- Time-sensitive matters (adds 15-30 seconds)

### Verification Strategy by Document Type

| Document Type | Default | Recommended |
|--------------|---------|-------------|
| Court Filings | Standard | CoVe for final |
| Legal Advice | Standard | Standard sufficient |
| Affidavits | Standard + Hallucination Detection | CoVe recommended |
| Strategies | Standard | CoVe for complex cases |
| Research | Citation verification only | Standard sufficient |

### Performance Considerations

#### Token Usage
- Standard Verification: ~5-10K tokens
- CoVe: ~20-40K tokens (4x more expensive)
- Citation Verification: Minimal (API calls only)

#### Processing Time
- Pattern Validation: <100ms
- Database Verification: 1-2s per citation
- LLM Verification: 3-5 seconds
- Full CoVe: 15-30 seconds

#### API Limits
- Google CSE: 100 queries/day (free tier)
- OpenRouter: Based on account limits
- Rate limiting: Automatic exponential backoff

## AI Critique Capture System (Added 2025-01-25)

### Overview
The critique capture system ensures complete transparency by appending all AI verification feedback, critiques, and Chain of Verification dialogues directly to output files. This addresses the critical need for legal accountability by preserving the full AI reasoning trail.

### Implementation

#### Core Mechanism
The `save_command_output()` function in `litassist/logging/output_saver.py` now accepts an optional `critique_sections` parameter:

```python
def save_command_output(
    command_name: str,
    content: str,
    query_or_slug: str,
    metadata: Optional[Dict[str, str]] = None,
    critique_sections: Optional[List[Tuple[str, str]]] = None  # NEW
) -> str:
```

When critique sections are provided, they are appended to the output file:

```
================================================================================
AI CRITIQUE & VERIFICATION
================================================================================

## Citation Validation Issues
[Raw critique content from LLM]

## CoVe Stage 1: Questions Generated
[Questions generated for verification]

## CoVe Stage 2: Independent Answers
[Answers to verification questions]

## CoVe Stage 3: Verification Analysis
[Analysis of inconsistencies found]
```

### Command-Specific Critique Capture

| Command | Captured Critiques |
|---------|-------------------|
| **brainstorm** | Citation issues, verification feedback, regeneration reasons, legal soundness |
| **strategy** | Citation validation, full CoVe dialogue (questions, answers, analysis) |
| **draft** | CoVe stages, factual accuracy warnings (hallucination detection) |
| **verify** | Complete CoVe dialogue for all three stages |
| **digest** | Citation validation issues from all processed chunks |
| **extractfacts** | Verification integrated into main output (no separate critique) |

### Benefits for Legal Practice

1. **Professional Liability Protection**: Complete record of AI reasoning for accountability
2. **Client Transparency**: Clients can see verification process and confidence levels
3. **Quality Assurance**: Lawyers can review AI critiques before filing documents
4. **Training Tool**: Junior lawyers can learn from AI's verification reasoning
5. **Audit Trail**: Full documentation for professional indemnity insurance

### Example Output with Critiques

```text
Legal Strategy Analysis
Generated: 2025-01-25
----------------------------------------

[Main strategy content here...]

================================================================================
AI CRITIQUE & VERIFICATION
================================================================================

## Citation Validation Issues

- Warning: Citation "Smith v Jones [2019]" could not be verified on Jade.io
- Warning: Case year [1897] appears outdated, please verify currency
- Info: Successfully verified 18 of 20 citations

## CoVe Stage 1: Questions Generated

1. Are all case citations correctly formatted according to Australian standards?
2. Do the cited cases actually support the legal propositions stated?
3. Are there any contradictions between different strategic approaches?
4. Is the reasoning consistent with current Australian law?
5. Are all statutory references to current versions of legislation?

## CoVe Stage 2: Independent Answers

1. Two citations appear to use incorrect formatting: missing court identifiers
2. The proposition regarding estoppel is well-supported by High Court authority
3. No contradictions found between orthodox and unorthodox strategies
4. Reasoning aligns with recent Federal Court decisions on contract interpretation
5. References to Corporations Act 2001 are current as of 2025

## CoVe Stage 3: Verification Analysis

Issues requiring attention:
- Update citation format for consistency
- Verify currency of older case law references
- Consider adding more recent authorities to strengthen arguments

Overall assessment: Document is legally sound with minor citation formatting issues.
```

### Design Principles

1. **No Parsing**: Raw LLM outputs are preserved without processing
2. **Optional Parameter**: Backward compatible - no breaking changes
3. **Centralized**: Single modification point in `litassist/logging/output_saver.py`
4. **Transparent**: All reasoning visible, nothing hidden

### Usage Guidelines

- Critiques are automatically captured when verification runs
- The `--cove` flag triggers comprehensive critique capture
- Citation validation critiques are always captured when detected
- Order of critique sections reflects verification pipeline order
- Raw LLM responses are trusted without local parsing

## Conclusion

The LitAssist verification system provides comprehensive, multi-layered validation for Australian legal documents. The dual-pathway approach (Standard vs CoVe) offers flexibility between speed and thoroughness, while maintaining strict legal accuracy standards throughout.

Key strengths:
- **Legal Accountability**: Full audit trail for all verifications with critique capture
- **Citation Accuracy**: Real-time Jade.io verification
- **Transparency**: Complete AI reasoning trail preserved in output files
- **Flexibility**: Choose verification depth based on needs
- **Australian Focus**: Tailored for Australian legal practice
- **Hallucination Prevention**: Multiple independent checks

The system ensures that all generated legal content meets professional standards while providing transparent, auditable verification processes suitable for legal practice requirements. The new critique capture system (2025) further enhances accountability by making all AI reasoning visible directly in output files.
