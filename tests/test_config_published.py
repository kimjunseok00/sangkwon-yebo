"""결과 폴더 위치 규칙(core.config.resolve_published_dir) 확인. 배포 서버에서 published/를 찾는지 본다."""

from pathlib import Path

from core.config import resolve_published_dir


def test_env_absolute_path_wins(tmp_path):
    (tmp_path / "published").mkdir()
    assert resolve_published_dir(str(tmp_path / "x"), tmp_path) == tmp_path / "x"


def test_env_relative_path_is_from_repo_root(tmp_path):
    # 실행 위치와 상관없이 저장소 루트 기준으로 푼다
    assert resolve_published_dir("published", tmp_path) == tmp_path / "published"


def test_local_build_preferred_over_repo_copy(tmp_path):
    local = tmp_path / "data" / "processed" / "published"
    local.mkdir(parents=True)
    (tmp_path / "published").mkdir()
    assert resolve_published_dir(None, tmp_path) == local


def test_repo_copy_used_when_no_local_build(tmp_path):
    # 배포 서버 상황: data/processed/는 비어 있고 저장소의 published/만 있다
    (tmp_path / "data" / "processed").mkdir(parents=True)
    (tmp_path / "published").mkdir()
    assert resolve_published_dir(None, tmp_path) == tmp_path / "published"


def test_default_when_nothing_exists(tmp_path):
    assert resolve_published_dir(None, tmp_path) == Path(tmp_path / "data" / "processed" / "published")
