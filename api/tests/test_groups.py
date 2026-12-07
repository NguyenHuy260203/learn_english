from app.catalog.groups import CARD_GROUPS, group_of


def test_card_groups_mapping():
    assert CARD_GROUPS == {
        "collocation": ("term_def", "cloze"),
        "sentence": ("sent_en_vi", "en_vi", "vi_en"),
    }


def test_group_of_known_and_unknown():
    assert group_of("term_def") == "collocation"
    assert group_of("sent_en_vi") == "sentence"
    assert group_of("zzz") is None
