import pytest
from app.dictionary.lemma import lemmatize, warm_lemmatizer

@pytest.mark.parametrize("word,expected", [
    ("running", "run"), ("studies", "study"), ("ran", "run"),
    ("children", "child"), ("abandoned", "abandon"), ("played", "play"),
    ("run", "run"),            # already base -> unchanged
])
def test_lemmatize_known_inflections(word, expected):
    assert lemmatize(word) == expected

def test_lemmatize_is_lowercase():
    assert lemmatize("Running") == "run"

def test_warm_lemmatizer_is_safe():
    warm_lemmatizer()  # must not raise
