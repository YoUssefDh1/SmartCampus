from io import BytesIO
from types import SimpleNamespace
from uuid import uuid4

import pytest
from fastapi import UploadFile

from app.core.config import get_settings
from app.core.errors import ForbiddenError, UnprocessableError, UnsupportedMediaTypeError
from app.core.security import Actor, Role
from app.main import app
from app.schemas.candidate_document import CandidateDocumentCorrection
from app.services import candidate_document_service as service
from tests.conftest import TEST_PASSWORD, requires_db


def test_candidate_document_routes_are_exposed_in_swagger():
    paths = app.openapi()["paths"]

    assert "/api/v1/candidates/me/documents" in paths
    assert {"get", "post"} <= paths["/api/v1/candidates/me/documents"].keys()
    assert "/api/v1/candidates/me/documents/{document_id}/extraction" in paths


def test_extract_pdf_transcript_returns_correctable_subject_rows(tmp_path, monkeypatch):
    (tmp_path / "transcript.pdf").write_bytes(b"%PDF-test")

    class FakePage:
        def extract_text(self):
            return "Algorithmique 15,5 4\nMathématiques 22 3"

    monkeypatch.setattr(service, "_storage_root", lambda: tmp_path)
    monkeypatch.setattr(service, "PdfReader", lambda _path: SimpleNamespace(pages=[FakePage()]))

    text, data, status, warning = service._extract_document(
        "transcript.pdf", "application/pdf", "transcript"
    )

    assert text == "Algorithmique 15,5 4\nMathématiques 22 3"
    assert data == {"subjects": [{"name": "Algorithmique", "grade": 15.5, "credits": 4.0}]}
    assert status == "extracted"
    assert warning is None


@pytest.mark.parametrize(
    "line, expected",
    [
        (
            "Réseaux | Note: 12,5 / 20 | 3 ECTS | Coef: 2 | Semestre: S2",
            {"name": "Réseaux", "grade": 12.5, "credits": 3, "coefficient": 2, "semester": "S2"},
        ),
        (
            "Programmation 14 5 ECTS",
            {"name": "Programmation", "grade": 14, "credits": 5},
        ),
        (
            "Matière: Bases de données | Moyenne: 16.25 | Crédits ECTS: 4",
            {"name": "Bases de données", "grade": 16.25, "credits": 4},
        ),
    ],
)
def test_parse_subject_lines_with_common_transcript_formats(line, expected):
    assert service._parse_subject_line(line) == expected


def test_extract_pdf_subject_description_fields(tmp_path, monkeypatch):
    (tmp_path / "description.pdf").write_bytes(b"%PDF-test")
    text = (
        "Intitulé : Réseaux\n"
        "Objectifs : Comprendre les protocoles\nfondamentaux\n"
        "Volume horaire : 30 heures\n"
        "Crédits ECTS : 5"
    )

    class FakePage:
        def extract_text(self):
            return text

    monkeypatch.setattr(service, "_storage_root", lambda: tmp_path)
    monkeypatch.setattr(service, "PdfReader", lambda _path: SimpleNamespace(pages=[FakePage()]))

    extracted_text, data, status, warning = service._extract_document(
        "description.pdf", "application/pdf", "subject_description"
    )

    assert extracted_text == text
    assert data == {
        "description": text,
        "course_name": "Réseaux",
        "objectives": "Comprendre les protocoles\nfondamentaux",
        "hours": 30,
        "credits": 5,
    }
    assert status == "extracted"
    assert warning is None


def test_transcript_without_recognized_rows_is_marked_for_review(tmp_path, monkeypatch):
    (tmp_path / "transcript.pdf").write_bytes(b"%PDF-test")

    class FakePage:
        def extract_text(self):
            return "Relevé de notes - Résultat final en attente"

    monkeypatch.setattr(service, "_storage_root", lambda: tmp_path)
    monkeypatch.setattr(service, "PdfReader", lambda _path: SimpleNamespace(pages=[FakePage()]))

    _text, data, status, warning = service._extract_document(
        "transcript.pdf", "application/pdf", "transcript"
    )

    assert data["subjects"] == []
    assert status == "needs_review"
    assert "aucune matière structurée" in warning


def test_pdf_with_a_scanned_page_warns_even_when_other_pages_are_readable(tmp_path, monkeypatch):
    (tmp_path / "transcript.pdf").write_bytes(b"%PDF-test")

    class TextPage:
        def extract_text(self):
            return "Algorithmique 15,5 4"

    class ScannedPage:
        def extract_text(self):
            return ""

    monkeypatch.setattr(service, "_storage_root", lambda: tmp_path)
    monkeypatch.setattr(
        service, "PdfReader", lambda _path: SimpleNamespace(pages=[TextPage(), ScannedPage()])
    )

    _text, data, status, warning = service._extract_document(
        "transcript.pdf", "application/pdf", "transcript"
    )

    assert len(data["subjects"]) == 1
    assert status == "needs_review"
    assert "Certaines pages" in warning


