import inspect
import uuid

from app.ids import book_id, card_id, item_id, section_id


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
