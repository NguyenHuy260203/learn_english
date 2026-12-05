from datetime import datetime, timezone
from types import SimpleNamespace

import pytest
from fsrs import Rating

from app.review.fsrs import (
    apply,
    default_scheduler,
    fsrs_card_from_review,
    new_fsrs_card,
    review_fields_from_card,
    to_rating,
)

NOW = datetime(2026, 1, 1, tzinfo=timezone.utc)


def _s():
    return default_scheduler(fuzzing=False)


def test_to_rating_maps_and_rejects():
    assert to_rating(1) == Rating.Again
    assert to_rating(2) == Rating.Hard
    assert to_rating(3) == Rating.Good
    assert to_rating(4) == Rating.Easy
    for bad in (0, 5):
        with pytest.raises(ValueError):
            to_rating(bad)


def test_new_card_good_schedules_future():
    card2, _log = apply(_s(), new_fsrs_card(NOW), 3, NOW)
    assert card2.due > NOW
    assert int(card2.state) in (1, 2, 3)
    assert card2.stability is not None


def test_again_vs_good_ordering():
    s = _s()
    again, _ = apply(s, new_fsrs_card(NOW), 1, NOW)
    good, _ = apply(s, new_fsrs_card(NOW), 3, NOW)
    assert again.due <= good.due


def test_roundtrip_preserves_step_and_fields():
    card2, _ = apply(_s(), new_fsrs_card(NOW), 3, NOW)
    f = review_fields_from_card(card2)
    stub = SimpleNamespace(**f)
    rebuilt = fsrs_card_from_review(stub)
    assert rebuilt.step == card2.step
    assert int(rebuilt.state) == f["state"]
    assert rebuilt.stability == card2.stability
    assert rebuilt.due == card2.due


def test_review_fields_shape():
    card2, _ = apply(_s(), new_fsrs_card(NOW), 3, NOW)
    f = review_fields_from_card(card2)
    assert set(f) == {"state", "step", "stability", "difficulty", "due", "last_reviewed"}
    assert isinstance(f["state"], int)
    assert isinstance(f["due"], datetime)
    assert isinstance(f["last_reviewed"], datetime)
    assert isinstance(f["stability"], float)
