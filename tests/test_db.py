"""Persistence and tenant-isolation tests for the workspace store."""
import db


def test_briefs_are_scoped_to_their_owner(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.sqlite3"))
    db.init_db()
    first = db.create_user("one@example.com", "hash-one")
    second = db.create_user("two@example.com", "hash-two")
    brief_id = db.save_brief(first, "First brief", "Build a portal", {"findings": []})
    assert db.get_brief(first, brief_id)["title"] == "First brief"
    assert db.get_brief(second, brief_id) is None
    assert db.delete_brief(second, brief_id) is False
    assert db.get_brief(first, brief_id) is not None


def test_brief_update_is_owner_scoped(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.sqlite3"))
    db.init_db()
    first = db.create_user("owner@example.com", "hash")
    second = db.create_user("other@example.com", "hash")
    brief_id = db.save_brief(first, "Original", "Original request", {"x": 1})
    try:
        db.save_brief(second, "Hijack", "Changed", {"x": 2}, brief_id)
    except LookupError:
        pass
    else:
        raise AssertionError("A different user must not update this brief")
    assert db.get_brief(first, brief_id)["title"] == "Original"
    assert db.get_brief(first, brief_id)["analysis"] == {"x": 1}


def test_account_export_and_cascade_delete(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_PATH", str(tmp_path / "test.sqlite3"))
    db.init_db()
    user_id = db.create_user("export@example.com", "hash")
    brief_id = db.save_brief(user_id, "Export me", "Client request", {"findings": []})
    exported = db.export_user_data(user_id)
    assert exported["account"]["email"] == "export@example.com"
    assert exported["briefs"][0]["id"] == brief_id
    assert db.delete_user(user_id) is True
    assert db.get_brief(user_id, brief_id) is None
    assert db.export_user_data(user_id) is None
