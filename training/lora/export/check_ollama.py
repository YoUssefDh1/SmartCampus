#!/usr/bin/env python3
"""A6 - Verifie que Ollama rend le MEME prompt que l'entrainement.

Test 1 (template) : pour N prompts, /api/chat (Ollama applique son TEMPLATE) doit donner la
meme sortie que /api/generate en mode raw avec le ChatML ecrit a la main. 100 % attendu.
Test 2 (qualite de l'export) : compare la sortie d'Ollama (Q4_K_M) a celle du notebook
(modele fusionne fp16, fichier template_check.json). Quelques ecarts sont normaux
(quantification) ; une chute importante = probleme d'export.

    python check_ollama.py --reference template_check.json
"""
import argparse
import json
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
OPTIONS = {"temperature": 0, "seed": 42, "num_predict": 80}


def post(url: str, payload: dict) -> dict:
    request = urllib.request.Request(url, json.dumps(payload).encode(), {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=300) as response:
        return json.load(response)


def render_chatml(messages: list[dict]) -> str:
    text = "".join(f"<|im_start|>{m['role']}\n{m['content']}<|im_end|>\n" for m in messages)
    return text + "<|im_start|>assistant\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", default="smartcampus-translator")
    parser.add_argument("--base-url", default="http://localhost:11434")
    parser.add_argument("--reference", type=Path, required=True, help="template_check.json produit par le notebook")
    args = parser.parse_args()

    reference = json.loads(args.reference.read_text(encoding="utf-8"))
    template_mismatch, same_as_hf, rows = [], 0, []
    for item in reference:
        via_chat = post(f"{args.base_url}/api/chat", {"model": args.model, "messages": item["messages"],
                        "stream": False, "options": OPTIONS})["message"]["content"].strip()
        via_raw = post(f"{args.base_url}/api/generate", {"model": args.model, "prompt": render_chatml(item["messages"]),
                       "raw": True, "stream": False, "options": {**OPTIONS, "stop": ["<|im_end|>", "<|im_start|>"]}})["response"].strip()
        if via_chat != via_raw:
            template_mismatch.append((item["id"], via_chat, via_raw))
        same_as_hf += via_chat == item["hf_output"]
        rows.append(dict(id=item["id"], ollama_chat=via_chat, ollama_raw=via_raw, notebook_fp16=item["hf_output"]))

    n = len(reference)
    print(f"Test 1 - template : {n - len(template_mismatch)}/{n} identiques (chat vs raw)")
    for example_id, chat, raw in template_mismatch[:3]:
        print(f"  {example_id}\n    chat: {chat!r}\n    raw : {raw!r}")
    print(f"Test 2 - Ollama Q4 vs notebook fp16 : {same_as_hf}/{n} identiques ({100 * same_as_hf / n:.0f} %)")
    for row in [r for r in rows if r["ollama_chat"] != r["notebook_fp16"]][:3]:
        print(f"  {row['id']}\n    ollama  : {row['ollama_chat']!r}\n    notebook: {row['notebook_fp16']!r}")

    out_dir = HERE.parent / "results"
    out_dir.mkdir(exist_ok=True)
    out = out_dir / f"template_check_{time.strftime('%Y%m%d-%H%M%S')}.json"
    out.write_text(json.dumps(dict(model=args.model, n=n, template_mismatches=len(template_mismatch),
                                   same_as_notebook=same_as_hf, rows=rows), ensure_ascii=False, indent=2), encoding="utf-8")
    print("resultat sauvegarde :", out)
    verdict_ok = not template_mismatch
    print("VERDICT :", "OK" if verdict_ok else "ECHEC : le TEMPLATE du Modelfile ne correspond pas a l'entrainement")
    return 0 if verdict_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
