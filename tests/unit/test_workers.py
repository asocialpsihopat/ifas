from unittest.mock import patch


class TestCeleryTasks:
    def test_get_csv_questions_mapping(self):
        from app.core.config import AppSettings
        from app.workers.tasks import get_csv_questions_mapping

        csv_config = {
            "questions": {
                "vibe": "Что такое «Бессонница» для вас?",
                "praise": "Что на «Бессоннице—2025» было сделано особенно круто? Кому хотелось бы сказать спасибо?",
                "problem": "Что на «Бессоннице—2025» вам категорически не понравилось?",
                "solution": "Есть ли у вас понимание, как именно можно решить?",
                "proposal": "Есть ли у вас новые идеи для фестиваля?",
            }
        }

        mock_app_settings = AppSettings.__new__(AppSettings)
        mock_app_settings._data = {"csv": csv_config}

        with patch("app.workers.tasks.get_app_settings", return_value=mock_app_settings):
            mapping = get_csv_questions_mapping()

            assert "Что такое «Бессонница» для вас?" in mapping
            assert (
                "Что на «Бессоннице—2025» было сделано особенно круто? Кому хотелось бы сказать спасибо?"
                in mapping
            )
            assert mapping["Что такое «Бессонница» для вас?"] == "vibe"
            assert (
                mapping[
                    "Что на «Бессоннице—2025» было сделано особенно круто? Кому хотелось бы сказать спасибо?"
                ]
                == "praise"
            )

    def test_get_csv_questions_mapping_all_types(self):
        """Тест всех типов вопросов в маппинге."""
        from app.core.config import AppSettings
        from app.workers.tasks import get_csv_questions_mapping

        csv_config = {
            "questions": {
                "vibe": "Что такое «Бессонница» для вас?",
                "praise": "Что на «Бессоннице—2025» было сделано особенно круто?",
                "problem": "Что на «Бессоннице—2025» вам категорически не понравилось?",
                "solution": "Есть ли у вас понимание, как именно можно решить?",
                "proposal": "Есть ли у вас новые идеи для фестиваля?",
            }
        }

        mock_app_settings = AppSettings.__new__(AppSettings)
        mock_app_settings._data = {"csv": csv_config}

        with patch("app.workers.tasks.get_app_settings", return_value=mock_app_settings):
            mapping = get_csv_questions_mapping()

            assert "vibe" in mapping.values()
            assert "praise" in mapping.values()
            assert "problem" in mapping.values()
            assert "proposal" in mapping.values()
            assert "solution" in mapping.values()

    def test_get_current_year_july(self):
        from datetime import datetime

        from app.workers.tasks import get_current_year

        with patch("app.workers.tasks.datetime") as mock_datetime:
            mock_datetime.now.return_value = datetime(2025, 7, 15)
            year = get_current_year()

            assert year == 2025

    def test_get_current_year_january(self):
        from datetime import datetime

        from app.workers.tasks import get_current_year

        with patch("app.workers.tasks.datetime") as mock_datetime:
            mock_datetime.now.return_value = datetime(2025, 1, 15)
            year = get_current_year()

            assert year == 2024

    def test_get_current_year_june(self):
        from datetime import datetime

        from app.workers.tasks import get_current_year

        with patch("app.workers.tasks.datetime") as mock_datetime:
            mock_datetime.now.return_value = datetime(2025, 6, 30)
            year = get_current_year()

            assert year == 2024

    def test_get_current_year_july_boundary(self):
        from datetime import datetime

        from app.workers.tasks import get_current_year

        with patch("app.workers.tasks.datetime") as mock_datetime:
            mock_datetime.now.return_value = datetime(2025, 7, 1)
            year = get_current_year()

            assert year == 2025

    def test_get_current_year_december(self):
        """Тест для декабря - должен возвращать текущий год."""
        from datetime import datetime

        from app.workers.tasks import get_current_year

        with patch("app.workers.tasks.datetime") as mock_datetime:
            mock_datetime.now.return_value = datetime(2025, 12, 15)
            year = get_current_year()

            assert year == 2025

    def test_get_current_year_may(self):
        """Тест для мая - должен возвращать предыдущий год."""
        from datetime import datetime

        from app.workers.tasks import get_current_year

        with patch("app.workers.tasks.datetime") as mock_datetime:
            mock_datetime.now.return_value = datetime(2025, 5, 15)
            year = get_current_year()

            assert year == 2024


