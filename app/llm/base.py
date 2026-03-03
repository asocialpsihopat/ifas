from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional


@dataclass
class ChunkResult:
    text: str
    sentiment: str
    topics: list[str]
    chunk_type: str


@dataclass
class EmbeddingResult:
    embedding: list[float]
    model: str


@dataclass
class ChatMessage:
    role: str
    content: str


@dataclass
class ChatResult:
    content: str
    model: str
    usage: dict


class LLMProvider(ABC):
    @abstractmethod
    async def chat(
        self,
        messages: list[ChatMessage],
        system_prompt: Optional[str] = None,
        temperature: float = 0.7,
    ) -> ChatResult:
        pass

    @abstractmethod
    async def embed(self, text: str) -> EmbeddingResult:
        pass

    @abstractmethod
    async def embed_batch(self, texts: list[str]) -> list[EmbeddingResult]:
        pass

    @abstractmethod
    async def parse_chunks(
        self,
        answer: str,
        question: str,
        system_prompt: str,
        user_template: str,
    ) -> list[ChunkResult]:
        pass

    @abstractmethod
    async def parse_philosophy(
        self,
        answer: str,
        system_prompt: str,
        user_template: str,
    ) -> list[ChunkResult]:
        pass
