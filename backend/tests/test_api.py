from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from signready import main


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr(main, "JOBS_DIR", tmp_path)
    return TestClient(main.app)


def test_job_roundtrip(client: TestClient, good_pdf: bytes, incomplete_pdf: bytes) -> None:
    res = client.post(
        "/jobs",
        files=[("files", ("a.pdf", good_pdf)), ("files", ("b.pdf", incomplete_pdf))],
        data={"paths": ["lote/a.pdf", "lote/b.pdf"]},
    )
    assert res.status_code == 200, res.text
    body = res.json()
    assert (body["processed"], body["failed"]) == (1, 1)

    zip_res = client.get(f"/jobs/{body['id']}/zip")
    assert zip_res.status_code == 200
    assert zip_res.headers["content-type"] == "application/zip"


def test_unknown_job_is_404(client: TestClient) -> None:
    assert client.get("/jobs/" + "0" * 32 + "/zip").status_code == 404
    assert client.get("/jobs/../etc/zip").status_code == 404


def test_no_pdfs_is_422(client: TestClient) -> None:
    res = client.post("/jobs", files=[("files", ("x.txt", b"hola"))])
    assert res.status_code == 422
