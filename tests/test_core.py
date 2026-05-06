from pathlib import Path

import openlidar.core as core
from openlidar.core import (
    S3Object,
    build_tile_index,
    catalogue_from_readme,
    enrich_tile_sizes,
    estimate_csv_size,
    normalize_prefixes,
    read_csv,
    sample_tiles,
    sample_tiles_from_plan,
    tile_row_from_footprint,
    write_csv,
)
from openlidar.cli import main


class FakeGeometry:
    bounds = (1.0, 2.0, 3.0, 4.0)


class FakeFeature(dict):
    geometry = FakeGeometry()


class FakeS3:
    def __init__(self):
        self.head_calls = []
        self.download_calls = []

    def head_object(self, Bucket, Key):
        self.head_calls.append((Bucket, Key))
        return {"ContentLength": 456}

    def download_file(self, Bucket, Key, Filename):
        self.download_calls.append((Bucket, Key, Filename))


def test_normalize_prefixes_from_catalogue_path():
    path, s3, https = normalize_prefixes("data/PL/GUGiK/Skaning_laserowy_2023/copc/")

    assert path == "data/PL/GUGiK/Skaning_laserowy_2023/copc"
    assert s3 == "s3://open-lidar-data/data/PL/GUGiK/Skaning_laserowy_2023/copc"
    assert https == "https://open-lidar-data.s3.eu-central-1.amazonaws.com/data/PL/GUGiK/Skaning_laserowy_2023/copc"


def test_normalize_prefixes_from_s3_prefix():
    path, s3, https = normalize_prefixes("s3://open-lidar-data/data/SI/GURS/CLSS_2024/copc")

    assert path == "data/SI/GURS/CLSS_2024/copc"
    assert s3.endswith("/data/SI/GURS/CLSS_2024/copc")
    assert https.endswith("/data/SI/GURS/CLSS_2024/copc")


def test_normalize_prefixes_url_encodes_spaces():
    _, _, https = normalize_prefixes("data/X/Test folder/copc")

    assert https == "https://open-lidar-data.s3.eu-central-1.amazonaws.com/data/X/Test%20folder/copc"


def test_catalogue_from_readme_parses_overview_table(tmp_path: Path):
    readme = tmp_path / "README.md"
    readme.write_text(
        """
| Dataset Name | EPSG | Path | Start | End | Point Density \\(points/m²\\) | Licences |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| Poland | 2180 | data/PL/GUGiK/Skaning\\_laserowy\\_2023/copc | 2023-01-01 | 2023-12-31 | 21.3 | The user can download any required data |
""",
        encoding="utf-8",
    )

    rows = catalogue_from_readme(readme)

    assert rows == [
        {
            "dataset": "Poland",
            "epsg": "2180",
            "path": "data/PL/GUGiK/Skaning_laserowy_2023/copc",
            "s3_prefix": "s3://open-lidar-data/data/PL/GUGiK/Skaning_laserowy_2023/copc",
            "https_prefix": "https://open-lidar-data.s3.eu-central-1.amazonaws.com/data/PL/GUGiK/Skaning_laserowy_2023/copc",
            "start_date": "2023-01-01",
            "end_date": "2023-12-31",
            "point_density": "21.3",
            "license": "The user can download any required data",
        }
    ]


def test_build_tile_index_resumes_existing_rows(tmp_path: Path, monkeypatch):
    output = tmp_path / "tiles.csv"
    existing = {
        "key": "data/example/a.copc.laz",
        "s3_url": "s3://open-lidar-data/data/example/a.copc.laz",
        "https_url": "https://open-lidar-data.s3.eu-central-1.amazonaws.com/data/example/a.copc.laz",
        "file_name": "a.copc.laz",
        "size_bytes": 10,
        "size_gb": 0.00000001,
        "size_gib": 10 / 1024**3,
        "file_size": 10,
    }
    write_csv([existing], output, core.TILE_COLUMNS)

    monkeypatch.setattr(
        core,
        "list_copc_files",
        lambda prefix: [
            S3Object("data/example/a.copc.laz", 10),
            S3Object("data/example/b.copc.laz", 20),
        ],
    )

    rows = build_tile_index("data/example", output, with_pdal=False, progress=False)

    assert [row["key"] for row in rows] == [
        "data/example/a.copc.laz",
        "data/example/b.copc.laz",
    ]
    assert [row["key"] for row in read_csv(output)] == [
        "data/example/a.copc.laz",
        "data/example/b.copc.laz",
    ]


