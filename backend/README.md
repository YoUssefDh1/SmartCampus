# SmartCampus AI - Backend (FastAPI)

## Lancer
    python -m venv .venv
    source .venv/bin/activate        # Windows : .venv\Scripts\activate
    pip install -r requirements.txt
    cp .env.example .env
    uvicorn app.main:app --reload

- Swagger : http://localhost:8000/docs
- ReDoc   : http://localhost:8000/redoc
- Santé   : http://localhost:8000/api/v1/health

## Ollama (LLM local)

Installez Ollama sur la machine qui exécutera le modèle, puis téléchargez un
modèle à comparer :

    ollama pull gemma3:4b
    ollama pull qwen3:8b
    ollama pull minicpm-v:latest
    ollama pull mistral:latest

Configurez `LLM_MODEL` dans `backend/.env` pour le modèle installé, par exemple
`gemma3:4b` ou `qwen3:8b`. Le backend appelle l'API Ollama locale à
`http://localhost:11434`; modifiez `LLM_BASE_URL` si Ollama tourne ailleurs.
Les sessions sont actuellement conservées en mémoire et seront perdues au
redémarrage du backend. Les appels au modèle nécessitent qu'Ollama soit lancé.

## RAG sur les sources officielles IIT/ISB

Le RAG utilise PostgreSQL/pgvector et un modèle d'embeddings Ollama séparé du
modèle de chat. Placez les documents officiels vérifiés (PDF texte, Markdown ou
texte UTF-8) dans `data/knowledge_base/`.

Depuis la racine du dépôt, lancez PostgreSQL :

    docker compose up -d

Puis depuis `backend/`, lancez Ollama et ingérez les sources :

    ollama pull nomic-embed-text-v2-moe
    python -m scripts.ingest_knowledge

Activez ensuite `RAG_ENABLED=true` dans `backend/.env` et redémarrez l'API.
`RAG_EMBEDDING_MODEL` choisit le modèle d'embeddings; `LLM_MODEL` reste libre
pour Gemma, Qwen ou un autre modèle Ollama. L'ingestion crée/actualise la table
pgvector `rag_chunks`. Si le RAG est activé sans base ou sans passages pertinents,
le backend signale l'indisponibilité ou demande une confirmation officielle au
lieu d'inventer une réponse. Après avoir changé `RAG_EMBEDDING_MODEL`, réingérez
tous les documents afin que les vecteurs de la base correspondent au modèle.
Le modèle par défaut `nomic-embed-text-v2-moe` est multilingue et prend en
charge le français. Les embeddings de requête et de document utilisent ses
préfixes de tâche recommandés. Les passages font au plus 1 200 caractères,
privilégient les limites de phrases et de paragraphes, gardent les titres
Markdown avec leur texte, et se chevauchent jusqu'à 90 caractères.



## Gestion des documents officiels

Les modèles partagés par type de document sont dans
[`backend/docs/document-templates/`](./docs/document-templates/). Ils restent
hors du dossier d'ingestion RAG; n'ingérez que les copies complétées et vérifiées.

Les routes `/api/v1/documents` sont réservées aux responsables IIT/ISB et à
l'administration pour l'écriture; la direction peut consulter. Elles acceptent
des fichiers PDF, DOCX, Markdown et texte UTF-8. Un nouveau document est créé
en brouillon; une nouvelle version importée reste inactive jusqu'à sa publication.
Publiez une version avec
`POST /api/v1/documents/{id}/versions/{version_id}/publish`; le retrait par
`DELETE /api/v1/documents/{id}` est logique et conserve l'historique.

Les fichiers sont stockés sur disque, tandis que PostgreSQL conserve les
métadonnées et le chemin relatif du fichier. `DOCUMENTS_STORAGE_DIR` configure
le répertoire (par défaut `backend/data/official_documents`) et
`DOCUMENT_MAX_UPLOAD_BYTES` fixe la limite (10 Mio par défaut). Le répertoire
est exclu de Git. Si plusieurs membres exécutent des backends séparés avec la
même base, ils doivent aussi partager ce répertoire ou le monter depuis un
stockage commun; la base seule ne transporte pas les fichiers.

En mode développement, les écritures exigent un compte du personnel existant :
utilisez un jeton de connexion ou `X-Dev-Role` avec `X-Dev-User-Id`.

## Documents académiques des candidats

