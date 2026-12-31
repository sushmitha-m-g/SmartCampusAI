import pytest, db, services as s

@pytest.fixture
def users(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("SEED_PASSWORD", "test-password-1")
    db.init()
    return {r: s.login(f"{r}@campus.edu", "test-password-1") for r in ("admin","lecturer","student")}
