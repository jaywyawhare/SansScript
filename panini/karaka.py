"""Phase 10 karaka-vibhakti constraint checks."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Sequence, Tuple


VIBHAKTI_BY_KARAKA: Dict[str, Tuple[str, ...]] = {
    "कर्तृ": ("प्रथमा",),
    "कर्म": ("द्वितीया",),
    "करण": ("तृतीया",),
    "सम्प्रदान": ("चतुर्थी",),
    "अपादान": ("पञ्चमी",),
    "सम्बन्ध": ("षष्ठी",),
    "अधिकरण": ("सप्तमी",),
}


@dataclass(frozen=True)
class KarakaArg:
    name: str
    karaka: str
    vibhakti: str


@dataclass(frozen=True)
class KarakaConstraintError:
    argument: str
    karaka: str
    vibhakti: str
    expected: Tuple[str, ...]
    message: str


def validate_karaka_args(args: Sequence[KarakaArg]) -> List[KarakaConstraintError]:
    errors: List[KarakaConstraintError] = []
    seen_karaka: Dict[str, int] = {}
    for idx, a in enumerate(args):
        allowed = VIBHAKTI_BY_KARAKA.get(a.karaka)
        if allowed is None:
            errors.append(
                KarakaConstraintError(
                    argument=a.name,
                    karaka=a.karaka,
                    vibhakti=a.vibhakti,
                    expected=tuple(),
                    message=f"Unknown karaka: {a.karaka}",
                )
            )
            continue
        if a.vibhakti not in allowed:
            errors.append(
                KarakaConstraintError(
                    argument=a.name,
                    karaka=a.karaka,
                    vibhakti=a.vibhakti,
                    expected=allowed,
                    message=(
                        f"Invalid vibhakti {a.vibhakti} for karaka {a.karaka}; "
                        f"expected one of {', '.join(allowed)}"
                    ),
                )
            )
        # Simple structural constraint: only one explicit कर्तृ in this baseline model.
        if a.karaka == "कर्तृ":
            if "कर्तृ" in seen_karaka:
                errors.append(
                    KarakaConstraintError(
                        argument=a.name,
                        karaka=a.karaka,
                        vibhakti=a.vibhakti,
                        expected=("single",),
                        message="Multiple कर्तृ arguments are not allowed in baseline validator",
                    )
                )
            seen_karaka["कर्तृ"] = idx
    return errors


def parse_labeled_args(rows: Iterable[str]) -> List[KarakaArg]:
    """
    Parse rows like:
      रामः|कर्तृ|प्रथमा
      फलम्|कर्म|द्वितीया
    """
    out: List[KarakaArg] = []
    for raw in rows:
        s = raw.strip()
        if not s:
            continue
        parts = [p.strip() for p in s.split("|")]
        if len(parts) != 3:
            raise ValueError(f"Invalid labeled arg row: {raw!r}")
        out.append(KarakaArg(name=parts[0], karaka=parts[1], vibhakti=parts[2]))
    return out

