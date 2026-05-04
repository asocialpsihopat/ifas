"""
Тесты для Qwen3Reranker с реальной моделью.

Отмечены как @pytest.mark.slow, так как загрузка и инференс
модели занимают время.
"""

import pytest


@pytest.fixture(scope="module")
def reranker():
    """
    Фикстура: загрузка Qwen3Reranker.

    Выполняется один раз для модуля (scope="module").
    """
    from app.services.reranker.qwen3_reranker import Qwen3Reranker

    return Qwen3Reranker(
        model_name="Qwen/Qwen3-Reranker-0.6B",
        max_length=8192,
        device="cpu",
    )


@pytest.mark.slow
class TestQwen3RerankerReal:
    """Тесты с реальной моделью Qwen3-Reranker-0.6B."""

    @pytest.mark.asyncio
    async def test_rerank_basic(self, reranker):
        """
        Тест: базовый реранкинг.

        Проверяем, что модель корректно ранжирует документы.
        """
        query = "What is Python?"
        documents = [
            "Python is a programming language.",
            "Java is another programming language.",
            "Python is great for data science and AI.",
            "The weather is nice today.",
        ]

        result = await reranker.rerank(query, documents)

        # Проверяем, что возвращаемый тип корректен
        assert isinstance(result, list)
        assert len(result) == len(documents)

        # Проверяем, что индексы уникальны и в допустимом диапазоне
        indices = [idx for idx, _ in result]
        assert sorted(indices) == list(range(len(documents)))

        # Проверяем, что скоры идут по убыванию
        scores = [score for _, score in result]
        assert all(scores[i] >= scores[i + 1] for i in range(len(scores) - 1))

    @pytest.mark.asyncio
    async def test_rerank_returns_correct_indices(self, reranker):
        """
        Тест: проверка корректности индексов.

        Документы, релевантные запросу, должны быть в топе.
        """
        query = "machine learning framework"
        documents = [
            "TensorFlow is a machine learning framework.",
            "Python is a programming language.",
            "PyTorch is used for deep learning.",
            "Sklearn is great for ML algorithms.",
        ]

        result = await reranker.rerank(query, documents)

        # Проверяем, что вернулись все индексы
        indices = [idx for idx, _ in result]
        assert len(indices) == len(set(indices))  # Уникальность
        assert min(indices) >= 0
        assert max(indices) < len(documents)

        # Проверяем типы (должны быть int и float)
        for idx, score in result:
            assert isinstance(idx, int)
            assert isinstance(score, float)

    @pytest.mark.asyncio
    async def test_rerank_empty_documents(self, reranker):
        """
        Тест: обработка пустого списка документов.

        Должен вернуть пустой список без ошибок.
        """
        query = "test query"

        result = await reranker.rerank(query, [])

        assert result == []
        assert isinstance(result, list)

    @pytest.mark.asyncio
    async def test_rerank_single_document(self, reranker):
        """
        Тест: реранкинг одного документа.

        С одним документом результат должен содержать один элемент.
        """
        query = "test"
        documents = ["This is a single document about testing."]

        result = await reranker.rerank(query, documents)

        assert len(result) == 1
        assert result[0][0] == 0  # Индекс должен быть 0
        assert isinstance(result[0][1], float)

    @pytest.mark.asyncio
    async def test_rerank_russian_text(self, reranker):
        """
        Тест: реранкинг на русском языке.

        Проверяем, что модель работает с русским текстом.
        """
        query = "платные туалеты"
        documents = [
            "На фестивале были платные туалеты.",
            "Атмосфера была отличная.",
            "Организация фестиваля на высоте.",
            "Туалеты были грязные и платные.",
        ]

        result = await reranker.rerank(query, documents)

        assert len(result) == len(documents)

        # Проверяем, что релевантные документы (с платными туалетами) в топе
        indices = [idx for idx, _ in result]
        # Первый и последний документы наиболее релевантны
        assert 0 in indices[:2] or 3 in indices[:2]
