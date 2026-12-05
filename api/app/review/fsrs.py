"""Thin wrapper around py-fsrs. All datetimes are tz-aware UTC."""
from datetime import datetime

from fsrs import Card, Rating, ReviewLog, Scheduler, State

RATINGS: dict[int, Rating] = {
    1: Rating.Again,
    2: Rating.Hard,
    3: Rating.Good,
    4: Rating.Easy,
}


def to_rating(n: int) -> Rating:
    try:
        return RATINGS[n]
    except KeyError:
        raise ValueError(f"rating must be 1..4, got {n!r}") from None


def default_scheduler(*, fuzzing: bool = True) -> Scheduler:
    return Scheduler(enable_fuzzing=fuzzing)


SCHEDULER = default_scheduler()


def new_fsrs_card(now: datetime) -> Card:
    return Card(due=now)


def fsrs_card_from_review(review) -> Card:
    """Rebuild an FSRS Card from a Review row (state is always 1/2/3)."""
    stability = review.stability if review.stability and review.stability > 0 else None
    difficulty = review.difficulty if review.difficulty and review.difficulty > 0 else None
    return Card(
        state=State(review.state),
        step=review.step,
        stability=stability,
        difficulty=difficulty,
        due=review.due,
        last_review=review.last_reviewed,
    )


def apply(
    scheduler: Scheduler, card: Card, rating: int, now: datetime
) -> tuple[Card, ReviewLog]:
    """Schedule one review. Does not touch reps/lapses (caller owns those)."""
    return scheduler.review_card(card, to_rating(rating), review_datetime=now)


def review_fields_from_card(card: Card) -> dict:
    return {
        "state": int(card.state),
        "step": card.step,
        "stability": card.stability,
        "difficulty": card.difficulty,
        "due": card.due,
        "last_reviewed": card.last_review,
    }
