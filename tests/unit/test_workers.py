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


class TestCeleryApp:
    def test_celery_app_config(self):
        from app.workers.celery import celery_app

        assert celery_app.conf.task_serializer == "json"
        assert celery_app.conf.accept_content == ["json"]
        assert celery_app.conf.result_serializer == "json"
        assert celery_app.conf.timezone == "UTC"
        # Значения берутся из конфига при старте, проверяем что они установлены
        assert celery_app.conf.worker_prefetch_multiplier is not None
        assert celery_app.conf.worker_concurrency is not None

    def test_celery_app_include(self):
        """Тест включения модуля задач."""
        from app.workers.celery import celery_app

        assert "app.workers.tasks" in celery_app.conf.include


class TestProcessCSVUpload:
    """Тесты для задачи process_csv_upload."""

    def test_process_csv_upload_is_celery_task(self):
        """Тест что process_csv_upload зарегистрирована как Celery task."""
        from app.workers.celery import celery_app
        from app.workers.tasks import process_csv_upload

        assert process_csv_upload.name in celery_app.tasks

    def test_process_csv_upload_has_retry_config(self):
        """Тест что task настроен с max_retries."""
        from app.workers.tasks import process_csv_upload

        assert process_csv_upload.max_retries == 3


class TestProcessFeedbackChunking:
    """Тесты для задачи process_feedback_chunking."""

    def test_process_feedback_chunking_is_celery_task(self):
        """Тест что process_feedback_chunking зарегистрирована как Celery task."""
        from app.workers.celery import celery_app
        from app.workers.tasks import process_feedback_chunking

        assert process_feedback_chunking.name in celery_app.tasks

    def test_process_feedback_chunking_has_retry_config(self):
        """Тест что task настроен с max_retries."""
        from app.workers.tasks import process_feedback_chunking

        assert process_feedback_chunking.max_retries == 3


class TestGenerateEmbeddingsBatch:
    """Тесты для задачи generate_embeddings_batch."""

    def test_generate_embeddings_batch_is_celery_task(self):
        """Тест что generate_embeddings_batch зарегистрирована как Celery task."""
        from app.workers.celery import celery_app
        from app.workers.tasks import generate_embeddings_batch

        assert generate_embeddings_batch.name in celery_app.tasks

    def test_generate_embeddings_batch_has_retry_config(self):
        """Тест что task настроен с max_retries."""
        from app.workers.tasks import generate_embeddings_batch

        assert generate_embeddings_batch.max_retries == 3
