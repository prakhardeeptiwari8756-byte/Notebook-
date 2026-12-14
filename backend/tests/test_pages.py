from fastapi.testclient import TestClient

from app.main import app

DRAWING = {"document": {"store": {"shape:abc": {"id": "shape:abc", "type": "draw"}}, "schema": {}}}


def test_first_start_makes_a_notebook_with_one_page():
    with TestClient(app) as client:   # "with" runs the startup code that creates the tables
        notebooks = client.get("/api/notebooks").json()
        assert notebooks[0]["name"] == "My notebook"
        pages = client.get(f"/api/notebooks/{notebooks[0]['id']}/pages").json()
        assert len(pages) >= 1


def test_save_and_load_a_page():
    with TestClient(app) as client:
        nb = client.get("/api/notebooks").json()[0]
        page = client.post(f"/api/notebooks/{nb['id']}/pages").json()
        assert page["drawing"] is None and page["title"].startswith("Page ")

        r = client.put(f"/api/pages/{page['id']}", json={"drawing": DRAWING, "title": "Physics notes"})
        assert r.status_code == 200 and r.json()["title"] == "Physics notes"

        loaded = client.get(f"/api/pages/{page['id']}").json()
        assert loaded["drawing"] == DRAWING
        assert loaded["title"] == "Physics notes"


def test_new_notebook_and_delete_rules():
    with TestClient(app) as client:
        nb = client.post("/api/notebooks", json={"name": "Maths"}).json()
        pages = client.get(f"/api/notebooks/{nb['id']}/pages").json()
        assert len(pages) == 1
        # The last page of a notebook can't be deleted
        assert client.delete(f"/api/pages/{pages[0]['id']}").status_code == 400
        second = client.post(f"/api/notebooks/{nb['id']}/pages").json()
        assert client.delete(f"/api/pages/{second['id']}").status_code == 204
        assert client.get(f"/api/pages/{second['id']}").status_code == 404


def test_missing_things_give_404():
    with TestClient(app) as client:
        assert client.get("/api/pages/99999").status_code == 404
        assert client.get("/api/notebooks/99999/pages").status_code == 404
        assert client.put("/api/pages/99999", json={"title": "x"}).status_code == 404
