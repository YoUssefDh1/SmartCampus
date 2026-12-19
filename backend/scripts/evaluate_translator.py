"""A3. Score local French rewrites, from Ollama or saved ID-aligned JSONL."""
import argparse
import asyncio
import csv
import hashlib
import json
import math
import os
import re
import statistics
import sys
import time
import unicodedata

import sacrebleu
from sacrebleu.metrics import BLEU, CHRF
from collections import Counter
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.agents import query_rewriter as qr
from app.core.config import get_settings
from scripts.benchmark_models import messages
from scripts.build_translator_v2 import courses

DATA = ROOT / "data/translator_eval/a2_v2/test.jsonl"
NAMES = {name for pair in courses for name in pair}


def scores(pairs, *, signatures=None):
    """SacreBLEU corpus metrics on information requests, excluding social NONE."""
    if not pairs:
        return {"bleu": None, "chrf_pp": None}
    refs, predictions = map(list, zip(*pairs))
    result = {}
    for key, metric in (("bleu", BLEU(tokenize="13a")), ("chrf_pp", CHRF(word_order=2))):
        score = metric.corpus_score(predictions, [refs]).score
        result[key] = round(score, 4)
        if signatures is not None:
            signatures[key] = str(metric.get_signature())
    return result


def entities(text):
    text = unicodedata.normalize("NFC", text).casefold()
    return {n for n in NAMES if re.search(r"(?<!\w)"+re.escape(n.casefold())+r"(?!\w)", text)}


def numbers(text):
    # Ignore digits inside words (9adech, 2I2S). Preserve ordinals and decimal values.
    text = re.sub(r"(?<=\d)(?:ère|ème|eme|er|re|e|h)\b", "", text.casefold())
    return Counter(x.replace(",", ".") for x in re.findall(r"(?<!\w)\d+(?:[.,]\d+)?(?!\w)", text))


def evaluate(case, raw, ms=None, error=None):
    ref = case["output"]
    pred = qr.parse_rewrite(raw) or ""
    if pred.casefold() == case["input"].strip().casefold():
        pred = ""
    social = ref == "NONE"
    none = raw.strip().upper() == "NONE"
    expected, got = entities(ref), entities(pred)
    nums = numbers(ref)
    return dict(id=case["id"], language=case["language"], input=case["input"],
                history=case.get("history", []), reference=ref, raw=raw, query=pred,
                error=error, latency_ms=ms, social=social, none=none,
                missing=sorted(expected-got), added=sorted(got-expected),
                names_ok=expected == got if expected else None,
                numbers_ok=nums == numbers(pred) if nums else None,
                invented_numbers=bool(numbers(pred)-nums),
                format_ok=none if social else bool(pred and pred.endswith("?") and len(raw.strip().splitlines())==1))


def summary(rows, *, signatures=None):
    def rate(flags):
        return round(statistics.mean(flags), 5) if flags else None
    info = [r for r in rows if not r["social"]]
    lat = sorted(r["latency_ms"] for r in rows if not r["error"] and r["latency_ms"] is not None)
    result = scores([(r["reference"], r["query"]) for r in info], signatures=signatures)
    result.update(n=len(rows), errors=sum(bool(r["error"]) for r in rows),
                  none_accuracy=rate([r["none"] for r in rows if r["social"]]),
                  failed_rewrites=sum(not r["query"] for r in info),
                  format_rate=rate([r["format_ok"] for r in rows]),
                  invented_numbers=sum(r["invented_numbers"] for r in rows),
                  latency_n=len(lat), p50_ms=statistics.median(lat) if lat else None,
                  p95_ms=lat[math.ceil(.95*len(lat))-1] if lat else None)
    for key in ["numbers_ok", "names_ok"]:
        flags = [r[key] for r in info if r[key] is not None]
        result[key] = rate(flags)
        result[key+"_n"] = len(flags)
    return result


def load(path):
    data = {}
    for line in path.read_text(encoding="utf-8-sig").splitlines():
        row = json.loads(line)
        if row["id"] in data:
            raise ValueError("Identifiant répété : "+str(row["id"]))
        data[row["id"]] = row
    if not data:
        raise ValueError("Fichier vide")
    return data


async def generate(case, settings):
    # Use the same messages as A1 and expose the raw output before backend filtering.
    return await qr.llm_service.generate_reply(
        messages(dict(message=case["input"], history=case.get("history", []))),
        settings=settings, temperature=0, max_tokens=qr.REWRITE_MAX_TOKENS)


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    src = parser.add_mutually_exclusive_group(required=True)
    src.add_argument("--model")
    src.add_argument("--predictions", type=Path)
    parser.add_argument("--dataset", type=Path, default=DATA)
    parser.add_argument("--out", type=Path, default=Path.home()/"SmartCampus_A3")
    args = parser.parse_args()
    cases = load(args.dataset)
    saved = load(args.predictions) if args.predictions else None
    if saved and saved.keys()!=cases.keys():
        parser.error("Les identifiants des prédictions et des exemples doivent correspondre.")
    out = args.out.resolve()/datetime.now().strftime("%Y%m%d-%H%M%S-%f")
    report = dict(model=args.model, source=str(args.predictions or "Ollama"),
                  dataset=str(args.dataset.resolve()), sha256=hashlib.sha256(args.dataset.read_bytes()).hexdigest())
    if not saved:
        os.chdir(ROOT)
        settings = get_settings().model_copy(update={"llm_model":args.model})
        report["num_ctx"] = settings.llm_num_ctx
        start = time.perf_counter()
        await generate({"input":"Where can I contact the school?"}, settings)
        report["warmup_ms"] = round((time.perf_counter()-start)*1000, 2)
    out.mkdir(parents=True)
    print(out, flush=True)
    rows = []
    with (out/"predictions.jsonl").open("w", encoding="utf8") as f:
        for key, case in cases.items():
            if saved:
                record = saved[key]
            else:
                start = time.perf_counter()
                try:
                    record = dict(id=key,raw=await generate(case,settings))
                except qr.AIUnavailableError as exc:
                    record = dict(id=key,raw="",error=str(exc))
                record["latency_ms"] = round(1000*(time.perf_counter()-start),2)
            print(json.dumps(record,ensure_ascii=False),file=f,flush=True)
            rows.append(evaluate(case,record["raw"],record.get("latency_ms"),record.get("error")))
            if not saved and len(rows)%10==0:
                print(len(rows), "/", len(cases),flush=True)
            if not saved and len(rows)>=3 and all(r["error"] for r in rows[-3:]):
                raise SystemExit("Trois erreurs consécutives. Résultats partiels, sans score final.")
    report["sacrebleu_version"] = sacrebleu.__version__
    report["metric_signatures"] = {}
    report["global"] = summary(rows, signatures=report["metric_signatures"])
    report["by_category"] = {k: summary([r for r in rows if r["language"]==k])
                             for k in sorted({r["language"] for r in rows})}
    with (out/"details.csv").open("w",encoding="utf-8-sig",newline="") as f:
        writer = csv.DictWriter(f,fieldnames=list(rows[0]),delimiter=";")
        writer.writeheader()
        writer.writerows(rows)
    (out/"metrics.json").write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding="utf8")
    print(report["global"])
    if report["global"]["errors"]:
        raise SystemExit(1)


if __name__=="__main__":
    asyncio.run(main())
