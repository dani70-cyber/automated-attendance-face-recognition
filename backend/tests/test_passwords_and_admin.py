import pytest

from app import create_app
from app.auth import passwords as pw
from app.db import get_db

GOOD = "correct horse battery"


@pytest.fixture
def app(tmp_path):
    return create_app({"TESTING": True, "DATABASE": str(tmp_path / "test.db")})


def create_admin(app, username="Admin", password=GOOD, confirm=None):
    runner = app.test_cli_runner()
    return runner.invoke(args=["create-admin", "--username", username],
                         input=f"{password}\n{confirm or password}\n")


def test_hash_verifies_and_wrong_password_fails():
    h = pw.hash_password(GOOD)
    assert pw.verify_password(GOOD, h) is True
    assert pw.verify_password("wrong password!!", h) is False


def test_salt_is_unique_and_params_are_stored():
    a, b = pw.hash_password(GOOD), pw.hash_password(GOOD)
    assert a != b
    assert a.startswith(f"scrypt${pw.N}${pw.R}${pw.P}$")
    assert GOOD not in a


def test_tampered_and_malformed_hashes_fail_closed():
    h = pw.hash_password(GOOD)
    assert pw.verify_password(GOOD, h[:-4] + "AAAA") is False
    for bad in ("", "garbage", "scrypt$1$2", "md5$1$1$1$AA$AA", "scrypt$x$8$1$AA$AA", "scrypt$99999999$8$1$AA$AA"):
        assert pw.verify_password(GOOD, bad) is False


def test_needs_rehash_detects_old_parameters():
    assert pw.needs_rehash(pw.hash_password(GOOD)) is False
    assert pw.needs_rehash("scrypt$1024$8$1$AAAA$AAAA") is True
    assert pw.needs_rehash("garbage") is True


def test_username_and_password_rules():
    assert pw.normalize_username("  Admin ") == "admin"
    assert pw.validate_username("admin.1") is None
    assert pw.validate_username("a") is not None
    assert pw.validate_username("bad name") is not None
    assert pw.validate_password(GOOD) is None
    assert pw.validate_password("short") is not None
    assert pw.validate_password("x" * 200) is not None


def test_create_admin_stores_hash_and_audit_without_password(app):
    result = create_admin(app)
    assert result.exit_code == 0
    assert GOOD not in result.output
    with app.app_context():
        user = get_db().execute("SELECT * FROM users").fetchone()
        assert user["username"] == "admin" and user["role"] == "admin"
        assert user["password_hash"].startswith("scrypt$") and GOOD not in user["password_hash"]
        assert pw.verify_password(GOOD, user["password_hash"])
        audit = get_db().execute("SELECT * FROM audit_events").fetchone()
        assert audit["action"] == "user.create" and audit["outcome"] == "success"
        assert GOOD not in str(tuple(audit))


def test_create_admin_rejects_duplicate_weak_and_mismatch(app):
    assert create_admin(app).exit_code == 0
    assert create_admin(app, username=" ADMIN ").exit_code != 0           # duplicate after normalizing
    assert create_admin(app, username="second", password="short").exit_code != 0
    assert create_admin(app, username="third", confirm="different pass 1").exit_code != 0
    with app.app_context():
        assert get_db().execute("SELECT count(*) FROM users").fetchone()[0] == 1