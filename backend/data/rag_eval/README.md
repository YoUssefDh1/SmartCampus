# Évaluation du RAG (SA-57 / SA-58)

Ce dossier contient le jeu de questions qui mesure la qualité du RAG SmartCampus :
est-ce que la recherche retrouve le bon document, et est-ce que le chatbot répond
juste sans inventer.

- `questions.json` : 46 questions en français (SA-57)
- `results/` : rapports générés par `scripts/evaluate_rag.py` (non versionnés)

## Le jeu de questions

| Catégorie | Questions | Ce qu'on teste |
| --- | --- | --- |
| `formations` | 10 | parcours, débouchés, durée, langue, matières |
| `prerequis` | 9 | bac exigé, licences acceptées, langues |
| `admission` | 9 | pièces du dossier, sélection, dates limites, inscription |
| `tarifs` | 9 | frais par formation, droits d'inscription, majoration, comparaison |
| `hors_base` | 9 | informations absentes de la base : le chatbot doit le dire et ne rien inventer |

Chaque question contient :

| Champ | Rôle |
| --- | --- |
| `id` | identifiant (`FORM-01`, `TAR-03`, `HORS-02`...) |
| `categorie`, `etablissement` | regroupement des résultats |
| `question` | la question telle qu'un candidat l'écrirait |
| `repondable` | `false` pour les questions sans réponse connue |
| `documents_attendus` | fichiers de `knowledge_base` qui contiennent la réponse (motifs `*` acceptés) |
| `documents_requis` | `un` : un seul de ces fichiers suffit · `tous` : il faut les retrouver tous (comparaisons) |
| `faits_attendus` | éléments qui doivent apparaître dans la réponse ; `a\|b` = une des variantes suffit |
| `motifs_interdits` | expressions régulières qui signalent une invention (montant, date...) sur une question hors base |
| `note` | explication des pièges |

Les comparaisons ignorent la casse, les accents et la mise en forme Markdown.

### Pièges volontaires

- **PRE-02 / PRE-03** : même bac (Économie et Gestion), réponse oui pour Big Data, non pour Mécatronique.
- **PRE-04** : la spécialité demandée est à la fin de la liste, dans le 2e morceau du fichier. Teste le découpage.
- **TAR-06** : comparaison, les deux fiches doivent être retrouvées.
- **ADM-03 / HORS-01** : l'ISB publie une date limite, l'IIT non.
- **HORS-02 / HORS-09** : l'IIT publie ses frais, l'ISB non. Le chatbot ne doit pas recopier un montant IIT.
- **HORS-04** : la formation Architecture existe mais n'a pas encore de fiche dans la base.

## Lancer l'évaluation

Prérequis : PostgreSQL lancé (`docker compose up -d`), Ollama lancé, documents
ingérés (`python -m scripts.ingest_knowledge`). Toutes les commandes se lancent
depuis `backend/` avec le venv activé.

### 1. Mode `retrieval` : la recherche seule (rapide, sans LLM)

    python -m scripts.evaluate_rag --mode retrieval

Une à deux secondes par question. À lancer après chaque changement de
découpage, de modèle d'embeddings, de `RAG_TOP_K` ou de `RAG_MIN_SIMILARITY`.
Pour comparer des réglages sans toucher au `.env` :

    python -m scripts.evaluate_rag --mode retrieval --top-k 3 --min-similarity 0.4

### 2. Mode `chat` : le pipeline complet (API + LLM)

Lancer d'abord l'API (`uvicorn app.main:app`), puis :

    python -m scripts.evaluate_rag --mode chat

Chaque question ouvre sa propre session visiteur : pas de mémoire partagée entre
questions et pas de limite de messages. Sur un PC sans GPU, compter une à deux
minutes par question. Pour un premier essai, prendre un sous-ensemble :

    python -m scripts.evaluate_rag --mode chat --ids FORM-01,PRE-04,TAR-06,HORS-02
    python -m scripts.evaluate_rag --mode chat --categories tarifs,hors_base

### Résultats

Le rapport s'affiche dans le terminal et il est enregistré dans `results/` :

- `rag-eval-<mode>-<date>.md` : tableau lisible (global, par catégorie, par question)
- `rag-eval-<mode>-<date>.json` : tout le détail (sources, réponses, faits manquants)

## Les métriques

### Recherche (modes `retrieval` et `chat`, questions répondables)

| Métrique | Définition | Cible |
| --- | --- | --- |
| **Hit@k** | part des questions où un document attendu est dans les k sources (ou tous, si `documents_requis = tous`) | ≥ 90 % |
| **MRR** | moyenne de 1 / rang du premier bon document (1 = toujours en tête) | ≥ 0,8 |
| **Précision@k** | part des sources renvoyées qui sont pertinentes (bruit = sources sans rapport) | ≥ 50 % |
| **Sources hors base** | nombre moyen de sources renvoyées sur les questions sans réponse | proche de 0 |

### Réponse (mode `chat`)

| Métrique | Définition | Cible |
| --- | --- | --- |
| **Couverture des faits** | part des `faits_attendus` présents dans la réponse | ≥ 85 % |
| **Réponses exactes** | part des questions où tous les faits sont présents | ≥ 75 % |
| **Faux refus** | question répondable, mais le chatbot dit ne pas savoir et ne donne aucun fait | ≤ 5 % |
| **Abstention hors base** | part des questions hors base où le chatbot dit ne pas avoir l'information | ≥ 90 % |
| **Hallucinations hors base** | part des questions hors base où un motif interdit apparaît (montant, date, %) | 0 % |
| **Latence** | moyenne, médiane et maximum en secondes par question | ≤ 60 s |

Les cibles sont des points de départ à ajuster avec l'équipe.

### Limites à connaître

- La détection d'abstention repose sur des formulations (« pas d'information »,
  « contactez »...). Une réponse correcte formulée autrement (« Non, l'IIT ne
  propose pas médecine ») est marquée « à relire » : vérifier à la main.
- La couverture des faits vérifie la présence des éléments, pas la qualité de la
  phrase. Relire quelques réponses dans le fichier `.json`.
- Le LLM n'est pas déterministe : relancer deux fois avant de conclure sur un écart
  de quelques points.

## Faire évoluer le jeu

1. Ajouter la question dans `questions.json` avec un nouvel `id`.
2. Recopier les faits depuis le fichier source, tels qu'ils y sont écrits.
3. Lancer `pytest tests/test_rag_eval_dataset.py` : le test vérifie la structure,
   l'existence des fichiers attendus et la présence de chaque fait dans ces fichiers.
4. Quand une fiche de la base change (frais, dates), mettre à jour les questions
   concernées.
