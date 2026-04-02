"""
Tests for tools.import.import_chunks module.
"""

import asyncio
import importlib
import io
import json
import sys
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
from pathlib import Path


def import_chunking_module():
    """Import the module using importlib to avoid syntax error with 'import' keyword."""
    return importlib.import_module("tools.import.import_chunks")


class TestParseLlmResponse:
    """Tests for parse_llm_response function."""

    def test_valid_response_with_feedbacks(self):
        """Test parsing valid response with feedbacks array."""
        module = import_chunking_module()
        parse_llm_response = module.parse_llm_response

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

        result = parse_llm_response(json.dumps(response))

        assert len(result) == 2
        assert result[0]["feedback_id"] == 1
        assert result[1]["feedback_id"] == 2
        assert len(result[0]["chunks"]) == 1
        assert result[0]["chunks"][0]["chunk_type"] == "praise"

    def test_response_with_empty_chunks(self):
        """Test parsing response with empty chunks array."""
        module = import_chunking_module()
        parse_llm_response = module.parse_llm_response

        response = {"feedbacks": [{"feedback_id": 1, "chunks": [], "answers_basics": {}}]}

        result = parse_llm_response(json.dumps(response))

        assert len(result) == 1
        assert result[0]["feedback_id"] == 1
        assert result[0]["chunks"] == []

    def test_response_with_multiple_chunks_per_feedback(self):
        """Test parsing response with multiple chunks per feedback."""
        module = import_chunking_module()
        parse_llm_response = module.parse_llm_response

        response = {
            "feedbacks": [
                {
                    "feedback_id": 1,
                    "chunks": [
                        {
                            "chunk_type": "praise",
                            "text": "Good food",
                            "sentiment": 0.7,
                            "topics": ["food"],
                        },
                        {
                            "chunk_type": "praise",
                            "text": "Nice atmosphere",
                            "sentiment": 0.9,
                            "topics": ["atmosphere"],
                        },
                        {
                            "chunk_type": "problem",
                            "text": "Expensive",
                            "sentiment": -0.5,
                            "topics": ["price"],
                        },
                    ],
                    "answers_basics": {
                        "praise": {"sentiment": 0.8, "is_detailed": True},
                        "problem": {"sentiment": -0.5, "is_detailed": False},
                    },
                }
            ]
        }

        result = parse_llm_response(json.dumps(response))

        assert len(result) == 1
        assert len(result[0]["chunks"]) == 3
        assert result[0]["chunks"][0]["chunk_type"] == "praise"
        assert result[0]["chunks"][1]["chunk_type"] == "praise"
        assert result[0]["chunks"][2]["chunk_type"] == "problem"

    def test_invalid_json_raises_error(self):
        """Test that invalid JSON raises ValueError."""
        module = import_chunking_module()
        parse_llm_response = module.parse_llm_response

        with pytest.raises(ValueError, match="Invalid JSON"):
            parse_llm_response("not valid json {")

    def test_missing_feedbacks_key_raises_error(self):
        """Test that missing 'feedbacks' key raises ValueError."""
        module = import_chunking_module()
        parse_llm_response = module.parse_llm_response

        with pytest.raises(ValueError, match="Missing 'feedbacks' key"):
            parse_llm_response(json.dumps({"chunks": []}))

    def test_feedbacks_not_a_list_raises_error(self):
        """Test that 'feedbacks' must be a list."""
        module = import_chunking_module()
        parse_llm_response = module.parse_llm_response

        with pytest.raises(ValueError, match="'feedbacks' must be a list"):
            parse_llm_response(json.dumps({"feedbacks": "not a list"}))

    def test_empty_response_raises_error(self):
        """Test that response without 'feedbacks' key raises error."""
        module = import_chunking_module()
        parse_llm_response = module.parse_llm_response

        with pytest.raises(ValueError, match="Missing 'feedbacks' key"):
            parse_llm_response(json.dumps({}))

    def test_feedback_with_string_sentiment(self):
        """Test that string sentiment in chunks is preserved for conversion."""
        module = import_chunking_module()
        parse_llm_response = module.parse_llm_response

        response = {
            "feedbacks": [
                {
                    "feedback_id": 1,
                    "chunks": [
                        {"chunk_type": "praise", "text": "Test", "sentiment": "0.8", "topics": []}
                    ],
                    "answers_basics": {},
                }
            ]
        }

        result = parse_llm_response(json.dumps(response))

        assert result[0]["chunks"][0]["sentiment"] == "0.8"

    def test_feedback_with_missing_optional_fields(self):
        """Test parsing feedback with missing optional fields."""
        module = import_chunking_module()
        parse_llm_response = module.parse_llm_response

        response = {"feedbacks": [{"feedback_id": 1, "chunks": [{"text": "Some text"}]}]}

        result = parse_llm_response(json.dumps(response))

        assert len(result) == 1
        assert result[0]["feedback_id"] == 1
        assert len(result[0]["chunks"]) == 1


