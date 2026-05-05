"""
Тесты Celery tasks.

Тестируют бизнес-логику задач с мокированными зависимостями.
"""

from unittest.mock import MagicMock, patch

from tools.config import get_question_mapping


class TestParseCsvRow:
    """Тесты parse_csv_row."""

    def setup_method(self):
        """Получаем маппинг вопросов перед каждым тестом."""
        self.question_to_type = get_question_mapping()
        # Берём реальные тексты вопросов
        self.vibe_question = None
        self.praise_question = None
        self.problem_question = None
        self.solution_question = None
        self.proposal_question = None
        
        questions = get_question_mapping()
        for q_text, q_type in questions.items():
            if q_type == "vibe":
                self.vibe_question = q_text
            elif q_type == "praise":
                self.praise_question = q_text
            elif q_type == "problem":
                self.problem_question = q_text
            elif q_type == "solution":
                self.solution_question = q_text
            elif q_type == "proposal":
                self.proposal_question = q_text

    def test_parses_all_fields(self):
        """Тест: парсинг всех полей CSV."""
        from app.workers.tasks import parse_csv_row

        row = {
            "Сколько вам лет?": "18—24",
            "В какой сфере вы работаете?": "IT",
            "Какая у вас позиция?": "Разработчик",
            self.vibe_question: "Свобода",
            self.praise_question: "Атмосфера",
            self.problem_question: "Туалеты",
            self.proposal_question: "Больше музыки",
            self.solution_question: "Улучшить инфраструктуру",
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
            self.vibe_question: "Друзья",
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
            self.vibe_question: "Вайб",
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
            self.vibe_question: "Отдых",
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
            self.vibe_question: "Свобода",
        }

        answers, metadata, answered_at, first_time, willing_to_help = parse_csv_row(
            row, self.question_to_type
        )

        assert first_time is True


class TestChunking:
    """Тесты чанкинга."""

    def setup_method(self):
        """Получаем маппинг вопросов."""
        self.question_to_type = get_question_mapping()
        questions = get_question_mapping()
        for q_text, q_type in questions.items():
            if q_type == "vibe":
                self.vibe_question = q_text
            elif q_type == "praise":
                self.praise_question = q_text
            elif q_type == "problem":
                self.problem_question = q_text

    def test_chunking_single_answer(self):
        """Тест: чанкинг одного ответа."""
        from app.workers.tasks import chunk_feedback_answers

        answers = {
            "vibe": "Свобода",
        }
        answers_basics = {
            "vibe": {"char_count": 7, "word_count": 1},
        }

        result = chunk_feedback_answers(1, answers, answers_basics)

        assert len(result) >= 1
        assert result[0].text == "Свобода"
        assert result[0].question_type == "vibe"

    def test_chunking_multiple_answers(self):
        """Тест: чанкинг нескольких ответов."""
        from app.workers.tasks import chunk_feedback_answers

        answers = {
            "vibe": "Свобода",
            "praise": "Отличная организация",
            "problem": "Долгие очереди",
        }
        answers_basics = {
            "vibe": {"char_count": 7, "word_count": 1},
            "praise": {"char_count": 21, "word_count": 2},
            "problem": {"char_count": 17, "word_count": 2},
        }

        result = chunk_feedback_answers(1, answers, answers_basics)

        assert len(result) == 3
        assert result[0].question_type == "vibe"
        assert result[1].question_type == "praise"
        assert result[2].question_type == "problem"

    def test_chunking_question_type(self):
        """Тест: правильный question_type в чанках."""
        from app.workers.tasks import chunk_feedback_answers

        answers = {
            "vibe": "Свобода и творчество",
        }
        answers_basics = {
            "vibe": {"char_count": 23, "word_count": 3},
        }

        result = chunk_feedback_answers(1, answers, answers_basics)

        assert result[0].question_type == "vibe"
        assert self.vibe_question in result[0].text


class TestChunkingIntegration:
    """Интеграционные тесты чанкинга."""

    def setup_method(self):
        """Получаем маппинг вопросов."""
        self.question_to_type = get_question_mapping()
        questions = get_question_mapping()
        for q_text, q_type in questions.items():
            if q_type == "vibe":
                self.vibe_question = q_text

    def test_chunking_with_mock_tokenizer(self):
        """Тест чанкинга с моком токенизатора."""
        from unittest.mock import MagicMock, patch

        from app.workers.tasks import chunk_feedback_answers

        with patch("app.workers.tasks.tiktoken.get_encoding") as mock_get_encoding:
            mock_encoder = MagicMock()
            mock_encoder.encode.return_value = list(range(50))
            mock_get_encoding.return_value = mock_encoder

            answers = {
                "vibe": "Свобода и творчество",
            }
            answers_basics = {
                "vibe": {"char_count": 23, "word_count": 3},
            }

            result = chunk_feedback_answers(1, answers, answers_basics)

            assert len(result) >= 1
            assert result[0].feedback_id == 1
            assert result[0].question_type == "vibe"
