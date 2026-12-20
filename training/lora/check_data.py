#!/usr/bin/env python3
"""A5 - Verifications a faire AVANT d'entrainer (checklist automatique).

    cd backend && python ../training/lora/check_data.py

Verifie : ids uniques, fuites train/val/test, test.jsonl intact, equilibre des NONE,
cibles compatibles avec parse_rewrite(), format identique au backend (donnees generees).
Code de sortie 1 s'il y a une ERREUR ; les AVERTISSEMENTS sont a discuter avec Member 1.
"""
from __future__ import annotations

import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
SOURCE = REPO / "backend" / "data" / "translator_eval" / "a2_v2"
sys.path.insert(0, str(REPO / "backend"))
from app.agents import query_rewriter  # noqa: E402

errors: list[str] = []
warnings: list[str] = []


def load(name: str) -> list[dict]:
    with (SOURCE / f"{name}.jsonl").open(encoding="utf-8-sig") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def main() -> int:
    splits = {name: load(name) for name in ("train", "validation", "test")}

    for name, rows in splits.items():
        ids = [row["id"] for row in rows]
        if len(ids) != len(set(ids)):
            errors.append(f"{name}: identifiants repetes")
        print(f"[ok] {name}: {len(rows)} exemples")

    # Fuites : memes phrases ou memes familles de questions dans deux splits
    inputs = {n: {r["input"].strip().casefold() for r in rows} for n, rows in splits.items()}
    families = {n: {r["family"] for r in rows if r["language"] != "social"} for n, rows in splits.items()}
    for a, b in (("train", "validation"), ("train", "test"), ("validation", "test")):
        shared_inputs = inputs[a] & inputs[b]
        shared_families = families[a] & families[b]
        if shared_inputs:
            errors.append(f"FUITE: {len(shared_inputs)} phrases identiques entre {a} et {b}")
        if shared_families:
            errors.append(f"FUITE: familles communes entre {a} et {b}: {sorted(shared_families)[:3]}")
    print("[ok] pas de phrase ni de famille commune entre les splits" if not errors else "")

    # Cibles compatibles avec le parseur du backend
    bad = []
    for name in ("train", "validation"):
        for row in splits[name]:
            parsed = query_rewriter.parse_rewrite(row["output"])
            expected = None if row["output"].strip() == "NONE" else row["output"].strip()
            if parsed != expected or "\n" in row["output"].strip():
                bad.append(row["id"])
    if bad:
        errors.append(f"{len(bad)} cibles que parse_rewrite() deformerait : {bad[:5]}")
    else:
        print("[ok] toutes les cibles passent intactes dans parse_rewrite()")

    # Equilibre NONE et "type" de NONE
    for name, rows in splits.items():
        none = [r for r in rows if r["output"].strip() == "NONE"]
        share = 100 * len(none) / len(rows)
        print(f"[info] {name}: NONE {len(none)}/{len(rows)} = {share:.1f}%")
    train_share = sum(r["output"] == "NONE" for r in splits["train"]) / len(splits["train"])
    test_share = sum(r["output"] == "NONE" for r in splits["test"]) / len(splits["test"])
    if test_share > 3 * train_share:
        warnings.append(
            f"NONE = {train_share:.1%} du train mais {test_share:.1%} du test. "
            "Option: prepare_data.py --oversample-none 5 (repete les NONE du train; aucune donnee du test utilisee)."
        )
    warnings.append(
        "Les NONE n'ont pas le meme TYPE dans les 3 splits (train = salutations/remerciements, "
        "validation = au revoir, test = un autre type de message sans question). Le modele peut ne pas "
        "generaliser a un type absent du train : c'est voulu par Member 1 (test hors famille) mais "
        "a discuter avec lui. NE JAMAIS copier de phrases du test dans le train."
    )

    # test.jsonl intact depuis la derniere preparation
    meta_path = HERE / "data" / "meta.json"
    test_hash = hashlib.sha256((SOURCE / "test.jsonl").read_bytes()).hexdigest()
    lock = HERE / "TEST_SHA256.txt"
    if lock.exists():
        if lock.read_text().strip() != test_hash:
            errors.append("test.jsonl a CHANGE depuis TEST_SHA256.txt (le test doit rester fige)")
        else:
            print("[ok] test.jsonl identique a la version verrouillee")
    else:
        lock.write_text(test_hash + "\n")
        print(f"[ok] test.jsonl verrouille (sha256 {test_hash[:12]}...) -> TEST_SHA256.txt (a committer)")

    # Donnees generees = format actuel du backend
    if meta_path.exists():
        meta = json.loads(meta_path.read_text(encoding="utf-8"))
        current = hashlib.sha256(query_rewriter.REWRITE_PROMPT.encode("utf-8")).hexdigest()
        if meta["rewrite_prompt_sha256"] != current:
            errors.append("REWRITE_PROMPT a change depuis prepare_data.py : relance prepare_data.py puis re-entraine")
        else:
            print("[ok] les donnees generees utilisent le REWRITE_PROMPT actuel")
    else:
        warnings.append("training/lora/data/meta.json absent : lance prepare_data.py")

    print()
    for w in warnings:
        print("AVERTISSEMENT:", w)
    for e in errors:
        print("ERREUR:", e)
    print("\nResultat :", "ECHEC" if errors else "OK (lis les avertissements)")
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main())
