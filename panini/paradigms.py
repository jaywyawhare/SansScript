"""Phase 13: stri-pratyaya + sup/ting paradigm resources and agreement checks."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple, Union


@dataclass(frozen=True)
class StriPratyaya:
    name: str
    suffix: str
    notes: str = ""


@dataclass(frozen=True)
class SupParadigm:
    lemma: str
    gender: str
    forms: Dict[str, str]


@dataclass(frozen=True)
class TingParadigm:
    dhatu: str
    lakara: str
    forms: Dict[str, str]


@dataclass(frozen=True)
class ParadigmResources:
    stri_pratyaya: Dict[str, StriPratyaya]
    sup_paradigms: Dict[Tuple[str, str], SupParadigm]
    ting_paradigms: Dict[Tuple[str, str], TingParadigm]


def load_paradigm_resources(path: Union[str, Path]) -> ParadigmResources:
    p = Path(path)
    data = json.loads(p.read_text(encoding="utf-8"))

    sp: Dict[str, StriPratyaya] = {}
    for row in data.get("stri_pratyaya", []):
        a = StriPratyaya(name=row["name"], suffix=row["suffix"], notes=row.get("notes", ""))
        sp[a.name] = a

    sup: Dict[Tuple[str, str], SupParadigm] = {}
    for row in data.get("sup_paradigms", []):
        s = SupParadigm(lemma=row["lemma"], gender=row["gender"], forms=dict(row.get("forms", {})))
        sup[(s.lemma, s.gender)] = s

    ting: Dict[Tuple[str, str], TingParadigm] = {}
    for row in data.get("ting_paradigms", []):
        t = TingParadigm(dhatu=row["dhatu"], lakara=row["lakara"], forms=dict(row.get("forms", {})))
        ting[(t.dhatu, t.lakara)] = t

    return ParadigmResources(stri_pratyaya=sp, sup_paradigms=sup, ting_paradigms=ting)


def phase13_resources() -> ParadigmResources:
    here = Path(__file__).resolve().parent
    return load_paradigm_resources(here / "data" / "paradigms_phase13.json")


def validate_paradigm_resources(res: ParadigmResources) -> List[str]:
    errors: List[str] = []
    for name, a in res.stri_pratyaya.items():
        if name != a.name:
            errors.append(f"Stri pratyaya key mismatch: {name}")
        if not a.suffix:
            errors.append(f"Empty suffix for stri pratyaya: {name}")

    for (lemma, gender), p in res.sup_paradigms.items():
        if lemma != p.lemma or gender != p.gender:
            errors.append(f"Sup paradigm key mismatch: {(lemma, gender)}")
        if not p.forms:
            errors.append(f"Empty sup forms for {lemma}/{gender}")

    for (dhatu, lakara), t in res.ting_paradigms.items():
        if dhatu != t.dhatu or lakara != t.lakara:
            errors.append(f"Ting paradigm key mismatch: {(dhatu, lakara)}")
        if not t.forms:
            errors.append(f"Empty ting forms for {dhatu}/{lakara}")

    return errors


def derive_stri_form(stem: str, pratyaya_name: str, res: ParadigmResources) -> str:
    if pratyaya_name not in res.stri_pratyaya:
        raise ValueError(f"Unknown stri pratyaya: {pratyaya_name}")
    suf = res.stri_pratyaya[pratyaya_name].suffix
    if stem.endswith("अ") and suf.startswith("ा"):
        return stem[:-1] + suf
    return stem + suf


def get_sup_form(lemma: str, gender: str, slot: str, res: ParadigmResources) -> Optional[str]:
    p = res.sup_paradigms.get((lemma, gender))
    if p is None:
        return None
    return p.forms.get(slot)


def get_ting_form(dhatu: str, lakara: str, slot: str, res: ParadigmResources) -> Optional[str]:
    p = res.ting_paradigms.get((dhatu, lakara))
    if p is None:
        return None
    return p.forms.get(slot)


def validate_subject_verb_agreement(
    subject_number: str, verb_slot: str
) -> Optional[str]:
    """
    Baseline check for number agreement using slot suffix:
    - slots end with '-एक' for singular in this scaffold.
    """
    subj_singular = subject_number == "एक"
    verb_singular = verb_slot.endswith("एक")
    if subj_singular != verb_singular:
        return f"Number mismatch: subject={subject_number}, verb_slot={verb_slot}"
    return None

