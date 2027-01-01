"""
Citation handling and verification for LLM responses.

This module manages citation verification workflows, including initial validation,
retry logic coordination, and issue reporting.
"""

from typing import Tuple, List, Optional, Any
from litassist.utils.formatting import error_message, warning_message
from litassist.citation.exceptions import CitationVerificationError


def handle_citation_verification(
    content: str,
    validate_func: Any,
    strict_mode: bool = True,
    skip_verification: bool = False,
) -> Tuple[str, Optional[List[str]]]:
    """
    Handle citation verification with appropriate warning messages.

    Args:
        content: The content to verify
        validate_func: Bound method to validate citations
        strict_mode: Whether to use strict verification mode
        skip_verification: Whether to skip verification entirely

    Returns:
        Tuple of (verified content, list of issues or None)

    Raises:
        CitationVerificationError: If strict mode verification fails
    """
    if skip_verification:
        return content, None

    # Perform verification
    verified_content, verification_issues = validate_func(
        content, strict_mode=strict_mode
    )

    # Handle any issues found
    if verification_issues:
        display_verification_warning(verification_issues[0])
        return verified_content, verification_issues

    return verified_content, None


def display_verification_warning(issue: str) -> None:
    """
    Display a warning message for citation verification issues.

    Args:
        issue: The verification issue to display
    """
    print(warning_message(f"Citation verification: {issue}"))


def handle_retry_failure(retry_error: CitationVerificationError) -> None:
    """
    Handle the case when citation retry also fails.

    Args:
        retry_error: The error from the retry attempt

    Raises:
        CitationVerificationError: Always raises with comprehensive error message
    """
    print(error_message(f"Retry also failed: {str(retry_error)}"))
    raise CitationVerificationError(
        "CRITICAL: Multiple attempts to generate content with verified citations failed. "
        "The AI model is consistently generating unverifiable legal citations. "
        "Manual intervention required."
    )


def determine_strict_mode(client_instance: Any) -> bool:
    """
    Determine whether to use strict citation verification mode.

    Args:
        client_instance: The LLM client instance

    Returns:
        True for strict mode, False for lenient mode
    """
    # For commands like lookup that have enforce_citations=False, use lenient mode
    return getattr(client_instance, "_enforce_citations", True)


def process_citation_verification(
    content: str, client_instance: Any, skip_verification: bool = False
) -> Tuple[str, Optional[List[str]]]:
    """
    Complete citation verification workflow for LLM responses.

    Args:
        content: The content to verify
        client_instance: The LLM client instance with validate_and_verify_citations method
        skip_verification: Whether to skip verification

    Returns:
        Tuple of (verified content, list of issues or None)

    Raises:
        CitationVerificationError: If strict mode verification fails
    """
    if skip_verification:
        return content, None

    strict_mode = determine_strict_mode(client_instance)

    return handle_citation_verification(
        content=content,
        validate_func=client_instance.validate_and_verify_citations,
        strict_mode=strict_mode,
        skip_verification=False,
    )
