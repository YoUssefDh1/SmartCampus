"""A3 regression tests without Ollama, a GPU or a PostgreSQL instance."""
import asyncio
import json
import sys
from types import SimpleNamespace

import pytest
from scripts import evaluate_rag as rag
from scripts import evaluate_translator as tr


def test_metrics():
    ref = "Quel est le prix ?"
    assert tr.scores([(ref, ref)]) == {"bleu": 100, "chrf_pp": 100}
    assert tr.scores([(ref, "")]) == {"bleu": 0, "chrf_pp": 0}
    assert 0 < tr.scores([(ref, "Quel est le coût ?")])["bleu"] < 100
    assert tr.scores([])["bleu"] is None


def test_values():
    assert tr.numbers("9adech 3andi 2I2S 12,5 et 2e") == tr.numbers("12.5, 2")
    assert tr.entities("génie civil à l’IIT") == {"Génie Civil", "IIT"}
    assert tr.entities("IITX") == set()


def test_report():
    case = dict(id="a", language="tn", input="soumel?", output="Prix IIT 2027 ?")
    social = dict(case, output="NONE")
    rows = [tr.evaluate(case,"Prix ISB 2026 ?", 8), tr.evaluate(social,"NONE", 4),
            tr.evaluate(social,"",error="timeout"),tr.evaluate(case,"NONE", 6)]
    s = tr.summary(rows)
    assert s["none_accuracy"] == .5 and s["failed_rewrites"] == 1
    assert s["names_ok"] == s["numbers_ok"] == 0
    assert s["p50_ms"] == 6 and s["p95_ms"] == 8
    assert s["errors"] == 1


def test_duplicate_ids(tmp_path):
    f = tmp_path/"dup.jsonl"
    f.write_text('{"id":1}\n'*2)
    with pytest.raises(ValueError):
        tr.load(f)


@pytest.mark.parametrize("model,raw", [(None,None),("demo","NONE"),("demo","Question française ?")])
def test_retrieval(monkeypatch, model, raw):
    calls = []
    async def retrieve(query, settings):
        calls.append(query)
        return []
    async def generate(case, settings):
        assert settings.llm_model == model
        return raw
    monkeypatch.setitem(sys.modules,"app.services.rag_service", SimpleNamespace(retrieve=retrieve))
    monkeypatch.setattr(tr,"generate",generate)
    q = rag.load_dataset()[0]
    rows = asyncio.run(rag.run_retrieval([q],tr.get_settings(),model))
    assert not rows[0].get("error")
    assert calls == [[q["question"],raw] if raw and raw!="NONE" else q["question"]]


def test_recall():
    q = {"documents_attendus":["a","f"],"repondable":True}
    assert rag.score_retrieval(q,list("abcdef"))["recall_at_5"] == .5


def test_cli(tmp_path, monkeypatch):
    pred = tmp_path/"saved.jsonl"
    cases = tr.load(tr.DATA)
    pred.write_text("".join(json.dumps(dict(id=k,raw=c["output"]))+"\n" for k,c in cases.items()))
    monkeypatch.setattr(sys,"argv",["a3","--predictions",str(pred),"--out",str(tmp_path)])
    asyncio.run(tr.main())
    stats = json.loads(next(tmp_path.glob("*/metrics.json")).read_text())["global"]
    assert stats["n"]==600 and stats["numbers_ok"]==stats["names_ok"]==1
    assert stats["bleu"]==stats["chrf_pp"]==100 and stats["none_accuracy"]==1

    assert "tok:13a" in json.loads(next(tmp_path.glob("*/metrics.json")).read_text())["metric_signatures"]["bleu"]


def test_sacrebleu_reference():
    from sacrebleu.metrics import BLEU, CHRF
    refs = ["Puis-je entrer à l’IIT ?", "L’ISB accepte-t-elle 12,5 ?"]
    hypotheses = ["Puis-je entrer à IIT ?", ""]
    result = tr.scores(list(zip(refs, hypotheses)))
    assert result["bleu"] == round(BLEU().corpus_score(hypotheses, [refs]).score, 4)
    assert result["chrf_pp"] == round(CHRF(word_order=2).corpus_score(hypotheses, [refs]).score, 4)
