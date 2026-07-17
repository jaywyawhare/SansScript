"""Phase 8 lexical resources: dhatus, stems, and frequencies."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Tuple, Union


@dataclass(frozen=True)
class DhatuEntry:
    root: str
    gana: str
    gloss: str
    weight: int = 1


@dataclass(frozen=True)
class Lexicon:
    dhatus: Dict[str, DhatuEntry]
    stem_frequency: Dict[str, int]
    particles: Tuple[str, ...] = ()


def load_lexicon(path: Union[str, Path]) -> Lexicon:
    p = Path(path)
    data = json.loads(p.read_text(encoding="utf-8"))

    dhatus: Dict[str, DhatuEntry] = {}
    for row in data.get("dhatus", []):
        d = DhatuEntry(
            root=row["root"],
            gana=row.get("gana", ""),
            gloss=row.get("gloss", ""),
            weight=int(row.get("weight", 1)),
        )
        dhatus[d.root] = d

    stem_frequency = {k: int(v) for k, v in data.get("stem_frequency", {}).items()}
    particles = tuple(data.get("particles", []))
    return Lexicon(dhatus=dhatus, stem_frequency=stem_frequency, particles=particles)


def phase8_demo_lexicon() -> Lexicon:
    here = Path(__file__).resolve().parent
    return load_lexicon(here / "data" / "lexicon_phase8.json")


def validate_lexicon(lex: Lexicon) -> List[str]:
    errors: List[str] = []
    for root, d in lex.dhatus.items():
        if root != d.root:
            errors.append(f"Dhatu key mismatch: {root} vs {d.root}")
        if d.weight < 0:
            errors.append(f"Negative dhatu weight: {root}")
    for stem, freq in lex.stem_frequency.items():
        if freq < 0:
            errors.append(f"Negative frequency for stem: {stem}")
    return errors

