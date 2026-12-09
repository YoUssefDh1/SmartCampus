import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import api_router
from app.core.config import get_settings
from app.core.errors import register_error_handlers
from app.core.middleware import RequestIdMiddleware
from app.db.session import close_pool
from app.services.indexing_service import run_worker
from app.services.model_warmup import warm_up_models

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

TAGS = [
    {"name": "Système", "description": "Santé du service"},
    {"name": "Auth", "description": "Sessions visiteur, comptes, connexion"},
    {"name": "Catalogue", "description": "Consultation publique : formations IIT / ISB / 2I2S / ISA, tarifs et conditions "
                                         "d'admission officiels (publiés et valides)"},
    {"name": "Gestion des formations", "description": "Responsables / admin : formations, spécialités, "
                                                      "programmes pédagogiques, matières"},
    {"name": "Tarifs et admission", "description": "Responsables / admin : frais de scolarité, modalités de "
                                                   "paiement, conditions d'admission, publication et validité"},
    {"name": "Candidats", "description": "Dossier et profil d'orientation"},
    {"name": "Conversations", "description": "Chat texte et vocal, historique"},
    {"name": "Documents", "description": "Documents officiels des établissements : métadonnées, versions, publication et fichiers"},
    {"name": "Préinscriptions", "description": "Création et suivi des préinscriptions"},
    {"name": "QCM", "description": "QCM ciblé avant l'entretien"},
    {"name": "Rendez-vous", "description": "Planification des entretiens"},
    {"name": "Statistiques", "description": "Tableaux de bord (direction, admin)"},
    {"name": "Administration", "description": "Comptes, rôles, journaux"},
]


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    warmup = None
    if settings.llm_warmup_on_startup:
        # En arrière-plan : l'API répond tout de suite, les modèles se chargent en parallèle.
        warmup = asyncio.create_task(warm_up_models(settings))
    stop_worker = asyncio.Event()
    worker = None
    if settings.rag_enabled and settings.rag_index_worker:
        # Synchronise les documents publiés / modifiés / retirés avec la base vectorielle.
        worker = asyncio.create_task(run_worker(stop_worker))
    yield
    if warmup is not None and not warmup.done():
        warmup.cancel()
    if worker is not None:
        stop_worker.set()
        try:
            # Un traitement en cours s'arrête ici ; il sera repris au prochain démarrage.
            await asyncio.wait_for(worker, timeout=5)
        except (asyncio.TimeoutError, asyncio.CancelledError):
            worker.cancel()
    close_pool()


def create_app() -> FastAPI:
    s = get_settings()
    app = FastAPI(
        title=s.app_name,
        version=s.app_version,
        description="API de la plateforme agentique d'orientation universitaire (IIT / ISB / 2I2S / ISA).",
        openapi_tags=TAGS,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )
    app.add_middleware(CORSMiddleware, allow_origins=s.cors_origins, allow_credentials=True,
                       allow_methods=["*"], allow_headers=["*"])
    app.add_middleware(RequestIdMiddleware)
    register_error_handlers(app)
    app.include_router(api_router, prefix=s.api_prefix)
    return app


app = create_app()
