"""Configuration centrale : toutes les valeurs viennent de l'environnement (.env)."""
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "SmartCampus AI"
    app_version: str = "0.1.0"
    environment: str = "development"  # development | production
    api_prefix: str = "/api/v1"

    # Frontend autorisé à appeler l'API (CORS)
    cors_origins: list[str] = ["http://localhost:3000"]

    # Utilisés par les autres membres (à compléter dans .env)
    database_url: str = "postgresql+psycopg://smartcampus:smartcampus@localhost:5433/smartcampus"
    db_pool_max_size: int = 10
    db_pool_timeout_seconds: float = 5.0
    jwt_secret: str = "change-me"
    jwt_algorithm: str = "HS256"
    access_token_minutes: int = 30

    # Comptes utilisateurs
    refresh_token_days: int = Field(default=7, gt=0)
    password_min_length: int = Field(default=8, gt=0)

    # Mode démo de l'authentification (tant que /auth/login n'existe pas, SA-28).
    # Actif UNIQUEMENT si ENVIRONMENT=development : l'en-tête X-Dev-Role simule un utilisateur.
    auth_dev_mode: bool = False

    # Sessions visiteur
    guest_session_ttl_hours: int = Field(default=24, gt=0)
    guest_max_messages: int = Field(default=20, gt=0)
    guest_rate_limit_per_minute: int = Field(default=5, gt=0)
    guest_purge_interval_minutes: int = Field(default=60, gt=0)

    # Mémoire conversationnelle
    memory_window_size: int = Field(default=10, gt=0)
    max_message_length: int = Field(default=2000, gt=0)

    # Ollama
    llm_base_url: str = "http://localhost:11434"
    llm_model: str = "gemma3:4b"
    llm_timeout_seconds: float = Field(default=60, gt=0)
    llm_max_tokens: int = Field(default=600, gt=0)
    llm_temperature: float = Field(default=0.2, ge=0, le=2)
    # false : les messages en tunisien (arabizi ou caractères arabes) reçoivent une
    # réponse en français, fiable avec les petits modèles. true : le modèle répond dans
    # la langue de l'étudiant (à activer seulement si le modèle la maîtrise).
    llm_reply_in_dialect: bool = False
    # Durée pendant laquelle Ollama garde les modèles en mémoire après la dernière
    # requête (« 30m », « 2h », « -1 » = toujours). Par défaut Ollama les libère après
    # 5 minutes, et le message suivant attend le rechargement.
    llm_keep_alive: str = "30m"
    # Taille du contexte (en tokens) donnée à Ollama : consignes + extraits + historique
    # doivent y tenir. Sans valeur explicite, Ollama peut tronquer le début du prompt.
    llm_num_ctx: int = Field(default=8192, ge=2048)
    # Charge les modèles dans Ollama au démarrage de l'API, en arrière-plan : le premier
    # message du chatbot n'attend plus leur chargement.
    llm_warmup_on_startup: bool = True

    # Retrieval-augmented generation
    rag_enabled: bool = False
    rag_embedding_model: str = "nomic-embed-text-v2-moe"
    rag_documents_dir: str = "data/knowledge_base"
    rag_top_k: int = Field(default=4, gt=0, le=20)
    # Seuil mesuré sur data/rag_eval (questions fr/en/tunisien/arabizi) : les questions
    # couvertes par les documents obtiennent au moins 0,60, les questions hors sujet
    # restent presque toutes sous 0,48. Sous ce seuil, aucun passage n'est jugé fiable.
    rag_min_similarity: float = Field(default=0.5, ge=-1, le=1)
    # Reformule le message (tunisien, arabizi, question de suivi) en requête française
    # autonome avant la recherche ; la recherche combine message original et reformulation.
    rag_query_rewrite: bool = True
    # Nombre de passages voisins ajoutés de chaque côté d'un résultat (0 = aucun) :
    # évite les listes coupées entre deux passages.
    rag_neighbor_chunks: int = Field(default=1, ge=0, le=3)
    # Modèle Ollama de la reformulation ; vide = même modèle que LLM_MODEL.
    rag_rewrite_model: str = ""
    # Traitement en arrière-plan de la file ingestion_job (documents publiés, modifiés,
    # retirés) par l'API. Actif seulement si RAG_ENABLED=true.
    rag_index_worker: bool = True
    # Le worker est réveillé à chaque changement ; sinon il vérifie la file à cet intervalle.
    rag_index_poll_seconds: float = Field(default=15, gt=0)
    # Un traitement « en cours » depuis plus longtemps (API arrêtée en plein travail)
    # est remis en attente.
    rag_index_stale_seconds: int = Field(default=900, ge=60)
    # Délai avant la 1re relance automatique d'un échec (doublé à chaque tentative).
    rag_index_retry_seconds: int = Field(default=30, ge=1)

    # Agent : sélection et appel des outils métier (SA-62). Les règles choisissent l'outil
    # (catalogue officiel, relais humain) ; false = chat RAG seul, comme avant.
    agent_tools_enabled: bool = True
    # Si les règles ne reconnaissent pas le besoin, le LLM choisit l'outil (un appel de plus).
    agent_tool_llm_fallback: bool = True
    # Sécurité des actions (SA-63) : budget d'appels d'outils par session visiteur sur une
    # fenêtre de temps, et délai pour confirmer une action qui modifie des données.
    agent_tool_calls_per_window: int = Field(default=15, gt=0)
    agent_tool_window_minutes: int = Field(default=10, gt=0)
    agent_confirmation_ttl_minutes: int = Field(default=10, gt=0)

    # Documents officiels
    documents_storage_dir: str = "data/official_documents"
    document_max_upload_bytes: int = Field(default=10 * 1024 * 1024, gt=0)

    # Réinitialisation du mot de passe et envoi d'e-mails (SMTP vide = lien écrit dans le journal en développement)
    frontend_base_url: str = "http://localhost:3000"
    password_reset_minutes: int = Field(default=30, gt=0)
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "SmartCampus <no-reply@smartcampus.local>"
    smtp_starttls: bool = True

    @property
    def dev_auth_enabled(self) -> bool:
        return self.auth_dev_mode and self.environment == "development"

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
