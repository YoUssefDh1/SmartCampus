#!/usr/bin/env python3
"""A7 - Latence et memoire avec LES DEUX modeles charges (reformulation + reponse).

Utilise les prompts de la VALIDATION (jamais le test). Reproduit les options du backend
(num_ctx 8192, keep_alive 30m). Les chiffres sont sauvegardes dans training/lora/results/.

    python measure_ollama.py --models mistral:latest smartcampus-translator --n 30
"""
import argparse
import json
import statistics
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parent / "data" / "validation_chat.jsonl"


def call(url: str, payload: dict | None = None) -> dict:
    data = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(url, data, {"Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=300) as response:
        return json.load(response)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--models", nargs="+", default=["mistral:latest", "smartcampus-translator"])
    parser.add_argument("--base-url", default="http://localhost:11434")
    parser.add_argument("--n", type=int, default=30)
    parser.add_argument("--num-ctx", type=int, default=8192)
    parser.add_argument("--keep-alive", default="30m")
    args = parser.parse_args()

    with DATA.open(encoding="utf-8") as handle:
        prompts = [json.loads(line)["messages"][:-1] for line in handle][: args.n]

    report = {"n": len(prompts), "num_ctx": args.num_ctx, "models": {}}
    for model in args.models:
        options = {"temperature": 0, "num_predict": 80, "num_ctx": args.num_ctx}
        started = time.perf_counter()
        call(f"{args.base_url}/api/chat", {"model": model, "messages": prompts[0], "stream": False,
                                           "keep_alive": args.keep_alive, "options": options})
        load_and_first_ms = (time.perf_counter() - started) * 1000
        times = []
        for messages in prompts:
            started = time.perf_counter()
            call(f"{args.base_url}/api/chat", {"model": model, "messages": messages, "stream": False,
                                               "keep_alive": args.keep_alive, "options": options})
            times.append((time.perf_counter() - started) * 1000)
        report["models"][model] = {
            "median_ms": round(statistics.median(times), 1),
            "p95_ms": round(sorted(times)[int(0.95 * (len(times) - 1))], 1),
            "first_call_incl_load_ms": round(load_and_first_ms, 1),
        }
        print(f"{model}: median {report['models'][model]['median_ms']} ms | p95 {report['models'][model]['p95_ms']} ms | "
              f"1er appel (chargement) {report['models'][model]['first_call_incl_load_ms']} ms")

    loaded = call(f"{args.base_url}/api/ps").get("models", [])
    report["loaded_after_all_calls"] = [
        {"name": m["name"], "size_mb": round(m["size"] / 1e6), "size_vram_mb": round(m.get("size_vram", 0) / 1e6)} for m in loaded]
    print("\nModeles encore charges dans Ollama (memoire) :")
    for m in report["loaded_after_all_calls"]:
        print(f"  {m['name']}: {m['size_mb']} Mo au total, dont {m['size_vram_mb']} Mo en VRAM")
    if len(loaded) < len(args.models):
        print("ATTENTION : Ollama n'a pas pu garder tous les modeles en memoire -> il les recharge a chaque requete.")

    out_dir = HERE.parent / "results"
    out_dir.mkdir(exist_ok=True)
    out = out_dir / f"latency_memory_{time.strftime('%Y%m%d-%H%M%S')}.json"
    out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print("resultat sauvegarde :", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
