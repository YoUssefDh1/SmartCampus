# Entraînement LoRA du modèle de reformulation (A5)

Objectif : un petit modèle (Qwen2.5-1.5B-Instruct + LoRA) qui remplace Mistral pour **une seule étape** du chat :
transformer un message tunisien / arabizi / anglais / mixte en **une requête française autonome**, ou `NONE`
pour les messages sans question. Voir `backend/app/agents/query_rewriter.py`.

## Fichiers

| Fichier | Rôle |
|---|---|
| `prepare_data.py` | `train.jsonl` / `validation.jsonl` → conversations system/user/assistant, avec **`build_rewrite_messages`** du backend (format exact du chat). Ne lit jamais `test.jsonl`. |
| `check_data.py` | Vérifications avant entraînement (fuites, test figé, cibles compatibles avec `parse_rewrite`, équilibre NONE). |
| `train.ipynb` | Colab/Kaggle : entraînement, courbe de loss, évaluation interne (chrF++, NONE), merge, GGUF Q4_K_M. |
| `compare_runs.py` | Critère de reproductibilité (2 runs, chrF++ à ±1 point). |
| `export/` | Modelfile, `check_ollama.py`, `measure_ollama.py`, README de reconstruction (A6/A7). |
| `data/` | Données générées (≈ 8 Mo, committées) + `meta.json` (empreintes). |
| `runs/` | Résultats de chaque entraînement (ignoré par git, sauf `metrics.json` copiés à la main dans `results/`). |

## Reproduire

```bash
cd backend
python ../training/lora/check_data.py          # 1. vérifications
python ../training/lora/prepare_data.py        # 2. données (option : --oversample-none 5)
python -m pytest tests/test_rewrite_messages.py -q   # 3. le format des données == le backend
```
Puis dans Colab (GPU T4) : envoyer `train_chat.jsonl`, `validation_chat.jsonl`, `meta.json` dans `/content/data/`,
ouvrir `train.ipynb`, exécuter avec `MODE="tiny"` (preuve du pipeline), puis `MODE="full"`.

## Réglages

| Paramètre | Valeur |
|---|---|
| Base | `Qwen/Qwen2.5-1.5B-Instruct` |
| LoRA | rang 16, alpha 32, dropout 0,05, cibles `q_proj k_proj v_proj o_proj` |
| Optimisation | lr 2e-4 (cosine, warmup 3 %), 3 époques, batch effectif 16, graine 42 |
| Loss | **uniquement sur la réponse de l'assistant** (+ `<|im_end|>`), le prompt est masqué (−100) |
| Longueur max | **calculée automatiquement** (≥ 512) : le prompt système seul fait plusieurs centaines de tokens ; tronquer couperait la réponse |
| Journal | `env.json` (versions), `log_history.json`, `loss.png`, `metrics.json`, `val_predictions.jsonl` |

Écarts par rapport au cahier des charges, et pourquoi :
- **Pas de TRL** : `Trainer` + masque de labels explicite = « loss sur l'assistant seulement » vérifiable (cellule 5 décode le texte supervisé), sans dépendre de la version de TRL.
- **Longueur max** : 512 est un minimum ; la valeur réellement utilisée est affichée par la cellule 5 et doit être notée ici après le premier run.

## Critères de fin
1. La validation loss baisse (cellule 8 affiche le verdict).
2. Deuxième run (graine 43) : `python compare_runs.py runs/full-seed42-r16/metrics.json runs/full-seed43-r16/metrics.json` → écart chrF++ ≤ 1.
3. Chaque nombre cité dans le rapport vient d'un fichier `metrics.json` / `results/*.json` sauvegardé.

## Règles
- `test.jsonl` ne sert ni à entraîner ni à régler (hash verrouillé dans `TEST_SHA256.txt`, contrôlé par `check_data.py`).
- Si `REWRITE_PROMPT` ou le format change → relancer `prepare_data.py` et ré-entraîner (le test `test_lora_training_data_matches_current_backend_format` casse sinon).
- Adaptateur > 50 Mo : partagé par lien (Drive), pas committé. Les `.gguf` ne sont jamais committés.

## Résultats (à remplir après les runs)

| Run | exemples train | MAX_LEN | val loss début → meilleure | chrF++ base → LoRA (validation) | NONE accuracy base → LoRA |
|---|---|---|---|---|---|
| tiny-seed42 | | | | | |
| full-seed42 | | | | | |
| full-seed43 | | | | | |
