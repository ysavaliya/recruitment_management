"""Tests for the common error shape."""

from typing import Annotated

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from pydantic import BaseModel
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

from app.core.database import engine, get_db
from app.core.errors import ConflictError, NotFoundError, register_error_handlers


class SampleItem(BaseModel):
    name: str
    tags: list[str] = []


@pytest.fixture
def sample_client() -> TestClient:
    """A small app whose routes fail in the ways we want to test."""
    app = FastAPI()
    register_error_handlers(app)

    @app.post("/items")
    def create_item(item: SampleItem, limit: int = 1) -> SampleItem:
        return item

    @app.get("/missing")
    def raise_not_found() -> None:
        raise NotFoundError("ITEM_NOT_FOUND", "Item not found.")

    @app.get("/duplicate")
    def raise_conflict() -> None:
        raise ConflictError("DUPLICATE_ITEM", "This item already exists.")

    @app.get("/crash")
    def crash() -> None:
        raise RuntimeError("secret detail")

    @app.get("/sql-error")
    def run_bad_query(db: Annotated[Session, Depends(get_db)]) -> None:
        db.execute(text("SELECT * FROM secret_table"))

    @app.get("/crash-while-saving")
    def crash_while_saving(db: Annotated[Session, Depends(get_db)]) -> None:
        db.execute(text("CREATE TABLE unsaved_items (id integer)"))
        raise RuntimeError("failed before commit")

    # Without this flag, TestClient raises the error instead of returning the 500 response.
    return TestClient(app, raise_server_exceptions=False)


def test_unknown_route_returns_404(client: TestClient) -> None:
    response = client.get("/unknown")

    assert response.status_code == 404
    assert response.json() == {
        "error": {"code": "NOT_FOUND", "message": "Not Found", "details": []}
    }


def test_wrong_method_returns_405(client: TestClient) -> None:
    response = client.post("/health")

    assert response.status_code == 405
    assert response.headers["allow"] == "GET, HEAD"
    assert response.json()["error"]["code"] == "METHOD_NOT_ALLOWED"


def test_not_found_error_returns_404(sample_client: TestClient) -> None:
    response = sample_client.get("/missing")

    assert response.status_code == 404
    assert response.json() == {
        "error": {"code": "ITEM_NOT_FOUND", "message": "Item not found.", "details": []}
    }


def test_conflict_error_returns_409(sample_client: TestClient) -> None:
    response = sample_client.get("/duplicate")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "DUPLICATE_ITEM"


def test_invalid_input_returns_422_with_field_names(sample_client: TestClient) -> None:
    response = sample_client.post("/items?limit=abc", json={"tags": ["ok", 5]})

    error = response.json()["error"]
    assert response.status_code == 422
    assert error["code"] == "VALIDATION_ERROR"
    assert error["message"] == "Invalid input."
    assert {detail["field"] for detail in error["details"]} == {"limit", "name", "tags.1"}
    assert all(detail["message"] for detail in error["details"])


@pytest.mark.parametrize("body", ["", "{broken"])
def test_missing_or_broken_json_returns_422(sample_client: TestClient, body: str) -> None:
    response = sample_client.post(
        "/items", content=body, headers={"Content-Type": "application/json"}
    )

    assert response.status_code == 422
    assert response.json()["error"]["details"][0]["field"] == "body"


def test_unexpected_error_is_logged_but_not_shown(
    sample_client: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    response = sample_client.get("/crash")

    assert response.status_code == 500
    assert response.json() == {
        "error": {
            "code": "INTERNAL_SERVER_ERROR",
            "message": "Something went wrong. Please try again later.",
            "details": [],
        }
    }
    assert "secret detail" in caplog.text


def test_sql_error_is_not_shown(sample_client: TestClient) -> None:
    response = sample_client.get("/sql-error")

    assert response.status_code == 500
    assert "secret_table" not in response.text


def test_unsaved_changes_are_rolled_back_after_an_error(sample_client: TestClient) -> None:
    response = sample_client.get("/crash-while-saving")

    assert response.status_code == 500
    assert not inspect(engine).has_table("unsaved_items")