def test_tile_row_from_footprint_builds_copc_urls_from_laz_name():
    feature = FakeFeature({"filename": "77379_1338306_M-34-53-D-b-1-4-4.laz", "size": "123"})

    row = tile_row_from_footprint(
        feature,
        "s3://open-lidar-data/data/PL/GUGiK/Skaning_laserowy_2023/copc/",
        "filename",
        "size",
    )

    assert row["key"] == "data/PL/GUGiK/Skaning_laserowy_2023/copc/77379_1338306_M-34-53-D-b-1-4-4.copc.laz"
    assert row["s3_url"].startswith("s3://open-lidar-data/")
    assert row["https_url"].endswith("/77379_1338306_M-34-53-D-b-1-4-4.copc.laz")
    assert row["size_bytes"] == 123
    assert (row["minx"], row["miny"], row["maxx"], row["maxy"]) == (1.0, 2.0, 3.0, 4.0)


def test_tile_row_from_footprint_preserves_copc_name():
    feature = FakeFeature({"path": "folder/tile.copc.laz"})

    row = tile_row_from_footprint(feature, "data/example/copc", "path")

    assert row["file_name"] == "tile.copc.laz"
    assert row["key"] == "data/example/copc/tile.copc.laz"


def test_estimate_csv_size_uses_size_bytes(tmp_path: Path):
    path = tmp_path / "tiles.csv"
    write_csv(
        [
            {"key": "a", "size_bytes": "100", "file_size": "1"},
            {"key": "b", "size_bytes": "200", "file_size": "1"},
        ],
        path,
        ["key", "size_bytes", "file_size"],
    )

    size = estimate_csv_size(path)

    assert size["count"] == 2
    assert size["missing_count"] == 0
    assert size["bytes"] == 300


def test_estimate_csv_size_falls_back_to_file_size_and_counts_missing(tmp_path: Path):
    path = tmp_path / "tiles.csv"
    write_csv(
        [
            {"key": "a", "file_size": "100"},
            {"key": "b", "file_size": "0"},
            {"key": "c", "file_size": ""},
        ],
        path,
        ["key", "file_size"],
    )

    size = estimate_csv_size(path)

    assert size["count"] == 3
    assert size["missing_count"] == 2
    assert size["bytes"] == 100


def test_estimate_csv_size_empty_csv(tmp_path: Path):
    path = tmp_path / "tiles.csv"
    write_csv([], path, ["key", "size_bytes"])

    size = estimate_csv_size(path)

    assert size["count"] == 0
    assert size["missing_count"] == 0
    assert size["bytes"] == 0


def test_enrich_tile_sizes_fetches_only_missing_sizes(tmp_path: Path):
    source = tmp_path / "tiles.csv"
    output = tmp_path / "tiles_sized.csv"
    write_csv(
        [
            {"key": "data/example/a.copc.laz", "size_bytes": "123", "file_size": "123"},
            {"key": "data/example/b.copc.laz", "size_bytes": "0", "file_size": "0"},
        ],
        source,
        ["key", "size_bytes", "file_size"],
    )
    s3 = FakeS3()

    rows = enrich_tile_sizes(source, output, s3=s3, progress=False)

    assert s3.head_calls == [("open-lidar-data", "data/example/b.copc.laz")]
    assert rows[1]["size_bytes"] == 456
    assert read_csv(output)[1]["size_bytes"] == "456"
    assert read_csv(output)[1]["file_size"] == "456"


