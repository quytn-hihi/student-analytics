import pytest

from app.common.config import APP_NAME, LOG_FILE, ROOT_DIR, ConfigError, get_database_url


@pytest.fixture(autouse=True)
def _no_database_url(monkeypatch):
    # setenv trước để monkeypatch khôi phục cả biến do load_dotenv thêm vào
    monkeypatch.setenv("DATABASE_URL", "")
    monkeypatch.delenv("DATABASE_URL")


def test_missing_file(tmp_path):
    with pytest.raises(ConfigError, match="DATABASE_URL="):
        get_database_url(tmp_path / ".env")


def test_wrong_scheme(tmp_path):
    env = tmp_path / ".env"
    env.write_text("DATABASE_URL=https://abc.supabase.co", encoding="utf-8")
    with pytest.raises(ConfigError, match="postgresql://"):
        get_database_url(env)


def test_reads_url(tmp_path):
    env = tmp_path / ".env"
    env.write_text("DATABASE_URL=postgresql://u:p@host:5432/postgres", encoding="utf-8")
    assert get_database_url(env) == "postgresql://u:p@host:5432/postgres"


def test_password_not_filled(tmp_path):
    env = tmp_path / ".env"
    env.write_text("DATABASE_URL=postgresql://u:CHUA_DIEN@host:5432/postgres", encoding="utf-8")
    with pytest.raises(ConfigError, match="thay CHUA_DIEN") as error:
        get_database_url(env)
    assert "scripts" not in str(error.value) and "%40" in str(error.value)


def test_log_is_kept_outside_the_project():
    assert ROOT_DIR not in LOG_FILE.parents
    assert LOG_FILE.parent.name == APP_NAME
