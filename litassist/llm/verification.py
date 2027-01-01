"""
LLM Verification Module for LitAssist.

This module provides verification and citation validation functionality for LLM-generated content,
ensuring legal accuracy and citation integrity in Australian legal contexts.
"""

import re
from typing import List, Tuple

from litassist.timing import timed
from litassist.utils.core import heartbeat
from litassist.utils.formatting import warning_message
from litassist.config import get_config
from litassist.prompts import PROMPTS
from litassist.citation.verify import (
    verify_all_citations,
    remove_citation_from_text,
)
from litassist.citation.exceptions import CitationVerificationError


class LLMVerificationMixin:
    """
    Mixin class providing verification and citation validation functionality for LLM clients.

    This mixin provides methods for:
    - Content verification and self-critique
    - Citation validation and verification
    - Risk-based auto-verification logic
    - Multi-level verification depth control

    Designed to be mixed into LLMClient instances to add verification capabilities.
    """

    @heartbeat()
    @timed
    def verify(
        self,
        primary_text: str,
        citation_context: str = None,
        reasoning_context: str = None,
    ) -> Tuple[str, str]:
        """
        Run a self-critique pass to identify and correct legal inaccuracies in text.

        Uses the same model as the client instance but with deterministic settings
        (temperature=0, top_p=0.2) to minimize variability in verification.

        Args:
            primary_text: The text content to verify for legal accuracy.
            citation_context: Optional citation verification report to inform analysis.
            reasoning_context: Optional reasoning trace analysis to inform verification.

        Returns:
            Tuple of (corrections to any legal inaccuracies found, model name used for verification).

        Raises:
            Exception: If the verification API call fails.
        """
        # Use prompts from centralized system - no fallbacks allowed
        base_prompt = PROMPTS.get("verification.base_prompt")
        # Select appropriate critique prompt based on available context
        if citation_context and reasoning_context:
            # Both contexts available - use comprehensive soundness check
            self_critique = PROMPTS.get("verification.soundness_with_context")
        else:
            # Standard verification
            self_critique = PROMPTS.get("verification.self_critique")

        # Build the full text with optional verification contexts using === separators
        full_text = primary_text
        if citation_context:
            full_text += "\n\n# Previous Verification: Citations\n\n" + citation_context
        if reasoning_context:
            full_text += (
                "\n\n# Previous Verification: Reasoning Analysis\n\n"
                + reasoning_context
            )

        critique_prompt = [
            {
                "role": "system",
                "content": base_prompt,
            },
            {
                "role": "user",
                "content": full_text + "\n\n" + self_critique,
            },
        ]
        # Let the factory configuration handle all parameters
        params = {}
        verification_result, usage = self.complete(
            critique_prompt, skip_citation_verification=True, **params
        )
        return verification_result, self.model

    def validate_and_verify_citations(
        self, content: str, strict_mode: bool = True
    ) -> Tuple[str, List[str]]:
        """
        Validate and verify citations with strict real-time checking.

        Args:
            content: Text content to validate and verify
            strict_mode: If True, raise CitationVerificationError on unverified citations

        Returns:
            Tuple of (cleaned_content, issues_list)

        Raises:
            CitationVerificationError: If strict_mode=True and unverified citations found
        """
        issues = []

        # Optionally perform offline pattern validation if enabled in config
        config = get_config()
        if config.offline_validation:
            pattern_issues = self.validate_citations(content, enable_online=False)
            if pattern_issues:
                issues.extend(pattern_issues)
                print(
                    warning_message(
                        f"Offline validation found {len(pattern_issues)} potential issues"
                    )
                )

        # Always do real-time online database verification
        _, unverified_citations = verify_all_citations(content)

        if unverified_citations and strict_mode:
            # Categorize issues for better error messages
            format_errors = []
            existence_errors = []
            verification_errors = []

            for citation, reason in unverified_citations:
                # Don't block for offline validation warnings - treat as warnings only
                if "OFFLINE VALIDATION ONLY" in reason:
                    continue  # Skip - these are warnings, not errors
                elif "format" in reason.lower() and "not found" not in reason.lower():
                    format_errors.append((citation, reason))
                elif (
                    "not found" in reason.lower() or "case not found" in reason.lower()
                ):
                    existence_errors.append((citation, reason))
                else:
                    verification_errors.append((citation, reason))

            # Only raise error if there are actual blocking issues
            blocking_errors = format_errors + existence_errors + verification_errors

            if blocking_errors:
                # Build categorized error message
                error_msg = "[CRITICAL] Citation verification failed:\n\n"

                if existence_errors:
                    error_msg += "[NOT FOUND] CASES NOT FOUND IN DATABASE:\n"
                    for citation, reason in existence_errors:
                        error_msg += f"   * {citation}\n     -> {reason}\n"
                    error_msg += "\n"

                if format_errors:
                    error_msg += "[WARNING] CITATION FORMAT ISSUES:\n"
                    for citation, reason in format_errors:
                        error_msg += f"   * {citation}\n     -> {reason}\n"
                    error_msg += "\n"

                if verification_errors:
                    error_msg += "[VERIFICATION] VERIFICATION PROBLEMS:\n"
                    for citation, reason in verification_errors:
                        error_msg += f"   * {citation}\n     -> {reason}\n"
                    error_msg += "\n"

                error_msg += "[ACTION REQUIRED] These citations appear to be AI hallucinations.\n"
                error_msg += "   Remove these citations and regenerate, or verify them independently."

                raise CitationVerificationError(error_msg)

        # If not strict mode or no unverified citations, clean up the content
        cleaned_content = content

        for citation, reason in unverified_citations:
            # Add to issues list
            issues.append(f"UNVERIFIED: {citation} - {reason}")

            # Remove the citation from content
            cleaned_content = remove_citation_from_text(cleaned_content, citation)

        if unverified_citations:
            issues.insert(
                0,
                f"CITATION VERIFICATION WARNING: {len(unverified_citations)} citations removed as unverified",
            )

        return cleaned_content, issues

    def should_auto_verify(self, content: str, command: str = None) -> bool:
        """
        Determine if content should be automatically verified based on risk factors.

        Args:
            content: The generated content to analyze
            command: The command that generated this content (optional)

        Returns:
            True if auto-verification should be triggered
        """
        # Check if factory has set force verification
        if hasattr(self, "_enforce_citations") and self._enforce_citations:
            return True

        # Always verify critical foundation commands
        if command in ["extractfacts", "strategy"]:
            return True

        # Auto-verify Grok outputs (prone to hallucination)
        if "grok" in self.model.lower():
            return True

        # Auto-verify when output contains high-risk content
        risk_patterns = [
            r"\[\d{4}\]\s+\w+\s+\d+",  # Case citations
            r"\d+%",  # Percentage claims
            r'"must"|"cannot"|"will"',  # Strong legal conclusions
            r"section\s+\d+",  # Statutory references
            r"rule\s+\d+",  # Court rules
            r"paragraph\s+\d+",  # Paragraph references
        ]

        for pattern in risk_patterns:
            if re.search(pattern, content, re.IGNORECASE):
                return True

        return False

    def validate_citations(self, content: str, enable_online: bool = True) -> List[str]:
        """
        Validate citations using pattern-based checking.

        Delegates to citation_patterns module for the actual validation logic.

        Args:
            content: Text content to validate
            enable_online: Whether to perform online database verification after offline checks

        Returns:
            List of potential citation issues found
        """
        from litassist.citation_patterns import validate_citation_patterns

        return validate_citation_patterns(content, enable_online)

    # NOTE: verify_with_level removed. The boolean --heavy flag (Nov 2025) supplies
    # the two-tier (standard/heavy) model via run_verification_chain; this string-level
    # method had no production callers.

