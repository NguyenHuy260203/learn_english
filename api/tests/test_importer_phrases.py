from pathlib import Path

import pytest

from app.importers.registry import REGISTRY

SRC = str(Path(__file__).resolve().parents[2] / "pdf_vocabulary" / "1000_common_phrases.json")


@pytest.fixture(scope="module")
def book():
    from app.importers.common_phrases import CommonPhrasesImporter

    return CommonPhrasesImporter().parse(SRC)


def test_registered():
    import app.importers  # noqa: F401  (side-effect registration)

    assert REGISTRY["common-phrases"].slug == "common-phrases"


def test_book_fields(book):
    assert (book.slug, book.track, book.grouping_label, book.importer, book.order) == (
        "common-phrases", "sentence", "Part", "common-phrases", 2)
    assert book.source_file == "1000_common_phrases.json"


def test_item_count(book):
    assert sum(len(s.items) for s in book.sections) == 857


def test_part_count(book):
    assert len(book.sections) == 43


def test_last_part_size(book):
    assert len(book.sections[-1].items) == 17


def test_section_title_not_duplicate_label(book):
    sec = book.sections[0]
    assert sec.label == "Part 1"
    assert sec.title == ""  # BookPage joins label — title; empty title avoids "Part 1 — Part 1"


def test_no_section_title_duplicates_label(book):
    for s in book.sections:
        assert s.title == ""


def test_part_labels_and_order(book):
    assert [s.order for s in book.sections] == list(range(1, 44))
    assert book.sections[0].label == "Part 1"
    assert book.sections[-1].label == "Part 43"


def test_item_index_zero_based_within_part(book):
    for s in book.sections:
        assert [i.index for i in s.items] == list(range(len(s.items)))


def test_two_cards_en_vi_vi_en(book):
    for s in book.sections:
        for it in s.items:
            assert {c.template for c in it.cards} == {"en_vi", "vi_en"}
            assert len(it.cards) == 2


def test_payload_has_both_languages(book):
    for s in book.sections:
        for it in s.items:
            assert it.kind == "sentence"
            assert it.payload["english"] and it.payload["vietnamese"]
            assert it.term == it.payload["english"]


def test_source_order_preserved(book):
    import json

    with open(SRC, encoding="utf-8") as f:
        raw = json.load(f)
    flat = [it.payload["english"] for s in book.sections for it in s.items]
    assert flat == [obj["english"] for obj in raw]
