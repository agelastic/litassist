"""
Tests to verify that all prompt keys used in litassist/ exist in YAML files.
Simple regex-based extraction - no overengineering.
"""

import re
from pathlib import Path
import pytest
from litassist.prompts import PROMPTS


REPO_ROOT = Path(__file__).resolve().parents[2]

# Matches: PROMPTS.get("key"), PROMPTS.get_system_prompt("command") and
# PROMPTS.get_format_template("name"), with either quote style
STATIC_KEY = (
    r'PROMPTS\.(get|get_system_prompt|get_format_template)\s*'
    r'\(\s*["\']([^"\']+)["\']'
)


class TestPromptValidation:
    """Test that all prompt keys referenced in litassist/ exist."""

    # Discovered, not listed, so modules added later are checked too.
    PROMPT_FILES = [
        str(path.relative_to(REPO_ROOT))
        for path in sorted((REPO_ROOT / "litassist").rglob("*.py"))
        if re.search(STATIC_KEY, path.read_text(encoding="utf-8"))
    ]

    @pytest.mark.parametrize("prompt_file", PROMPT_FILES)
    def test_prompts_exist(self, prompt_file):
        """Test that all static PROMPTS lookups reference existing keys."""
        content = (REPO_ROOT / prompt_file).read_text(encoding="utf-8")

        static_keys = re.findall(STATIC_KEY, content)

        # Check each key exists
        missing = []
        for method, key in static_keys:
            try:
                getattr(PROMPTS, method)(key)
            except KeyError:
                missing.append(key)

        # Find f-string uses (just report them, don't try to resolve)
        # Matches: PROMPTS.get(f"...") or PROMPTS.get(f'...')
        fstring_uses = re.findall(r'PROMPTS\.get\s*\(\s*f["\']([^"\']+)["\']', content)

        # Report missing keys as test failure
        assert not missing, f"Missing prompt keys in {prompt_file}: {missing}"

        # Report f-string usage as warning (doesn't fail test)
        if fstring_uses:
            print(f"\nWarning: {prompt_file} uses f-string prompt keys:")
            for pattern in fstring_uses:
                print(f"  - {pattern}")
