"""Tests for Notes API."""
import pytest
import sys
from pathlib import Path

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent))

import db
from app import app
from db import init_db


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Create test client with isolated temporary database."""
    test_db_path = tmp_path / "notes.db"
    monkeypatch.setattr(db, "DB_PATH", test_db_path)

    app.config["TESTING"] = True

    with app.test_client() as client:
        with app.app_context():
            init_db()
        yield client


def test_health(client):
    """Test health endpoint."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json["status"] == "ok"


def test_list_notes_empty(client):
    """Test listing notes when empty."""
    response = client.get("/notes")
    assert response.status_code == 200
    assert response.json == []


def test_create_note(client):
    """Test creating a note."""
    response = client.post("/notes", json={
        "title": "Test Note",
        "content": "Test content"
    })
    assert response.status_code == 201
    data = response.json
    assert data["title"] == "Test Note"
    assert data["content"] == "Test content"
    assert "id" in data
    assert "created_at" in data


def test_create_note_missing_fields(client):
    """Test creating note with missing fields."""
    response = client.post("/notes", json={"title": "Only title"})
    assert response.status_code == 400


def test_get_note(client):
    """Test getting a single note."""
    # Create first
    create_resp = client.post("/notes", json={
        "title": "Get Test",
        "content": "Content"
    })
    note_id = create_resp.json["id"]
    
    # Get
    response = client.get(f"/notes/{note_id}")
    assert response.status_code == 200
    assert response.json["title"] == "Get Test"


def test_get_note_not_found(client):
    """Test getting non-existent note."""
    response = client.get("/notes/9999")
    assert response.status_code == 404


def test_update_note(client):
    """Test updating a note."""
    # Create first
    create_resp = client.post("/notes", json={
        "title": "Original",
        "content": "Original content"
    })
    note_id = create_resp.json["id"]
    
    # Update
    response = client.put(f"/notes/{note_id}", json={
        "title": "Updated",
        "content": "Updated content"
    })
    assert response.status_code == 200
    assert response.json["title"] == "Updated"
    assert response.json["content"] == "Updated content"


def test_delete_note(client):
    """Test deleting a note."""
    # Create first
    create_resp = client.post("/notes", json={
        "title": "To Delete",
        "content": "Will be deleted"
    })
    note_id = create_resp.json["id"]
    
    # Delete
    response = client.delete(f"/notes/{note_id}")
    assert response.status_code == 204
    
    # Verify deleted
    get_resp = client.get(f"/notes/{note_id}")
    assert get_resp.status_code == 404


def test_delete_note_not_found(client):
    """Test deleting non-existent note."""
    response = client.delete("/notes/9999")
    assert response.status_code == 404
