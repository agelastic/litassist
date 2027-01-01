"""Tests for the shared 10-heading case-facts validator.

The validator must accept the formats `extractfacts` is actually told to
produce (numbered/bold headings with the description inline) as well as the
plain own-line style, so that downstream commands (strategy, barbrief) do not
reject genuine extractfacts output.
"""

import os
import time

import click
import pytest

from litassist.prompts import PROMPTS
from litassist.utils.case_facts import (
    validate_case_facts_format,
    resolve_case_facts_file,
)

_HEADINGS = [
    "Parties",
    "Background",
    "Key Events",
    "Legal Issues",
    "Evidence Available",
    "Opposing Arguments",
    "Procedural History",
    "Jurisdiction",
    "Applicable Law",
    "Client Objectives",
]


def test_accepts_extractfacts_format_template():
    """The exact case_facts_10_heading template must validate."""
    template = PROMPTS.get_format_template("case_facts_10_heading")
    assert validate_case_facts_format(template) is True


def test_accepts_numbered_bold_inline_headings():
    """`N. **Heading**: description` (extractfacts style) must validate."""
    content = "\n".join(
        f"{i}. **{h}**: some description text" for i, h in enumerate(_HEADINGS, 1)
    )
    assert validate_case_facts_format(content) is True


def test_accepts_own_line_headings():
    """`Heading:` on its own line with content on the next line must validate."""
    content = "\n".join(f"{h}:\nsome content" for h in _HEADINGS)
    assert validate_case_facts_format(content) is True


def test_accepts_lowercase_headings():
    """Validation is case-insensitive: lower-case heading lines (e.g.
    `parties:`) must still validate. All other cases here use Title-case, so
    this is the sole guard on the matcher's case-folding."""
    content = "\n".join(f"{h.lower()}:\nsome content" for h in _HEADINGS)
    assert validate_case_facts_format(content) is True


def test_accepts_extra_notes_section():
    """An extra 11th 'Notes' section (added by updatefacts) must not break the
    10-heading validation - the validator checks presence, not exact count."""
    content = "\n".join(
        f"{i}. **{h}**: detail" for i, h in enumerate(_HEADINGS, 1)
    )
    content += "\n11. **Notes**: anything that did not fit a heading above"
    assert validate_case_facts_format(content) is True


def test_rejects_missing_heading():
    content = "\n".join(f"{h}:\nx" for h in _HEADINGS if h != "Jurisdiction")
    assert validate_case_facts_format(content) is False


def test_does_not_match_heading_word_mid_prose():
    """A heading word buried mid-sentence is not a heading line."""
    content = "\n".join(f"{h}:\nx" for h in _HEADINGS if h != "Parties")
    content += "\nthe parties later agreed to settle"  # not a heading line
    assert validate_case_facts_format(content) is False


def test_does_not_match_heading_word_starting_a_prose_line():
    """A line that STARTS with a heading word but is prose (no heading
    terminator like ':' / markdown / end-of-line) is not a heading."""
    content = "\n".join(f"{h}:\nx" for h in _HEADINGS if h != "Parties")
    content += "\nParties met on Tuesday to discuss the matter"  # prose, not a heading
    assert validate_case_facts_format(content) is False


class TestResolveCaseFactsFile:
    """resolve_case_facts_file picks the case_facts file when none is given."""

    def test_none_present_raises(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        with pytest.raises(click.ClickException):
            resolve_case_facts_file()

    def test_recent_plain_beats_old_timestamped(self, tmp_path, monkeypatch):
        # A freshly-edited case_facts.txt must NOT be shadowed by an older
        # timestamped version (the lexical-sort stale-pick bug).
        monkeypatch.chdir(tmp_path)
        (tmp_path / "case_facts_20200101_000000.txt").write_text("x")
        (tmp_path / "case_facts.txt").write_text("x")  # mtime = now
        assert resolve_case_facts_file() == "case_facts.txt"

    def test_filename_timestamp_beats_mtime(self, tmp_path, monkeypatch):
        # Among timestamped files the filename timestamp is authoritative, even
        # if an older-named file was touched more recently.
        monkeypatch.chdir(tmp_path)
        older = tmp_path / "case_facts_20260101_000000.txt"
        newer = tmp_path / "case_facts_20260530_101500.txt"
        older.write_text("x")
        newer.write_text("x")
        future = time.time() + 10_000
        os.utime(older, (future, future))  # older name, newest mtime
        assert resolve_case_facts_file() == "case_facts_20260530_101500.txt"
