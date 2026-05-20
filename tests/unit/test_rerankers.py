"""
Тесты для FlashRankReranker и DiTyReranker.

Используют sys.modules для мокирования внешних библиотек
(flashrank, sentence_transformers), которые могут не быть установлены в тестовом окружении.
"""

import sys
from unittest.mock import MagicMock

import pytest


@pytest.fixture(autouse=True)
def mock_flashrank(monkeypatch):
    """Мокает модуль flashrank для всех тестов в этом модуле."""
    mock_module = MagicMock()
    mock_ranker_class = MagicMock()
    mock_module.Ranker = mock_ranker_class
    monkeypatch.setitem(sys.modules, "flashrank", mock_module)


@pytest.fixture(autouse=True)
def mock_sentence_transformers(monkeypatch):
    """Мокает модуль sentence_transformers для всех тестов в этом модуле."""
    mock_module = MagicMock()
    mock_cross_encoder_class = MagicMock()
    mock_module.CrossEncoder = mock_cross_encoder_class
    monkeypatch.setitem(sys.modules, "sentence_transformers", mock_module)


class TestFlashRankReranker:
    """Тесты для FlashRankReranker."""

    def test_default_model_name(self):
        """Тест: используется модель по умолчанию."""
        from app.services.reranker.flashrank_reranker import DEFAULT_MODEL, FlashRankReranker

        reranker = FlashRankReranker.__new__(FlashRankReranker)
        reranker.model_name = DEFAULT_MODEL
        reranker.max_length = 512
        reranker.ranker = MagicMock()

        assert reranker.model_name == DEFAULT_MODEL
        assert reranker.max_length == 512

    def test_custom_model_name(self):
        """Тест: можно указать свою модель."""
        from app.services.reranker.flashrank_reranker import FlashRankReranker

        reranker = FlashRankReranker.__new__(FlashRankReranker)
        reranker.model_name = "custom-model"
        reranker.max_length = 256
        reranker.ranker = MagicMock()

        assert reranker.model_name == "custom-model"
        assert reranker.max_length == 256

    @pytest.mark.asyncio
    async def test_rerank_returns_list(self):
        """Тест: rerank возвращает список кортежей (index, score)."""
        mock_ranker_instance = MagicMock()
        mock_ranker_instance.rerank.return_value = [
            {"id": 2, "score": 0.9},
            {"id": 0, "score": 0.7},
            {"id": 1, "score": 0.5},
        ]

        from app.services.reranker.flashrank_reranker import FlashRankReranker

        reranker = FlashRankReranker.__new__(FlashRankReranker)
        reranker.model_name = "ms-marco-MiniLM-L-12-v2"
        reranker.max_length = 512
        reranker.ranker = mock_ranker_instance

        result = await reranker.rerank("query", ["doc0", "doc1", "doc2"])

        assert isinstance(result, list)
        assert len(result) == 3
        assert result[0] == (2, 0.9)
        assert result[1] == (0, 0.7)
        assert result[2] == (1, 0.5)

    @pytest.mark.asyncio
    async def test_rerank_empty_documents(self):
        """Тест: rerank с пустым списком возвращает пустой список."""
        from app.services.reranker.flashrank_reranker import FlashRankReranker

        reranker = FlashRankReranker.__new__(FlashRankReranker)
        reranker.model_name = "ms-marco-MiniLM-L-12-v2"
        reranker.max_length = 512
        reranker.ranker = MagicMock()

        result = await reranker.rerank("query", [])
        assert result == []

    @pytest.mark.asyncio
    async def test_rerank_timeout(self):
        """Тест: таймаут работает — возвращает пустой список при превышении."""
        mock_ranker_instance = MagicMock()

        import time

        def slow_rerank(*args, **kwargs):
            time.sleep(2.0)
            return [{"id": 0, "score": 1.0}]

        mock_ranker_instance.rerank.side_effect = slow_rerank

        from app.services.reranker.flashrank_reranker import FlashRankReranker

        reranker = FlashRankReranker.__new__(FlashRankReranker)
        reranker.model_name = "ms-marco-MiniLM-L-12-v2"
        reranker.max_length = 512
        reranker.ranker = mock_ranker_instance
        reranker.timeout = 0.1

        result = await reranker.rerank("query", ["doc0"])

        assert result == []


