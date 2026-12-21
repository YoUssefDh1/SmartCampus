import json
from scripts import baseline_a4 as a4


def test_snapshot():
    a4.check()


def test_collect(tmp_path):
    for scenario, model in [('S1',None),('S2','main'),('S3','small')]:
        folder = tmp_path/scenario
        if model:
            path = folder/'translation'/'run'
            path.mkdir(parents=True)
            metrics = dict(n=600,errors=0,bleu=1,chrf_pp=2,names_ok=1,numbers_ok=1,
                           none_accuracy=1,format_rate=1,failed_rewrites=0,p50_ms=10,p95_ms=20)
            (path/'metrics.json').write_text(json.dumps(
                {'global':metrics,'sha256':a4.sha(a4.DATA),'model':model}))
        for dataset in (a4.FR,a4.MULTI):
            path = folder/dataset.stem
            path.mkdir(parents=True)
            summary = dict(errors=0,questions=46,hit_at_k=1,recall_at_5=1,mrr=1,
                           latency_p50_s=.1,sources_on_out_of_base=0)
            (path/'rag-eval-demo.json').write_text(json.dumps(
                dict(meta=dict(rewrite_model=model),summary=summary)))
            row = a4.collect(tmp_path,scenario,model,dataset)
            assert row['scenario']==scenario and row['corpus']==dataset.stem
            assert ('bleu' in row)==bool(model)
