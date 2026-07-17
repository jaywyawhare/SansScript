"""Phase 16: verb valency and karaka-frame validation."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Iterable, List, Sequence, Tuple, Union

from .karaka import KarakaArg


@dataclass(frozen=True)
class VerbFrame:
    lemma: str
    required_karaka: Tuple[str, ...]
    optional_karaka: Tuple[str, ...]


@dataclass(frozen=True)
class ValencyResources:
    frames: Dict[str, VerbFrame]


@dataclass(frozen=True)
class ValencyError:
    verb: str
    message: str


def load_valency_resources(path: Union[str, Path]) -> ValencyResources:
    p = Path(path)
    payload = json.loads(p.read_text(encoding="utf-8"))
    frames: Dict[str, VerbFrame] = {}
    for row in payload.get("verbs", []):
        f = VerbFrame(
            lemma=row["lemma"],
            required_karaka=tuple(row.get("required_karaka", [])),
            optional_karaka=tuple(row.get("optional_karaka", [])),
        )
        frames[f.lemma] = f
    return ValencyResources(frames=frames)


def phase16_resources() -> ValencyResources:
    here = Path(__file__).resolve().parent
    return load_valency_resources(here / "data" / "valency_phase16.json")


def validate_valency_resources(res: ValencyResources) -> List[str]:
    errors: List[str] = []
    for lemma, f in res.frames.items():
        if lemma != f.lemma:
            errors.append(f"Frame key mismatch: {lemma} vs {f.lemma}")
        if not f.required_karaka:
            errors.append(f"Frame has no required karaka: {lemma}")
        overlap = set(f.required_karaka).intersection(set(f.optional_karaka))
        if overlap:
            errors.append(f"Frame overlap required/optional in {lemma}: {sorted(overlap)}")
    return errors


def validate_verb_frame(
    verb_lemma: str, args: Sequence[KarakaArg], res: ValencyResources
) -> List[ValencyError]:
    if verb_lemma not in res.frames:
        return [ValencyError(verb=verb_lemma, message=f"Unknown verb frame: {verb_lemma}")]

    frame = res.frames[verb_lemma]
    present = {a.karaka for a in args}
    errors: List[ValencyError] = []

    for req in frame.required_karaka:
        if req not in present:
            errors.append(
                ValencyError(
                    verb=verb_lemma,
                    message=f"Missing required karaka {req} for verb {verb_lemma}",
                )
            )

    allowed = set(frame.required_karaka).union(set(frame.optional_karaka))
    extras = sorted(present - allowed)
    for e in extras:
        errors.append(
            ValencyError(
                verb=verb_lemma,
                message=f"Unexpected karaka {e} for verb {verb_lemma}",
            )
        )

    return errors


def summarize_frame(verb_lemma: str, res: ValencyResources) -> str:
    f = res.frames.get(verb_lemma)
    if f is None:
        return f"{verb_lemma}: <unknown>"
    req = ", ".join(f.required_karaka)
    opt = ", ".join(f.optional_karaka) if f.optional_karaka else "-"
    return f"{verb_lemma}: required=[{req}] optional=[{opt}]"

