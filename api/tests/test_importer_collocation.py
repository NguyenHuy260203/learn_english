from pathlib import Path

import pytest

from app.importers.registry import REGISTRY

SRC = str(Path(__file__).resolve().parents[2] / "pdf_vocabulary" / "all_vocabulary_merged.json")


@pytest.fixture(scope="module")
def book():
    from app.importers.collocation_merged import CollocationMergedImporter

    return CollocationMergedImporter().parse(SRC)


def test_registered():
    import app.importers.collocation_merged  # noqa: F401

    assert REGISTRY["vocab-merged"].slug == "vocab-merged"


def test_book_fields(book):
    assert (book.slug, book.track, book.grouping_label, book.importer, book.order) == (
        "vocab-merged", "collocation", "Unit", "vocab-merged", 1)


def test_section_count(book):
    assert len(book.sections) == 25


def test_item_count(book):
    assert sum(len(s.items) for s in book.sections) == 1974


def test_three_cards_per_item(book):
    for s in book.sections:
        for it in s.items:
            assert {c.template for c in it.cards} == {"term_def", "cloze", "sent_en_vi"}
            assert len(it.cards) == 3
            assert [(c.template, c.order) for c in it.cards] == [
                ("term_def", 0), ("cloze", 1), ("sent_en_vi", 2),
            ]


def test_payload_has_example_vi(book):
    for s in book.sections:
        for it in s.items:
            assert isinstance(it.payload["example_vi"], str)
            assert it.payload["example_vi"]


def test_sections_numeric_order(book):
    orders = [s.order for s in book.sections]
    assert orders == list(range(1, 26))
    assert [s.label for s in book.sections][9] == "Unit 10"
    assert orders.index(10) == orders.index(9) + 1


def test_item_index_zero_based(book):
    for s in book.sections:
        assert [i.index for i in s.items] == list(range(len(s.items)))


def test_cloze_match_flag_count(book):
    n = sum(1 for s in book.sections for i in s.items if i.payload["cloze_match"] is False)
    assert n == 80


def test_payload_fields_present(book):
    it = book.sections[0].items[0]
    for k in ("sources", "example", "example_source", "definition_vi", "notes", "cloze_match"):
        assert k in it.payload
    assert it.kind and it.term and it.payload["definition_vi"] and it.payload["example"]
