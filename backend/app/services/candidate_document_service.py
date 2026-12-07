"""Candidate academic document storage, extraction, and correction."""

import hashlib
import logging
import math
import os
import re
import tempfile
import unicodedata
from pathlib import Path, PureWindowsPath
from typing import Any
from uuid import UUID, uuid4

import psycopg
from fastapi import UploadFile
from psycopg.types.json import Jsonb
from pypdf import PdfReader
from pypdf.errors import PdfReadError

from app.core.config import get_settings
from app.core.errors import (FileTooLargeError, ForbiddenError, NotFoundError, UnprocessableError,
                             UnsupportedMediaTypeError)
from app.core.security import Actor, Role
from app.services.db_utils import audit
from app.schemas.candidate_document import (
    CandidateDocumentCorrection,
    CandidateDocumentOut,
    CandidateDocumentPage,
    CandidateDocumentType,
    CandidateDocumentUploadType,
    ExtractionStatus,
)

logger = logging.getLogger(__name__)

_MIME_TYPES = {
    ".pdf": ("application/pdf", b"%PDF-"),
    ".jpg": ("image/jpeg", b"\xff\xd8\xff"),
    ".jpeg": ("image/jpeg", b"\xff\xd8\xff"),
    ".png": ("image/png", b"\x89PNG\r\n\x1a\n"),
}
_NUMBER = r"\d+(?:[.,]\d+)?"
_SUBJECT_LINE = re.compile(
    rf"^\s*(?P<name>.+?)\s+(?P<grade>\d{{1,2}}(?:[.,]\d{{1,2}})?)"
    rf"\s*(?:/\s*20)?\s+(?P<credits>{_NUMBER})\s*$"
)
_LABELED_GRADE = re.compile(
    r"\b(?:note|moyenne|grade|score|résultat|resultat)\b\s*[:=]?\s*"
    r"(?P<grade>\d{1,2}(?:[.,]\d{1,2})?)\s*(?:/\s*20)?",
    re.IGNORECASE,
)
_FRACTION_GRADE = re.compile(
    r"(?<![\d.,])(?P<grade>\d{1,2}(?:[.,]\d{1,2})?)\s*/\s*20\b"
)
_CREDITS = re.compile(
    rf"(?:(?P<value_before>{_NUMBER})\s*(?:cr[eé]dit(?:s)?|ects)|"
    rf"(?:cr[eé]dit(?:s)?(?:\s+ects)?|ects)\s*[:=]?\s*(?P<value_after>{_NUMBER}))",
    re.I,
)
_COEFFICIENT = re.compile(rf"\b(?:coef(?:f(?:icient)?)?)\b\s*[:=]?\s*(?P<value>{_NUMBER})", re.I)
_SEMESTER = re.compile(
    r"\b(?:semestre|semester|sem\.?)\s*[:=]?\s*(?P<value>S?[1-6])\b", re.I
)
_TRANSCRIPT_LABELS = {
    "candidate_name": (
        "nom", "nom complet", "nom et prénom", "student name", "candidate", "candidat", "étudiant"
    ),
    "institution": (
        "établissement", "université", "university", "institution", "faculté", "faculty"
    ),
    "program": ("formation", "diplôme", "programme", "program", "degree", "parcours"),
    "academic_year": ("année universitaire", "année académique", "academic year", "school year"),
}
_DESCRIPTION_LABELS = {
    "course_name": (
        "intitulé", "intitule", "matière", "module", "unité d'enseignement", "cours", "course", "subject"
    ),
    "objectives": ("objectif", "objectifs", "objectives", "compétences visées", "learning outcomes"),
    "content": ("contenu", "programme détaillé", "topics", "course content", "description"),
    "hours": ("volume horaire", "heures", "hours", "workload"),
    "credits": ("crédits", "crédits ects", "credit", "credits ects", "ects"),
}
_MULTILINE_DESCRIPTION_FIELDS = frozenset({"objectives", "content"})


