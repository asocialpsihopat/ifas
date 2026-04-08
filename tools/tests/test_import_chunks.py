"""
Tests for tools.import.import_chunks module.

Тесты проверяют:
- Загрузку JSON файла
- Парсинг LLM-ответа (делегирует в response_parser)
- Импорт результатов stage1 и stage2
- CLI аргументы
"""

import importlib
import json
import sys
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest


def get_module():
    """Return the imported module using importlib."""
    return importlib.import_module("tools.import.import_chunks")


class TestLoadLlmResponse:
    """Tests for load_llm_response function."""

    def test_load_valid_json(self, tmp_path):
        """Test loading valid JSON file."""
        module = get_module()
        test_file = tmp_path / "test.json"
        data = {"feedbacks": [{"feedback_id": 1, "chunks": []}]}
        test_file.write_text(json.dumps(data))

        result = module.load_llm_response(test_file)

        assert result == data
        assert "feedbacks" in result

    def test_load_missing_file_raises(self, tmp_path):
        """Test that missing file raises FileNotFoundError."""
        module = get_module()
        test_file = tmp_path / "missing.json"

        with pytest.raises(FileNotFoundError):
            module.load_llm_response(test_file)

    def test_load_invalid_json_raises(self, tmp_path):
        """Test that invalid JSON raises json.JSONDecodeError."""
        module = get_module()
        test_file = tmp_path / "test.json"
        test_file.write_text("not valid json {")

        with pytest.raises(json.JSONDecodeError):
            module.load_llm_response(test_file)


class TestCliArguments:
    """Tests for CLI argument parsing."""

    def test_parse_json_file_required(self, tmp_path):
        """Test that json_file argument is required."""
        module = get_module()
        test_file = tmp_path / "test.json"
        test_file.write_text('{"feedbacks": []}')

        with patch.object(sys, "argv", ["import_chunks.py", str(test_file)]):
            args = module.parse_args()

        assert args.json_file == str(test_file)

    def test_stage_default(self, tmp_path):
        """Test that stage defaults to stage1."""
        module = get_module()
        test_file = tmp_path / "test.json"
        test_file.write_text('{"feedbacks": []}')

        with patch.object(sys, "argv", ["import_chunks.py", str(test_file)]):
            args = module.parse_args()

        assert args.stage == "stage1"

    def test_stage_choices(self, tmp_path):
        """Test that only valid stage values are accepted."""
        module = get_module()
        test_file = tmp_path / "test.json"
        test_file.write_text('{"feedbacks": []}')

        with patch.object(sys, "argv", ["import_chunks.py", str(test_file), "--stage", "stage2"]):
            args = module.parse_args()

        assert args.stage == "stage2"

    def test_dry_run_default(self, tmp_path):
        """Test that dry_run defaults to False."""
        module = get_module()
        test_file = tmp_path / "test.json"
        test_file.write_text('{"feedbacks": []}')

        with patch.object(sys, "argv", ["import_chunks.py", str(test_file)]):
            args = module.parse_args()

        assert args.dry_run is False

    def test_dry_run_flag(self, tmp_path):
        """Test that --dry-run sets dry_run to True."""
        module = get_module()
        test_file = tmp_path / "test.json"
        test_file.write_text('{"feedbacks": []}')

        with patch.object(sys, "argv", ["import_chunks.py", str(test_file), "--dry-run"]):
            args = module.parse_args()

        assert args.dry_run is True

    def test_feedback_ids_parsing(self, tmp_path):
        """Test that --feedback-ids is parsed correctly."""
        module = get_module()
        test_file = tmp_path / "test.json"
        test_file.write_text('{"feedbacks": []}')

        with patch.object(
            sys, "argv", ["import_chunks.py", str(test_file), "--feedback-ids", "1,2,3"]
        ):
            args = module.parse_args()

        assert args.feedback_ids == "1,2,3"

    def test_generate_embeddings_default(self, tmp_path):
        """Test that generate_embeddings defaults to False."""
        module = get_module()
        test_file = tmp_path / "test.json"
        test_file.write_text('{"feedbacks": []}')

        with patch.object(sys, "argv", ["import_chunks.py", str(test_file)]):
            args = module.parse_args()

        assert args.generate_embeddings is False


