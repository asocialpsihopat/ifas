"""
Тесты Celery tasks.

Тестируют бизнес-логику задач с мокированными зависимостями.
"""

from unittest.mock import MagicMock, patch

from tools.config import get_question_to_type_mapping


class TestParseCsvRow:
    """Тесты parse_csv_row."""

    def setup_method(self):
        """Получаем маппинг вопросов перед каждым тестом."""
        self.question_to_type = get_question_to_type_mapping()

    def test_parses_all_fields(self):
        """Тест: парсинг всех полей CSV."""
        from app.workers.tasks import parse_csv_row

        row = {
            "Сколько вам лет?": "18—24",
            "В какой сфере вы работаете?": "IT",
            "Какая у вас позиция?": "Разработчик",
            "Что такое «Бессонница» для вас?": "Свобода",
            "Что на «Бессоннице—2025» было сделано особенно круто? Кому хотелось бы сказать спасибо?": "Атмосфера",
            "Что на «Бессоннице—2025» вам категорически не понравилось? Что хотелось бы улучшить?": "Туалеты",
            "Есть ли у вас новые идеи для фестиваля на следующий год?": "Больше музыки",
            "Есть ли у вас понимание, как именно можно решить обозначенные вами проблемы или претворить в жизнь новую идею?": "Улучшить инфраструктуру",
        }

        answers, metadata, answered_at, first_time, willing_to_help = parse_csv_row(
            row, self.question_to_type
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

        row = {
            "Отметка времени": "invalid-date",
            "Сколько вам лет?": "25—34",
            "В какой сфере вы работаете?": "Маркетинг",
            "Какая у вас позиция?": "Менеджер",
            "Вы были первый раз на «Бессоннице»?": "",
            "Готовы ли вы лично помочь нам решить какую-либо из обозначенных вами проблем или претворить в жизнь идею?": "",
            "Что такое «Бессонница» для вас?": "Друзья",
        }

        question_to_type = self.question_to_type

        answers, metadata, answered_at, first_time, willing_to_help = parse_csv_row(
            row, question_to_type
        )

        assert answered_at is None
        assert first_time is None
        assert willing_to_help is None

    def test_parses_first_time_yes(self):
        """Тест: парсинг first_time=yes."""
        from app.workers.tasks import parse_csv_row

        row = {
            "Сколько вам лет?": "25—34",
            "В какой сфере вы работаете?": "",
            "Какая у вас позиция?": "",
            "Вы были первый раз на «Бессоннице»?": "Да",
            "Готовы ли вы лично помочь нам решить какую-либо из обозначенных вами проблем или претворить в жизнь идею?": "",
            "Что такое «Бессонница» для вас?": "Вайб",
        }

        answers, metadata, answered_at, first_time, willing_to_help = parse_csv_row(
            row, self.question_to_type
        )

        assert first_time is True

    def test_parses_first_time_no(self):
        """Тест: парсинг first_time=no."""
        from app.workers.tasks import parse_csv_row

        row = {
            "Сколько вам лет?": "35—44",
            "В какой сфере вы работаете?": "",
            "Какая у вас позиция?": "",
            "Вы были первый раз на «Бессоннице»?": "Нет",
            "Готовы ли вы лично помочь нам решить какую-либо из обозначенных вами проблем или претворить в жизнь идею?": "",
            "Что такое «Бессонница» для вас?": "Отдых",
        }

        answers, metadata, answered_at, first_time, willing_to_help = parse_csv_row(
            row, self.question_to_type
        )

        assert first_time is False

    def test_parses_case_insensitive_first_time(self):
        """Тест: регистронезависимость first_time."""
        from app.workers.tasks import parse_csv_row

        row = {
            "Сколько вам лет?": "45—54",
            "В какой сфере вы работаете?": "",
            "Какая у вас позиция?": "",
            "Вы были первый раз на «Бессоннице»?": "ДА",
            "Готовы ли вы лично помочь нам решить какую-либо из обозначенных вами проблем или претворить в жизнь идею?": "",
            "Что такое «Бессонница» для вас?": "Свобода",
        }

        answers, metadata, answered_at, first_time, willing_to_help = parse_csv_row(
            row, self.question_to_type
        )

        assert first_time is True
