import asyncio
import hashlib
import logging
import re
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from uuid import UUID
from zipfile import BadZipFile

import psycopg
from docx import Document as WordDocument
from docx.opc.exceptions import PackageNotFoundError
from docx.table import Table
from docx.text.paragraph import Paragraph
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.core.config import Settings, get_settings
from app.core.errors import AIUnavailableError, NotFoundError
from app.services.embedding_service import embed_texts
from app.services.document_storage import resolve_stored_file

logger = logging.getLogger(__name__)

CHUNK_SIZE = 600
CHUNK_OVERLAP = 90
EMBEDDING_BATCH_SIZE = 16
MULTILINGUAL_EMBEDDING_MODEL = "nomic-embed-text-v2-moe"
RERANK_CANDIDATE_MULTIPLIER = 5
MIN_RERANK_CANDIDATES = 20
MAX_RERANK_CANDIDATES = 100
LEXICAL_RERANK_WEIGHT = 0.1
TITLE_RERANK_WEIGHT = 0.25
RRF_K = 60
SUPPORTED_SUFFIXES = {".pdf", ".docx", ".md", ".txt"}
_RERANK_STOPWORDS = frozenset(
    "a an and are as at au aux avec ce ces dans de des du elle en est et for from "
    "how i il in is it la le les of on or ou par pour que quelle quelles quel quels "
    "qui sur the this to un une was what when where which who with".split()
)
_SOURCE_TYPE_LABELS = {
    "admission": "Admission",
    "brochure": "Brochure",
    "curriculum": "Plan d'études",
}
_SOURCE_WORD_LABELS = {
    "cybersecurite": "Cybersécurité",
    "donnees": "Données",
    "embarques": "Embarqués",
    "energies": "Énergies",
    "genie": "Génie",
    "informatique": "Informatique",
    "ingenieur": "Ingénieur",
    "mecanique": "Mécanique",
    "preparatoire": "Préparatoire",
    "procedes": "Procédés",
    "reseaux": "Réseaux",
    "systemes": "Systèmes",
}


@dataclass(frozen=True)
class RetrievedChunk:
    source_id: str
    title: str
    origin: str
    page: int | None
    content: str
    similarity: float
    # Position du passage dans son document, pour aller chercher ses voisins.
    source_path: str = ""
    page_key: int = 0
    chunk_index: int | None = None


@dataclass
class IngestResult:
    chunks: int = 0
    # Documents skipped or only partly read; the rest of the index is still built.
    problems: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class DocumentChunk:
    source_path: str
    title: str
    page: int
    chunk_index: int
    content: str
    document_id: UUID | None = None
    document_version_id: UUID | None = None
    # Titre du document ajouté devant le passage pour l'embedding seulement : un
    # passage « ## Dates et frais — Frais national : 778 DT » n'indique pas de
    # quelle formation il parle ; avec le titre, la recherche peut les distinguer.
    context: str = ""

    def embedding_text(self) -> str:
        if not self.context or self.content.startswith(self.context):
            return self.content
        return f"{self.context} — {self.content}"


_MAIN_HEADING = re.compile(r"^\s{0,3}#\s+(.+?)\s*#*\s*$", re.M)


def _document_context(pages: list[tuple[int, str]], fallback_title: str) -> str:
    """Titre principal (premier « # ») du document, sinon son titre lisible."""
    for _page, text in pages:
        heading = _MAIN_HEADING.search(text)
        if heading:
            return re.sub(r"\s+", " ", f"# {heading[1]}").strip()
    return _humanize_source_title(fallback_title)


class DocumentExtractionError(ValueError):
    """Raised when a source cannot be fully converted to searchable text."""


def chunk_text(text: str, *, size: int = CHUNK_SIZE, overlap: int = CHUNK_OVERLAP) -> list[str]:
    if size <= 0 or overlap < 0 or overlap >= size:
        raise ValueError("Chunk size must be positive and overlap must be smaller than size.")
    if not text.strip():
        return []

    segments = []
    pending_heading = None
    paragraphs = re.split(r"\n[ \t]*\n+", text.replace("\r\n", "\n").replace("\r", "\n").strip())
    for paragraph in paragraphs:
        lines = paragraph.splitlines()
        heading = re.fullmatch(r"\s{0,3}#{1,6}\s+.+?\s*", lines[0]) if lines else None
        if heading:
            pending_heading = re.sub(r"\s+", " ", lines.pop(0)).strip()

        normalized = re.sub(r"\s+", " ", "\n".join(lines)).strip()
        if not normalized:
            continue

        sentences = [
            sentence.strip()
            for sentence in re.split(r"(?<=[.!?…])\s+", normalized)
            if sentence.strip()
        ]
        if pending_heading:
            sentences[0] = f"{pending_heading} — {sentences[0]}"
            pending_heading = None
        segments.extend(sentences)

    if pending_heading:
        segments.append(pending_heading)

    segments = [
        piece
        for segment in segments
        for piece in _split_oversized_segment(segment, size=size, overlap=overlap)
    ]

    chunks = []
    current = []
    for segment in segments:
        if current and len(" ".join([*current, segment])) > size:
            chunks.append(" ".join(current))
            carried = []
            for previous in reversed(current):
                candidate = " ".join([previous, *carried])
                if len(candidate) > overlap:
                    break
                carried.insert(0, previous)
            current = carried
            while current and len(" ".join([*current, segment])) > size:
                current.pop(0)
        current.append(segment)
    if current:
        chunks.append(" ".join(current))
    return chunks


