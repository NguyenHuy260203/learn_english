"""ORM models. Importing this package registers every table on Base.metadata."""
from app.models.book import Book, Section
from app.models.dictionary import Dictionary
from app.models.gamification import PointEvent, UserStreak, WeeklyGoal
from app.models.item import Card, Item
from app.models.review import Review, ReviewLog
from app.models.user import User

__all__ = [
    "Book", "Section", "Item", "Card", "User", "Review", "ReviewLog",
    "Dictionary", "WeeklyGoal", "PointEvent", "UserStreak",
]
