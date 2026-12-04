"""Importer for pdf_vocabulary/1000_common_phrases.json (sentence track).

The source is a flat list of {"english", "vietnamese"} pairs with no units, so
it is split into consecutive Parts of PART_SIZE items each.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

from app.importers.base import ParsedBook, ParsedCard, ParsedItem, ParsedSection
from app.importers.registry import REGISTRY

PART_SIZE = 20


class CommonPhrasesImporter:
    slug = "common-phrases"
    track = "sentence"
    grouping_label = "Part"

    def parse(self, path: str) -> ParsedBook:
        with open(path, encoding="utf-8") as f:
            data = json.load(f)

        n_parts = math.ceil(len(data) / PART_SIZE)
        sections: list[ParsedSection] = []
        for part in range(1, n_parts + 1):
            chunk = data[(part - 1) * PART_SIZE : part * PART_SIZE]
            items = [
                ParsedItem(
                    index=i,
                    kind="sentence",
                    term=obj["english"],
                    payload={"english": obj["english"], "vietnamese": obj["vietnamese"]},
                    cards=[ParsedCard("en_vi", 0), ParsedCard("vi_en", 1)],
                )
                for i, obj in enumerate(chunk)
            ]
            sections.append(
                ParsedSection(order=part, label=f"Part {part}", title=f"Part {part}", items=items)
            )

        return ParsedBook(
            slug=self.slug,
            title="1000 Common Phrases",
            track=self.track,
            grouping_label=self.grouping_label,
            importer=self.slug,
            source_file=Path(path).name,
            order=2,
            sections=sections,
        )


REGISTRY[CommonPhrasesImporter.slug] = CommonPhrasesImporter()