def _candidate_id(actor: Actor) -> UUID:
    if actor.role != Role.CANDIDATE or actor.user_id is None:
        raise ForbiddenError("Un compte candidat authentifié est requis.")
    return actor.user_id


def _storage_root() -> Path:
    root = Path(get_settings().documents_storage_dir)
    if not root.is_absolute():
        root = Path(__file__).resolve().parents[2] / root
    return root.resolve()


def _clean_filename(filename: str | None) -> tuple[str, str]:
    if not filename:
        raise UnprocessableError("Le nom du fichier est obligatoire.")
    name = "".join(
        character for character in PureWindowsPath(filename.replace("/", "\\")).name
        if ord(character) >= 32 and ord(character) != 127
    ).strip(" .")
    suffix = PureWindowsPath(name).suffix.lower()
    if suffix not in _MIME_TYPES:
        raise UnsupportedMediaTypeError("Formats acceptés : PDF, JPEG et PNG.")
    if not name:
        raise UnprocessableError("Le nom du fichier est invalide.")
    if len(name) > 255:
        name = f"{name[:255 - len(suffix)]}{suffix}"
    return name, suffix


def _store_upload(upload: UploadFile, candidate_id: UUID, document_id: UUID) -> tuple[str, str, int, str]:
    filename, suffix = _clean_filename(upload.filename)
    signature = _MIME_TYPES[suffix][1]
    root = _storage_root()
    relative_path = Path("candidates") / str(candidate_id) / f"{document_id}{suffix}"
    destination = root / relative_path
    destination.parent.mkdir(parents=True, exist_ok=True)
    temp_path: Path | None = None
    checksum = hashlib.sha256()
    size = 0
    first_chunk = True
    try:
        descriptor, temp_name = tempfile.mkstemp(prefix=".candidate-upload-", suffix=".tmp", dir=root)
        temp_path = Path(temp_name)
        with os.fdopen(descriptor, "wb") as target:
            while chunk := upload.file.read(64 * 1024):
                size += len(chunk)
                if size > get_settings().document_max_upload_bytes:
                    raise FileTooLargeError("Le fichier dépasse la taille maximale autorisée.")
                if first_chunk and not chunk.startswith(signature):
                    raise UnsupportedMediaTypeError("Le contenu du fichier ne correspond pas à son extension.")
                target.write(chunk)
                checksum.update(chunk)
                first_chunk = False
            if size == 0:
                raise UnprocessableError("Le fichier ne peut pas être vide.")
        os.replace(temp_path, destination)
    except (OSError, FileTooLargeError, UnsupportedMediaTypeError, UnprocessableError):
        if temp_path:
            temp_path.unlink(missing_ok=True)
        raise
    return relative_path.as_posix(), filename, size, checksum.hexdigest()


def _normalize_label(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value).casefold()
    return " ".join("".join(char for char in decomposed if not unicodedata.combining(char)).split())


def _as_number(value: str) -> int | float:
    number = float(value.replace(",", "."))
    return int(number) if number.is_integer() else number


def _extract_labeled_fields(
    text: str,
    labels: dict[str, tuple[str, ...]],
    *,
    multiline_fields: frozenset[str] = frozenset(),
    numeric_fields: frozenset[str] = frozenset(),
) -> dict[str, Any]:
    label_lookup = {
        _normalize_label(alias).rstrip(" :-"): field
        for field, aliases in labels.items()
        for alias in aliases
    }
    values: dict[str, Any] = {}
    current_multiline_field: str | None = None

    for line in text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        parts = re.split(r"\s*[:=：]\s*", stripped, maxsplit=1)
        field = label_lookup.get(_normalize_label(parts[0]).rstrip(" :-")) if len(parts) == 2 else None
        if field:
            value = parts[1].strip()
            if value:
                values[field] = value
            current_multiline_field = field if field in multiline_fields else None
            continue
        if current_multiline_field:
            previous = values.get(current_multiline_field, "")
            values[current_multiline_field] = f"{previous}\n{stripped}".strip()

    for field in numeric_fields.intersection(values):
        number_match = re.search(_NUMBER, str(values[field]))
        if number_match:
            values[field] = _as_number(number_match.group())
    return values


