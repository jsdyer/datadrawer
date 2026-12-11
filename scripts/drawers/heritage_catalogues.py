"""CHIN museum survey coverage and bilingual public vocabulary snapshots."""
import json
import re
from collections import Counter, defaultdict

from drawers.civic_files import csv_records
from drawers.federal_series import dataset


def museum_survey(meta, fetch):
    url, raw = dataset(meta, fetch)
    regions = defaultdict(Counter)
    seen = set()
    for record in csv_records(raw):
        ident, region = record["ID"], record["Province/ Territory"].strip()
        kind = record["Online Collection Type"]
        portal = record["Artefacts Canada"]
        if not ident or ident in seen or not re.fullmatch(r"[A-Z]{2}", region) or kind not in "ABCDE" or len(kind) != 1 or portal not in {"TRUE", "FALSE"}:
            raise ValueError("Unexpected CHIN institution, classification or province")
        seen.add(ident)
        for area in ("Canada", region):
            group = regions[area]
            group["Institutions reviewed"] += 1
            group["Some collection material online"] += kind in {"A", "B", "C", "D"}
            group["Searchable online collection or sample"] += kind in {"A", "C"}
            group["Contributed to Artefacts Canada"] += portal == "TRUE"
    if not seen or sum(d["Institutions reviewed"] for k, d in regions.items() if k != "Canada") != len(seen):
        raise ValueError("CHIN coverage does not reconcile")
    return {k: dict(total=d["Institutions reviewed"], counts=dict(d), source=url) for k, d in regions.items()}, len(seen)


def museum_vocabulary(meta, fetch):
    url = meta["request"]["url"]
    response = json.loads(fetch("nom-classes", url))
    if set(response["head"]["vars"]) != {"top", "label", "class"}:
        raise ValueError("Unexpected Nomenclature query results")
    groups = defaultdict(dict)
    for binding in response["results"]["bindings"]:
        language = binding["label"]["xml:lang"]
        label = binding["label"]["value"]
        top, child = (binding[k]["value"] for k in ("top", "class"))
        if language not in meta["languages"] or not label or not all(re.fullmatch(r"https://nomenclature\.info/nom/\d+", s) for s in (top, child)):
            raise ValueError("Unexpected language or museum concept URI")
        entry = groups[language].setdefault(top, (label, set()))
        if entry[0] != label or child in entry[1]:
            raise ValueError("Repeated or inconsistent Nomenclature category")
        entry[1].add(child)
    if set(groups) != set(meta["languages"]):
        raise ValueError("Incomplete Nomenclature language coverage")
    reference = None
    profile = {}
    for language, categories in groups.items():
        coverage = {top: children for top, (_, children) in categories.items()}
        if reference is not None and coverage != reference:
            raise ValueError("Bilingual Nomenclature classifications differ")
        reference = coverage
        counts = {label: len(children) for label, children in categories.values()}
        total = len(set().union(*coverage.values()))
        if len(counts) != len(categories) or not total:
            raise ValueError("Empty or ambiguous Nomenclature categories")
        profile[meta["languages"][language]] = dict(total=total, counts=counts, source=url)
    return profile, total
