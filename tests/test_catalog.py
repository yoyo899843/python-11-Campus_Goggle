import pytest

from app.catalog import CatalogError, filter_for_profile, load_catalog
from app.models import Audience, Grade, UserProfile

EXPECTED_IDS = {
    "leave_request", "activity_registration", "graduation_hours", "course_info",
    "activity_application", "club_management", "club_create", "club_join",
}


def test_catalog_loads_and_validates():
    entries = load_catalog()
    assert {e.id for e in entries} == EXPECTED_IDS


def test_all_entries_have_official_https_source():
    for e in load_catalog():
        assert str(e.entry_url).startswith("https://")
        assert e.sources and e.steps


def test_unverified_entries_flagged():
    # 在人工驗證前，所有條目都必須標示為未驗證
    assert all(not e.verified for e in load_catalog())


def test_empty_audience_applies_to_everyone():
    profile = UserProfile(department="資訊工程學系", grade=Grade.FRESHMAN)
    assert len(filter_for_profile(load_catalog(), profile)) == len(EXPECTED_IDS)


def test_audience_filtering():
    a = Audience(departments=["資訊工程學系"], grades=[Grade.SENIOR])
    assert a.matches(UserProfile(department="資訊工程學系", grade=Grade.SENIOR))
    assert not a.matches(UserProfile(department="資訊工程學系", grade=Grade.FRESHMAN))
    assert not a.matches(UserProfile(department="中國文學系", grade=Grade.SENIOR))


def test_invalid_entry_rejected(tmp_path):
    (tmp_path / "bad.yaml").write_text("id: Bad-ID\nname: x\n", encoding="utf-8")
    with pytest.raises(CatalogError):
        load_catalog(tmp_path)


def test_duplicate_id_rejected(tmp_path):
    src = (load_catalog.__globals__["CATALOG_DIR"] / "services" / "club_join.yaml").read_text(encoding="utf-8")
    (tmp_path / "a.yaml").write_text(src, encoding="utf-8")
    (tmp_path / "b.yaml").write_text(src, encoding="utf-8")
    with pytest.raises(CatalogError, match="重複"):
        load_catalog(tmp_path)