def _parse_subject_line(line: str) -> dict[str, Any] | None:
    cleaned = re.sub(r"\s+", " ", line).strip(" \t|")
    if not cleaned or len(cleaned) > 500:
        return None

    row_match = _SUBJECT_LINE.match(cleaned)
    if row_match:
        grade = _as_number(row_match["grade"])
        if grade > 20:
            return None
        return {
            "name": row_match["name"].strip(" :-|"),
            "grade": grade,
            "credits": _as_number(row_match["credits"]),
        }

    grade_match = _LABELED_GRADE.search(cleaned) or _FRACTION_GRADE.search(cleaned)
    credits_match = _CREDITS.search(cleaned)
    if grade_match is None and credits_match:
        before_credits = cleaned[:credits_match.start()]
        grade_match = re.search(rf"(?P<grade>{_NUMBER})\s*$", before_credits)
    if grade_match is None:
        return None

    grade = _as_number(grade_match["grade"])
    if grade > 20:
        return None
    name = cleaned[:grade_match.start()]
    name = _CREDITS.sub("", name)
    name = _COEFFICIENT.sub("", name)
    name = _SEMESTER.sub("", name)
    name = re.sub(r"^\s*(?:mati[eè]re|module|cours|subject|course)\s*[:=]\s*", "", name, flags=re.I)
    name = name.strip(" \t:;,.|-/–—")
    if not name or _normalize_label(name).startswith(("note ", "moyenne generale")):
        return None

    subject: dict[str, Any] = {"name": name, "grade": grade}
    if credits_match:
        subject["credits"] = _as_number(
            credits_match["value_before"] or credits_match["value_after"]
        )
    coefficient_match = _COEFFICIENT.search(cleaned)
    if coefficient_match:
        subject["coefficient"] = _as_number(coefficient_match["value"])
    semester_match = _SEMESTER.search(cleaned)
    if semester_match:
        subject["semester"] = semester_match["value"].upper()
    return subject


def _extract_document(
    storage_path: str,
    mime_type: str,
    doc_type: CandidateDocumentType,
) -> tuple[str | None, dict[str, Any], ExtractionStatus, str | None]:
    empty_data: dict[str, Any] = {"subjects": []} if doc_type == "transcript" else {"description": ""}
    if mime_type != "application/pdf":
        return None, empty_data, "needs_review", (
            "L'extraction automatique des images n'est pas disponible ; vérifiez et saisissez les données."
        )
    try:
        pages = PdfReader(str(_storage_root() / Path(storage_path))).pages
        page_texts = [page.extract_text() or "" for page in pages]
    except (PdfReadError, OSError, ValueError) as exc:
        logger.info("Could not extract candidate PDF %s: %s", storage_path, exc)
        return None, empty_data, "failed", "Le PDF n'a pas pu être lu ; corrigez les données manuellement."

    text = "\n".join(page_texts).strip()
    if not text:
        return None, empty_data, "needs_review", (
            "Aucun texte sélectionnable trouvé (document scanné) ; une vérification manuelle est nécessaire."
        )

    warnings = []
    if any(not page_text.strip() for page_text in page_texts):
        warnings.append("Certaines pages ne contiennent pas de texte sélectionnable ; vérifiez le document.")

    if doc_type == "transcript":
        subjects = [
            subject for line in text.splitlines()
            if (subject := _parse_subject_line(line)) is not None
        ]
        metadata = _extract_labeled_fields(text, _TRANSCRIPT_LABELS)
        data = {"subjects": subjects, **metadata}
        if not subjects:
            warnings.append(
                "Le texte est récupéré, mais aucune matière structurée n'a été reconnue ; vérifiez les données."
            )
    else:
        description_fields = _extract_labeled_fields(
            text,
            _DESCRIPTION_LABELS,
            multiline_fields=_MULTILINE_DESCRIPTION_FIELDS,
            numeric_fields=frozenset({"hours", "credits"}),
        )
        data = {"description": text, **description_fields}

    status: ExtractionStatus = "needs_review" if warnings else "extracted"
    return text, data, status, " ".join(warnings) or None


