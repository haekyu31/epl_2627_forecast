from src.download import SOURCES, download_all


def test_sources_cover_files_the_pipeline_reads():
    names = set(SOURCES)
    for season in ["2021-22", "2022-23", "2023-24", "2024-25", "2025-26", "2026-27"]:
        assert f"epl_matches_{season}.csv" in names
    assert "fpl_bootstrap-static_2026-12-10.json" in names
    assert "fpl_fixtures_2026-12-10.json" in names
    assert SOURCES["epl_matches_2026-27.csv"] == "https://www.football-data.co.uk/mmz4281/2627/E0.csv"


def test_download_skips_existing_files(tmp_path):
    (tmp_path / "epl_matches_2026-27.csv").write_bytes(b"old")
    got = []
    fetch = lambda url: (got.append(url), b"new")[1]
    saved = download_all(tmp_path, fetch=fetch)
    assert (tmp_path / "epl_matches_2026-27.csv").read_bytes() == b"old"   # raw 파일은 덮어쓰지 않음
    assert "epl_matches_2026-27.csv" not in saved
    assert len(saved) == len(SOURCES) - 1 and len(got) == len(SOURCES) - 1
    assert (tmp_path / "epl_matches_2021-22.csv").read_bytes() == b"new"
