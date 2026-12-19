"""A1 : comparaison locale des reformulations. Sans --run, aucun appel réseau."""
import argparse
import csv
import hashlib
import json
import math
import re
import statistics
import sys
import time
from collections import Counter
from datetime import datetime
from pathlib import Path
from urllib.request import Request, build_opener, ProxyHandler

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.agents import query_rewriter as qr

DATA = ROOT / "data/translator_eval/pilot.json"
MODELS = ["llama3.2:1b", "qwen2.5:1.5b", "gemma2:2b"]
client = build_opener(ProxyHandler({}))


def api(route, payload=None):
    body = None if payload is None else json.dumps(payload).encode()
    req = Request("http://127.0.0.1:11434/api/" + route, data=body,
                  headers={"Content-Type": "application/json"})
    with client.open(req, timeout=180) as res:
        return json.load(res)


def messages(case):
    history = qr._conversation_excerpt(case["history"])
    prefix = f"Conversation so far:\n{history}\n\n" if history else ""
    text = case["message"]
    content = prefix + qr.glossary.rewrite_hint(text) + f"Message: {text}\nQuery:"
    return [{"role": "system", "content": qr.REWRITE_PROMPT},
            {"role": "user", "content": content}]


def missing(case, output):
    normalized = re.sub(r"(?<=\d),(?=\d)", ".", output.casefold())
    absent = []
    for term in case["preserve"]:
        edge = r"\d" if term[0].isdigit() else r"\w"
        pattern = rf"(?<!{edge}){re.escape(term.casefold())}(?!{edge})"
        if not re.search(pattern, normalized):
            absent.append(term)
    return ", ".join(absent)


def validate(cases):
    expected = dict(tunisien=6, arabizi=6, anglais=5, mixte=5, suivi=5, abreviations=3)
    if Counter(c["category"] for c in cases) != expected:
        raise ValueError("Répartition inattendue")
    for field in ("id", "message"):
        if len({c[field] for c in cases}) != 30:
            raise ValueError("Doublon : " + field)
    for c in cases:
        if (bool(c["history"]) != (c["category"] == "suivi")
                or missing(c, c["reference"]) or not c["reference"].endswith("?")):
            raise ValueError(c["id"])
        messages(c)
    print("30 cas valides. Aucun modèle sollicité.")


def infer(model, case, options):
    start = time.perf_counter()
    res = api("chat", dict(model=model, messages=messages(case), stream=False,
                           options=options, keep_alive="5m"))
    ms = round(1000 * (time.perf_counter() - start), 1)
    raw = res["message"]["content"]
    parsed = qr.parse_rewrite(raw)
    if parsed and parsed.casefold() == case["message"].strip().casefold():
        parsed = None
    return dict(raw=raw, query=parsed or "", ms=ms, missing=missing(case, parsed or ""),
                truncated=res.get("done_reason") == "length")


def run(cases, args):
    installed = {m["name"]: m["digest"] for m in api("tags")["models"]}
    absent = [m for m in args.models if m not in installed]
    if absent:
        raise SystemExit("Modèles manquants : " + ", ".join(absent))
    if api("ps")["models"]:
        raise SystemExit("Des modèles sont déjà chargés. Attendre leur déchargement.")
    folder = Path(args.out).resolve() / datetime.now().strftime("%Y%m%d-%H%M%S")
    folder.mkdir(parents=True)
    print(folder, flush=True)
    options = dict(temperature=0, num_predict=qr.REWRITE_MAX_TOKENS, num_ctx=4096, seed=42)
    results = {}
    report = dict(options=options, repeats=args.repeats, results=results,
                  dataset_sha256=hashlib.sha256(DATA.read_bytes()).hexdigest(),
                  prompt=qr.REWRITE_PROMPT, ollama=api("version"))
    warmup = dict(message="How do I contact the school?", history=[], preserve=[])
    for model in args.models:
        rows = []
        try:
            cold = infer(model, warmup, options)["ms"]
            with (folder / (model.replace(":", "_") + ".csv")).open(
                    "w", encoding="utf-8-sig", newline="") as f:
                for rep in range(1, args.repeats + 1):
                    for c in cases:
                        result = infer(model, c, options)
                        row = dict(**c, **result, repetition=rep, sens_sur_2="", remarque="")
                        if not rows:
                            writer = csv.DictWriter(f, fieldnames=list(row), delimiter=";")
                            writer.writeheader()
                        writer.writerow(row)
                        f.flush()
                        rows.append(row)
                        print(model, rep, c["id"], result["ms"], "ms", flush=True)
            lat = sorted(r["ms"] for r in rows)
            results[model] = dict(digest=installed[model], cold_ms=cold, n=len(rows),
                median_ms=statistics.median(lat), p95_ms=lat[math.ceil(.95*len(lat))-1],
                parsed=sum(bool(r["query"]) for r in rows),
                missing_cases=sum(bool(r["missing"]) for r in rows),
                truncated=sum(r["truncated"] for r in rows))
            (folder / "model_comparison.json").write_text(
                json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8")
            print(results[model])
        finally:
            api("generate", dict(model=model, keep_alive=0, stream=False))
        for _ in range(30):
            if not api("ps")["models"]:
                break
            time.sleep(1)
        else:
            raise SystemExit("Déchargement non confirmé. Comparaison interrompue.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--models", nargs="+", choices=MODELS, default=MODELS)
    parser.add_argument("--repeats", type=int, choices=[1, 2, 3], default=3)
    parser.add_argument("--out", default=str(Path.home() / "SmartCampus_A1"))
    args = parser.parse_args()
    cases = json.loads(DATA.read_text(encoding="utf8"))
    validate(cases)
    if args.run:
        try:
            run(cases, args)
        except OSError as exc:
            sys.exit(f"Erreur de communication ou de fichier : {exc}")
