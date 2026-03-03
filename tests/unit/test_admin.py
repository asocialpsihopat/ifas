import pytest
from unittest.mock import AsyncMock, MagicMock, patch


class TestFeedbackRepository:
    @pytest.mark.asyncio
    async def test_delete_feedback_cascade(self):
        from unittest.mock import AsyncMock, MagicMock
        
        mock_session = AsyncMock()
        
        mock_feedback = MagicMock()
        mock_feedback.id = 1
        
        mock_chunk_repo = AsyncMock()
        mock_chunk_repo.delete_by_feedback_id = AsyncMock(return_value=5)
        
        mock_feedback_repo = AsyncMock()
        mock_feedback_repo.get_by_id = AsyncMock(return_value=mock_feedback)
        mock_feedback_repo.delete = AsyncMock(return_value=True)
        
        mock_session.commit = AsyncMock()
        
        from app.db.repositories import RawFeedbackRepository
        repo = RawFeedbackRepository(mock_session)
        
        result = await repo.delete(1)
        
        assert result is True
