"""
Tests for tools.import.import_chunks module.
"""

import asyncio
import importlib
import io
import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock, MagicMock, patch

import pytest


def get_module():
    """Return the imported module using importlib."""
    return importlib.import_module("tools.import.import_chunks")


class TestParseLlmResponseStage1:
    """Tests for parse_llm_response_stage1 function."""

    def test_valid_response_with_feedbacks(self):
        """Test parsing valid response with feedbacks array."""
        module = get_module()
        parse_fn = module.parse_llm_response_stage1

        response = {
            "feedbacks": [
                {
                    "feedback_id": 1,
                    "chunks": [
                        {
                            "chunk_type": "praise",
                            "text": "Great service",
                            "sentiment": 0.8,
                            "topics": ["service"],
                        }
                    ],
                    "answers_basics": {"praise": {"sentiment": 0.8, "is_detailed": True}},
                },
                {
                    "feedback_id": 2,
                    "chunks": [
                        {
                            "chunk_type": "problem",
                            "text": "Slow service",
                            "sentiment": -0.6,
                            "topics": [],
                        }
                    ],
                    "answers_basics": {},
                },
            ]
        }

        result = parse_fn(json.dumps(response))

        assert len(result) == 2
        assert result[0]["feedback_id"] == 1
        assert result[1]["feedback_id"] == 2
        assert len(result[0]["chunks"]) == 1
        assert result[0]["chunks"][0]["chunk_type"] == "praise"

    def test_response_with_empty_chunks(self):
        """Test parsing response with empty chunks array."""
        module = get_module()
        parse_fn = module.parse_llm_response_stage1

        response = {"feedbacks": [{"feedback_id": 1, "chunks": [], "answers_basics": {}}]}

        result = parse_fn(json.dumps(response))

        assert len(result) == 1
        assert result[0]["feedback_id"] == 1
        assert result[0]["chunks"] == []

    def test_invalid_json_raises_error(self):
        """Test that invalid JSON raises ValueError."""
        module = get_module()
        parse_fn = module.parse_llm_response_stage1

        with pytest.raises(ValueError):
            parse_fn("not valid json {")

    def test_missing_feedbacks_key_raises_error(self):
        """Test that missing 'feedbacks' key raises ValueError."""
        module = get_module()
        parse_fn = module.parse_llm_response_stage1

        with pytest.raises(ValueError, match="Invalid JSON"):
            parse_fn(json.dumps({"chunks": []}))


class TestParseLlmResponseStage2:
    """Tests for parse_llm_response_stage2 function."""

    def test_valid_response_with_feedbacks(self):
        """Test parsing valid response for stage2."""
        module = get_module()
        parse_fn = module.parse_llm_response_stage2

        response = {
            "feedbacks": [
                {
                    "feedback_id": 1,
                    "answers_details": {
                        "praise": {"headline": "Great!", "detailed_topics": ["service"]}
                    },
                    "feedback_summary": {
                        "headline": "Overall good",
                        "main_topics": ["service"],
                        "writing_style": "positive",
                        "overall_sentiment": 0.8,
                    },
                }
            ]
        }

        result = parse_fn(json.dumps(response))

        assert len(result) == 1
        assert result[0]["feedback_id"] == 1
        assert result[0]["answers_details"]["praise"]["headline"] == "Great!"
        assert result[0]["feedback_summary"]["overall_sentiment"] == 0.8

    def test_missing_feedbacks_key_raises_error(self):
        """Test that missing 'feedbacks' key raises ValueError."""
        module = get_module()
        parse_fn = module.parse_llm_response_stage2

        with pytest.raises(ValueError, match="Invalid JSON"):
            parse_fn(json.dumps({"answers_details": {}}))


