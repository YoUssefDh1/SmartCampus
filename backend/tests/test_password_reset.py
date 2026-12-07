"""Self-service password reset and candidate account deletion."""

from app.services import auth_service, mail_service
from tests.conftest import TEST_PASSWORD
from tests.helpers import API, assert_error


def test_password_reset_link_changes_the_password_once(client, candidate, monkeypatch):
    sent: list[str] = []
    monkeypatch.setattr(mail_service, "send_mail", lambda to, subject, body: sent.append(body) or True)
    monkeypatch.setattr(auth_service.mail_service, "send_mail",
                        lambda to, subject, body: sent.append(body) or True)

    unknown = client.post(f"{API}/auth/password-reset", json={"email": "nobody-here@example.com"})
    assert unknown.status_code == 202
    assert sent == []

    response = client.post(f"{API}/auth/password-reset", json={"email": candidate["email"]})
    assert response.status_code == 202
    assert len(sent) == 1
    token = sent[0].split("token=")[1].split()[0]

    assert client.post(f"{API}/auth/password-reset/check", json={"token": token}).status_code == 204
    assert_error(client.post(f"{API}/auth/password-reset/check", json={"token": "x" * 32}), 422, "INVALID_RESET_TOKEN")
    short = client.post(f"{API}/auth/password-reset/confirm", json={"token": token, "password": "short"})
    assert short.status_code == 422
    done = client.post(f"{API}/auth/password-reset/confirm",
                       json={"token": token, "password": "NewPassword456!"})
    assert done.status_code == 204, done.text
    reused = client.post(f"{API}/auth/password-reset/confirm",
                         json={"token": token, "password": "OtherPassword789!"})
    assert_error(reused, 422, "INVALID_RESET_TOKEN")
    assert_error(client.post(f"{API}/auth/password-reset/check", json={"token": token}), 422, "INVALID_RESET_TOKEN")

    assert client.post(f"{API}/auth/login",
                       json={"email": candidate["email"], "password": TEST_PASSWORD}).status_code == 401
    assert client.post(f"{API}/auth/login",
                       json={"email": candidate["email"], "password": "NewPassword456!"}).status_code == 200


def test_candidate_deletes_their_account(client, candidate):
    wrong = client.request("DELETE", f"{API}/auth/me", headers=candidate["headers"], json={"password": "nope"})
    assert_error(wrong, 401, "INVALID_CREDENTIALS")
    deleted = client.request("DELETE", f"{API}/auth/me", headers=candidate["headers"],
                             json={"password": TEST_PASSWORD})
    assert deleted.status_code == 204, deleted.text
    assert client.post(f"{API}/auth/login",
                       json={"email": candidate["email"], "password": TEST_PASSWORD}).status_code == 401