def test_image_extraction_requests_manual_review():
    text, data, status, warning = service._extract_document("scan.png", "image/png", "transcript")

    assert text is None
    assert data == {"subjects": []}
    assert status == "needs_review"
    assert "images" in warning


def test_candidate_document_cannot_be_accessed_without_candidate_identity():
    with pytest.raises(ForbiddenError):
        service._candidate_id(Actor(None, Role.CANDIDATE))

    with pytest.raises(ForbiddenError):
        service._candidate_id(Actor(uuid4(), Role.ADMIN))


def test_upload_rejects_mismatched_file_signature(tmp_path, monkeypatch):
    monkeypatch.setattr(service, "_storage_root", lambda: tmp_path)
    monkeypatch.setattr(
        service, "get_settings", lambda: SimpleNamespace(document_max_upload_bytes=100)
    )
    upload = UploadFile(filename="transcript.pdf", file=BytesIO(b"not a PDF"))

    with pytest.raises(UnsupportedMediaTypeError):
        service._store_upload(upload, uuid4(), uuid4())

    assert not list(tmp_path.rglob("*candidate-upload*"))


def test_candidate_correction_rejects_oversized_extracted_data():
    with pytest.raises(ValueError, match="100 Ko"):
        CandidateDocumentCorrection(extracted_data={"description": "x" * 100_001})


def test_candidate_correction_validates_subject_grades_and_description_fields():
    with pytest.raises(UnprocessableError, match="au moins une matière"):
        service._validate_corrected_data("transcript", {"subjects": []})

    with pytest.raises(UnprocessableError, match="entre 0 et 20"):
        service._validate_corrected_data(
            "transcript",
            {"subjects": [{"name": "Mathématiques", "grade": 21}]},
        )

    with pytest.raises(UnprocessableError, match="doit être du texte"):
        service._validate_corrected_data("subject_description", {"objectives": 5})

    with pytest.raises(UnprocessableError, match="doit contenir"):
        service._validate_corrected_data("subject_description", {"hours": 30})


@requires_db
def test_candidate_upload_extraction_correction_and_private_access(
    client, candidate, make_account, tmp_path, monkeypatch
):
    settings = get_settings().model_copy(update={"documents_storage_dir": str(tmp_path)})
    monkeypatch.setattr(service, "get_settings", lambda: settings)

    class FakePage:
        def extract_text(self):
            return "Algorithmique 15,5 4"

    monkeypatch.setattr(service, "PdfReader", lambda _path: SimpleNamespace(pages=[FakePage()]))
    uploaded = client.post(
        "/api/v1/candidates/me/documents",
        headers=candidate["headers"],
        data={"doc_type": "transcript"},
        files={"file": ("releve.pdf", b"%PDF-1.7 test content", "application/pdf")},
    )
    assert uploaded.status_code == 201, uploaded.text
    document = uploaded.json()
    document_id = document["id"]
    stored_file = tmp_path / "candidates" / candidate["id"] / f"{document_id}.pdf"

    try:
        assert document["extracted_data"]["subjects"] == [
            {"name": "Algorithmique", "grade": 15.5, "credits": 4.0}
        ]
        assert document["extraction_status"] == "extracted"

        updated = client.patch(
            f"/api/v1/candidates/me/documents/{document_id}/extraction",
            headers=candidate["headers"],
            json={"extracted_data": {"subjects": [{"name": "Algorithmique", "grade": 17, "credits": 4}]}},
        )
        assert updated.status_code == 200, updated.text
        assert updated.json()["extracted_data"]["subjects"][0]["grade"] == 17
        assert client.get(
            f"/api/v1/candidates/me/documents/{document_id}/download",
            headers=candidate["headers"],
        ).content == b"%PDF-1.7 test content"

        stranger = make_account("candidate")
        stranger_login = client.post("/api/v1/auth/login", json={
            "email": stranger.email,
            "password": TEST_PASSWORD,
        })
        stranger_headers = {"Authorization": f"Bearer {stranger_login.json()['access_token']}"}
        assert client.get(
            f"/api/v1/candidates/me/documents/{document_id}", headers=stranger_headers
        ).status_code == 403
    finally:
        stored_file.unlink(missing_ok=True)
