# noqa: F401, E402, F841, E712
"""
Unit tests for the verify command.

Tests citation verification, legal soundness checking, and reasoning trace
generation/verification functionality.
"""

import sys
from unittest.mock import Mock, patch
import pytest
from click.testing import CliRunner

_MOCK_MODEL = "test/mock-model"

# Mock pdfplumber to avoid import errors in test environment
sys.modules["pdfplumber"] = Mock()

from litassist.commands.verify import verify  # noqa: E402
from litassist.commands.verify.formatters import (  # noqa: E402
    format_citation_report,
    parse_soundness_issues,
    verify_reasoning_trace,
)
from litassist.utils.legal_reasoning import LegalReasoningTrace  # noqa: E402


class TestVerifyCommand:
    """Test suite for verify command functionality."""

    @pytest.fixture
    def runner(self):
        """Create a Click test runner."""
        return CliRunner()

    @pytest.fixture
    def sample_legal_text(self):
        """Sample legal text for testing."""
        return """
        In the landmark case of Mabo v Queensland (No 2) [1992] HCA 23, the High Court 
        recognized native title in Australia. This decision overturned the doctrine of 
        terra nullius.

        The principle established in Donoghue v Stevenson [1932] AC 562 regarding 
        duty of care remains fundamental to negligence law.

        As stated in Smith v Jones [2025] NSWSC 999, the test for causation requires...
        (Note: This is a fictional future case for testing)
        """

    @pytest.fixture
    def sample_text_with_reasoning(self):
        """Sample legal text with existing reasoning trace."""
        return """
        Legal analysis of contract breach...

        ## Overall Strategic Reasoning
        Issue: Whether the defendant breached the service contract by failing to deliver on time
        Applicable Law: Contract law principles regarding breach and remedies under Australian Consumer Law
        Application to Facts: The defendant agreed to deliver goods by March 1 but delivered on March 15
        Conclusion: The defendant materially breached the contract entitling plaintiff to damages
        Confidence: 85%
        Sources: Hadley v Baxendale (1854) 9 Exch 341; Competition and Consumer Act 2010
        """

    @pytest.fixture
    def temp_file(self, tmp_path):
        """Create a temporary file for testing."""
        path = tmp_path / "test_document.txt"
        return str(path)

    def test_verify_all_checks_by_default(self, runner, temp_file, sample_legal_text):
        """Test that verify runs all checks when no flags are provided."""
        with open(temp_file, "w") as f:
            f.write(sample_legal_text)

        with (
            patch("litassist.commands.verify.citation_verifier.verify_all_citations") as mock_citations,
            patch("litassist.commands.verify.citation_verifier.fetch_citation_context") as mock_fetch,
            patch("litassist.commands.verify.reasoning_handler.fetch_citation_context") as mock_reasoning_fetch,
            patch("litassist.commands.verify.soundness_checker.fetch_citation_context") as mock_soundness_fetch,
            patch("litassist.commands.verify.reasoning_handler.LLMClientFactory") as mock_reasoning_factory,
            patch("litassist.commands.verify.soundness_checker.LLMClientFactory") as mock_soundness_factory,
            patch("litassist.commands.verify.core.save_log") as _mock_save_log,
        ):
            mock_citations.return_value = (
                [
                    {"citation": "Mabo v Queensland (No 2) [1992] HCA 23", "url": "", "snippet": "", "reason": ""},
                    {"citation": "Donoghue v Stevenson [1932] AC 562", "url": "", "snippet": "", "reason": ""},
                ],
                [("Smith v Jones [2025] NSWSC 999", "Future citation")],
            )
            mock_fetch.return_value = ({}, [])  # Mock empty case content, no failures
            mock_reasoning_fetch.return_value = ({}, [])  # Mock empty case content, no failures
            mock_soundness_fetch.return_value = ({}, [])  # Mock empty case content, no failures
            mock_client = Mock()
            mock_client.verify.return_value = (
                "No legal issues found.",
                _MOCK_MODEL,
            )
            mock_client.complete.return_value = ("Analysis with reasoning trace", {})
            mock_reasoning_factory.for_command.return_value = mock_client
            mock_soundness_factory.for_command.return_value = mock_client

            result = runner.invoke(verify, [temp_file])
            assert result.exit_code == 0
            assert "[VERIFYING]" in result.output
            assert "Citation verification complete" in result.output
            assert "2 citations verified, 1 unverified" in result.output
            assert "Legal soundness check complete" in result.output
            assert "0 issues identified" in result.output
            assert "Reasoning trace generated" in result.output
            assert (
                "3 reports generated" in result.output
            )  # Citations + Reasoning + Soundness (now separate)

    def test_verify_citations_only(self, runner, temp_file, sample_legal_text):
        """Test citation verification only."""
        with open(temp_file, "w") as f:
            f.write(sample_legal_text)

        with (
            patch("litassist.commands.verify.citation_verifier.verify_all_citations") as mock_citations,
            patch("litassist.commands.verify.citation_verifier.fetch_citation_context") as mock_fetch,
            patch("litassist.commands.verify.citation_verifier.extract_citations") as mock_extract,
            patch("litassist.commands.verify.core.save_log") as _mock_save_log,
        ):
            mock_extract.return_value = ["Mabo v Queensland (No 2) [1992] HCA 23"]
            mock_citations.return_value = (
                [{"citation": "Mabo v Queensland (No 2) [1992] HCA 23", "url": "", "snippet": "", "reason": ""}],
                [],
            )
            mock_fetch.return_value = ({}, [])  # Mock empty case content, no failures
            result = runner.invoke(verify, [temp_file, "--citations"])
            assert result.exit_code == 0
            assert "Citation verification complete" in result.output
            assert "1 citations verified, 0 unverified" in result.output
            assert "Legal soundness check" not in result.output
            assert "Reasoning trace" not in result.output
            assert "1 reports generated" in result.output

    def test_verify_soundness_only(self, runner, temp_file, sample_legal_text):
        """Test legal soundness verification only."""
        with open(temp_file, "w") as f:
            f.write(sample_legal_text)

        with (
            patch("litassist.commands.verify.soundness_checker.fetch_citation_context") as mock_fetch,
            patch("litassist.commands.verify.soundness_checker.LLMClientFactory") as mock_llm_factory,
            patch("litassist.commands.verify.core.save_log") as _mock_save_log,
        ):
            mock_fetch.return_value = ({}, [])  # Mock empty case content, no failures
            mock_client = Mock()
            mock_client.verify.return_value = (
                """
## Issues Found
1. The document contains an error in citation format.
""",
                _MOCK_MODEL,
            )
            mock_llm_factory.for_command.return_value = mock_client

            result = runner.invoke(verify, [temp_file, "--soundness"])
            assert result.exit_code == 0
            assert "Legal soundness check complete" in result.output
            assert "1 issues identified" in result.output
            assert "Citation verification" not in result.output
            assert "Reasoning trace" not in result.output

    def test_verify_reasoning_existing_trace(
        self, runner, temp_file, sample_text_with_reasoning
    ):
        """Test verification of existing reasoning trace."""
        with open(temp_file, "w") as f:
            f.write(sample_text_with_reasoning)

        with (
            patch("litassist.commands.verify.soundness_checker.fetch_citation_context") as mock_fetch_soundness,
            patch("litassist.commands.verify.reasoning_handler.fetch_citation_context") as mock_fetch_reasoning,
            patch("litassist.commands.verify.core.save_log") as _mock_save_log,
        ):
            mock_fetch_soundness.return_value = ({}, [])  # Mock empty case content, no failures
            mock_fetch_reasoning.return_value = ({}, [])  # Mock empty case content, no failures
            result = runner.invoke(verify, [temp_file, "--reasoning"])
            assert result.exit_code == 0
            assert "Reasoning trace verified" in result.output
            assert "IRAC structure complete" in result.output
            assert "Confidence: 85%" in result.output
            assert "Details: " in result.output  # File is now saved
            assert "verify_reasoning_test_document_" in result.output

    def test_verify_reasoning_generate_new(self, runner, temp_file, sample_legal_text):
        """Test generation of new reasoning trace."""
        with open(temp_file, "w") as f:
            f.write(sample_legal_text)

        with (
            patch("litassist.commands.verify.reasoning_handler.fetch_citation_context") as mock_fetch,
            patch("litassist.commands.verify.reasoning_handler.LLMClientFactory") as mock_llm_factory,
            patch("litassist.commands.verify.core.save_log") as _mock_save_log,
        ):
            mock_fetch.return_value = ({}, [])  # Mock empty case content, no failures
            mock_client = Mock()
            mock_client.complete.return_value = (
                """Analysis of the legal text...
                
                ## Overall Strategic Reasoning
                Issue: Analysis of native title and negligence principles
                Applicable Law: Mabo v Queensland, Donoghue v Stevenson
                Application to Facts: The text discusses landmark cases
                Conclusion: The principles remain fundamental to Australian law
                Confidence: 90%
                Sources: Mabo v Queensland (No 2) [1992] HCA 23; Donoghue v Stevenson [1932] AC 562
                """,
                {},
            )
            mock_llm_factory.for_command.return_value = mock_client
            result = runner.invoke(verify, [temp_file, "--reasoning"])
            assert result.exit_code == 0
            assert "Reasoning trace generated" in result.output
            assert "IRAC structure complete" in result.output
            assert "Confidence: 90%" in result.output
            assert "Details: " in result.output  # File is now saved
            assert "verify_reasoning_test_document_" in result.output

    def test_verify_empty_file(self, runner, temp_file):
        """Test handling of empty file."""
        with open(temp_file, "w") as f:
            f.write("")
        result = runner.invoke(verify, [temp_file])
        assert result.exit_code != 0
        assert "No text found in file" in result.output

    def test_verify_glob_uses_newest(self, runner):
        """verify FILE accepts a glob and resolves to the newest match.

        draft writes raw+final under one prefix, so `verify draft_memo_*.txt`
        matches two files even in a clean run; the newest (final save) is used.
        """
        import os

        with runner.isolated_filesystem():
            older = "draft_memo_20260101_000000_000000000.txt"
            newer = "draft_memo_20260102_000000_000000000.txt"
            for name, body in ((older, "raw draft"), (newer, "final draft")):
                with open(name, "w") as fh:
                    fh.write(body)
            os.utime(older, (1_000, 1_000))
            os.utime(newer, (2_000, 2_000))
            with patch(
                "litassist.commands.verify.run_verification_workflow"
            ) as mock_wf:
                result = runner.invoke(verify, ["draft_memo_*.txt", "--citations"])
                assert result.exit_code == 0, result.output
                assert "Matched 2 files; using newest" in result.output
                mock_wf.assert_called_once()
                assert mock_wf.call_args.kwargs["file"] == newer

    def test_verify_faithfulness_requires_reference(self, runner):
        """--faithfulness without --reference fails fast before any workflow runs."""
        with runner.isolated_filesystem():
            with open("doc.txt", "w") as fh:
                fh.write("some content")
            with patch(
                "litassist.commands.verify.run_verification_workflow"
            ) as mock_wf:
                result = runner.invoke(verify, ["doc.txt", "--faithfulness"])
                assert result.exit_code != 0
                assert "--faithfulness requires --reference" in result.output
                mock_wf.assert_not_called()

    def test_verify_faithfulness_only_does_not_enable_default_stages(self, runner):
        """verify FILE --faithfulness --reference runs ONLY faithfulness, leaving the
        default three (citations/soundness/reasoning) off."""
        with runner.isolated_filesystem():
            with open("doc.txt", "w") as fh:
                fh.write("some content")
            with open("sources.txt", "w") as fh:
                fh.write("ground truth")
            with patch(
                "litassist.commands.verify.run_verification_workflow"
            ) as mock_wf:
                result = runner.invoke(
                    verify, ["doc.txt", "--faithfulness", "--reference", "sources.txt"]
                )
                assert result.exit_code == 0, result.output
                kwargs = mock_wf.call_args.kwargs
                assert kwargs["faithfulness"] is True
                assert kwargs["citations"] is False
                assert kwargs["soundness"] is False
                assert kwargs["reasoning"] is False

    def test_faithfulness_fails_fast_when_reference_matches_no_files(self, tmp_path):
        """--reference glob that matches nothing must fail before any LLM stage runs,
        not classify every claim UNSUPPORTED against an empty source set."""
        import click
        from litassist.commands.verify.core import run_verification_workflow

        doc = tmp_path / "doc.txt"
        doc.write_text("The contract was signed on 1 March 2020.")
        with patch(
            "litassist.commands.verify.core.verify_faithfulness"
        ) as mock_faith, patch("litassist.commands.verify.core.save_log"), patch(
            "litassist.commands.verify.core.log_task_event"
        ):
            with pytest.raises(click.ClickException, match="matched no"):
                run_verification_workflow(
                    file=str(doc),
                    citations=False,
                    soundness=False,
                    reasoning=False,
                    cove=False,
                    faithfulness=True,
                    reference=str(tmp_path / "nomatch*.txt"),
                )
            mock_faith.assert_not_called()

    def test_cove_runs_when_citations_paired_with_faithfulness(self, tmp_path):
        """--citations --faithfulness --cove is not a citations-only run: the
        requested CoVe stage must execute, not be skipped."""
        from litassist.commands.verify.core import run_verification_workflow

        doc = tmp_path / "doc.txt"
        doc.write_text("The contract was signed on 1 March 2020.")
        src = tmp_path / "src.txt"
        src.write_text("Deed dated 1 March 2020.")
        with patch(
            "litassist.commands.verify.core.verify_citations"
        ) as mock_cit, patch(
            "litassist.commands.verify.core.verify_faithfulness"
        ) as mock_faith, patch(
            "litassist.commands.verify.core.run_cove_verification"
        ) as mock_cove, patch(
            "litassist.commands.verify.core.format_cove_report"
        ), patch(
            "litassist.commands.verify.core.save_command_output"
        ) as mock_save, patch(
            "litassist.commands.verify.core.save_log"
        ), patch(
            "litassist.commands.verify.core.log_task_event"
        ):
            mock_cit.return_value = ("report", {}, "cit.txt", [], [])
            mock_faith.return_value = ({}, 100, "faith.txt", None)
            mock_cove.return_value = (
                "content",
                {"cove": {"regenerated": False, "issues": None}},
            )
            mock_save.return_value = "cove_report.txt"
            run_verification_workflow(
                file=str(doc),
                citations=True,
                soundness=False,
                reasoning=False,
                cove=True,
                faithfulness=True,
                reference=str(src),
            )
            mock_cove.assert_called_once()

    def testformat_citation_report(self):
        """Test citation report formatting."""
        verified = ["Case1 [2020] HCA 1", "Case2 [2021] FCA 2"]
        unverified = [("Case3 [2025] VSC 999", "Future date")]
        report = format_citation_report(verified, unverified, total_found=3)
        # No longer has the header since save_command_output handles it
        assert "# Citation Verification Report" not in report
        assert "**Total citations found**: 3" in report
        assert "**Verified citations**: 2" in report
        assert "**Unverified citations**: 1" in report
        assert "[VERIFIED] Case1 [2020] HCA 1" in report
        assert "[UNVERIFIED] Case3 [2025] VSC 999" in report
        assert "Future date" in report

    def testparse_soundness_issues(self):
        """Test parsing of soundness issues from LLM response."""
        response_with_issues = """
        ## Issues Found
        1. The document contains an incorrect citation format for the Queensland case.
        2. The date should be 1993, not 1992.
        3. The principle stated needs to be clarified.
        """
        issues = parse_soundness_issues(response_with_issues)
        assert len(issues) == 3
        assert (
            "The document contains an incorrect citation format for the Queensland case."
            in issues
        )

        response_no_issues = "The document is legally sound with no issues found."
        issues = parse_soundness_issues(response_no_issues)
        assert len(issues) == 0

    def testverify_reasoning_trace_complete(self):
        """Test verification of complete reasoning trace."""
        trace = LegalReasoningTrace(
            issue="Whether contract was breached",
            applicable_law="Australian Contract Law and Consumer Protection Act",
            application="The facts clearly show a breach of the delivery terms",
            conclusion="Breach established, damages warranted",
            confidence=85,
            sources=["Contract Act", "Case Law"],
            command="verify",
        )
        status = verify_reasoning_trace(trace)
        assert status["complete"]
        assert len(status["issues"]) == 0

    def testverify_reasoning_trace_incomplete(self):
        """Test verification of incomplete reasoning trace."""
        trace = LegalReasoningTrace(
            issue="Issue?",  # Too short
            applicable_law="Some law",  # Too short
            application="",  # Empty
            conclusion="Yes",  # Too short
            confidence=150,  # Invalid
            sources=[],  # Empty
            command="verify",
        )
        status = verify_reasoning_trace(trace)
        assert not status["complete"]
        assert len(status["issues"]) >= 5
        assert any("Issue statement" in issue for issue in status["issues"])
        assert any(
            "Invalid confidence score: 150" in issue for issue in status["issues"]
        )

    def test_verify_with_api_failure(self, runner, temp_file, sample_legal_text):
        """Test handling of API failures."""
        with open(temp_file, "w") as f:
            f.write(sample_legal_text)
        with patch("litassist.commands.verify.citation_verifier.verify_all_citations") as mock_citations:
            mock_citations.side_effect = Exception("API unavailable")
            result = runner.invoke(verify, [temp_file, "--citations"])
            assert "Citation verification failed" in result.output
            assert "API unavailable" in result.output

    def test_verify_exits_nonzero_when_selected_stage_fails(
        self, runner, temp_file, sample_legal_text
    ):
        # Regression: when a user explicitly selects --citations and that stage
        # raises, the command used to print "Verification complete. 0 reports
        # generated." and exit 0. Selected-stage failure must surface as a
        # non-zero exit so downstream scripts and CI catch it.
        with open(temp_file, "w") as f:
            f.write(sample_legal_text)
        with patch(
            "litassist.commands.verify.citation_verifier.verify_all_citations"
        ) as mock_citations:
            mock_citations.side_effect = Exception("API unavailable")
            result = runner.invoke(verify, [temp_file, "--citations"])

            assert result.exit_code != 0, (
                f"Selected-stage failure must exit non-zero, got "
                f"exit_code={result.exit_code}, output={result.output!r}"
            )
            assert "Verification complete" not in result.output, (
                "Failed runs must not print a normal completion message"
            )

    def test_output_files_created(self, runner, temp_file, sample_legal_text):
        """Test that output files are created with correct names."""
        with open(temp_file, "w") as f:
            f.write(sample_legal_text)
        with (
            patch("litassist.commands.verify.citation_verifier.verify_all_citations") as mock_citations,
            patch("litassist.commands.verify.citation_verifier.fetch_citation_context") as mock_fetch,
            patch("litassist.commands.verify.reasoning_handler.fetch_citation_context") as mock_reasoning_fetch,
            patch("litassist.commands.verify.soundness_checker.fetch_citation_context") as mock_soundness_fetch,
            patch("litassist.commands.verify.reasoning_handler.LLMClientFactory") as mock_reasoning_factory,
            patch("litassist.commands.verify.soundness_checker.LLMClientFactory") as mock_soundness_factory,
            patch("litassist.commands.verify.core.save_log") as _mock_save_log,
        ):
            mock_citations.return_value = ([{"citation": "Case1", "url": "", "snippet": "", "reason": ""}], [])
            mock_fetch.return_value = ({}, [])  # Mock empty case content, no failures
            mock_reasoning_fetch.return_value = ({}, [])  # Mock empty case content, no failures
            mock_soundness_fetch.return_value = ({}, [])  # Mock empty case content, no failures
            mock_client = Mock()
            mock_client.verify.return_value = ("No issues", _MOCK_MODEL)
            mock_client.complete.return_value = ("Analysis", {})
            mock_reasoning_factory.for_command.return_value = mock_client
            mock_soundness_factory.for_command.return_value = mock_client
            result = runner.invoke(verify, [temp_file])
            assert result.exit_code == 0
            assert "_citations_" in result.output
            assert "_soundness_" in result.output
            # Reasoning trace is now embedded, not saved separately
