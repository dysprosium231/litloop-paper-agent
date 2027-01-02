"""Offline integrity and distribution audit for acceptance test sets under tests/acceptance/."""

from __future__ import annotations

import json
from pathlib import Path

from litloop.identifiers import canonical_doi

ACCEPTANCE_DIR = Path(__file__).resolve().parent / "acceptance"
EXPECTED_SETS = (
    "pdc_aerogel_review",
    "rare_earth_drug_carriers",
    "sibcn_deep_search",
    "sic_al_infiltration",
)
VALID_RELEVANCE = {"高", "中", "低", "不相关"}


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_all_expected_acceptance_sets_and_judgments_exist():
    for name in EXPECTED_SETS:
        main_file = ACCEPTANCE_DIR / f"{name}.json"
        judg_file = ACCEPTANCE_DIR / f"{name}.judgments.json"
        assert main_file.is_file(), f"Missing acceptance set: {main_file.name}"
        assert judg_file.is_file(), f"Missing judgments file: {judg_file.name}"


def test_acceptance_sets_have_valid_non_overlapping_seeds_and_targets():
    for name in EXPECTED_SETS:
        data = _load_json(ACCEPTANCE_DIR / f"{name}.json")
        assert str(data.get("name") or "").strip(), f"{name}: missing name"
        assert str(data.get("question") or data.get("purpose") or "").strip(), f"{name}: missing question/purpose"

        seeds = data.get("seeds") or []
        targets = data.get("targets") or []
        assert len(seeds) >= 1, f"{name}: expected at least 1 seed"
        assert len(targets) >= 1, f"{name}: expected at least 1 target"

        seed_dois: set[str] = set()
        for item in seeds:
            doi = canonical_doi(item.get("doi") or "")
            assert doi, f"{name}: seed missing valid DOI: {item}"
            assert doi not in seed_dois, f"{name}: duplicate seed DOI {doi}"
            seed_dois.add(doi)

        target_dois: set[str] = set()
        for item in targets:
            doi = canonical_doi(item.get("doi") or "")
            assert doi, f"{name}: target missing valid DOI: {item}"
            assert doi not in target_dois, f"{name}: duplicate target DOI {doi}"
            assert doi not in seed_dois, f"{name}: DOI appears in both seeds and targets: {doi}"
            target_dois.add(doi)


def test_acceptance_judgments_have_valid_labels_and_rare_earth_coverage():
    for name in EXPECTED_SETS:
        jdata = _load_json(ACCEPTANCE_DIR / f"{name}.judgments.json")
        judgments = jdata.get("judgments")
        assert isinstance(judgments, dict) and len(judgments) >= 20, f"{name}: judgments too small"

        counts = {label: 0 for label in VALID_RELEVANCE}
        for key, entry in judgments.items():
            assert isinstance(entry, dict), f"{name}: non-dict judgment for {key!r}"
            rel = entry.get("relevance")
            assert rel in VALID_RELEVANCE, f"{name}: invalid relevance {rel!r} for {key!r}"
            counts[rel] += 1

        assert counts["高"] >= 5, f"{name}: expected >=5 high-relevance judgments, got {counts}"
        assert (counts["低"] + counts["不相关"]) >= 5, f"{name}: expected >=5 negative judgments, got {counts}"

    # Specific audit for the multi-branch low-cross-citation set tracked in docs/dev/TODO.md.
    re_main = _load_json(ACCEPTANCE_DIR / "rare_earth_drug_carriers.json")
    assert len(re_main["seeds"]) == 3
    assert len(re_main["targets"]) == 9
