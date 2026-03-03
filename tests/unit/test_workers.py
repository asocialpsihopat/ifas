import pytest
from unittest.mock import AsyncMock, MagicMock, patch


class TestCeleryTasks:
    def test_get_csv_questions_mapping(self):
        from app.workers.tasks import get_csv_questions_mapping
        
        mapping = get_csv_questions_mapping()
        
        assert "Что такое «Бессонница» для вас?" in mapping
        assert "Что на «Бессоннице—2025» было сделано особенно круто? Кому хотелось бы сказать спасибо?" in mapping
        assert mapping["Что такое «Бессонница» для вас?"] == "philosophy"
        assert mapping["Что на «Бессоннице—2025» было сделано особенно круто? Кому хотелось бы сказать спасибо?"] == "praise"

    def test_get_current_year_july(self):
        from datetime import datetime
        from app.workers.tasks import get_current_year
        
        with patch('app.workers.tasks.datetime') as mock_datetime:
            mock_datetime.now.return_value = datetime(2025, 7, 15)
            year = get_current_year()
            
            assert year == 2025

    def test_get_current_year_january(self):
        from datetime import datetime
        from app.workers.tasks import get_current_year
        
        with patch('app.workers.tasks.datetime') as mock_datetime:
            mock_datetime.now.return_value = datetime(2025, 1, 15)
            year = get_current_year()
            
            assert year == 2024

    def test_get_current_year_june(self):
        from datetime import datetime
        from app.workers.tasks import get_current_year
        
        with patch('app.workers.tasks.datetime') as mock_datetime:
            mock_datetime.now.return_value = datetime(2025, 6, 30)
            year = get_current_year()
            
            assert year == 2024

    def test_get_current_year_july_boundary(self):
        from datetime import datetime
        from app.workers.tasks import get_current_year
        
        with patch('app.workers.tasks.datetime') as mock_datetime:
            mock_datetime.now.return_value = datetime(2025, 7, 1)
            year = get_current_year()
            
            assert year == 2025


class TestCeleryApp:
    def test_celery_app_config(self):
        from app.workers.celery import celery_app
        
        assert celery_app.conf.task_serializer == "json"
        assert celery_app.conf.accept_content == ["json"]
        assert celery_app.conf.result_serializer == "json"
        assert celery_app.conf.timezone == "UTC"
        assert celery_app.conf.worker_prefetch_multiplier == 4
        assert celery_app.conf.worker_concurrency == 4