Les candidats authentifiés déposent leurs relevés et descriptifs via
`POST /api/v1/candidates/me/documents` (multipart : `doc_type` vaut `transcript`
ou `subject_description`, et `file` est un PDF, JPEG ou PNG). Les fichiers sont
privés et chaque requête est limitée au candidat du jeton. Les PDF contenant du
texte sont extraits automatiquement. Pour les relevés, les matières, notes,
crédits ECTS, coefficients, semestres et informations de dossier explicitement
libellées sont récupérés lorsque leur présentation est reconnue. Pour les
descriptifs, le texte brut et les champs libellés (intitulé, objectifs, contenu,
volume horaire et crédits) sont retournés. Les lignes non reconnues sont
signalées pour vérification manuelle. Il n'y a pas d'OCR : les scans et images
doivent être vérifiés et corrigés par le candidat. Celui-ci consulte ses
documents avec `GET /api/v1/candidates/me/documents`, puis corrige les données
avec `PATCH /api/v1/candidates/me/documents/{id}/extraction` en envoyant
`{"extracted_data": {...}}`. Le texte brut extrait reste disponible dans
`extracted_text`; le fichier original peut être téléchargé via
`GET /api/v1/candidates/me/documents/{id}/download`. La documentation complète
de cette fonctionnalité figure dans le fichier racine `README70.md`.

## Pré-analyse des équivalences (SA-71)

Un candidat authentifié peut comparer son relevé au programme pédagogique actif
d'une formation d'ingénieur avec `POST /api/v1/candidates/me/equivalence-comparisons`,
en envoyant `program_id` et `curriculum_id`. L'API lit uniquement les relevés et descriptifs appartenant au
candidat connecté; le programme et le curriculum doivent être actifs et
correspondre à une formation du cycle ingénieur.

La comparaison rapproche les matières une à une à partir des intitulés, contenus,
compétences explicites, crédits et volumes horaires lorsqu'ils sont disponibles.
Le score indicatif par matière pondère ces dimensions à 30 %, 25 %, 20 %, 15 %
et 10 %; les poids des données absentes sont redistribués. Le rapprochement
retient un score d'au moins 50 % avec un recouvrement lexical d'intitulé ou de
contenu/compétences. Le taux global est pondéré par les crédits officiels; une
matière sans crédits renseignés compte pour une unité. La réponse détaille les
correspondances, les matières officielles manquantes, les matières candidat non
rapprochées et les données officielles manquantes. Le calcul est déterministe,
sans OCR ni décision automatique : il reste indicatif et doit être validé par un
responsable.

## Rapports et décision humaine (SA-72)

Chaque `POST /api/v1/candidates/me/equivalence-comparisons` enregistre désormais
un instantané immuable du résultat dans `equivalence_report`, rattaché au candidat,
à la formation et à son programme pédagogique. Le rapport est créé avec le statut
`to_review` (« à examiner »). Le candidat peut consulter ses rapports et leur
statut via `GET /api/v1/candidates/me/equivalence-comparisons`, puis ouvrir un
rapport avec `GET /api/v1/candidates/me/equivalence-comparisons/{report_id}`.

Les responsables académiques consultent la file via
`GET /api/v1/equivalence-reports` (filtre facultatif `status=to_review`,
`validated` ou `refused`). Un responsable IIT/ISB ne voit et ne décide que pour
les formations de son établissement; l'administrateur peut traiter toutes les
écoles. `PATCH /api/v1/equivalence-reports/{report_id}/decision` accepte
`{"status":"validated","decision_comment":"..."}` ou
`{"status":"refused","decision_comment":"..."}`. Une décision finale ne peut
pas être remplacée. Le décideur, la date et le commentaire sont conservés et
l'action est ajoutée au journal d'audit.

Dans l'interface, le candidat retrouve l'historique dans son espace et les
responsables disposent de **Espace responsable > Décisions d'équivalence**.
Les libellés de statut affichés sont « À examiner », « Validé » et « Refusé ».

## Préinscription candidat (SA-74)

Le candidat authentifié peut créer un brouillon incomplet avec
`POST /api/v1/preregistrations` (un objet vide `{}` est autorisé), consulter ses
brouillons avec `GET /api/v1/preregistrations/me/drafts`, puis en ouvrir un avec
`GET /api/v1/preregistrations/drafts/{draft_id}`. `PATCH
/api/v1/preregistrations/drafts/{draft_id}` sauvegarde les champs envoyés sans
effacer les autres; envoyer `null` efface un champ optionnel. Les données
d'identité (nom et email) viennent du compte candidat, qui ne peut consulter et
modifier que ses propres brouillons.

