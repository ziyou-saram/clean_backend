# src/domain/interfaces.py

from abc import ABC, abstractmethod
from src.domain.entities import User

class IUserRepository(ABC):
    @abstractmethod
    async def create(self, user: User, password_hash: str) -> User:
        pass

    @abstractmethod
    async def get_by_email(self, email: str) -> User | None:
        pass