class TestImportStage1:
    """Tests for stage1 import functionality."""

    @pytest.mark.asyncio
    async def test_import_stage1_creates_chunks(self):
        """Test that stage1 import creates chunks in database."""
        module = get_module()
        import_stage1 = module.import_stage1

        feedbacks_data = [
            {
                "feedback_id": 1,
                "chunks": [
                    {
                        "chunk_type": "praise",
                        "text": "Great",
                        "sentiment": 0.8,
                        "topics": ["service"],
                    }
                ],
                "answers_basics": {},
            }
        ]

        mock_session = AsyncMock()
        mock_session.commit = AsyncMock()
        mock_session.flush = AsyncMock()

        mock_session_maker = MagicMock()
        mock_session_maker.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session_maker.return_value.__aexit__ = AsyncMock()

        with patch("tools.import.import_chunks.ChunkRepository") as mock_chunk_repo_cls:
            mock_chunk_repo = mock_chunk_repo_cls.return_value
            mock_chunk_repo.delete_by_feedback_id = AsyncMock(return_value=0)
            mock_chunk_repo.create_batch = AsyncMock(return_value=[])

            with patch("tools.import.import_chunks.FeedbackAnswerRepository"):
                with patch(
                    "tools.import.import_chunks.FeedbackRepository"
                ) as mock_feedback_repo_cls:
                    mock_feedback_repo = mock_feedback_repo_cls.return_value
                    mock_feedback = MagicMock()
                    mock_feedback_repo.get_by_id = AsyncMock(return_value=mock_feedback)

                    stats = await import_stage1(feedbacks_data, None, mock_session_maker, False)

                    assert stats["feedbacks_processed"] == 1
                    mock_chunk_repo.delete_by_feedback_id.assert_called_once_with(1)
                    mock_chunk_repo.create_batch.assert_called_once()

    @pytest.mark.asyncio
    async def test_import_stage1_updates_answers_basics(self):
        """Test that stage1 import updates FeedbackAnswer with answers_basics."""
        module = get_module()
        import_stage1 = module.import_stage1

        feedbacks_data = [
            {
                "feedback_id": 1,
                "chunks": [],
                "answers_basics": {
                    "praise": {"sentiment": 0.9, "is_detailed": True},
                },
            }
        ]

        mock_session = AsyncMock()
        mock_session.commit = AsyncMock()
        mock_session.flush = AsyncMock()

        mock_session_maker = MagicMock()
        mock_session_maker.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session_maker.return_value.__aexit__ = AsyncMock()

        with patch("tools.import.import_chunks.ChunkRepository") as mock_chunk_repo_cls:
            mock_chunk_repo = mock_chunk_repo_cls.return_value
            mock_chunk_repo.delete_by_feedback_id = AsyncMock(return_value=0)
            mock_chunk_repo.create_batch = AsyncMock(return_value=[])

            with patch(
                "tools.import.import_chunks.FeedbackAnswerRepository"
            ) as mock_answer_repo_cls:
                mock_answer_repo = mock_answer_repo_cls.return_value
                mock_answer_repo.update_by_feedback_and_type = AsyncMock(return_value=True)

                with patch(
                    "tools.import.import_chunks.FeedbackRepository"
                ) as mock_feedback_repo_cls:
                    mock_feedback_repo = mock_feedback_repo_cls.return_value
                    mock_feedback_repo.get_by_id = AsyncMock(return_value=MagicMock())

                    stats = await import_stage1(feedbacks_data, None, mock_session_maker, False)

                    assert stats["answers_updated"] == 1
                    mock_answer_repo.update_by_feedback_and_type.assert_called_once_with(
                        feedback_id=1,
                        question_type="praise",
                        sentiment=0.9,
                        is_coherent=True,
                    )

    @pytest.mark.asyncio
    async def test_import_stage1_respects_feedback_ids_filter(self):
        """Test that stage1 import respects feedback_ids filter."""
        module = get_module()
        import_stage1 = module.import_stage1

        feedbacks_data = [
            {"feedback_id": 1, "chunks": [], "answers_basics": {}},
            {"feedback_id": 2, "chunks": [], "answers_basics": {}},
            {"feedback_id": 3, "chunks": [], "answers_basics": {}},
        ]

        mock_session = AsyncMock()
        mock_session.commit = AsyncMock()
        mock_session.flush = AsyncMock()

        mock_session_maker = MagicMock()
        mock_session_maker.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session_maker.return_value.__aexit__ = AsyncMock()

        with patch("tools.import.import_chunks.ChunkRepository") as mock_chunk_repo_cls:
            mock_chunk_repo = mock_chunk_repo_cls.return_value
            mock_chunk_repo.delete_by_feedback_id = AsyncMock(return_value=0)
            mock_chunk_repo.create_batch = AsyncMock(return_value=[])

            with patch("tools.import.import_chunks.FeedbackAnswerRepository"):
                with patch(
                    "tools.import.import_chunks.FeedbackRepository"
                ) as mock_feedback_repo_cls:
                    mock_feedback_repo = mock_feedback_repo_cls.return_value
                    mock_feedback_repo.get_by_id = AsyncMock(return_value=MagicMock())

                    stats = await import_stage1(feedbacks_data, [1, 3], mock_session_maker, False)

                    assert stats["feedbacks_processed"] == 2
                    assert mock_chunk_repo.delete_by_feedback_id.call_count == 2