def _split_oversized_segment(segment: str, *, size: int, overlap: int) -> list[str]:
    if len(segment) <= size:
        return [segment]

    pieces = []
    start = 0
    while start < len(segment):
        end = min(start + size, len(segment))
        if end < len(segment):
            boundary = segment.rfind(" ", start + size // 2, end)
            if boundary > start:
                end = boundary
        pieces.append(segment[start:end].strip())
        if end == len(segment):
            break

        next_start = max(start + 1, end - overlap)
        boundary = segment.find(" ", next_start, end)
        if boundary >= 0:
            next_start = boundary + 1
        start = next_start
    return pieces


def _embedding_inputs(texts: list[str], *, task: str, settings: Settings) -> list[str]:
    model_name = settings.rag_embedding_model.split(":", 1)[0].casefold()
    if model_name == MULTILINGUAL_EMBEDDING_MODEL:
        prefix = f"search_{task}: "
        return [f"{prefix}{text}" for text in texts]
    return texts


def _knowledge_base_path(settings: Settings) -> Path:
    directory = Path(settings.rag_documents_dir)
    if not directory.is_absolute():
        directory = Path(__file__).resolve().parents[2] / directory
    return directory


def _read_document(path: Path) -> list[tuple[int, str]]:
    """Strict reading: any page without selectable text is an error."""
    pages, empty_pages = _extract_document(path)
    if empty_pages:
        raise DocumentExtractionError(_incomplete_pdf_message(path.name, empty_pages))
    return pages


def _incomplete_pdf_message(filename: str, empty_pages: list[int]) -> str:
    pages_text = ", ".join(map(str, empty_pages))
    return (
        f"PDF extraction may be incomplete for '{filename}': "
        f"no selectable text on page(s) {pages_text}; pages may be blank or scanned."
    )


def _read_document_for_index(path: Path, label: str) -> tuple[list[tuple[int, str]], str | None]:
    """Lenient reading used for indexing: readable pages of a partly scanned PDF are kept,
    and the missing pages are reported instead of blocking the document."""
    pages, empty_pages = _extract_document(path)
    if not any(text.strip() for _page, text in pages):
        raise DocumentExtractionError(f"No selectable text could be extracted from document: {label}")
    warning = _incomplete_pdf_message(label, empty_pages) if empty_pages else None
    return pages, warning


def inspect_document(path: Path, filename: str) -> str | None:
    """Check an uploaded file the way the indexer will read it.

    Returns a message for the manager when the chatbot will not be able to use all or
    part of the document, or None when the text is fully readable.
    """
    try:
        pages, empty_pages = _extract_document(path)
    except (DocumentExtractionError, UnicodeDecodeError, OSError):
        return (
            f"Le fichier « {filename} » est illisible : l'assistant ne pourra pas l'utiliser. "
            "Vérifiez qu'il n'est pas endommagé, puis importez une nouvelle version."
        )
    if not any(text.strip() for _page, text in pages):
        return (
            f"Aucun texte n'a pu être extrait de « {filename} » (document scanné ou vide ?). "
            "L'assistant ne pourra pas l'utiliser : importez une version avec du texte sélectionnable."
        )
    if empty_pages:
        pages_text = ", ".join(map(str, empty_pages))
        label = "la page" if len(empty_pages) == 1 else "les pages"
        return (
            f"Extraction incomplète pour « {filename} » : aucun texte sur {label} {pages_text} "
            "(pages vides ou scannées). Le reste du document sera utilisé par l'assistant."
        )
    return None


def _extract_document(path: Path) -> tuple[list[tuple[int, str]], list[int]]:
    """Return the readable pages and the numbers of PDF pages without selectable text."""
    if path.suffix.lower() == ".pdf":
        try:
            pages = list(PdfReader(str(path)).pages)
            if not pages:
                raise DocumentExtractionError(f"PDF has no pages: {path.name}")

            extracted = []
            empty_pages = []
            for page_number, page in enumerate(pages, start=1):
                text = page.extract_text() or ""
                if text.strip():
                    extracted.append((page_number, text))
                else:
                    empty_pages.append(page_number)
        except DocumentExtractionError:
            raise
        except (PdfReadError, OSError, EOFError, ValueError) as exc:
            raise DocumentExtractionError(
                f"Unable to read PDF '{path.name}': {exc}"
            ) from exc
        return extracted, empty_pages

    if path.suffix.lower() == ".docx":
        try:
            document = WordDocument(str(path))
            blocks = []
            for item in document.iter_inner_content():
                if isinstance(item, Paragraph):
                    text = item.text.strip()
                    if not text:
                        continue
                    style_name = item.style.name.casefold() if item.style else ""
                    heading = re.fullmatch(r"(?:heading|titre)\s+([1-6])", style_name)
                    if heading:
                        text = f"{'#' * int(heading[1])} {text}"
                    elif style_name in {"title", "titre"}:
                        text = f"# {text}"
                    elif style_name in {"subtitle", "sous-titre"}:
                        text = f"## {text}"
                    blocks.append(text)
                elif isinstance(item, Table):
                    for row in item.rows:
                        cells = [re.sub(r"\s+", " ", cell.text).strip() for cell in row.cells]
                        if any(cells):
                            blocks.append(" | ".join(cells))
            text = "\n\n".join(blocks)
        except (BadZipFile, PackageNotFoundError, OSError, KeyError, ValueError) as exc:
            raise DocumentExtractionError(
                f"Unable to read DOCX '{path.name}': {exc}"
            ) from exc

        if not text.strip():
            raise DocumentExtractionError(f"No extractable text found in DOCX: {path.name}")
        return [(0, text)], []

    try:
        return [(0, path.read_text(encoding="utf-8"))], []
    except UnicodeDecodeError as exc:
        raise DocumentExtractionError(f"Text file is not valid UTF-8: {path.name}") from exc


def _document_chunks(root: Path, problems: list[str] | None = None) -> list[DocumentChunk]:
    files = sorted(
        path for path in root.rglob("*")
        if path.is_file()
        and path.name.casefold() != "readme.md"
        and path.suffix.lower() in SUPPORTED_SUFFIXES
    )
    if not files:
        raise FileNotFoundError(
            f"No PDF, DOCX, Markdown, or text documents found in the knowledge-base folder: {root}"
        )

    chunks: list[DocumentChunk] = []
    for path in files:
        try:
            pages, warning = _read_document_for_index(path, path.name)
        except DocumentExtractionError as exc:
            _report_problem(problems, f"Skipped: {exc}")
            continue
        if warning:
            _report_problem(problems, warning)
        chunks.extend(_chunks_for_pages(
            pages, source_path=path.relative_to(root).as_posix(), title=_folder_file_title(path.stem, pages),
        ))
    return chunks


def _folder_file_title(stem: str, pages: list[tuple[int, str]]) -> str:
    """Titre affiché d'un fichier du dossier : « iit-genie-civil-brochure » reste tel quel (son
    titre lisible est construit à l'affichage) ; un autre nom prend le titre principal du
    document, plus parlant que le nom de fichier."""
    if _humanize_source_title(stem) != stem:
        return stem
    for _page, text in pages:
        heading = _MAIN_HEADING.search(text)
        if heading:
            return re.sub(r"\s+", " ", heading[1]).strip()
    return stem


def _report_problem(problems: list[str] | None, message: str) -> None:
    logger.warning("RAG ingestion: %s", message)
    if problems is not None:
        problems.append(message)


def _chunks_for_pages(
    pages: list[tuple[int, str]],
    *,
    source_path: str,
    title: str,
    document_id: UUID | None = None,
    document_version_id: UUID | None = None,
) -> list[DocumentChunk]:
    context = _document_context(pages, title)
    return [
        DocumentChunk(
            source_path=source_path,
            title=title,
            page=page,
            chunk_index=index,
            content=content,
            document_id=document_id,
            document_version_id=document_version_id,
            context=context,
        )
        for page, text in pages
        for index, content in enumerate(chunk_text(text))
    ]


PUBLISHED_DOCUMENTS_SQL = """
    SELECT d.id, d.current_version_id, d.title, v.original_filename, v.storage_path
    FROM document_source AS d
    JOIN document_version AS v ON v.id = d.current_version_id
    WHERE d.status = 'active'
      AND d.deleted_at IS NULL
"""


def _published_rows_chunks(rows, settings: Settings, problems: list[str] | None) -> list[DocumentChunk]:
    chunks: list[DocumentChunk] = []
    for document_id, version_id, title, filename, storage_path in rows:
        try:
            path = resolve_stored_file(storage_path, settings=settings)
            pages, warning = _read_document_for_index(path, filename)
        except (DocumentExtractionError, NotFoundError) as exc:
            _report_problem(problems, f"Skipped '{title}' ({filename}): {exc}")
            continue
        if warning:
            _report_problem(problems, warning)
        chunks.extend(_chunks_for_pages(
            pages, source_path=storage_path, title=title,
            document_id=document_id, document_version_id=version_id,
        ))
    return chunks


def _published_document_chunks(settings: Settings, problems: list[str] | None = None) -> list[DocumentChunk]:
    with psycopg.connect(_database_url(settings)) as connection:
        rows = connection.execute(f"{PUBLISHED_DOCUMENTS_SQL} ORDER BY d.id").fetchall()
    return _published_rows_chunks(rows, settings, problems)


def _database_url(settings: Settings) -> str:
    return settings.database_url.replace("postgresql+psycopg://", "postgresql://", 1)


def _vector_literal(vector: list[float]) -> str:
    return "[" + ",".join(format(value, ".8g") for value in vector) + "]"


def _lexical_terms(text: str) -> set[str]:
    terms = set()
    for token in re.findall(r"[^\W_]+", text.casefold()):
        if len(token) <= 2 or token in _RERANK_STOPWORDS:
            continue
        if len(token) > 4 and token.endswith("s"):
            token = token[:-1]
        terms.add(token)
    return terms


def program_page_name(chunk: RetrievedChunk) -> str | None:
    """Nom de la formation d'une fiche (« iit-big-data-analyse-donnees-admission.md » ->
    « big data analyse donnees »), ou None pour un document général (« conditions générales
    de frais », guide téléversé…)."""
    stem = Path(chunk.origin or chunk.source_path or "").stem
    if not stem or _humanize_source_title(stem) == stem:
        return None
    return " ".join(stem.casefold().split("-")[1:-1])


def is_program_page(chunk: RetrievedChunk) -> bool:
    return program_page_name(chunk) is not None


def _humanize_source_title(title: str) -> str:
    parts = title.casefold().split("-")
    # Fichiers nommés « <établissement>-<formation>-<type>.md », quel que soit l'établissement.
    if len(parts) < 3 or not parts[0].isalnum():
        return title

    source_type = _SOURCE_TYPE_LABELS.get(parts[-1])
    if source_type is None:
        return title

    program_name = " ".join(
        _SOURCE_WORD_LABELS.get(word, word.capitalize())
        for word in parts[1:-1]
    )
    return f"{source_type} — {program_name} ({parts[0].upper()})"


def _rerank_score(query_terms: set[str], chunk: RetrievedChunk) -> float:
    if not query_terms:
        return chunk.similarity
    title_terms = _lexical_terms(f"{chunk.title} {chunk.origin}")
    chunk_terms = _lexical_terms(chunk.content)
    lexical_coverage = len(query_terms & chunk_terms) / len(query_terms)
    title_coverage = len(query_terms & title_terms) / len(query_terms)
    return (
        chunk.similarity
        + LEXICAL_RERANK_WEIGHT * lexical_coverage
        + TITLE_RERANK_WEIGHT * title_coverage
    )


def _rerank_chunks(
    query: str,
    chunks: list[RetrievedChunk],
    top_k: int,
) -> list[RetrievedChunk]:
    query_terms = _lexical_terms(query)
    if not query_terms:
        return chunks[:top_k]
    return sorted(
        chunks,
        key=lambda chunk: (
            -_rerank_score(query_terms, chunk),
            -chunk.similarity,
            chunk.origin,
            chunk.page or 0,
        ),
    )[:top_k]


def _merge_ranked(
    candidates_by_query: list[tuple[str, list[RetrievedChunk]]],
    top_k: int,
) -> list[RetrievedChunk]:
    """Fuse the ranked results of several queries (reciprocal rank fusion).

    Typically the student's own words and their French rewrite. Each list
    counts by rank, not raw similarity: a French rewrite always scores higher
    against French documents, so comparing raw scores would let a misread
    rewrite bury what the original message found. A chunk found by both
    queries rises to the top.
    """
    fused: dict[tuple[str, int | None, str], list] = {}
    for query, chunks in candidates_by_query:
        query_terms = _lexical_terms(query)
        ranked = _rerank_chunks(query, chunks, len(chunks))
        for rank, chunk in enumerate(ranked, start=1):
            key = (chunk.source_id, chunk.page, chunk.content)
            score = _rerank_score(query_terms, chunk)
            entry = fused.setdefault(key, [0.0, chunk, score])
            entry[0] += 1 / (RRF_K + rank)
            if score > entry[2]:
                entry[1], entry[2] = chunk, score
    ordered = sorted(
        fused.values(),
        key=lambda item: (-item[0], -item[2], item[1].origin, item[1].page or 0),
    )
    return [chunk for _fused, chunk, _score in ordered[:top_k]]


def _initialize_schema(settings: Settings, embedding_dimensions: int) -> None:
    if not 1 <= embedding_dimensions <= 16000:
        raise ValueError("Embedding dimensions must be between 1 and 16000.")

    with psycopg.connect(_database_url(settings)) as connection:
        connection.execute("CREATE EXTENSION IF NOT EXISTS vector")
        connection.execute(
            f"""
            CREATE TABLE IF NOT EXISTS rag_chunks (
                source_id TEXT PRIMARY KEY,
                source_path TEXT NOT NULL,
                title TEXT NOT NULL,
                page INTEGER NOT NULL,
                chunk_index INTEGER NOT NULL,
                content TEXT NOT NULL,
                embedding_model TEXT NOT NULL,
                embedding vector({embedding_dimensions}) NOT NULL,
                document_id UUID,
                document_version_id UUID,
                UNIQUE (source_path, page, chunk_index)
            )
            """
        )
        connection.execute(
            "ALTER TABLE rag_chunks ADD COLUMN IF NOT EXISTS embedding_model TEXT"
        )
        connection.execute(
            "ALTER TABLE rag_chunks ADD COLUMN IF NOT EXISTS document_id UUID"
        )
        connection.execute(
            "ALTER TABLE rag_chunks ADD COLUMN IF NOT EXISTS document_version_id UUID"
        )
        embedding_type = connection.execute(
            """
            SELECT format_type(attribute.atttypid, attribute.atttypmod)
            FROM pg_attribute AS attribute
            WHERE attribute.attrelid = 'public.rag_chunks'::regclass
              AND attribute.attname = 'embedding'
              AND NOT attribute.attisdropped
            """
        ).fetchone()[0]
        expected_type = f"vector({embedding_dimensions})"
        if embedding_type == "vector":
            connection.execute(
                f"""
                ALTER TABLE rag_chunks
                ALTER COLUMN embedding TYPE {expected_type}
                USING embedding::{expected_type}
                """
            )
        elif embedding_type != expected_type:
            raise ValueError(
                f"rag_chunks uses {embedding_type}, but the configured embedding model "
                f"produces {expected_type}. Rebuild the RAG index before changing embedding models."
            )
        if embedding_dimensions <= 2000:
            connection.execute(
                """
                CREATE INDEX IF NOT EXISTS rag_chunks_embedding_idx
                ON rag_chunks USING hnsw (embedding vector_cosine_ops)
                """
            )


def _store_document_chunks(
    source_path: str,
    chunks: list[DocumentChunk],
    embeddings: list[list[float]],
    settings: Settings,
    *,
    document_id: UUID | None = None,
) -> None:
    with psycopg.connect(_database_url(settings)) as connection:
        with connection.transaction():
            connection.execute("DELETE FROM rag_chunks WHERE source_path = %s", (source_path,))
            if document_id is not None:
                # Passages of the document's previous published version (other file path).
                connection.execute("DELETE FROM rag_chunks WHERE document_id = %s", (document_id,))
            with connection.cursor() as cursor:
                cursor.executemany(
                    """
                    INSERT INTO rag_chunks
                        (source_id, source_path, title, page, chunk_index, content, embedding_model,
                         embedding, document_id, document_version_id)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s::vector, %s, %s)
                    """,
                    [
                        (
                            hashlib.sha256(
                                f"{chunk.source_path}:{chunk.page}:{chunk.chunk_index}".encode("utf-8")
                            ).hexdigest(),
                            chunk.source_path,
                            chunk.title,
                            chunk.page,
                            chunk.chunk_index,
                            chunk.content,
                            settings.rag_embedding_model,
                            _vector_literal(embedding),
                            chunk.document_id,
                            chunk.document_version_id,
                        )
                        for chunk, embedding in zip(chunks, embeddings, strict=True)
                    ],
                )


class _Embedder:
    """Embeds passages in batches and creates the vector table on the first batch."""

    def __init__(self, config: Settings):
        self.config = config
        self.dimensions: int | None = None

    async def embed(self, chunks: list[DocumentChunk]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for start in range(0, len(chunks), EMBEDDING_BATCH_SIZE):
            batch = chunks[start:start + EMBEDDING_BATCH_SIZE]
            embeddings = await embed_texts(
                _embedding_inputs(
                    [chunk.embedding_text() for chunk in batch],
                    task="document",
                    settings=self.config,
                ),
                settings=self.config,
            )
            if len(embeddings) != len(batch):
                raise AIUnavailableError("Le nombre de vecteurs ne correspond pas au nombre de passages.")
            batch_dimensions = {len(embedding) for embedding in embeddings}
            if len(batch_dimensions) != 1:
                raise AIUnavailableError("Le modèle a renvoyé des vecteurs de dimensions différentes.")
            current_dimensions = batch_dimensions.pop()
            if self.dimensions is None:
                self.dimensions = current_dimensions
                await asyncio.to_thread(_initialize_schema, self.config, current_dimensions)
            elif current_dimensions != self.dimensions:
                raise AIUnavailableError("La dimension des vecteurs a changé pendant l'ingestion.")
            vectors.extend(embeddings)
        return vectors


async def ingest_documents(*, settings: Settings | None = None) -> IngestResult:
    """Rebuild the index from the knowledge-base folder and every published document.

    An unreadable document is skipped and listed in `problems`: it no longer blocks
    the indexing of the others.
    """
    config = settings or get_settings()
    root = _knowledge_base_path(config)
    if not root.is_dir():
        raise FileNotFoundError(f"Knowledge-base folder does not exist: {root}")
    result = IngestResult()
    chunks = _document_chunks(root, result.problems)
    chunks.extend(await asyncio.to_thread(_published_document_chunks, config, result.problems))

    grouped: dict[str, list[DocumentChunk]] = {}
    for chunk in chunks:
        grouped.setdefault(chunk.source_path, []).append(chunk)

    embedder = _Embedder(config)
    for source_path, document_chunks in grouped.items():
        document_embeddings = await embedder.embed(document_chunks)
        await asyncio.to_thread(
            _store_document_chunks,
            source_path,
            document_chunks,
            document_embeddings,
            config,
        )
        result.chunks += len(document_chunks)
    return result


def prune_missing_files(settings: Settings | None = None) -> int:
    """Drop the passages of knowledge-base files that were renamed or deleted.

    Only folder files (no `document_id`) are concerned; a file still on disk keeps its passages
    even if it could not be read this time. Run by the ingestion command, against the real
    folder: never call it with a temporary folder on a shared database.
    """
    config = settings or get_settings()
    root = _knowledge_base_path(config)
    if not root.is_dir():
        return 0
    present = [path.relative_to(root).as_posix() for path in root.rglob("*") if path.is_file()]
    with psycopg.connect(_database_url(config)) as connection:
        cursor = connection.execute(
            "DELETE FROM rag_chunks WHERE document_id IS NULL AND NOT (source_path = ANY(%s))",
            (present,),
        )
        return cursor.rowcount


async def index_document(
    document_id: UUID,
    *,
    settings: Settings | None = None,
    on_step: Callable[[str], Awaitable[None]] | None = None,
) -> IngestResult:
    """Bring the index in line with the document's current state.

    A published document gets the passages of its current version, replacing those of
    any previous version in one transaction (running it twice never duplicates them).
    A document that is not published (draft, withdrawn, archived) loses its passages.
    `on_step` is told each step: extract, chunk, embed, index, or cleanup.
    Raises DocumentExtractionError when no text can be read from the file.
    """
    config = settings or get_settings()

    async def step(name: str) -> None:
        if on_step is not None:
            await on_step(name)

    def load_rows():
        with psycopg.connect(_database_url(config)) as connection:
            return connection.execute(
                f"{PUBLISHED_DOCUMENTS_SQL} AND d.id = %s", (document_id,)
            ).fetchall()

    rows = await asyncio.to_thread(load_rows)
    if not rows:
        await step("cleanup")
        await asyncio.to_thread(remove_document_chunks, document_id, settings=config)
        return IngestResult()

    _id, version_id, title, filename, storage_path = rows[0]
    await step("extract")
    path = resolve_stored_file(storage_path, settings=config)
    pages, warning = await asyncio.to_thread(_read_document_for_index, path, filename)
    result = IngestResult(problems=[warning] if warning else [])
    await step("chunk")
    chunks = _chunks_for_pages(
        pages, source_path=storage_path, title=title,
        document_id=document_id, document_version_id=version_id,
    )
    await step("embed")
    embeddings = await _Embedder(config).embed(chunks)
    await step("index")
    await asyncio.to_thread(
        lambda: _store_document_chunks(storage_path, chunks, embeddings, config, document_id=document_id)
    )
    result.chunks = len(chunks)
    return result


def remove_document_chunks(document_id: UUID, *, settings: Settings | None = None) -> None:
    config = settings or get_settings()
    with psycopg.connect(_database_url(config)) as connection:
        if connection.execute("SELECT to_regclass('public.rag_chunks') IS NOT NULL").fetchone()[0]:
            connection.execute("DELETE FROM rag_chunks WHERE document_id = %s", (document_id,))


# À incrémenter quand le découpage ou le texte envoyé au modèle d'embeddings change
# (ex. 2 : titre du document ajouté devant chaque passage). Force une réingestion
# chez tous les membres de l'équipe au prochain démarrage.
# 3 : titre principal du document pour les fichiers sans type reconnu dans leur nom.
INGEST_FORMAT_VERSION = 3


def ingest_fingerprint(settings: Settings) -> str:
    """Empreinte de tout ce qui détermine le contenu de l'index RAG.

    Si elle n'a pas changé depuis la dernière ingestion, réingérer ne servirait à
    rien : `scripts.ingest_knowledge --if-changed` saute alors l'étape (~1 min).
    """
    digest = hashlib.sha256()
    digest.update(
        f"{INGEST_FORMAT_VERSION}|{settings.rag_embedding_model}|{CHUNK_SIZE}|{CHUNK_OVERLAP}".encode()
    )
    root = _knowledge_base_path(settings)
    if root.is_dir():
        for path in sorted(root.rglob("*")):
            if (path.is_file() and path.name.casefold() != "readme.md"
                    and path.suffix.lower() in SUPPORTED_SUFFIXES):
                digest.update(path.relative_to(root).as_posix().encode())
                # Fins de ligne normalisées : même empreinte sous Windows et Linux.
                digest.update(hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).digest())
    with psycopg.connect(_database_url(settings)) as connection:
        rows = connection.execute(
            """
            SELECT id::text, current_version_id::text FROM document_source
            WHERE status = 'active' AND deleted_at IS NULL ORDER BY id
            """
        ).fetchall()
    for document_id, version_id in rows:
        digest.update(f"doc:{document_id}:{version_id}".encode())
    return digest.hexdigest()


def stored_ingest_fingerprint(settings: Settings) -> str | None:
    with psycopg.connect(_database_url(settings)) as connection:
        exists = connection.execute("SELECT to_regclass('public.rag_ingest_state') IS NOT NULL").fetchone()[0]
        if not exists:
            return None
        row = connection.execute("SELECT fingerprint FROM rag_ingest_state WHERE id = 1").fetchone()
    return row[0] if row else None


def store_ingest_fingerprint(settings: Settings, fingerprint: str) -> None:
    with psycopg.connect(_database_url(settings)) as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS rag_ingest_state (
                id integer PRIMARY KEY CHECK (id = 1),
                fingerprint char(64) NOT NULL,
                ingested_at timestamptz NOT NULL DEFAULT now()
            )
            """
        )
        connection.execute(
            """
            INSERT INTO rag_ingest_state (id, fingerprint) VALUES (1, %s)
            ON CONFLICT (id) DO UPDATE SET fingerprint = EXCLUDED.fingerprint, ingested_at = now()
            """,
            (fingerprint,),
        )


def _search(
    vectors: list[list[float]],
    queries: list[str],
    top_k: int,
    min_similarity: float,
    settings: Settings,
) -> list[RetrievedChunk]:
    candidate_limit = min(
        max(top_k * RERANK_CANDIDATE_MULTIPLIER, MIN_RERANK_CANDIDATES),
        MAX_RERANK_CANDIDATES,
    )
    with psycopg.connect(_database_url(settings)) as connection:
        candidates_by_query = [
            (query, _candidates(connection, vector, candidate_limit, min_similarity, settings))
            for vector, query in zip(vectors, queries, strict=True)
        ]
        if len(candidates_by_query) == 1:
            query, candidates = candidates_by_query[0]
            hits = _rerank_chunks(query, candidates, top_k)
        else:
            hits = _merge_ranked(candidates_by_query, top_k)
        if settings.rag_neighbor_chunks <= 0:
            return _merge_same_document(hits)
        neighbors = _fetch_neighbors(connection, hits, settings.rag_neighbor_chunks, settings)
    return _merge_same_document(_expand_with_neighbors(hits, neighbors, settings.rag_neighbor_chunks))


def _merge_same_document(hits: list[RetrievedChunk]) -> list[RetrievedChunk]:
    """Un seul extrait par document (et par page) : ses passages sont réunis au rang du meilleur.

    Le numéro [n] cité par le modèle est aussi la source affichée : sans cette fusion, deux
    passages éloignés d'une même fiche apparaîtraient comme deux sources au même titre.
    """
    merged: list[RetrievedChunk] = []
    position: dict[tuple[str, int], int] = {}
    for hit in hits:
        key = (hit.source_path or hit.source_id, hit.page_key)
        if key not in position:
            position[key] = len(merged)
            merged.append(hit)
            continue
        first = merged[position[key]]
        merged[position[key]] = RetrievedChunk(
            source_id=first.source_id, title=first.title, origin=first.origin, page=first.page,
            content=f"{first.content}\n[…]\n{hit.content}", similarity=first.similarity,
            source_path=first.source_path, page_key=first.page_key, chunk_index=first.chunk_index,
        )
    return merged


def _fetch_neighbors(
    connection: psycopg.Connection,
    hits: list[RetrievedChunk],
    radius: int,
    settings: Settings,
) -> dict[tuple[str, int], dict[int, str]]:
    """Contenu des passages voisins de chaque résultat, par document et page."""
    wanted: dict[tuple[str, int], set[int]] = {}
    for hit in hits:
        if hit.chunk_index is None:
            continue
        indexes = wanted.setdefault((hit.source_path, hit.page_key), set())
        indexes.update(range(hit.chunk_index - radius, hit.chunk_index + radius + 1))

    found: dict[tuple[str, int], dict[int, str]] = {}
    for (source_path, page), indexes in wanted.items():
        rows = connection.execute(
            """
            SELECT chunk_index, content
            FROM rag_chunks
            WHERE source_path = %s AND page = %s AND embedding_model = %s
              AND chunk_index = ANY(%s)
            """,
            (source_path, page, settings.rag_embedding_model, sorted(i for i in indexes if i >= 0)),
        ).fetchall()
        found[(source_path, page)] = {row[0]: row[1] for row in rows}
    return found


def _join_chunks(texts: list[str]) -> str:
    """Recolle des passages consécutifs sans répéter leur chevauchement."""
    joined = texts[0]
    for text in texts[1:]:
        overlap = 0
        for size in range(min(len(joined), len(text), CHUNK_OVERLAP + CHUNK_SIZE // 2), 9, -1):
            if joined.endswith(text[:size]):
                overlap = size
                break
        joined = f"{joined} {text[overlap:].lstrip()}" if overlap < len(text) else joined
    return joined


def _expand_with_neighbors(
    hits: list[RetrievedChunk],
    neighbors: dict[tuple[str, int], dict[int, str]],
    radius: int,
) -> list[RetrievedChunk]:
    """Ajoute à chaque résultat le passage qui le précède et celui qui le suit.

    Les fiches découpent une liste ou une section sur plusieurs passages (liste des
    licences acceptées, débouchés placés après les modules) : sans les voisins, le
    modèle reçoit une liste coupée et complète le reste de lui-même. Deux résultats
    du même document qui se touchent sont fusionnés en un seul extrait, au rang du
    meilleur des deux.
    """
    expanded: list[RetrievedChunk] = []
    windows: list[set[int]] = []
    for hit in hits:
        chunks = neighbors.get((hit.source_path, hit.page_key), {})
        if hit.chunk_index is None or not chunks:
            expanded.append(hit)
            windows.append(set())
            continue
        window = {
            index for index in range(hit.chunk_index - radius, hit.chunk_index + radius + 1)
            if index in chunks
        } | {hit.chunk_index}
        merged_into = next(
            (
                position for position, previous in enumerate(expanded)
                if previous.source_path == hit.source_path
                and previous.page_key == hit.page_key
                and windows[position]
                and min(window) <= max(windows[position]) + 1
                and min(windows[position]) <= max(window) + 1
            ),
            None,
        )
        if merged_into is not None:
            window |= windows[merged_into]
            base = expanded[merged_into]
        else:
            base = hit
        contents = {**chunks, hit.chunk_index: hit.content}
        content = _join_chunks([contents[index] for index in sorted(window) if index in contents])
        updated = RetrievedChunk(
            source_id=base.source_id, title=base.title, origin=base.origin, page=base.page,
            content=content, similarity=base.similarity, source_path=base.source_path,
            page_key=base.page_key, chunk_index=base.chunk_index,
        )
        if merged_into is not None:
            expanded[merged_into] = updated
            windows[merged_into] = window
        else:
            expanded.append(updated)
            windows.append(window)
    return expanded


def _candidates(
    connection: psycopg.Connection,
    vector: list[float],
    candidate_limit: int,
    min_similarity: float,
    settings: Settings,
) -> list[RetrievedChunk]:
    literal = _vector_literal(vector)
    rows = connection.execute(
        """
        SELECT chunk.source_id, chunk.title,
               COALESCE(version.original_filename, chunk.source_path) AS origin,
               chunk.page, chunk.content,
               1 - (chunk.embedding <=> %s::vector) AS similarity,
               chunk.source_path, chunk.chunk_index
        FROM rag_chunks AS chunk
        LEFT JOIN document_version AS version ON version.id = chunk.document_version_id
        WHERE chunk.embedding_model = %s
          AND (
              -- Fiches du dossier : l'école est le début du nom de fichier (« iit-... »).
              -- Configuration de l'agent (migration 014) : réglage global puis réglage de l'école.
              (chunk.document_id IS NULL AND NOT EXISTS (
                  SELECT 1
                  FROM agent_setting AS setting
                  LEFT JOIN institution AS school ON school.id = setting.institution_id
                  WHERE NOT setting.knowledge_base_enabled
                    AND (setting.institution_id IS NULL
                         OR lower(school.code) = lower(split_part(
                                regexp_replace(chunk.source_path, '^.*/', ''), '-', 1)))
              ))
              OR EXISTS (
                  SELECT 1
                  FROM document_source AS document
                  WHERE document.id = chunk.document_id
                    AND document.status = 'active'
                    AND document.deleted_at IS NULL
                    AND document.current_version_id = chunk.document_version_id
                    AND document.agent_enabled
                    AND NOT EXISTS (
                        SELECT 1
                        FROM agent_setting AS setting
                        WHERE NOT setting.uploaded_documents_enabled
                          AND (setting.institution_id IS NULL
                               OR setting.institution_id = document.institution_id)
                    )
              )
          )
          AND 1 - (chunk.embedding <=> %s::vector) >= %s
        ORDER BY chunk.embedding <=> %s::vector
        LIMIT %s
        """,
        (
            literal,
            settings.rag_embedding_model,
            literal,
            min_similarity,
            literal,
            candidate_limit,
        ),
    ).fetchall()
    return [
        RetrievedChunk(
            source_id=row[0],
            title=_humanize_source_title(row[1]),
            origin=row[2],
            page=row[3] or None,
            content=row[4],
            similarity=float(row[5]),
            source_path=row[6],
            page_key=row[3] or 0,
            chunk_index=row[7],
        )
        for row in rows
    ]


async def retrieve(
    query: str | Sequence[str],
    *,
    settings: Settings | None = None,
) -> list[RetrievedChunk]:
    """Search the official documents with one query or several.

    Several queries (e.g. the student's message and its French rewrite) are
    searched separately and their rankings fused into one top-k list.
    """
    config = settings or get_settings()
    candidates = [query] if isinstance(query, str) else query
    queries = list(dict.fromkeys(text.strip() for text in candidates if text.strip()))
    if not queries:
        return []
    embeddings = await embed_texts(
        _embedding_inputs(queries, task="query", settings=config),
        settings=config,
    )
    try:
        return await asyncio.to_thread(
            _search,
            embeddings,
            queries,
            config.rag_top_k,
            config.rag_min_similarity,
            config,
        )
    except psycopg.Error as exc:
        raise AIUnavailableError(
            "La base RAG n'est pas disponible ou initialisée. Démarrez PostgreSQL et ingérez les documents officiels."
        ) from exc
