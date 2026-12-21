#!/usr/bin/env python3
"""A5 - Convertit train.jsonl / validation.jsonl en conversations (system/user/assistant).

Le format vient de app.agents.query_rewriter.build_rewrite_messages : c'est EXACTEMENT
ce que le backend envoie a Ollama. Le fichier test.jsonl n'est JAMAIS lu ici.

A lancer depuis le dossier backend/ avec le venv du projet (il faut pydantic, fastapi...) :
    cd backend
    python ../training/lora/prepare_data.py            # ecrit training/lora/data/*.jsonl
    python ../training/lora/prepare_data.py --show 3   # affiche 3 exemples lisibles
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
BACKEND = REPO / "backend"
SOURCE = BACKEND / "data" / "translator_eval" / "a2_v2"
ALLOWED = ("train", "validation")  # "test" est volontairement absent

sys.path.insert(0, str(BACKEND))
from app.agents import query_rewriter  # noqa: E402


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load(split: str) -> list[dict]:
    if split not in ALLOWED:
        raise SystemExit(f"Split interdit : {split} (le test ne sert jamais a l'entrainement).")
    path = SOURCE / f"{split}.jsonl"
    with path.open(encoding="utf-8-sig") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def to_chat(row: dict) -> dict:
    history = row.get("history") or []
    if isinstance(history, str):  # ancien format : une phrase au lieu d'une liste de messages
        history = [{"role": "user", "content": history}]
    messages = query_rewriter.build_rewrite_messages(row["input"], history)
    messages.append({"role": "assistant", "content": row["output"].strip()})
    return {"id": row["id"], "family": row.get("family"), "language": row.get("language"), "messages": messages}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=HERE / "data")
    parser.add_argument("--oversample-none", type=int, default=1, metavar="N",
                        help="repete N fois les exemples NONE du TRAIN (defaut 1 = pas de repetition)")
    parser.add_argument("--show", type=int, default=0, help="affiche N exemples lisibles et s'arrete")
    args = parser.parse_args()

    if args.show:
        rows = load("train")
        sample = ([r for r in rows if r["history"]][:1] + [r for r in rows if r["output"] == "NONE"][:1]
                  + [r for r in rows if not r["history"] and r["output"] != "NONE"][: args.show])
        for row in sample[: args.show]:
            chat = to_chat(row)
            for message in chat["messages"][1:]:
                print(f"--- {message['role']} ---\n{message['content']}")
            print("=" * 60)
        return

    args.out.mkdir(parents=True, exist_ok=True)
    meta = {
        "rewrite_prompt_sha256": hashlib.sha256(query_rewriter.REWRITE_PROMPT.encode("utf-8")).hexdigest(),
        "oversample_none": args.oversample_none,
        "sources": {},
        "counts": {},
    }
    for split in ALLOWED:
        rows = load(split)
        chats = [to_chat(row) for row in rows]
        if split == "train" and args.oversample_none > 1:
            chats += [c for c in chats if c["messages"][-1]["content"] == "NONE"] * (args.oversample_none - 1)
            random.Random(42).shuffle(chats)
        target = args.out / f"{split}_chat.jsonl"
        with target.open("w", encoding="utf-8", newline="\n") as handle:
            for chat in chats:
                handle.write(json.dumps(chat, ensure_ascii=False) + "\n")
        none = sum(c["messages"][-1]["content"] == "NONE" for c in chats)
        meta["sources"][split] = sha256(SOURCE / f"{split}.jsonl")
        meta["counts"][split] = {"examples": len(chats), "none": none, "languages": dict(Counter(c["language"] for c in chats))}
        print(f"{split}: {len(chats)} exemples ({none} NONE) -> {target.relative_to(REPO)}")

    (args.out / "meta.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print("meta.json ecrit. Pense a copier train_chat.jsonl + validation_chat.jsonl + meta.json dans Colab.")


if __name__ == "__main__":
    main()