class TestParseCSVRow:
    """Tests for parse_csv_row function."""

    def test_parse_csv_row_full(self):
        """Тест полного разбора строки CSV с нормализацией ключей."""
        from app.workers.tasks import parse_csv_row

        row = {
            "Отметка времени": "01/15/2025 14:30:00",
            "Сколько вам лет?": "18-24",
            "В какой сфере вы работаете?": "IT",
            "Какая у вас позиция?": "Developer",
            "Вы были первый раз на «Бессоннице»?": "Да",
            "Готовы ли вы лично помочь нам решить какую-либо из обозначенных вами проблем или претворить в жизнь идею?": "Нет",
            "Что такое «Бессонница» для вас?": "Это было круто!",
            "Что на «Бессоннице—2025» было сделано особенно круто? Кому хотелось бы сказать спасибо?": "Все понравилось",
        }

        result = parse_csv_row(row)

        assert result["age"] == "18-24"
        assert result["job_field"] == "IT"
        assert result["position"] == "Developer"
        assert result["first_time"] is True
        assert result["willing_to_help"] is False
        assert result["interview_date"] is not None
        # Проверяем нормализацию ключей - текст вопроса -> тип (singular)
        assert "vibe" in result["answers"]
        assert result["answers"]["vibe"] == "Это было круто!"
        assert "praise" in result["answers"]
        assert result["answers"]["praise"] == "Все понравилось"

    def test_parse_csv_row_minimal(self):
        """Тест минимального набора полей."""
        from app.workers.tasks import parse_csv_row

        row = {
            "Что такое «Бессонница» для вас?": "Test answer",
        }

        result = parse_csv_row(row)

        assert result["age"] is None
        assert result["job_field"] is None
        assert result["position"] is None
        assert result["first_time"] is None
        assert result["willing_to_help"] is None
        assert result["interview_date"] is None
        assert result["answers"]["vibe"] == "Test answer"

    def test_parse_csv_row_invalid_timestamp(self):
        """Тест с некорректной датой."""
        from app.workers.tasks import parse_csv_row

        row = {
            "Отметка времени": "invalid-date",
            "Сколько вам лет?": "25-34",
        }

        result = parse_csv_row(row)

        assert result["interview_date"] is None
        assert result["age"] == "25-34"

    def test_parse_csv_row_no_timestamp(self):
        """Тест без даты."""
        from app.workers.tasks import parse_csv_row

        row = {"Сколько вам лет?": "35-44"}

        result = parse_csv_row(row)

        assert result["interview_date"] is None
        assert result["age"] == "35-44"

    def test_parse_csv_row_first_time_no(self):
        """Тест с 'Нет' в поле first_time."""
        from app.workers.tasks import parse_csv_row

        row = {"Вы были первый раз на «Бессоннице»?": "Нет"}

        result = parse_csv_row(row)

        assert result["first_time"] is False

    def test_parse_csv_row_willing_yes(self):
        """Тест с 'Да' в поле willing_to_help."""
        from app.workers.tasks import parse_csv_row

        row = {
            "Готовы ли вы лично помочь нам решить какую-либо из обозначенных вами проблем или претворить в жизнь идею?": "Да"
        }

        result = parse_csv_row(row)

        assert result["willing_to_help"] is True


class TestCeleryApp:
    def test_celery_app_config(self):
        from app.workers.celery import celery_app

        assert celery_app.conf.task_serializer == "json"
        assert celery_app.conf.accept_content == ["json"]
        assert celery_app.conf.result_serializer == "json"
        assert celery_app.conf.timezone == "UTC"
        assert celery_app.conf.worker_prefetch_multiplier == 4
        assert celery_app.conf.worker_concurrency == 4

    def test_celery_app_include(self):
        """Тест включения модуля задач."""
        from app.workers.celery import celery_app

        assert "app.workers.tasks" in celery_app.conf.include


class TestProcessCSVUpload:
    """Тесты для задачи process_csv_upload."""

    def test_process_csv_upload_callable(self):
        """Тест что функция process_csv_upload импортируется и вызывается."""
        from app.workers.tasks import process_csv_upload

        assert callable(process_csv_upload)

    def test_process_csv_upload_function_signature(self):
        """Тест сигнатуры функции process_csv_upload."""
        import inspect

        from app.workers.tasks import process_csv_upload

        sig = inspect.signature(process_csv_upload)
        params = list(sig.parameters.keys())

        assert "file_content" in params
        assert "year" in params
        assert "delimiter" in params


class TestProcessFeedbackChunking:
    """Тесты для задачи process_feedback_chunking."""

    def test_process_feedback_chunking_callable(self):
        """Тест что функция process_feedback_chunking импортируется и вызывается."""
        from app.workers.tasks import process_feedback_chunking

        assert callable(process_feedback_chunking)

    def test_process_feedback_chunking_function_signature(self):
        """Тест сигнатуры функции process_feedback_chunking."""
        import inspect

        from app.workers.tasks import process_feedback_chunking

        sig = inspect.signature(process_feedback_chunking)
        params = list(sig.parameters.keys())

        assert "feedback_id" in params


class TestGenerateEmbeddingsBatch:
    """Тесты для задачи generate_embeddings_batch."""

    def test_generate_embeddings_batch_callable(self):
        """Тест что функция generate_embeddings_batch импортируется и вызывается."""
        from app.workers.tasks import generate_embeddings_batch

        assert callable(generate_embeddings_batch)

    def test_generate_embeddings_batch_function_signature(self):
        """Тест сигнатуры функции generate_embeddings_batch."""
        import inspect

        from app.workers.tasks import generate_embeddings_batch

        sig = inspect.signature(generate_embeddings_batch)
        params = list(sig.parameters.keys())

        assert "chunk_ids" in params