def _document_out(row: dict) -> CandidateDocumentOut:
    return CandidateDocumentOut(**row)


def create_document(
    conn: psycopg.Connection,
    actor: Actor,
    doc_type: CandidateDocumentUploadType,
    upload: UploadFile,
) -> CandidateDocumentOut:
    candidate_id = _candidate_id(actor)
    document_id = uuid4()
    storage_path, filename, size, checksum = _store_upload(upload, candidate_id, document_id)
    mime_type = _MIME_TYPES[PureWindowsPath(filename).suffix.lower()][0]
    extracted_text, extracted_data, status, warning = _extract_document(storage_path, mime_type, doc_type)
    try:
        with conn.transaction():
            row = conn.execute(
                """
                INSERT INTO candidate_document
                    (id, candidate_id, doc_type, original_filename, storage_path, mime_type, size_bytes,
                     checksum_sha256, extracted_text, extracted_data, extraction_status, extraction_warning)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                RETURNING id, doc_type, original_filename, mime_type, size_bytes, created_at, extracted_text,
                          extracted_data, extraction_status, extraction_warning
                """,
                (document_id, candidate_id, doc_type, filename, storage_path, mime_type, size, checksum,
                 extracted_text, Jsonb(extracted_data), status, warning),
            ).fetchone()
    except psycopg.Error:
        try:
            (_storage_root() / Path(storage_path)).unlink(missing_ok=True)
        except OSError:
            logger.exception("Could not remove uncommitted candidate document %s", storage_path)
        raise
    return _document_out(row)


def list_documents(
    conn: psycopg.Connection, actor: Actor, *, page: int = 1, size: int = 20
) -> CandidateDocumentPage:
    candidate_id = _candidate_id(actor)
    total = conn.execute(
        "SELECT count(*) AS n FROM candidate_document WHERE candidate_id = %s", (candidate_id,)
    ).fetchone()["n"]
    rows = conn.execute(
        """
        SELECT id, doc_type, original_filename, mime_type, size_bytes, created_at, extracted_text,
               extracted_data, extraction_status, extraction_warning
          FROM candidate_document
         WHERE candidate_id = %s
         ORDER BY created_at DESC, id
         LIMIT %s OFFSET %s
        """,
        (candidate_id, size, (page - 1) * size),
    ).fetchall()
    return CandidateDocumentPage(items=[_document_out(row) for row in rows], total=total, page=page, size=size)


def _fetch_document(conn: psycopg.Connection, candidate_id: UUID, document_id: UUID, *, lock: bool = False) -> dict:
    suffix = " FOR UPDATE" if lock else ""
    row = conn.execute(
        """
        SELECT id, candidate_id, storage_path, doc_type, original_filename, mime_type, size_bytes, created_at,
               extracted_text, extracted_data, extraction_status, extraction_warning
          FROM candidate_document
         WHERE id = %s
        """ + suffix,
        (document_id,),
    ).fetchone()
    if not row:
        raise NotFoundError("Document candidat introuvable.")
    if row["candidate_id"] != candidate_id:
        raise ForbiddenError("Ce document appartient à un autre candidat.")
    return row


def get_document(conn: psycopg.Connection, actor: Actor, document_id: UUID) -> CandidateDocumentOut:
    return _document_out(_fetch_document(conn, _candidate_id(actor), document_id))


