"""Registry mapping book_slug -> Importer. Importers register themselves here."""
from app.importers.base import Importer

REGISTRY: dict[str, Importer] = {}


def get_importer(slug: str) -> Importer:
    try:
        return REGISTRY[slug]
    except KeyError:
        raise KeyError(f"no importer registered for slug {slug!r}") from None
