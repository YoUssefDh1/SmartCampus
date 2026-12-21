"""Validate the A2 release offline against SmartCampus query parsing rules."""
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

from build_translator_v2 import BASE, OUT, names, normalize

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from app.agents.query_rewriter import _conversation_excerpt, parse_rewrite
from app.agents.glossary import rewrite_hint


def audit():
    report = {}
    ids, seen, owners = set(), set(), {}
    pilot = {normalize(x["message"]) for x in json.loads((BASE/"pilot.json").read_text(encoding="utf8"))}
    for split, expected in zip(["train","validation","test"], [3600,450,600]):
        path = OUT / (split+".jsonl")
        rows = [json.loads(line) for line in path.read_text(encoding="utf8").splitlines()]
        if len(rows) != expected:
            raise ValueError(split)
        for row in rows:
            key = row["id"]
            text, target = row["input"], row["output"]
            history = _conversation_excerpt(row["history"])
            rewrite_hint(text)
            pair = normalize(history), normalize(text)
            if key in ids or pair in seen or pair[1] in pilot or not pair[1]:
                raise ValueError(key)
            ids.add(key)
            seen.add(pair)
            for field in ["input","output","family"]:
                value = normalize(row[field])
                if field != "input" and row["language"] == "social":
                    continue
                if owners.setdefault((field,value),split)!=split:
                    raise ValueError(key)
            if target == "NONE":
                if row["language"]!="social" or parse_rewrite(target) is not None:
                    raise ValueError(key)
            else:
                found = [name for name in names if name in target]
                if (parse_rewrite(target)!=target or not target.endswith("?") or len(found)!=1
                        or found[0] not in history+text or bool(history)!=(row["language"]=="followup")):
                    raise ValueError(key)
        report[split] = dict(rows=len(rows), categories=dict(Counter(x["language"] for x in rows)),
            families=len({x["family"] for x in rows if x["output"]!="NONE"}),
            sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    print(json.dumps(report,indent=2))
    (OUT/"audit.json").write_text(json.dumps(report,indent=2)+"\n", encoding="utf8")


if __name__=="__main__":
    audit()
