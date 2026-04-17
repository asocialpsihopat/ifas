"""
Тесты Celery tasks.

Тестируют бизнес-логику задач с мокированными зависимостями.
"""

from unittest.mock import MagicMock, patch


class TestParseCsvRow:
    """Тесты parse_csv_row."""

    def test_parses_all_fields(self):
        """Тест: парсинг всех полей CSV."""
        from app.workers.tasks import parse_csv_row

        question_to_type = {
            "Что такое «Бессонница» для вас?": "vibe",
            "Что вам понравилось больше всего?": "praise",
            "Что можно улучшить?": "problem",
            "Ваши предложения на будущее": "proposal",
            "Как вы узнали о фестивале?": "solution",
        }

        row = {
            "Сколько вам лет?": "18—24",
            "В какой сфере вы работаете?": "IT",
            "Какая у вас позиция?": "Разработчик",
            "Что такое «Бессонница» для вас?": "Свобода",
            "Что вам понравилось больше всего?": "Атмосфера",
            "Что можно улучшить?": "Туалеты",
            "Ваши предложения на будущее": "Больше музыки",
            "Как вы узнали о фестивале?": "Друзья",
        }

        answers, metadata, answered_at, first_time, willing_to_help = parse_csv_row(
            row, question_to_type
        )

        assert metadata["age"] == "18—24"
        assert metadata["occupation"] == "IT"
        assert metadata["position"] == "Разработчик"
        assert answers["vibe"] == "Свобода"
        assert answers["praise"] == "Атмосфера"
        assert answers["problem"] == "Туалеты"
        assert answers["proposal"] == "Больше музыки"

    def test_handles_malformed_timestamp(self):
        """Тест: некорректная дата обрабатывается gracefully."""
        from app.workers.tasks import parse_csv_row

        question_to_type = {
            "Что такое «Бессонница» для вас?": "vibe",
        }

        row = {
            "Отметка времени": "invalid-date",
            "Сколько вам лет?": "25—34",
            "В какой сфере вы работаете?": "Маркетинг",
            "Какая у вас позиция?": "Менеджер",
            "Что такое «Бессонница» для вас?": "Друзья",
        }

        answers, metadata, answered_at, _, _ = parse_csv_row(row, question_to_type)

        assert answered_at is None
        assert metadata["age"] == "25—34"
        assert answers["vibe"] == "Друзья"

    def test_parses_first_time_yes(self):
        """Тест: first_time = 'да' преобразуется в True."""
        from app.workers.tasks import parse_csv_row

        row = {
            "Сколько вам лет?": "18—24",
            "В какой сфере вы работаете?": "IT",
            "Какая у вас позиция?": "Разработчик",
            "Что такое «Бессонница» для вас?": "Вайб",
            "Вы были первый раз на «Бессоннице»?": "Да",
        }

        _, metadata, _, first_time, _ = parse_csv_row(
            row, {"Что такое «Бессонница» для вас?": "vibe"}
        )

        assert first_time is True

    def test_parses_first_time_no(self):
        """Тест: first_time = 'нет' преобразуется в False."""
        from app.workers.tasks import parse_csv_row

        row = {
            "Сколько вам лет?": "18—24",
            "В какой сфере вы работаете?": "IT",
            "Какая у вас позиция?": "Разработчик",
            "Что такое «Бессонница» для вас?": "Вайб",
            "Вы были первый раз на «Бессоннице»?": "Нет",
        }

        _, metadata, _, first_time, _ = parse_csv_row(
            row, {"Что такое «Бессонница» для вас?": "vibe"}
        )

        assert first_time is False

    def test_parses_first_time_empty(self):
        """Тест: first_time пустой -> None."""
        from app.workers.tasks import parse_csv_row

        row = {
            "Сколько вам лет?": "18—24",
            "В какой сфере вы работаете?": "IT",
            "Какая у вас позиция?": "Разработчик",
            "Что такое «Бессонница» для вас?": "Вайб",
            "Вы были первый раз на «Бессоннице»?": "",
        }

        _, metadata, _, first_time, _ = parse_csv_row(
            row, {"Что такое «Бессонница» для вас?": "vibe"}
        )

        assert first_time is None

    def test_parses_willing_to_help_yes(self):
        """Тест: willing_to_help = 'да' преобразуется в True."""
        from app.workers.tasks import parse_csv_row

        row = {
            "Сколько вам лет?": "18—24",
            "В какой сфере вы работаете?": "IT",
            "Какая у вас позиция?": "Разработчик",
            "Что такое «Бессонница» для вас?": "Вайб",
            "Готовы ли вы лично помочь нам решить какую-либо из обозначенных вами проблем или претворить в жизнь идею?": "Да",
        }

        question_type = "Что такое «Бессонница» для вас?"
        willing_key = "Готовы ли вы лично помочь нам решить какую-либо из обозначенных вами проблем или претворить в жизнь идею?"

        _, _, _, _, willing_to_help = parse_csv_row(
            row, {question_type: "vibe", willing_key: "willing_to_help"}
        )

        assert willing_to_help is True

    def test_handles_missing_optional_fields(self):
        """Тест: отсутствующие опциональные поля не вызывают ошибку."""
        from app.workers.tasks import parse_csv_row

        row = {
            "Что такое «Бессонница» для вас?": "Вайб",
        }

        answers, metadata, answered_at, first_time, willing_to_help = parse_csv_row(
            row, {"Что такое «Бессонница» для вас?": "vibe"}
        )

        assert answers == {"vibe": "Вайб"}
        assert metadata["age"] is None
        assert metadata["occupation"] is None
        assert metadata["position"] is None
        assert answered_at is None
        assert first_time is None
        assert willing_to_help is None


class TestFlushBatchBuffers:
    """Тесты flush_batch_buffers."""

    def test_empty_buffers(self):
        """Тест: пустые буферы возвращают 0."""
        from app.workers.tasks import flush_batch_buffers

        mock_accumulator = MagicMock()
        mock_accumulator.get_timed_out_buffers = MagicMock(return_value=[])

        with patch(
            "app.services.batch_accumulator.BatchAccumulator", return_value=mock_accumulator
        ):
            result = flush_batch_buffers.run()

        assert result["flushed_batches"] == 0
        assert result["total_feedbacks"] == 0

    def test_flushes_buffers(self):
        """Тест: flush отправляет задачи."""
        from app.workers.tasks import flush_batch_buffers

        mock_accumulator = MagicMock()
        mock_accumulator.get_timed_out_buffers = MagicMock(
            return_value=[("key1", [1, 2]), ("key2", [3])]
        )
        mock_accumulator._redis = MagicMock()

        with (
            patch("app.services.batch_accumulator.BatchAccumulator", return_value=mock_accumulator),
            patch("app.workers.tasks.process_feedbacks_batch") as mock_task,
        ):
            mock_task.delay = MagicMock()
            result = flush_batch_buffers.run()

        assert result["flushed_batches"] == 2
        assert result["total_feedbacks"] == 3
        assert mock_task.delay.call_count == 2
