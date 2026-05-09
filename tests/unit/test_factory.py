"""
Тесты для фабричных функций создания сервисов.

Проверяют корректность создания сервисов с внедрением зависимостей.
"""

from unittest.mock import MagicMock, patch


class TestCreateChunkingService:
    """Тесты для create_chunking_service."""

    def test_create_with_default_dependencies(self):
        """Тест: создание с зависимостями по умолчанию."""
        from app.services.factory import create_chunking_service

        with patch("app.services.factory.get_llm_provider") as mock_get_provider:
            mock_provider = MagicMock()
            mock_get_provider.return_value = mock_provider

            service = create_chunking_service()

            assert service is not None
            mock_get_provider.assert_called_once()

    def test_create_with_custom_provider(self):
        """Тест: создание с кастомным провайдером."""
        from app.services.factory import create_chunking_service

        custom_provider = MagicMock()

        service = create_chunking_service(provider=custom_provider)

        assert service is not None
        assert service._provider is custom_provider

    def test_create_with_custom_prompt_builder(self):
        """Тест: создание с кастомным PromptBuilder."""
        from app.services.factory import create_chunking_service

        custom_builder = MagicMock()

        with patch("app.services.factory.get_llm_provider") as mock_get_provider:
            mock_provider = MagicMock()
            mock_get_provider.return_value = mock_provider

            service = create_chunking_service(prompt_builder=custom_builder)

            assert service is not None
            assert service._prompt_builder is custom_builder


class TestCreateEmbeddingService:
    """Тесты для create_embedding_service."""

    def test_create_with_default_dependencies(self):
        """Тест: создание с зависимостями по умолчанию."""
        from app.services.factory import create_embedding_service

        with patch("app.services.factory.get_llm_provider") as mock_get_provider:
            mock_provider = MagicMock()
            mock_get_provider.return_value = mock_provider

            service = create_embedding_service()

            assert service is not None
            mock_get_provider.assert_called_once()

    def test_create_with_custom_provider(self):
        """Тест: создание с кастомным провайдером."""
        from app.services.factory import create_embedding_service

        custom_provider = MagicMock()

        service = create_embedding_service(provider=custom_provider)

        assert service is not None
        assert service._provider is custom_provider


class TestCreateRagService:
    """Тесты для create_rag_service."""

    def test_create_with_default_dependencies(self):
        """Тест: создание с зависимостями по умолчанию."""
        from app.services.factory import create_rag_service

        with patch("app.services.factory.get_llm_provider") as mock_get_provider:
            mock_provider = MagicMock()
            mock_get_provider.return_value = mock_provider

            service = create_rag_service()

            assert service is not None
            mock_get_provider.assert_called_once()

    def test_create_with_custom_provider(self):
        """Тест: создание с кастомным провайдером."""
        from app.services.factory import create_rag_service

        custom_provider = MagicMock()

        service = create_rag_service(provider=custom_provider)

        assert service is not None
        assert service._provider is custom_provider

    def test_create_with_custom_session_maker(self):
        """Тест: создание с кастомным session_maker."""
        from app.services.factory import create_rag_service

        custom_session_maker = MagicMock()

        with patch("app.services.factory.get_llm_provider") as mock_get_provider:
            mock_provider = MagicMock()
            mock_get_provider.return_value = mock_provider

            service = create_rag_service(session_maker=custom_session_maker)

            assert service is not None
            assert service._session_maker is custom_session_maker