class TestImportStage2:
    """Tests for stage2 import functionality."""

    @pytest.mark.asyncio
    async def test_import_stage2_updates_answers_details(self):
        """Test that stage2 import updates FeedbackAnswer with answers_details."""
        module = get_module()
        import_stage2 = module.import_stage2

        feedbacks_data = [
            {
                "feedback_id": 1,
                "answers_details": {
                    "praise": {"headline": "Great service!", "detailed_topics": ["service"]}
                },
                "feedback_summary": {
                    "headline": "Overall good",
                    "main_topics": ["service"],
                    "writing_style": "positive",
                    "overall_sentiment": 0.8,
                },
            }
        ]

        mock_session = AsyncMock()
        mock_session.commit = AsyncMock()
        mock_session.flush = AsyncMock()

        mock_session_maker = MagicMock()
        mock_session_maker.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session_maker.return_value.__aexit__ = AsyncMock()

        with patch("tools.import.import_chunks.FeedbackAnswerRepository") as mock_answer_repo_cls:
            mock_answer_repo = mock_answer_repo_cls.return_value
            mock_answer_repo.update_by_feedback_and_type = AsyncMock(return_value=True)

            with patch("tools.import.import_chunks.FeedbackRepository") as mock_feedback_repo_cls:
                mock_feedback_repo = mock_feedback_repo_cls.return_value
                mock_feedback = MagicMock()
                mock_feedback_repo.get_by_id = AsyncMock(return_value=mock_feedback)

                stats = await import_stage2(feedbacks_data, None, mock_session_maker)

                assert stats["answers_updated"] == 1
                mock_answer_repo.update_by_feedback_and_type.assert_called_once_with(
                    feedback_id=1,
                    question_type="praise",
                    headline="Great service!",
                    detailed_topics=["service"],
                )

    @pytest.mark.asyncio
    async def test_import_stage2_updates_feedback_summary(self):
        """Test that stage2 import updates Feedback with feedback_summary."""
        module = get_module()
        import_stage2 = module.import_stage2

        feedbacks_data = [
            {
                "feedback_id": 1,
                "answers_details": {},
                "feedback_summary": {
                    "headline": "Overall impression",
                    "main_topics": ["music"],
                    "writing_style": "emotional",
                    "overall_sentiment": 0.7,
                    "is_detailed": True,
                },
            }
        ]

        mock_session = AsyncMock()
        mock_session.commit = AsyncMock()
        mock_session.flush = AsyncMock()

        mock_session_maker = MagicMock()
        mock_session_maker.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session_maker.return_value.__aexit__ = AsyncMock()

        with patch("tools.import.import_chunks.FeedbackAnswerRepository"):
            with patch("tools.import.import_chunks.FeedbackRepository") as mock_feedback_repo_cls:
                mock_feedback_repo = mock_feedback_repo_cls.return_value
                mock_feedback = MagicMock()
                mock_feedback_repo.get_by_id = AsyncMock(return_value=mock_feedback)

                await import_stage2(feedbacks_data, None, mock_session_maker)

                assert mock_feedback.headline == "Overall impression"
                assert mock_feedback.overall_sentiment == 0.7
                assert mock_feedback.main_topics == ["music"]
                assert mock_feedback.writing_style == "emotional"
                assert mock_feedback.processing_stage == "completed"