class TestImportStage1:
    """Tests for _import_stage1 function."""

    @pytest.mark.asyncio
    async def test_deletes_existing_answers(self):
        """Test that stage1 deletes existing answers before creating new ones."""
        module = get_module()
        from app.llm.base import ChunkResult, FeedbackResult, FeedbackSummary

        result = FeedbackResult(
            feedback_id=1,
            chunks=[
                ChunkResult(
                    chunk_id="p1",
                    text="Great service",
                    sentiment=0.8,
                    topics=["service"],
                    chunk_type="praise",
                )
            ],
            answers_basics={},
            answers_details={},
            feedback_summary=FeedbackSummary(
                overall_sentiment=0.8,
                headline="Good",
                is_detailed=True,
            ),
        )

        mock_session = AsyncMock()
        mock_chunk_repo = AsyncMock()
        mock_chunk_repo.create_batch = AsyncMock(return_value=[])
        mock_answer_repo = AsyncMock()
        mock_embedding_service = AsyncMock()

        await module._import_stage1(
            session=mock_session,
            result=result,
            chunk_repo=mock_chunk_repo,
            feedback_answer_repo=mock_answer_repo,
            embedding_service=mock_embedding_service,
            generate_embeddings=False,
            dry_run=False,
        )

        mock_answer_repo.delete_by_feedback_id.assert_called_once_with(1)
        mock_chunk_repo.create_batch.assert_called_once()

    @pytest.mark.asyncio
    async def test_dry_run_does_not_create(self):
        """Test that dry_run does not create chunks."""
        module = get_module()
        from app.llm.base import ChunkResult, FeedbackResult, FeedbackSummary

        result = FeedbackResult(
            feedback_id=1,
            chunks=[
                ChunkResult(
                    chunk_id="p1",
                    text="Great service",
                    sentiment=0.8,
                    topics=["service"],
                    chunk_type="praise",
                )
            ],
            answers_basics={},
            answers_details={},
            feedback_summary=FeedbackSummary(
                overall_sentiment=0.8,
                headline="Good",
                is_detailed=True,
            ),
        )

        mock_session = AsyncMock()
        mock_chunk_repo = AsyncMock()
        mock_answer_repo = AsyncMock()
        mock_embedding_service = AsyncMock()

        chunks_created = await module._import_stage1(
            session=mock_session,
            result=result,
            chunk_repo=mock_chunk_repo,
            feedback_answer_repo=mock_answer_repo,
            embedding_service=mock_embedding_service,
            generate_embeddings=False,
            dry_run=True,
        )

        assert chunks_created == 0
        mock_chunk_repo.create_batch.assert_not_called()


class TestImportStage2:
    """Tests for _import_stage2 function."""

    @pytest.mark.asyncio
    async def test_updates_answers_details(self):
        """Test that stage2 updates answers_details."""
        module = get_module()
        from app.llm.base import AnswerDetail, FeedbackResult, FeedbackSummary

        result = FeedbackResult(
            feedback_id=1,
            chunks=[],
            answers_basics={},
            answers_details={
                "praise": AnswerDetail(
                    chunk_type="praise",
                    headline="Great!",
                    sentiment=0.9,
                    is_detailed=True,
                    detailed_topics=["service"],
                )
            },
            feedback_summary=FeedbackSummary(
                overall_sentiment=0.9,
                headline="Overall good",
                is_detailed=True,
                main_topics=["service"],
            ),
        )

        mock_session = AsyncMock()
        mock_answer_repo = AsyncMock()
        mock_feedback_repo = AsyncMock()

        await module._import_stage2(
            session=mock_session,
            result=result,
            feedback_answer_repo=mock_answer_repo,
            feedback_repo=mock_feedback_repo,
            dry_run=False,
        )

        mock_answer_repo.update_by_feedback_and_type.assert_called_once()

    @pytest.mark.asyncio
    async def test_dry_run_does_not_update(self):
        """Test that dry_run does not update answers."""
        module = get_module()
        from app.llm.base import AnswerDetail, FeedbackResult, FeedbackSummary

        result = FeedbackResult(
            feedback_id=1,
            chunks=[],
            answers_basics={},
            answers_details={
                "praise": AnswerDetail(
                    chunk_type="praise",
                    headline="Great!",
                    sentiment=0.9,
                    is_detailed=True,
                )
            },
            feedback_summary=FeedbackSummary(
                overall_sentiment=0.9,
                headline="Good",
                is_detailed=True,
            ),
        )

        mock_session = AsyncMock()
        mock_answer_repo = AsyncMock()
        mock_feedback_repo = AsyncMock()

        await module._import_stage2(
            session=mock_session,
            result=result,
            feedback_answer_repo=mock_answer_repo,
            feedback_repo=mock_feedback_repo,
            dry_run=True,
        )

        mock_answer_repo.update_by_feedback_and_type.assert_not_called()


class TestMain:
    """Tests for main function."""

    @pytest.mark.asyncio
    async def test_main_with_valid_file(self, tmp_path, capsys):
        """Test main function with valid JSON file."""
        module = get_module()
        test_file = tmp_path / "test.json"
        data = {"feedbacks": []}
        test_file.write_text(json.dumps(data))

        with patch.object(
            sys,
            "argv",
            ["import_chunks.py", str(test_file), "--stage", "stage1", "--dry-run"],
        ):
            with patch(
                "tools.import.import_chunks.import_results",
                new_callable=AsyncMock,
                return_value={"chunks_created": 0, "feedbacks_updated": 0, "errors": 0},
            ):
                await module.main()

        output = capsys.readouterr().out
        assert "=== Импорт результатов LLM ===" in output

    @pytest.mark.asyncio
    async def test_main_missing_file(self, tmp_path, capsys):
        """Test main function with missing file."""
        module = get_module()
        test_file = tmp_path / "missing.json"

        with patch.object(sys, "argv", ["import_chunks.py", str(test_file), "--stage", "stage1"]):
            with pytest.raises(SystemExit):
                await module.main()

        output = capsys.readouterr().err
        assert "не найден" in output


class TestParseArgs:
    """Tests for parse_args function."""

    def test_db_host_option(self, tmp_path):
        """Test that --db-host option is accepted."""
        module = get_module()
        test_file = tmp_path / "test.json"
        test_file.write_text('{"feedbacks": []}')

        with patch.object(
            sys,
            "argv",
            ["import_chunks.py", str(test_file), "--db-host", "localhost"],
        ):
            args = module.parse_args()

        assert args.db_host == "localhost"
