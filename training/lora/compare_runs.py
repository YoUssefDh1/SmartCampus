#!/usr/bin/env python3
"""A5 - Critere de reproductibilite : deux entrainements donnent le meme chrF++ (+/- 1 point).

    python compare_runs.py runs/full-seed42-r16/metrics.json runs/full-seed43-r16/metrics.json
"""
import json
import sys

if len(sys.argv) != 3:
    sys.exit(__doc__)
a, b = (json.load(open(path, encoding="utf-8")) for path in sys.argv[1:])
for key in ("train_examples", "val_examples"):
    if a[key] != b[key]:
        sys.exit(f"Les deux runs n'utilisent pas les memes donnees ({key}: {a[key]} vs {b[key]})")
diff = abs(a["lora"]["chrf_pp"] - b["lora"]["chrf_pp"])
print(f"chrF++ run 1 = {a['lora']['chrf_pp']} | run 2 = {b['lora']['chrf_pp']} | ecart = {diff:.2f}")
print(f"validation loss best : {a['val_loss_best']:.4f} vs {b['val_loss_best']:.4f}")
print("REPRODUCTIBLE (<= 1 point)" if diff <= 1 else "NON REPRODUCTIBLE (> 1 point) : verifier graines, donnees, versions (env.json)")
