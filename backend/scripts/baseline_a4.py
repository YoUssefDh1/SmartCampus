"""A4 baseline. Offline checks by default. Explicit --run for real measurements."""
import argparse
import csv
import hashlib
import importlib.util
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from scripts.benchmark_models import MODELS, api
from scripts.evaluate_translator import DATA, load
from app.core.config import get_settings

FR = ROOT/"data/rag_eval/questions.json"
MULTI = FR.with_name("a4_multilingual.json")


def read(p):
    return json.loads(p.read_text(encoding="utf8"))


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def check():
    original = read(FR)["questions"]
    adapted = read(MULTI)["questions"]
    if len(original)!=46 or len({q["id"] for q in adapted})!=46:
        raise ValueError("Corpus RAG incomplet")
    for ref, variant in zip(original, adapted, strict=True):
        restored = variant.copy()
        restored["question"] = restored.pop("original_fr")
        if restored != ref or not variant["question"].strip():
            raise ValueError(ref["id"])
    if len(load(DATA))!=600 or sha(DATA)!=read(DATA.with_name("audit.json"))["test"]["sha256"]:
        raise ValueError("Le test A2 a changé.")
    print("A2 : 600 cas vérifiés. RAG : 46 paires alignées, annotations conservées.")


def execute(script, *args, env):
    subprocess.run([sys.executable, "-B", str(ROOT/"scripts"/script), *args],
                   cwd=ROOT, env=env, check=True)


def collect(folder, scenario, model, dataset):
    sub = folder/scenario
    result, = (sub/dataset.stem).glob("rag-eval-*.json")
    report = read(result)
    s = report["summary"]
    if s["errors"] or s["questions"]!=46 or report["meta"]["rewrite_model"]!=model:
        raise ValueError(f"Rapport RAG incomplet : {result}")
    row = dict(scenario=scenario, model=model or "sans reformulation", corpus=dataset.stem,
               **{k:s[k] for k in ("hit_at_k","recall_at_5","mrr","latency_p50_s","sources_on_out_of_base")})
    if model:
        path, = (sub/"translation").glob("*/metrics.json")
        metrics = read(path)
        t = metrics["global"]
        if metrics["sha256"]!=sha(DATA) or metrics["model"]!=model or t["errors"] or t["n"]!=600:
            raise ValueError("Rapport de reformulation incomplet")
        row.update({k:t[k] for k in ("bleu","chrf_pp","names_ok","numbers_ok","none_accuracy",
                                      "format_rate","failed_rewrites","p50_ms","p95_ms")})
    return row


def run(args):
    settings = get_settings()
    if not args.run:
        check()
        print("Configuration locale :", settings.llm_model, settings.rag_embedding_model)
        print("Dépendances absentes :", [k for k in ("psycopg","docx","pypdf") if not importlib.util.find_spec(k)])
        return
    check()
    if not args.selected:
        raise SystemExit("Indiquer --selected avec le modèle retenu en A1.")
    main_model = args.main_model or settings.llm_model
    embedding = args.embedding or settings.rag_embedding_model
    if main_model==args.selected:
        raise SystemExit("Choisir deux modèles distincts.")
    if settings.llm_base_url.rstrip("/") not in ("http://localhost:11434","http://127.0.0.1:11434"):
        raise SystemExit("Ce protocole utilise Ollama local sur le port 11434.")
    from app.services import rag_service  # Vérifie les imports avant toute inférence.
    with rag_service.psycopg.connect(rag_service._database_url(settings), connect_timeout=5) as conn:
        count = conn.execute("SELECT count(*) FROM rag_chunks WHERE embedding_model = %s",
                             (embedding,)).fetchone()[0]
    if not count:
        raise SystemExit("Aucun passage indexé avec ce modèle d’embedding.")
    installed = {m["name"]:m["digest"] for m in api("tags")["models"]}
    def digest(model):
        tag = model if ":" in model else model+":latest"
        if tag not in installed:
            raise SystemExit("Modèle absent : "+model)
        return installed[tag]
    models = {m:digest(m) for m in [main_model,args.selected,embedding]}
    folder = args.out/datetime.now().strftime("%Y%m%d-%H%M%S")
    folder.mkdir(parents=True)
    env = dict(os.environ, RAG_EMBEDDING_MODEL=embedding, PYTHONUTF8="1")
    manifest = dict(models=models, embedding=embedding, main=main_model, selected=args.selected,
                    top_k=5, indexed_chunks=count, sha256={p.name:sha(p) for p in (FR,MULTI,DATA)})
    (folder/"manifest.json").write_text(json.dumps(manifest,indent=2),encoding="utf8")
    rows = []
    print(folder,flush=True)
    for scenario, model in [("S1",None),("S2",main_model),("S3",args.selected)]:
        sub=folder/scenario
        for dataset in (FR,MULTI):
            execute("evaluate_rag.py","--dataset",dataset,"--top-k","5","--output-dir",sub/dataset.stem,
                    *(["--rewrite-model",model] if model else []),env=env)
            path, = (sub/dataset.stem).glob("rag-eval-*.json")
            if read(path)["summary"]["errors"]:
                raise SystemExit(f"Erreurs dans {path}. Comparaison arrêtée.")
        if model:
            execute("evaluate_translator.py","--model",model,"--out",sub/"translation",env=env)
        rows.extend(collect(folder,scenario,model,d) for d in (FR,MULTI))
    with (folder/"comparaison.csv").open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(rows[-1]),delimiter=";")
        writer.writeheader()
        writer.writerows(rows)
    print(folder/"comparaison.csv")


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run",action="store_true")
    parser.add_argument("--selected",choices=MODELS)
    parser.add_argument("--main-model")
    parser.add_argument("--embedding",help="Doit correspondre au modèle de l’index existant.")
    parser.add_argument("--out",type=Path,default=Path.home()/"SmartCampus_A4")
    args=parser.parse_args()
    args.out=args.out.resolve()
    os.chdir(ROOT)
    run(args)