Les champs éditables sont `program_id`, `specialty_id`, `academic_year`,
`phone`, `school_level` et `declared_average`. Pour soumettre, la formation,
l'année académique, le téléphone et le niveau scolaire sont obligatoires; la
spécialité et la moyenne déclarée restent optionnelles. L'API vérifie que la
formation est active et que la spécialité appartient bien à cette formation.
`POST /api/v1/preregistrations/drafts/{draft_id}/submit` exige
`{"data_processing_consent": true}`; les champs manquants sont retournés dans
`error.details`. La soumission crée le consentement `data_processing` (version
de politique `v1`) et la préinscription finale dans une même transaction. Un
brouillon soumis devient non modifiable. Les préinscriptions soumises sont
consultables avec `GET /api/v1/preregistrations/me`.

## Créneaux et rendez-vous (SA-75)

Un intervieweur authentifié enregistre ses créneaux futurs avec
`POST /api/v1/appointments/slots` (`starts_at`, `ends_at` avec fuseau horaire
explicite, et `location_or_link` facultatif). Les créneaux qui se chevauchent
pour un même intervieweur sont refusés. `GET /api/v1/appointments/slots`
retourne au candidat uniquement les créneaux futurs libres; l'intervieweur voit
ses propres créneaux et l'administrateur peut consulter l'ensemble.

Le candidat consulte les rendez-vous de son dossier avec `GET
/api/v1/appointments/slots`, puis réserve un créneau avec
`POST /api/v1/appointments` en envoyant `{"preregistration_id":"…","slot_id":"…"}`.
La réservation est initialement `proposed` et bloque déjà le créneau. Le candidat
ou l'intervieweur associé confirme avec
`PATCH /api/v1/appointments/{appointment_id}` et `{"status":"confirmed"}`.
L'annulation via `{"status":"cancelled"}` libère le créneau; si aucun autre
rendez-vous n'est en attente ou confirmé, le statut de la préinscription revient
à celui qui précédait sa planification. Un rendez-vous peut aussi être déplacé
avec `{"slot_id":"…"}`.

