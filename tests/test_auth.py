"""Authentication, invalid credentials, profile, and user data isolation tests."""
from conftest import register_and_login


def test_register_login_and_me(client):
    res = client.post(
        "/api/auth/register",
        json={"full_name": "Alice Doe", "email": "alice@example.com", "password": "Password123"},
    )
    assert res.status_code == 201
    data = res.json()
    assert "access_token" in data
    assert data["user"]["email"] == "alice@example.com"
    assert "password_hash" not in data["user"]

    # Duplicate registration blocked
    dup = client.post(
        "/api/auth/register",
        json={"full_name": "Alice 2", "email": "alice@example.com", "password": "Password123"},
    )
    assert dup.status_code == 409

    # Login succeeds
    login = client.post(
        "/api/auth/login",
        json={"email": "alice@example.com", "password": "Password123"},
    )
    assert login.status_code == 200
    headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

    # Protected /me works
    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["full_name"] == "Alice Doe"

    # Update profile
    upd = client.put(
        "/api/auth/profile",
        headers=headers,
        json={"full_name": "Alice Updated", "institution": "MIT", "bio": "NLP student"},
    )
    assert upd.status_code == 200
    assert upd.json()["full_name"] == "Alice Updated"


def test_invalid_credentials_and_protected_route(client):
    # No token -> 401
    assert client.get("/api/documents").status_code == 401
    assert client.get("/api/auth/me").status_code == 401

    # Invalid token -> 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer fake.jwt.token"}).status_code == 401

    # Register and attempt wrong password
    register_and_login(client, "bob@example.com", "CorrectPass1")
    bad = client.post("/api/auth/login", json={"email": "bob@example.com", "password": "WrongPassword"})
    assert bad.status_code == 401


def test_user_data_isolation(client):
    h1, _ = register_and_login(client, "user1@example.com")
    h2, _ = register_and_login(client, "user2@example.com")

    # User 1 uploads a document & asks a question
    doc_res = client.post(
        "/api/documents/text",
        headers=h1,
        json={"title": "Private Notes", "text": "Quantum computing uses qubits that exploit superposition and entanglement."},
    )
    assert doc_res.status_code == 201
    doc_id = doc_res.json()["id"]

    q_res = client.post(
        "/api/qa/ask",
        headers=h1,
        json={"question": "What do qubits exploit?", "retriever": "bm25"},
    )
    assert q_res.status_code == 200
    q_id = q_res.json()["question_id"]

    # User 2 CANNOT see, fetch, or delete User 1's document or history
    assert client.get("/api/documents", headers=h2).json() == []
    assert client.get(f"/api/documents/{doc_id}", headers=h2).status_code == 404
    assert client.delete(f"/api/documents/{doc_id}", headers=h2).status_code == 404
    assert client.get("/api/qa/history", headers=h2).json() == []
    assert client.get(f"/api/qa/history/{q_id}", headers=h2).status_code == 404