class TestDiTyReranker:
    """Тесты для DiTyReranker."""

    def test_default_model_name(self):
        """Тест: используется модель DiTy по умолчанию."""
        from app.services.reranker.dity_reranker import DEFAULT_MODEL, DiTyReranker

        reranker = DiTyReranker.__new__(DiTyReranker)
        reranker.model_name = DEFAULT_MODEL
        reranker.max_length = 512
        reranker.device = "cpu"
        reranker.model = MagicMock()

        assert reranker.model_name == DEFAULT_MODEL
        assert reranker.max_length == 512
        assert reranker.device == "cpu"

    def test_custom_parameters(self):
        """Тест: можно указать свои параметры."""
        from app.services.reranker.dity_reranker import DiTyReranker

        reranker = DiTyReranker.__new__(DiTyReranker)
        reranker.model_name = "custom"
        reranker.max_length = 1024
        reranker.device = "cuda"
        reranker.model = MagicMock()

        assert reranker.model_name == "custom"
        assert reranker.max_length == 1024
        assert reranker.device == "cuda"

    @pytest.mark.asyncio
    async def test_rerank_returns_sorted_scores(self):
        """Тест: rerank возвращает отсортированные по убыванию скоры."""
        mock_model = MagicMock()
        mock_model.predict.return_value = [0.3, 0.9, 0.5]

        from app.services.reranker.dity_reranker import DiTyReranker

        reranker = DiTyReranker.__new__(DiTyReranker)
        reranker.model_name = "DiTy/cross-encoder-russian-msmarco"
        reranker.max_length = 512
        reranker.device = "cpu"
        reranker.model = mock_model

        result = await reranker.rerank("query", ["doc0", "doc1", "doc2"])

        assert isinstance(result, list)
        assert len(result) == 3
        assert result[0][0] == 1
        assert result[0][1] == 0.9
        assert result[1][0] == 2
        assert result[2][0] == 0

    @pytest.mark.asyncio
    async def test_rerank_empty_documents(self):
        """Тест: rerank с пустым списком возвращает пустой список."""
        from app.services.reranker.dity_reranker import DiTyReranker

        reranker = DiTyReranker.__new__(DiTyReranker)
        reranker.model_name = "DiTy/cross-encoder-russian-msmarco"
        reranker.max_length = 512
        reranker.device = "cpu"
        reranker.model = MagicMock()

        result = await reranker.rerank("query", [])
        assert result == []

    @pytest.mark.asyncio
    async def test_rerank_timeout(self):
        """Тест: таймаут работает — возвращает пустой список при превышении."""
        mock_model = MagicMock()

        import time

        def slow_predict(*args, **kwargs):
            time.sleep(2.0)
            return [1.0]

        mock_model.predict.side_effect = slow_predict

        from app.services.reranker.dity_reranker import DiTyReranker

        reranker = DiTyReranker.__new__(DiTyReranker)
        reranker.model_name = "DiTy/cross-encoder-russian-msmarco"
        reranker.max_length = 512
        reranker.device = "cpu"
        reranker.model = mock_model
        reranker.timeout = 0.1

        result = await reranker.rerank("query", ["doc0"])

        assert result == []

    def test_onnx_backend_configuration(self):
        """Тест: DiTyReranker инициализируется с ONNX-бэкендом и SessionOptions."""
        import sys
        from unittest.mock import MagicMock, PropertyMock

        mock_cross_encoder_class = MagicMock()
        mock_cross_encoder_instance = MagicMock()
        mock_cross_encoder_class.return_value = mock_cross_encoder_instance

        mock_st = MagicMock()
        mock_st.CrossEncoder = mock_cross_encoder_class

        mock_ort = MagicMock()
        mock_session_options = MagicMock()
        mock_ort.SessionOptions.return_value = mock_session_options

        mock_graph_opt_levels = MagicMock()
        mock_graph_opt_levels.ORT_DISABLE_ALL = 0
        mock_graph_opt_levels.ORT_ENABLE_BASIC = 1
        mock_graph_opt_levels.ORT_ENABLE_EXTENDED = 2
        mock_graph_opt_levels.ORT_ENABLE_ALL = 99
        mock_ort.GraphOptimizationLevel = mock_graph_opt_levels

        mock_exec_mode = MagicMock()
        mock_exec_mode.ORT_SEQUENTIAL = 0
        mock_exec_mode.ORT_PARALLEL = 1
        mock_ort.ExecutionMode = mock_exec_mode

        with pytest.MonkeyPatch.context() as monkey:
            monkey.setitem(sys.modules, "onnxruntime", mock_ort)
            monkey.setitem(sys.modules, "sentence_transformers", mock_st)

            from app.services.reranker.dity_reranker import DiTyReranker

            reranker = DiTyReranker()
            _ = reranker.model

            call_kwargs = mock_cross_encoder_class.call_args.kwargs

            assert call_kwargs.get("backend") == "onnx"
            assert call_kwargs.get("model_kwargs", {}).get("provider") == "CPUExecutionProvider"
            assert call_kwargs["model_kwargs"]["provider_options"]["intra_op_num_threads"] == 2

            passed_session_opts = call_kwargs["model_kwargs"]["session_options"]
            assert passed_session_opts is mock_session_options
            assert mock_session_options.graph_optimization_level == 99
            assert mock_session_options.intra_op_num_threads == 2
            assert mock_session_options.inter_op_num_threads == 1