def test_enrich_tile_sizes_requires_key(tmp_path: Path):
    source = tmp_path / "tiles.csv"
    output = tmp_path / "tiles_sized.csv"
    write_csv([{"size_bytes": "0"}], source, ["size_bytes"])

    try:
        enrich_tile_sizes(source, output, s3=FakeS3(), progress=False)
    except ValueError as exc:
        assert "key" in str(exc)
    else:
        raise AssertionError("Expected missing key to raise ValueError")


def test_sample_tiles_is_deterministic_and_preserves_columns(tmp_path: Path):
    source = tmp_path / "tiles.csv"
    out_a = tmp_path / "sample_a.csv"
    out_b = tmp_path / "sample_b.csv"
    rows = [{"key": str(i), "extra": f"value-{i}"} for i in range(10)]
    write_csv(rows, source, ["key", "extra"])

    sample_tiles(source, out_a, 4, seed=42)
    sample_tiles(source, out_b, 4, seed=42)

    assert read_csv(out_a) == read_csv(out_b)
    assert len(read_csv(out_a)) == 4
    assert set(read_csv(out_a)[0]) == {"key", "extra"}


def test_sample_tiles_count_larger_than_available_returns_all(tmp_path: Path):
    source = tmp_path / "tiles.csv"
    output = tmp_path / "sample.csv"
    write_csv([{"key": "a"}, {"key": "b"}], source, ["key"])

    rows = sample_tiles(source, output, 10, seed=42)

    assert len(rows) == 2
    assert len(read_csv(output)) == 2


def test_sample_tiles_empty_input_writes_empty_output(tmp_path: Path):
    source = tmp_path / "tiles.csv"
    output = tmp_path / "sample.csv"
    write_csv([], source, ["key"])

    rows = sample_tiles(source, output, 10, seed=42)

    assert rows == []
    assert read_csv(output) == []


def test_sample_tiles_from_plan_writes_outputs(tmp_path: Path):
    source = tmp_path / "tiles.csv"
    output = tmp_path / "out" / "sample.csv"
    plan = tmp_path / "plan.csv"
    write_csv([{"key": "a"}, {"key": "b"}, {"key": "c"}], source, ["key"])
    write_csv([{"tiles_csv": str(source), "count": "2", "output_csv": str(output)}], plan, ["tiles_csv", "count", "output_csv"])

    results = sample_tiles_from_plan(plan, seed=42)

    assert results == [{"tiles_csv": str(source), "output_csv": str(output), "available": 3, "sampled": 2}]
    assert len(read_csv(output)) == 2


def test_cli_estimate_size_tiles_prints_summary(tmp_path: Path, capsys):
    source = tmp_path / "tiles.csv"
    write_csv([{"key": "a", "size_bytes": "100"}], source, ["key", "size_bytes"])

    assert main(["estimate-size", "--tiles", str(source)]) == 0

    output = capsys.readouterr().out
    assert "Files: 1" in output
    assert "Total bytes: 100" in output


def test_cli_sample_tiles_writes_output(tmp_path: Path):
    source = tmp_path / "tiles.csv"
    output = tmp_path / "sample.csv"
    write_csv([{"key": "a"}, {"key": "b"}], source, ["key"])

    assert main(["sample-tiles", "--tiles", str(source), "--count", "1", "--output", str(output)]) == 0

    assert len(read_csv(output)) == 1


def test_cli_download_dry_run_does_not_call_download(tmp_path: Path, monkeypatch, capsys):
    source = tmp_path / "tiles.csv"
    write_csv([{"key": "data/example/a.copc.laz", "size_bytes": "100"}], source, ["key", "size_bytes"])

    def fail_download(*args, **kwargs):
        raise AssertionError("download_tiles should not be called during dry-run")

    monkeypatch.setattr("openlidar.cli.download_tiles", fail_download)

    assert main(["download", "--tiles", str(source), "--output-dir", str(tmp_path / "downloads"), "--dry-run"]) == 0

    output = capsys.readouterr().out
    assert "Dry run: no files downloaded." in output