def correct_extraction(
    conn: psycopg.Connection,
    actor: Actor,
    document_id: UUID,
    correction: CandidateDocumentCorrection,
) -> CandidateDocumentOut:
    candidate_id = _candidate_id(actor)
    with conn.transaction():
        document = _fetch_document(conn, candidate_id, document_id, lock=True)
        _validate_corrected_data(document["doc_type"], correction.extracted_data)
        row = conn.execute(
            """
            UPDATE candidate_document
               SET extracted_data = %s, extraction_status = 'extracted', extraction_warning = NULL
             WHERE id = %s
            RETURNING id, doc_type, original_filename, mime_type, size_bytes, created_at, extracted_text,
                      extracted_data, extraction_status, extraction_warning
            """,
            (Jsonb(correction.extracted_data), document_id),
        ).fetchone()
    return _document_out(row)


def _validate_corrected_data(doc_type: str, data: dict[str, Any]) -> None:
    def require_number(value: Any, field: str, *, maximum: float | None = None) -> None:
        if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
            raise UnprocessableError(f"Le champ {field} doit être numérique.")
        if value < 0 or (maximum is not None and value > maximum):
            limit = f" entre 0 et {maximum:g}" if maximum is not None else " positif ou nul"
            raise UnprocessableError(f"Le champ {field} doit être{limit}.")

    if doc_type == "transcript":
        subjects = data.get("subjects")
        if not isinstance(subjects, list) or not subjects:
            raise UnprocessableError("Le relevé corrigé doit contenir au moins une matière.")
        for index, subject in enumerate(subjects):
            if not isinstance(subject, dict) or not isinstance(subject.get("name"), str) or not subject["name"].strip():
                raise UnprocessableError(f"La matière {index + 1} doit avoir un nom.")
            if "grade" in subject:
                require_number(subject["grade"], f"subjects[{index}].grade", maximum=20)
            for key in ("credits", "coefficient"):
                if key in subject:
                    require_number(subject[key], f"subjects[{index}].{key}")
        return

    for field in ("description", "course_name", "objectives", "content"):
        if field in data and not isinstance(data[field], str):
            raise UnprocessableError(f"Le champ {field} doit être du texte.")
    for field in ("hours", "credits"):
        if field in data:
            require_number(data[field], field)
    if not any(
        isinstance(data.get(field), str) and data[field].strip()
        for field in ("description", "course_name", "objectives", "content")
    ):
        raise UnprocessableError("Le descriptif corrigé doit contenir un intitulé, un contenu ou une description.")


def stored_path(storage_path: str) -> Path:
    """Absolute path of a stored document, refused if it escapes the storage root."""
    root = _storage_root().resolve()
    path = (root / Path(storage_path)).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        raise NotFoundError("Le fichier associé au document est introuvable.")
    return path


def document_file(conn: psycopg.Connection, actor: Actor, document_id: UUID) -> tuple[Path, str, str]:
    row = _fetch_document(conn, _candidate_id(actor), document_id)
    return stored_path(row["storage_path"]), row["mime_type"], row["original_filename"]


def delete_document(conn: psycopg.Connection, actor: Actor, document_id: UUID) -> None:
    """The candidate removes one of their documents: the row first, then the file."""
    candidate_id = _candidate_id(actor)
    with conn.transaction():
        row = _fetch_document(conn, candidate_id, document_id, lock=True)
        conn.execute("DELETE FROM candidate_document WHERE id = %s", (document_id,))
        audit(conn, actor, "candidate_document.delete", "candidate_document", document_id,
              {"doc_type": row["doc_type"]})
    remove_stored_file(row["storage_path"])


def remove_stored_file(storage_path: str) -> None:
    try:
        (_storage_root() / Path(storage_path)).unlink(missing_ok=True)
    except OSError:
        logger.exception("Could not remove candidate document file %s", storage_path)
