"""English lemmatization helper for dictionary lookups (simplemma)."""

import logging

import simplemma


def lemmatize(word: str) -> str:
    """Return the lowercased English lemma of ``word``.

    Input is assumed already trimmed/lowercased; output is lowercased defensively.
    """
    return simplemma.lemmatize(word, lang="en").lower()


def warm_lemmatizer() -> None:
    """Trigger simplemma's one-time language-data load. Idempotent; never raises."""
    try:
        lemmatize("running")
    except Exception:
        logging.getLogger(__name__).warning("lemmatizer warm-up failed", exc_info=True)