Les contrôles de disponibilité sont faits dans une transaction avec verrouillage
du créneau; les index uniques PostgreSQL bloquent également les réservations
concurrentes. Ainsi, deux candidats ne peuvent pas obtenir le même créneau ni
avoir chacun un rendez-vous actif pour la même préinscription. `GET
/api/v1/appointments` liste les rendez-vous du candidat ou de l'intervieweur
connecté (l'administrateur peut consulter tous les rendez-vous). Les tables
`interview_slot` et `interview` sont déjà définies dans `schema.sql`.

Quand `RAG_ENABLED=true`, publier une version l'indexe automatiquement juste
après la réponse de l'API (tâche enregistrée dans `ingestion_job`), en
remplaçant les passages de la version précédente ; retirer un document l'enlève
de l'index. Le document renvoie `indexing_status` (`queued`, `running`,
`succeeded`, `failed`) et `indexing_message` (raison d'un échec, ou pages
ignorées d'un PDF scanné en partie). Si Ollama était arrêté pendant la
publication, l'indexation échoue et sera refaite au prochain démarrage
(`python -m scripts.ingest_knowledge --if-changed`), qui reconstruit aussi tout
l'index à partir de `RAG_DOCUMENTS_DIR` et des versions publiées. Les brouillons
ne sont pas indexés. La recherche vérifie aussi que chaque passage correspond
toujours à la version active du document; un document retiré ou remplacé cesse
donc d'être retourné même avant la prochaine ingestion. Les documents actifs
sont accessibles à tous les utilisateurs du chatbot, y compris les invités :
n'activez que des documents approuvés pour une diffusion publique.
L'extraction DOCX conserve les paragraphes de titre Word et le contenu des
tableaux. Chaque import est lu tout de suite comme le fera l'indexation : la
réponse contient `extraction_warning` si le fichier est illisible, sans texte
(scan) ou incomplet (pages sans texte sélectionnable, à OCRiser). L'import est
conservé, mais l'assistant ne pourra pas utiliser les parties signalées. À
l'ingestion, un document illisible est ignoré et listé à la fin au lieu
d'arrêter l'indexation des autres ; les pages lisibles d'un PDF scanné en partie
sont indexées.

## Évaluation comparative des modèles (SA-31–33)

Le jeu d'évaluation et le barème sont dans `data/llm_eval/`. Pour exécuter les
mêmes questions sur les deux modèles avec Ollama :

    ollama pull gemma3:4b
    ollama pull qwen3:4b
    ollama pull minicpm-v:latest
    ollama pull mistral:latest
    python scripts/benchmark_llm.py

Le rapport JSON conserve les réponses brutes, les mesures de latence et de
débit, ainsi que des champs de notation humaine. Complétez la revue selon
`data/llm_eval/README.md`; le script ne choisit pas automatiquement le meilleur
modèle. Les résultats locaux sont ignorés par Git.

Pour tester le modèle configuré via le parcours FastAPI (réponses réelles,
code-switching et mémoire entre tours), Ollama et PostgreSQL doivent être lancés.
Le test crée une vraie session visiteur et utilise PostgreSQL pour conserver
l'historique; Uvicorn n'a pas besoin d'être démarré.

Depuis la racine du dépôt, démarrez la base :

    docker compose up -d db

Puis, depuis `backend/`, appliquez le schéma et le seed avant de lancer le test :

    python -m app.db.migrate
    python -m app.db.seed

    $env:RUN_LLM_INTEGRATION="1"
    python -m pytest -q tests/integration/test_live_ollama.py

Le test appelle le modèle configuré par `LLM_MODEL`. Sans le drapeau
`RUN_LLM_INTEGRATION=1`, il est ignoré pendant les tests habituels. La détection
de langue actuelle est une heuristique conservatrice à valider et à ajuster
avec les résultats du jeu Tunisien/Arabizi; elle ne remplace pas l'évaluation
humaine.

## Tests
    python -m pytest -q

Les tests du catalogue (tests/test_catalog.py) ont besoin de PostgreSQL migré et seedé ; sinon ils sont ignorés.

## PostgreSQL
Depuis la racine du dépôt, démarrer PostgreSQL avec `docker compose up -d`.
Depuis le dossier `backend` (environnement Python activé), appliquer le schéma et charger
les données de démonstration :

    python -m app.db.migrate
    python -m app.db.seed

Les modifications de schéma ultérieures doivent être ajoutées comme fichiers SQL numérotés
dans `backend/migrations/`; une migration déjà appliquée ne doit pas être modifiée.

## Structure
    app/main.py              création de l'application
    app/core/                config, erreurs, middleware, rôles
    app/api/v1/endpoints/    routes par domaine (une par membre)
                             programs.py (public), catalog.py + catalog_pricing.py (gestion du catalogue)
    app/schemas/             schémas Pydantic (entrées / sorties)
    app/services/            logique métier (appelée par les routes)
                             catalog_service, tuition_admission_service, programs_service, db_utils
    app/models/  app/db/     base de données (Membre 2)
    app/agents/              agents LangGraph (Membre 5)

## Règle d'équipe
Une route reste fine : elle valide, appelle un service, renvoie le résultat.
Les erreurs se lèvent avec `AppError` (voir app/core/errors.py) :
    raise NotFoundError("Dossier introuvable.")

## Préinscription et rendez-vous guidés par l'agent (SA-76)

Le chat accepte une session visiteur pour les questions d'orientation et un jeton
de compte candidat pour préparer les démarches. Un visiteur doit se connecter
comme candidat pour créer ou soumettre une préinscription et réserver un entretien.
Les conversations de compte sont rattachées au candidat; les invités gardent leur
quota habituel.

L'agent recueille les champs requis de la préinscription au fil des réponses :
formation active, année universitaire, téléphone et niveau d'études. Le nom et
l'adresse e-mail sont lus depuis le compte authentifié; la moyenne déclarée est
facultative. L'agent présente le récapitulatif et demande une confirmation
explicite. Aucun brouillon, consentement ni dossier soumis n'est créé avant le
« oui ». Cette confirmation confirme aussi le consentement au traitement des
données; après accord, le brouillon est soumis via le service SA-74 dans une
transaction. « Non » annule l'action en attente.

Pour un rendez-vous, l'agent vérifie qu'une préinscription admissible existe,
affiche les créneaux futurs disponibles, demande le choix du candidat et présente
le récapitulatif du créneau choisi. La réservation n'est créée qu'après une
confirmation explicite; elle suit le flux SA-75 et commence au statut `proposed`.
Le candidat peut ensuite confirmer le rendez-vous depuis son espace.

Les étapes de ces deux parcours (questions, récapitulatif, liste des créneaux,
résultat) sont écrites par le Backend, sans LLM ni extraits RAG : un petit modèle
local oubliait sinon la consigne, répondait à côté ou recopiait son prompt. Une
réponse courte compte pour la question posée (« 2027 », « 22 123 456 », « bac »,
« 2 » pour la 2e formation ou le 2e créneau). Une autre question au milieu du
parcours (« quels sont les frais ? ») reçoit une réponse normale, suivie d'un
rappel de l'étape en cours. « annuler », « non merci », « laisse tomber » ou
« no need » arrêtent le parcours ; « non » à la moyenne facultative veut dire
« je passe ».

Le chat candidat utilise les mêmes routes `/api/v1/chat/message`,
`/api/v1/chat/sessions` et `/api/v1/chat/sessions/{id}/history`; les API SA-74 et
SA-75 restent disponibles indépendamment du chat. Les actions agent sont
journalisées et limitées à la conversation du compte qui les a demandées.
