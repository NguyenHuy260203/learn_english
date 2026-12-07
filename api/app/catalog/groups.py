"""Template-to-group mapping for study parts (collocation vs sentence)."""

CARD_GROUPS: dict[str, tuple[str, ...]] = {
    "collocation": ("term_def", "cloze"),
    "sentence": ("sent_en_vi", "en_vi", "vi_en"),
}


def group_of(template: str) -> str | None:
    """Return the group owning `template`, or None for an unknown template."""
    for group, templates in CARD_GROUPS.items():
        if template in templates:
            return group
    return None
