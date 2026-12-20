#!/usr/bin/env python3
"""A7 (partie 1) - ajoute build_rewrite_messages() dans query_rewriter.py.

Pourquoi : l'entrainement LoRA, l'evaluation et le chat doivent envoyer EXACTEMENT
les memes messages au modele. Ce script cree une fonction unique et fait appeler
cette fonction par rewrite_search_query() et par scripts/benchmark_models.py.

Usage (depuis la racine du depot) :   python apply_backend_patch.py
Il est sans danger : sauvegarde .bak, s'arrete si le code n'a pas la forme attendue,
et ne fait rien s'il a deja ete applique. Il garde les fins de ligne (CRLF/LF).
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
QR = ROOT / "backend" / "app" / "agents" / "query_rewriter.py"
BM = ROOT / "backend" / "scripts" / "benchmark_models.py"

NEW_FUNCTION = '''def build_rewrite_messages(message: str, history: list[dict]) -> list[dict[str, str]]:
    """Messages EXACTS envoyes au modele de reformulation.

    Source unique : le chat (rewrite_search_query), l'evaluation (A3) et le
    fine-tuning LoRA (training/lora/prepare_data.py) l'appellent tous. Si ce format
    change, il faut regenerer les donnees d'entrainement et re-entrainer.
    """
    conversation = _conversation_excerpt(history)
    user_content = (
        (f"Conversation so far:\\n{conversation}\\n\\n" if conversation else "")
        + glossary.rewrite_hint(message)
        + f"Message: {message}\\nQuery:"
    )
    return [
        {"role": "system", "content": REWRITE_PROMPT},
        {"role": "user", "content": user_content},
    ]


'''

OLD_CONTENT_BLOCK = '''    conversation = _conversation_excerpt(history)
    user_content = (
        (f"Conversation so far:\\n{conversation}\\n\\n" if conversation else "")
        + glossary.rewrite_hint(message)
        + f"Message: {message}\\nQuery:"
    )
    if settings.rag_rewrite_model:'''
NEW_CONTENT_BLOCK = '''    if settings.rag_rewrite_model:'''

OLD_CALL = '''            [
                {"role": "system", "content": REWRITE_PROMPT},
                {"role": "user", "content": user_content},
            ],
            settings=settings,'''
NEW_CALL = '''            build_rewrite_messages(message, history),
            settings=settings,'''

ANCHOR = "async def rewrite_search_query("

OLD_BM = '''def messages(case):
    history = qr._conversation_excerpt(case["history"])
    prefix = f"Conversation so far:\\n{history}\\n\\n" if history else ""
    text = case["message"]
    content = prefix + qr.glossary.rewrite_hint(text) + f"Message: {text}\\nQuery:"
    return [{"role": "system", "content": qr.REWRITE_PROMPT},
            {"role": "user", "content": content}]
'''
NEW_BM = '''def messages(case):
    # Meme fonction que le chat et l'entrainement LoRA (source unique).
    return qr.build_rewrite_messages(case["message"], case["history"])
'''


def read(path: Path) -> tuple[str, str]:
    raw = path.read_bytes().decode("utf-8")
    eol = "\r\n" if "\r\n" in raw else "\n"
    return raw.replace("\r\n", "\n"), eol


def write(path: Path, text: str, eol: str) -> None:
    shutil.copyfile(path, path.with_suffix(path.suffix + ".bak"))
    path.write_bytes(text.replace("\n", eol).encode("utf-8"))


def replace_once(text: str, old: str, new: str, label: str) -> str:
    if text.count(old) != 1:
        sys.exit(f"STOP : bloc '{label}' introuvable ou en double - le fichier a change. "
                 "Montre-moi query_rewriter.py et je corrige le patch.")
    return text.replace(old, new)


def patch_rewriter() -> None:
    text, eol = read(QR)
    if "def build_rewrite_messages" in text:
        print("query_rewriter.py : deja patche, rien a faire.")
        return
    text = replace_once(text, OLD_CONTENT_BLOCK, NEW_CONTENT_BLOCK, "construction du message")
    text = replace_once(text, OLD_CALL, NEW_CALL, "appel a generate_reply")
    text = replace_once(text, ANCHOR, NEW_FUNCTION + ANCHOR, "ancre rewrite_search_query")
    write(QR, text, eol)
    print("query_rewriter.py : OK (sauvegarde .bak creee).")


def patch_benchmark() -> None:
    if not BM.exists():
        print("benchmark_models.py absent : ignore (branche de Member 1 non presente).")
        return
    text, eol = read(BM)
    if "qr.build_rewrite_messages" in text:
        print("benchmark_models.py : deja patche.")
        return
    if OLD_BM not in text:
        print("benchmark_models.py : forme inattendue, NON modifie (pas grave pour A5/A6).")
        return
    write(BM, text.replace(OLD_BM, NEW_BM), eol)
    print("benchmark_models.py : OK (messages() appelle maintenant la fonction unique).")


def patch_gitignore() -> None:
    path = ROOT / ".gitignore"
    wanted = ["training/lora/runs/", "training/lora/export/*.gguf", "*.gguf", "training/lora/adapter*/"]
    text, eol = read(path) if path.exists() else ("", "\n")
    missing = [line for line in wanted if line not in text.splitlines()]
    if not missing:
        print(".gitignore : deja a jour.")
        return
    if path.exists():
        shutil.copyfile(path, path.with_suffix(".bak"))
    block = ("" if text.endswith("\n") or not text else "\n") + "\n# LoRA (Member 2) : gros fichiers\n" + "\n".join(missing) + "\n"
    path.write_bytes((text + block).replace("\n", eol).encode("utf-8"))
    print(".gitignore : OK (+", len(missing), "lignes).")


if __name__ == "__main__":
    if not QR.exists():
        sys.exit("Lance ce script depuis la RACINE du depot (le dossier qui contient backend/).")
    patch_rewriter()
    patch_benchmark()
    patch_gitignore()
    print("\nSuite : cd backend && python -m pytest tests/test_query_rewriter.py tests/test_rewrite_messages.py -q")
