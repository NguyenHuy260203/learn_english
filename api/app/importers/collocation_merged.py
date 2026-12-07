"""Importer for pdf_vocabulary/all_vocabulary_merged.json (collocation track)."""
from __future__ import annotations

import json
from pathlib import Path

from app.importers.base import ParsedBook, ParsedCard, ParsedItem, ParsedSection
from app.importers.registry import REGISTRY


class CollocationMergedImporter:
    slug = "vocab-merged"
    track = "collocation"
    grouping_label = "Unit"

    def parse(self, path: str) -> ParsedBook:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)

        sections: list[ParsedSection] = []
        for k in sorted((k for k in data if str(k).isdigit()), key=int):  # numeric, so "10" follows "9"
            unit = data[k]
            notes = unit.get("notes")
            items = [
                ParsedItem(
                    index=i,
                    kind=it["kind"],
                    term=it["term"],
                    payload={
                        "sources": it["sources"],
                        "example": it["example"],
                        "example_source": it["example_source"],
                        "definition_vi": it["definition_vi"],
                        "notes": notes,
                        "cloze_match": it["term"].lower() in it["example"].lower(),
                        "example_vi": it["example_vi"],
                    },
                    cards=[ParsedCard("term_def", 0), ParsedCard("cloze", 1), ParsedCard("sent_en_vi", 2)],
                )
                for i, it in enumerate(unit["items"])
            ]
            sections.append(
                ParsedSection(order=int(k), label=f"Unit {k}", title=unit["title"], items=items)
            )

        return ParsedBook(
            slug=self.slug,
            title="Vocabulary for IELTS",
            track=self.track,
            grouping_label=self.grouping_label,
            importer=self.slug,
            source_file=Path(path).name,
            order=1,
            sections=sections,
        )


REGISTRY[CollocationMergedImporter.slug] = CollocationMergedImporter()