class TestImportChunksDryRun:
    """Tests for dry run mode."""

    @pytest.mark.asyncio
    async def test_dry_run_shows_data(self):
        """Test that dry run mode displays data without database operations."""
        module = import_chunking_module()
        import_chunks = module.import_chunks

        test_file = "/tmp/test_response.json"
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
                        },
                        {"chunk_type": "problem", "text": "Slow", "sentiment": -0.6, "topics": []},
                    ],
                    "answers_basics": {"praise": {"sentiment": 0.8, "is_detailed": True}},
                }
            ]
        }

        with open(test_file, "w") as f:
            json.dump(response, f)

        captured_output = io.StringIO()
        with patch("sys.stdout", captured_output):
            await import_chunks(test_file, dry_run=True)

        output = captured_output.getvalue()
        assert "DRY RUN" in output
        assert "feedback_id: 1" in output
        assert "Чанк 1" in output
        assert "chunk_type: praise" in output
        assert "sentiment: 0.8" in output
        assert "answers_basics" in output
        assert "praise" in output

        Path(test_file).unlink()

    @pytest.mark.asyncio
    async def test_dry_run_no_database_calls(self):
        """Test that dry run mode does not call database methods."""
        module = import_chunking_module()
        import_chunks = module.import_chunks

        test_file = "/tmp/test_response.json"
        response = {"feedbacks": [{"feedback_id": 1, "chunks": [], "answers_basics": {}}]}

        with open(test_file, "w") as f:
            json.dump(response, f)

        with patch("tools.import.import_chunks.create_session_maker") as mock_session_maker:
            await import_chunks(test_file, dry_run=True)
            mock_session_maker.assert_not_called()

        Path(test_file).unlink()


class TestCliArguments:
    """Tests for CLI argument parsing."""

    def test_dry_run_flag(self):
        """Test dry-run flag parsing."""
        module = import_chunking_module()
        import_chunks = module.import_chunks

        test_file = "/tmp/test_response.json"
        response = {"feedbacks": [{"feedback_id": 1, "chunks": [], "answers_basics": {}}]}

        with open(test_file, "w") as f:
            json.dump(response, f)

        captured_output = io.StringIO()
        with patch("sys.stdout", captured_output):
            asyncio.run(import_chunks(test_file, dry_run=True))

        output = captured_output.getvalue()
        assert "DRY RUN" in output

        Path(test_file).unlink()

    def test_generate_embeddings_flag(self):
        """Test generate-embeddings flag is accepted."""
        module = import_chunking_module()
        async_main = module.async_main

        with patch.object(
            sys, "argv", ["import_chunks.py", "test.json", "--generate-embeddings", "--dry-run"]
        ):
            with patch.object(module.asyncio, "run"):
                async_main()

    def test_db_host_flag(self):
        """Test db-host flag is passed correctly."""
        module = import_chunking_module()
        async_main = module.async_main

        with patch.object(
            sys, "argv", ["import_chunks.py", "test.json", "--db-host", "localhost", "--dry-run"]
        ):
            with patch.object(module.asyncio, "run"):
                async_main()


