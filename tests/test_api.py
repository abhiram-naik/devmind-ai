import dataclasses
import io
import time

import pytest
from fastapi.testclient import TestClient

from devmind.main import create_app


@pytest.fixture
def client(settings):
    return TestClient(create_app(settings))


def _wait(client, run_id, timeout=60):
    deadline = time.time() + timeout
    while time.time() < deadline:
        data = client.get(f"/api/runs/{run_id}").json()
        if data["status"] not in ("queued", "running"):
            return data
        time.sleep(0.1)
    raise AssertionError("run did not finish")


def test_health_and_config(client):
    assert client.get("/api/health").json()["status"] == "ok"
    cfg = client.get("/api/config").json()
    assert cfg["live_enabled"] is False and cfg["uploads_enabled"] is False


def test_samples_listing_and_file(client):
    samples = client.get("/api/samples").json()
    calc = next(s for s in samples if s["id"] == "calculator")
    assert "calc.py" in calc["files"]
    assert "def average" in client.get("/api/samples/calculator/files/calc.py").json()["content"]
    assert client.get("/api/samples/calculator/files/../sample.json").status_code == 404


def test_demo_run_end_to_end(client):
    resp = client.post("/api/runs", json={"sample_id": "textstats", "mode": "demo"})
    assert resp.status_code == 201
    data = _wait(client, resp.json()["id"])
    assert data["status"] == "succeeded"
    assert data["tests_after"]["ok"] and "+++ b/textstats.py" in data["diff"]
    # incremental polling
    partial = client.get(f"/api/runs/{data['id']}?since=3").json()
    assert partial["events"][0]["seq"] == 3


def test_unknown_sample_and_run(client):
    assert client.post("/api/runs", json={"sample_id": "nope"}).status_code == 404
    assert client.get("/api/runs/doesnotexist").status_code == 404


def test_live_mode_needs_key(client):
    r = client.post("/api/runs", json={"sample_id": "calculator", "mode": "claude"})
    assert r.status_code == 400 and "demo mode" in r.json()["detail"]


def test_live_mode_access_code(settings):
    s = dataclasses.replace(settings, live_enabled=True, live_access_code="letmein")
    c = TestClient(create_app(s))
    r = c.post("/api/runs", json={"sample_id": "calculator", "mode": "claude", "access_code": "wrong"})
    assert r.status_code == 403


def test_uploads_disabled_by_default(client):
    files = {"file": ("repo.zip", io.BytesIO(b"x"), "application/zip")}
    r = client.post("/api/runs/upload", files=files, data={"task": "fix"})
    assert r.status_code == 403


def test_serves_built_ui(settings, tmp_path):
    ui = tmp_path / "dist"
    (ui / "assets").mkdir(parents=True)
    (ui / "index.html").write_text("<html>devmind</html>")
    (ui / "assets" / "app.js").write_text("console.log(1)")
    c = TestClient(create_app(dataclasses.replace(settings, static_dir=ui)))
    assert "devmind" in c.get("/").text
    assert "devmind" in c.get("/some/client/route").text
    assert c.get("/assets/app.js").status_code == 200
    assert c.get("/api/nope").status_code == 404
