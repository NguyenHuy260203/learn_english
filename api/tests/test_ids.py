import inspect
import uuid

import app.ids
from app.ids import book_id, card_id, item_id, section_id


# GOLDEN regression values. Any change to NAMESPACE or the "|" join re-keys every
# DB row and destroys FSRS history, so these must fail loudly if it happens.
def test_namespace_is_frozen():
    assert app.ids.NAMESPACE == uuid.UUID("de90bbfd-7f7d-446c-b7bc-9762a0b9cea6")


def test_golden_book_id():
    assert book_id("vocab-merged") == uuid.UUID("61a5215a-192e-5393-b3d0-8d38dfd9b471")


def test_golden_section_id():
    assert section_id("vocab-merged", 2) == uuid.UUID("529aae11-7d77-5cbd-a8c7-e29d6eaa84b0")


def test_golden_item_id():
    assert item_id("vocab-merged", 2, 5) == uuid.UUID("607bad32-ef97-50eb-9449-d4576ee7f468")


def test_golden_card_id():
    iid = item_id("vocab-merged", 2, 5)
    assert card_id(iid, "cloze") == uuid.UUID("8f59ef19-e48f-5dd2-9fe2-517bf26551b5")


def test_item_id_stable_across_calls():
    a = item_id("ielts-unit", 2, 5)
    b = item_id("ielts-unit", 2, 5)
    assert a == b
    assert isinstance(a, uuid.UUID)


def test_item_id_ignores_term_text():
    # item_id deliberately has no term parameter: a term edit must not change the id.
    params = list(inspect.signature(item_id).parameters)
    assert params == ["slug", "section_order", "item_index"]


def test_card_id_depends_on_template():
    iid = item_id("ielts-unit", 1, 0)
    assert card_id(iid, "cloze") != card_id(iid, "meaning")
    assert card_id(iid, "cloze") == card_id(iid, "cloze")


def test_namespacing():
    assert item_id("book-a", 1, 1) != item_id("book-b", 1, 1)
    assert book_id("book-a") != book_id("book-b")
    assert section_id("book-a", 1) != section_id("book-b", 1)
