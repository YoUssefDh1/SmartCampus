# Rapport – modèle de reformulation LoRA (Feature A)

> Règle : chaque nombre vient d'un fichier de résultats sauvegardé (chemin indiqué). Le test n'est jamais utilisé pour entraîner ni régler.

## 1. Quatre variantes comparées
| Variante | Source des chiffres |
|---|---|
| S1 question originale seule | `…` |
| S2 reformulation Mistral | `…` |
| S3 Qwen 2.5 1.5B avant LoRA | `…` |
| S4 Qwen 2.5 1.5B après LoRA (`smartcampus-translator`) | `…` |

| Mesure (test, 600 ex.) | S2 Mistral | S3 Qwen avant | S4 Qwen après |
|---|---|---|---|
| BLEU / chrF++ | | | |
| Noms conservés (/550) | | | |
| Nombres conservés (/100) | | | |
| NONE correct (/50) | | | |
| Format respecté (%) | | | |
| Latence médiane (ms) | | | |

| Recherche RAG (46 questions, top 5) | S1 | S2 | S3 | S4 |
|---|---|---|---|---|
| Hit@5 / Recall@5 / MRR | | | | |
| Latence médiane (s) | | | | |

Mémoire et latence avec les deux modèles chargés : `training/lora/results/latency_memory_….json`.

## 2. Cinq exemples améliorés
(id, message, avant, après, cible)

## 3. Cinq exemples encore faux
(id, message, sortie, cible, hypothèse d'explication)

## 4. Limites
- Données générées par gabarits (60 familles d'entraînement) : risque de mémorisation ; ajouter un petit jeu de phrases réelles relues à la main comme test supplémentaire.
- BLEU/chrF++ mesurent la ressemblance de surface, pas le sens.
- Exactitude de la réponse finale et capacité de dire « je ne sais pas » : non mesurées.

## 5. Recommandation
(garder Mistral / passer à Qwen+LoRA / réglage RAG_REWRITE_MODEL selon la mémoire disponible)

## 6. Reproduire
`training/lora/TRAINING.md`, `training/lora/export/README.md`.
Commandes d'évaluation (depuis `backend/`, Ollama lancé) :
```
python scripts/evaluate_translator.py --model smartcampus-translator --dataset data/translator_eval/a2_v2/test.jsonl
python scripts/evaluate_rag.py --mode retrieval --rewrite-model smartcampus-translator
```