class TestDryRun:
    """Tests for dry run mode."""

    @pytest.mark.asyncio
    async def test_dry_run_shows_data(self):
        """Test that dry run mode displays data without database operations."""
        module = get_module()
        main = module.main

        test_file = "/tmp/test_import_dry_run.json"
        response = {
            "feedbacks": [
                {
                    "feedback_id": 1,
                    "chunks": [
                        {
                            "chunk_type": "praise",
                            "text": "Great service",
                            "sentiment": 0.8,
                            "topics": ["service"],
                        }
                    ],
                    "answers_basics": {},
                }
            ]
        }

        with open(test_file, "w") as f:
            json.dump(response, f)

        with patch.object(
            sys, "argv", ["import_chunks.py", test_file, "--stage", "stage1", "--dry-run"]
        ):
            captured = io.StringIO()
            with patch("sys.stdout", captured):
                await main()

        output = captured.getvalue()
        assert "DRY RUN" in output
        assert "feedback_id: 1" in output

        Path(test_file).unlink()

    @pytest.mark.asyncio
    async def test_dry_run_no_database_calls(self):
        """Test that dry run mode does not call database methods."""
        module = get_module()
        main = module.main

        test_file = "/tmp/test_import_dry_run_nodb.json"
        response = {"feedbacks": [{"feedback_id": 1, "chunks": [], "answers_basics": {}}]}

        with open(test_file, "w") as f:
            json.dump(response, f)

        with patch.object(
            sys, "argv", ["import_chunks.py", test_file, "--stage", "stage1", "--dry-run"]
        ):
            with patch("tools.import.import_chunks.create_session_maker") as mock_sm:
                await main()
                mock_sm.assert_not_called()

        Path(test_file).unlink()


class TestCliArguments:
    """Tests for CLI argument parsing."""

    @pytest.mark.asyncio
    async def test_stage1_required(self):
        """Test that --stage is required."""
        module = get_module()
        main = module.main

        test_file = "/tmp/test_import_stage.json"
        response = {"feedbacks": []}

        with open(test_file, "w") as f:
            json.dump(response, f)

        with patch.object(sys, "argv", ["import_chunks.py", test_file, "--dry-run"]):
            captured = io.StringIO()
            with patch("sys.stderr", captured):
                with pytest.raises(SystemExit) as exc:
                    await main()
                assert exc.value.code == 2

        Path(test_file).unlink()

    @pytest.mark.asyncio
    async def test_feedback_ids_filter(self):
        """Test that --feedback-ids is accepted."""
        module = get_module()
        main = module.main

        test_file = "/tmp/test_import_ids.json"
        response = {
            "feedbacks": [
                {"feedback_id": 1, "chunks": [], "answers_basics": {}},
                {"feedback_id": 2, "chunks": [], "answers_basics": {}},
            ]
        }

        with open(test_file, "w") as f:
            json.dump(response, f)

        with patch.object(
            sys,
            "argv",
            [
                "import_chunks.py",
                test_file,
                "--stage",
                "stage1",
                "--feedback-ids",
                "1,2",
                "--dry-run",
            ],
        ):
            captured = io.StringIO()
            with patch("sys.stdout", captured):
                await main()

        output = captured.getvalue()
        assert "[1, 2]" in output

        Path(test_file).unlink()