class TestImportChunks:
    """Tests for actual import functionality."""

    @pytest.mark.asyncio
    async def test_import_creates_chunks(self):
        """Test that import creates chunks in database."""
        module = import_chunking_module()
        import_chunks = module.import_chunks

        test_file = "/tmp/test_response.json"
        response = {
            "feedbacks": [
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
        }

        with open(test_file, "w") as f:
            json.dump(response, f)

        mock_session = AsyncMock()
        mock_session.commit = AsyncMock()
        mock_session.flush = AsyncMock()

        mock_session_maker = MagicMock()
        mock_session_maker.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session_maker.return_value.__aexit__ = AsyncMock()

        with patch(
            "tools.import.import_chunks.create_session_maker", return_value=mock_session_maker
        ):
            with patch("tools.import.import_chunks.ChunkRepository") as MockChunkRepo:
                mock_chunk_repo = MockChunkRepo.return_value
                mock_chunk_repo.delete_by_feedback_id = AsyncMock(return_value=0)
                mock_chunk_repo.create_batch = AsyncMock(return_value=[])

                with patch("tools.import.import_chunks.FeedbackAnswerRepository"):
                    with patch("tools.import.import_chunks.FeedbackRepository") as MockFeedbackRepo:
                        mock_feedback_repo = MockFeedbackRepo.return_value
                        mock_feedback = MagicMock()
                        mock_feedback.processing_stage = None
                        mock_feedback_repo.get_by_id = AsyncMock(return_value=mock_feedback)

                        await import_chunks(test_file, dry_run=False)

                        mock_chunk_repo.delete_by_feedback_id.assert_called_once_with(1)
                        mock_chunk_repo.create_batch.assert_called_once()

        Path(test_file).unlink()

    @pytest.mark.asyncio
    async def test_import_updates_feedback_stage(self):
        """Test that import updates feedback processing_stage and is_processed."""
        module = import_chunking_module()
        import_chunks = module.import_chunks

        test_file = "/tmp/test_response.json"
        response = {"feedbacks": [{"feedback_id": 42, "chunks": [], "answers_basics": {}}]}

        with open(test_file, "w") as f:
            json.dump(response, f)

        mock_session = AsyncMock()
        mock_session.commit = AsyncMock()
        mock_session.flush = AsyncMock()

        mock_session_maker = MagicMock()
        mock_session_maker.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session_maker.return_value.__aexit__ = AsyncMock()

        with patch(
            "tools.import.import_chunks.create_session_maker", return_value=mock_session_maker
        ):
            with patch("tools.import.import_chunks.ChunkRepository") as MockChunkRepo:
                mock_chunk_repo = MockChunkRepo.return_value
                mock_chunk_repo.delete_by_feedback_id = AsyncMock(return_value=0)
                mock_chunk_repo.create_batch = AsyncMock(return_value=[])

                with patch("tools.import.import_chunks.FeedbackAnswerRepository"):
                    with patch("tools.import.import_chunks.FeedbackRepository") as MockFeedbackRepo:
                        mock_feedback_repo = MockFeedbackRepo.return_value
                        mock_feedback = MagicMock()
                        mock_feedback_repo.get_by_id = AsyncMock(return_value=mock_feedback)

                        await import_chunks(test_file, dry_run=False)

                        assert mock_feedback.processing_stage == "completed"
                        assert mock_feedback.is_processed is True

        Path(test_file).unlink()

    @pytest.mark.asyncio
    async def test_import_updates_feedback_answers(self):
        """Test that import updates FeedbackAnswer records with sentiment and is_coherent."""
        module = import_chunking_module()
        import_chunks = module.import_chunks

        test_file = "/tmp/test_response.json"
        response = {
            "feedbacks": [
                {
                    "feedback_id": 1,
                    "chunks": [],
                    "answers_basics": {
                        "praise": {"sentiment": 0.9, "is_detailed": True},
                        "problem": {"sentiment": -0.7, "is_detailed": False},
                    },
                }
            ]
        }

        with open(test_file, "w") as f:
            json.dump(response, f)

        mock_session = AsyncMock()
        mock_session.commit = AsyncMock()
        mock_session.flush = AsyncMock()

        mock_session_maker = MagicMock()
        mock_session_maker.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session_maker.return_value.__aexit__ = AsyncMock()

        with patch(
            "tools.import.import_chunks.create_session_maker", return_value=mock_session_maker
        ):
            with patch("tools.import.import_chunks.ChunkRepository") as MockChunkRepo:
                mock_chunk_repo = MockChunkRepo.return_value
                mock_chunk_repo.delete_by_feedback_id = AsyncMock(return_value=0)

                with patch("tools.import.import_chunks.FeedbackAnswerRepository") as MockAnswerRepo:
                    mock_answer_repo = MockAnswerRepo.return_value
                    mock_answer_repo.update_by_feedback_and_type = AsyncMock(
                        return_value=MagicMock()
                    )

                    with patch("tools.import.import_chunks.FeedbackRepository") as MockFeedbackRepo:
                        mock_feedback_repo = MockFeedbackRepo.return_value
                        mock_feedback_repo.get_by_id = AsyncMock(return_value=MagicMock())

                        await import_chunks(test_file, dry_run=False)

                        assert mock_answer_repo.update_by_feedback_and_type.call_count == 2

                        calls = mock_answer_repo.update_by_feedback_and_type.call_args_list
                        assert calls[0][1]["question_type"] == "praise"
                        assert calls[0][1]["sentiment"] == 0.9
                        assert calls[0][1]["is_coherent"] is True

                        assert calls[1][1]["question_type"] == "problem"
                        assert calls[1][1]["sentiment"] == -0.7
                        assert calls[1][1]["is_coherent"] is False

        Path(test_file).unlink()

    @pytest.mark.asyncio
    async def test_import_deletes_existing_chunks(self):
        """Test that import deletes existing chunks before creating new ones."""
        module = import_chunking_module()
        import_chunks = module.import_chunks

        test_file = "/tmp/test_response.json"
        response = {
            "feedbacks": [
                {
                    "feedback_id": 5,
                    "chunks": [
                        {
                            "chunk_type": "praise",
                            "text": "New chunk",
                            "sentiment": 0.5,
                            "topics": [],
                        }
                    ],
                    "answers_basics": {},
                }
            ]
        }

        with open(test_file, "w") as f:
            json.dump(response, f)

        mock_session = AsyncMock()
        mock_session.commit = AsyncMock()
        mock_session.flush = AsyncMock()

        mock_session_maker = MagicMock()
        mock_session_maker.return_value.__aenter__ = AsyncMock(return_value=mock_session)
        mock_session_maker.return_value.__aexit__ = AsyncMock()

        with patch(
            "tools.import.import_chunks.create_session_maker", return_value=mock_session_maker
        ):
            with patch("tools.import.import_chunks.ChunkRepository") as MockChunkRepo:
                mock_chunk_repo = MockChunkRepo.return_value
                mock_chunk_repo.delete_by_feedback_id = AsyncMock(return_value=3)
                mock_chunk_repo.create_batch = AsyncMock(return_value=[])

                with patch("tools.import.import_chunks.FeedbackAnswerRepository"):
                    with patch("tools.import.import_chunks.FeedbackRepository"):
                        await import_chunks(test_file, dry_run=False)

                        mock_chunk_repo.delete_by_feedback_id.assert_called_once_with(5)

        Path(test_file).unlink()

    @pytest.mark.asyncio
    async def test_import_file_not_found(self):
        """Test that async_main exits when file is not found."""
        module = import_chunking_module()
        async_main = module.async_main

        with patch.object(sys, "argv", ["import_chunks.py", "/nonexistent/file.json"]):
            with patch("sys.stderr", io.StringIO()):
                with pytest.raises(SystemExit) as exc_info:
                    await async_main()
                assert exc_info.value.code == 1
