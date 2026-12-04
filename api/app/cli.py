"""Import CLI: python -m app.cli {import <slug> <path> | import-dictionary <path> | import-all <dir>}."""
from __future__ import annotations

import argparse
import asyncio
import os
from dataclasses import asdict

from sqlalchemy.ext.asyncio import AsyncSession

import app.importers  # noqa: F401  (registers importers)
from app.importers.base import ImportStats, load
from app.importers.dictionary_oxford import load_dictionary
from app.importers.registry import get_importer

# (slug, filename) in load order for import-all.
ALL_BOOKS = [
    ("vocab-merged", "all_vocabulary_merged.json"),
    ("common-phrases", "1000_common_phrases.json"),
]
DICTIONARY_FILE = "oxford_dictionary.json"


async def import_book(session: AsyncSession, slug: str, path: str) -> ImportStats:
    return await load(session, get_importer(slug).parse(path))


async def run_import_all(session: AsyncSession, vocab_dir: str) -> dict:
    """Load both books then the dictionary. Does not commit."""
    summary: dict = {}
    for slug, filename in ALL_BOOKS:
        summary[slug] = await import_book(session, slug, os.path.join(vocab_dir, filename))
    summary["dictionary"] = await load_dictionary(session, os.path.join(vocab_dir, DICTIONARY_FILE))
    return summary


async def _main(args: argparse.Namespace) -> None:
    from app.db import engine, session_factory

    try:
        async with session_factory() as session:
            if args.command == "import":
                result = {args.slug: await import_book(session, args.slug, args.path)}
            elif args.command == "import-dictionary":
                result = {"dictionary": await load_dictionary(session, args.path)}
            else:
                result = await run_import_all(session, args.dir)
            await session.commit()
    finally:
        await engine.dispose()
    for name, val in result.items():
        print(f"{name}: {asdict(val) if isinstance(val, ImportStats) else val}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="app.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    p = sub.add_parser("import", help="import one book")
    p.add_argument("slug")
    p.add_argument("path")
    p = sub.add_parser("import-dictionary", help="import the Oxford dictionary")
    p.add_argument("path")
    p = sub.add_parser("import-all", help="import both books + dictionary")
    p.add_argument("dir")
    return parser


def main(argv: list[str] | None = None) -> None:
    asyncio.run(_main(build_parser().parse_args(argv)))


if __name__ == "__main__":
    main()
