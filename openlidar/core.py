from __future__ import annotations

import csv
import json
import random
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable, Iterable
from urllib.parse import quote

DEFAULT_BUCKET = "open-lidar-data"
DEFAULT_S3_ROOT = f"s3://{DEFAULT_BUCKET}/data"
DEFAULT_HTTPS_ROOT = "https://open-lidar-data.s3.eu-central-1.amazonaws.com/data"

CATALOGUE_COLUMNS = [
    "dataset",
    "epsg",
    "path",
    "s3_prefix",
    "https_prefix",
    "start_date",
    "end_date",
    "point_density",
    "license",
]

TILE_COLUMNS = [
    "key",
    "s3_url",
    "https_url",
    "file_name",
    "size_bytes",
    "size_gb",
    "size_gib",
    "minx",
    "miny",
    "maxx",
    "maxy",
    "num_points",
    "file_size",
    "dimensions",
]

FILENAME_COLUMNS = [
    "key",
    "s3_url",
    "s3_uri",
    "https_url",
    "url",
    "path",
    "file_path",
    "filename",
    "file_name",
    "file",
    "name",
]

SIZE_COLUMNS = [
    "size_bytes",
    "file_size",
    "filesize",
    "bytes",
    "size",
]


@dataclass(frozen=True)
class S3Object:
    key: str
    size: int


def unsigned_s3_client() -> Any:
    import boto3
    from botocore import UNSIGNED
    from botocore.config import Config

    return boto3.client("s3", config=Config(signature_version=UNSIGNED))


def clean_markdown_cell(value: str) -> str:
    value = value.strip()
    value = value.replace("<br/>", " ").replace("<br>", " ")
    return re.sub(r"\\([\\`*_{}\[\]()#+\-.!|])", r"\1", value)


def split_markdown_row(line: str) -> list[str]:
    line = line.strip()
    if not line.startswith("|") or not line.endswith("|"):
        return []
    return [clean_markdown_cell(cell) for cell in line.strip("|").split("|")]


def normalize_prefixes(path_or_prefix: str) -> tuple[str, str, str]:
    """Return path, s3 prefix, and HTTPS prefix for an Open LiDAR path/prefix."""
    value = path_or_prefix.strip().rstrip("/")
    if value.startswith("s3://"):
        without_scheme = value[5:]
        bucket, _, key = without_scheme.partition("/")
        if bucket != DEFAULT_BUCKET:
            raise ValueError(f"Expected bucket {DEFAULT_BUCKET!r}, got {bucket!r}")
        path = key
    elif value.startswith("https://"):
        prefix = DEFAULT_HTTPS_ROOT.rstrip("/") + "/"
        if not value.startswith(prefix):
            raise ValueError(f"Expected URL under {DEFAULT_HTTPS_ROOT}")
        path = value[len(prefix) :]
    else:
        path = value

    path = path.lstrip("/")
    if not path.startswith("data/"):
        path = f"data/{path}"
    path = path.rstrip("/")

    encoded_path = "/".join(quote(part) for part in path.split("/"))
    return path, f"s3://{DEFAULT_BUCKET}/{path}", f"https://open-lidar-data.s3.eu-central-1.amazonaws.com/{encoded_path}"


def catalogue_from_readme(readme_path: str | Path) -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    in_table = False
    for line in Path(readme_path).read_text(encoding="utf-8").splitlines():
        cells = split_markdown_row(line)
        if not cells:
            if in_table:
                break
            continue
        if len(cells) >= 7 and cells[:5] == ["Dataset Name", "EPSG", "Path", "Start", "End"] and cells[6] == "Licences":
            in_table = True
            continue
        if not in_table or all(set(cell) <= {":", "-"} for cell in cells):
            continue
        if len(cells) < 7:
            continue

        path, s3_prefix, https_prefix = normalize_prefixes(cells[2])
        rows.append(
            {
                "dataset": cells[0],
                "epsg": cells[1],
                "path": path,
                "s3_prefix": s3_prefix,
                "https_prefix": https_prefix,
                "start_date": cells[3],
                "end_date": cells[4],
                "point_density": cells[5],
                "license": cells[6],
            }
        )
    return rows


def write_csv(rows: Iterable[dict[str, Any]], output: str | Path, columns: list[str]) -> None:
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def append_csv_row(row: dict[str, Any], output: str | Path, columns: list[str]) -> None:
    output = Path(output)
    write_header = not output.exists() or output.stat().st_size == 0
    with output.open("a", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        if write_header:
            writer.writeheader()
        writer.writerow(row)
        f.flush()


def read_csv(path: str | Path) -> list[dict[str, str]]:
    with Path(path).open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def csv_columns(path: str | Path) -> list[str]:
    with Path(path).open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f).fieldnames or [])


def _size_value(row: dict[str, Any]) -> int:
    for column in ("size_bytes", "file_size"):
        value = row.get(column)
        if value in (None, ""):
            continue
        try:
            size = int(float(value))
        except (TypeError, ValueError):
            continue
        if size > 0:
            return size
    return 0


def _set_size_fields(row: dict[str, Any], size: int) -> dict[str, Any]:
    row["size_bytes"] = size
    row["size_gb"] = size / 1_000_000_000
    row["size_gib"] = size / 1024**3
    row["file_size"] = size
    return row


def estimate_csv_size(tile_csv: str | Path) -> dict[str, float | int]:
    rows = read_csv(tile_csv)
    sizes = [_size_value(row) for row in rows]
    total = sum(sizes)
    missing = sum(1 for size in sizes if size == 0)
    return {
        "count": len(rows),
        "missing_count": missing,
        "bytes": total,
        "gb": total / 1_000_000_000,
        "gib": total / 1024**3,
    }


def list_copc_files(prefix: str, s3: Any | None = None) -> list[S3Object]:
    path, _, _ = normalize_prefixes(prefix)
    key_prefix = path.rstrip("/") + "/"
    s3 = s3 or unsigned_s3_client()
    paginator = s3.get_paginator("list_objects_v2")
    files: list[S3Object] = []
    for page in paginator.paginate(Bucket=DEFAULT_BUCKET, Prefix=key_prefix):
        for item in page.get("Contents", []):
            key = item["Key"]
            if key.endswith(".copc.laz"):
                files.append(S3Object(key=key, size=int(item.get("Size", 0))))
    return files


def estimate_size(objects: Iterable[S3Object]) -> dict[str, float | int]:
    files = list(objects)
    total = sum(obj.size for obj in files)
    return {
        "count": len(files),
        "bytes": total,
        "gb": total / 1_000_000_000,
        "gib": total / 1024**3,
    }


def head_object_size(key: str, s3: Any | None = None) -> int:
    key = key.strip()
    if not key:
        raise ValueError("Cannot fetch S3 size for an empty key.")
    s3 = s3 or unsigned_s3_client()
    response = s3.head_object(Bucket=DEFAULT_BUCKET, Key=key)
    return int(response["ContentLength"])


def key_to_urls(key: str) -> tuple[str, str]:
    encoded_key = "/".join(quote(part) for part in key.split("/"))
    return f"s3://{DEFAULT_BUCKET}/{key}", f"https://open-lidar-data.s3.eu-central-1.amazonaws.com/{encoded_key}"


def _first_existing_column(columns: Iterable[str], candidates: list[str]) -> str | None:
    by_lower = {column.lower(): column for column in columns}
    for candidate in candidates:
        if candidate.lower() in by_lower:
            return by_lower[candidate.lower()]
    return None


def _copc_file_name(value: Any) -> str:
    raw = str(value).strip()
    if not raw:
        raise ValueError("Empty filename value in footprint index.")
    file_name = raw.rstrip("/").rsplit("/", 1)[-1]
    if file_name.endswith(".copc.laz"):
        return file_name
    if file_name.endswith(".laz"):
        return f"{file_name[:-4]}.copc.laz"
    return f"{file_name}.copc.laz"


def tile_row_from_footprint(
    feature: Any,
    dataset_prefix: str,
    filename_column: str,
    size_column: str | None = None,
) -> dict[str, Any]:
    path, _, _ = normalize_prefixes(dataset_prefix)
    file_name = _copc_file_name(feature[filename_column])
    key = f"{path.rstrip('/')}/{file_name}"
    s3_url, https_url = key_to_urls(key)
    bounds = feature.geometry.bounds
    size = int(feature[size_column]) if size_column and feature.get(size_column) not in (None, "") else 0
    return {
        "key": key,
        "s3_url": s3_url,
        "https_url": https_url,
        "file_name": file_name,
        "size_bytes": size,
        "size_gb": size / 1_000_000_000,
        "size_gib": size / 1024**3,
        "minx": bounds[0],
        "miny": bounds[1],
        "maxx": bounds[2],
        "maxy": bounds[3],
        "file_size": size,
    }


def pdal_summary(https_url: str) -> dict[str, Any]:
    result = subprocess.run(
        ["pdal", "info", "--summary", https_url],
        check=True,
        capture_output=True,
        text=True,
    )
    return json.loads(result.stdout)


def _find_first(mapping: Any, names: set[str]) -> Any:
    if isinstance(mapping, dict):
        for key, value in mapping.items():
            if key in names:
                return value
            found = _find_first(value, names)
            if found is not None:
                return found
    elif isinstance(mapping, list):
        for item in mapping:
            found = _find_first(item, names)
            if found is not None:
                return found
    return None


def _extract_bounds(summary: dict[str, Any]) -> tuple[Any, Any, Any, Any]:
    bounds = _find_first(summary, {"bounds", "bbox"})
    if not isinstance(bounds, dict):
        return None, None, None, None
    if "native" in bounds and isinstance(bounds["native"], dict):
        bounds = bounds["native"]
    if all(key in bounds for key in ("minx", "miny", "maxx", "maxy")):
        return bounds["minx"], bounds["miny"], bounds["maxx"], bounds["maxy"]
    if "min" in bounds and "max" in bounds:
        return bounds["min"][0], bounds["min"][1], bounds["max"][0], bounds["max"][1]
    return None, None, None, None


def tile_row(obj: S3Object, with_pdal: bool = True) -> dict[str, Any]:
    s3_url, https_url = key_to_urls(obj.key)
    row: dict[str, Any] = {
        "key": obj.key,
        "s3_url": s3_url,
        "https_url": https_url,
        "file_name": Path(obj.key).name,
        "size_bytes": obj.size,
        "size_gb": obj.size / 1_000_000_000,
        "size_gib": obj.size / 1024**3,
        "file_size": obj.size,
    }
    if with_pdal:
        summary = pdal_summary(https_url)
        row["minx"], row["miny"], row["maxx"], row["maxy"] = _extract_bounds(summary)
        row["num_points"] = _find_first(summary, {"num_points", "points"})
        dimensions = _find_first(summary, {"dimensions"})
        row["dimensions"] = ",".join(dimensions) if isinstance(dimensions, list) else dimensions
        row["file_size"] = _find_first(summary, {"file_size", "filesize"}) or obj.size
    return row


def _indexed_keys(output_csv: str | Path) -> set[str]:
    output_csv = Path(output_csv)
    if not output_csv.exists() or output_csv.stat().st_size == 0:
        return set()
    return {row["key"] for row in read_csv(output_csv) if row.get("key")}


def _progress_runner(enabled: bool) -> tuple[Any, Callable[[Any, int], None], Callable[[Any, str], None]]:
    if not enabled:
        return None, lambda task, amount=1: None, lambda task, name: None
    try:
        from rich.progress import BarColumn, Progress, SpinnerColumn, TextColumn, TimeElapsedColumn, TimeRemainingColumn
    except ImportError:
        return None, lambda task, amount=1: None, lambda task, name: None

    progress = Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        BarColumn(),
        TextColumn("{task.completed}/{task.total}"),
        TimeElapsedColumn(),
        TimeRemainingColumn(),
        TextColumn("{task.fields[current]}"),
    )
    return (
        progress,
        lambda task, amount=1: progress.advance(task, amount),
        lambda task, name: progress.update(task, current=Path(name).name),
    )


def build_tile_index(
    prefix: str,
    output_csv: str | Path,
    gpkg: str | Path | None = None,
    *,
    with_pdal: bool = True,
    resume: bool = True,
    progress: bool = True,
) -> list[dict[str, Any]]:
    output_csv = Path(output_csv)
    if not resume and output_csv.exists():
        output_csv.unlink()

    progress_ui, advance, update_current = _progress_runner(progress)
    if progress_ui:
        with progress_ui:
            listing = progress_ui.add_task("Listing COPC files", total=None, current="")
            objects = list_copc_files(prefix)
            progress_ui.update(listing, total=1, completed=1, current=f"{len(objects)} files")
            _write_tile_index_rows(objects, output_csv, with_pdal, resume, progress_ui, advance, update_current)
    else:
        objects = list_copc_files(prefix)
        _write_tile_index_rows(objects, output_csv, with_pdal, resume, None, advance, update_current)

    if not output_csv.exists():
        write_csv([], output_csv, TILE_COLUMNS)
    rows = read_csv(output_csv) if output_csv.exists() else []
    if gpkg:
        write_gpkg(rows, gpkg)
    return rows


def enrich_tile_sizes(
    tile_csv: str | Path,
    output_csv: str | Path,
    s3: Any | None = None,
    *,
    progress: bool = True,
) -> list[dict[str, Any]]:
    rows = read_csv(tile_csv)
    columns = csv_columns(tile_csv)
    for column in ("size_bytes", "size_gb", "size_gib", "file_size"):
        if column not in columns:
            columns.append(column)

    progress_ui, advance, update_current = _progress_runner(progress)

    def enrich_rows(task: Any = None) -> None:
        client = s3
        for row in rows:
            key = row.get("key", "").strip()
            if not key:
                raise ValueError("Cannot enrich tile sizes: row is missing required 'key' value.")
            if task is not None:
                update_current(task, key)
            if _size_value(row) == 0:
                client = client or unsigned_s3_client()
                _set_size_fields(row, head_object_size(key, s3=client))
            if task is not None:
                advance(task, 1)

    if progress_ui:
        with progress_ui:
            task = progress_ui.add_task("Enriching tile sizes", total=len(rows), current="")
            enrich_rows(task)
    else:
        enrich_rows()

    write_csv(rows, output_csv, columns)
    return rows


def sample_tiles(tile_csv: str | Path, output_csv: str | Path, count: int, seed: int = 42) -> list[dict[str, str]]:
    if count < 0:
        raise ValueError("Sample count must be zero or greater.")
    rows = read_csv(tile_csv)
    columns = csv_columns(tile_csv)
    sampled = random.Random(seed).sample(rows, k=min(count, len(rows))) if rows else []
    Path(output_csv).parent.mkdir(parents=True, exist_ok=True)
    write_csv(sampled, output_csv, columns)
    return sampled


def sample_tiles_from_plan(plan_csv: str | Path, seed: int = 42) -> list[dict[str, Any]]:
    plan_rows = read_csv(plan_csv)
    results = []
    for plan in plan_rows:
        tiles_csv = plan.get("tiles_csv", "").strip()
        output_csv = plan.get("output_csv", "").strip()
        count_value = plan.get("count", "").strip()
        if not tiles_csv or not output_csv or not count_value:
            raise ValueError("Sample plan rows must include tiles_csv, count, and output_csv.")
        if not Path(tiles_csv).exists():
            raise FileNotFoundError(f"Sample input file not found: {tiles_csv}")
        rows = sample_tiles(tiles_csv, output_csv, int(count_value), seed=seed)
        results.append(
            {
                "tiles_csv": tiles_csv,
                "output_csv": output_csv,
                "available": len(read_csv(tiles_csv)),
                "sampled": len(rows),
            }
        )
    return results


def build_tile_index_from_shp(
    footprint_path: str | Path,
    dataset_prefix: str,
    output_csv: str | Path,
    gpkg: str | Path | None = None,
    *,
    filename_column: str | None = None,
    size_column: str | None = None,
) -> list[dict[str, Any]]:
    try:
        import geopandas as gpd
    except ImportError as exc:
        raise RuntimeError("Install geopandas to build a tile index from shapefile/vector footprints.") from exc

    gdf = gpd.read_file(footprint_path)
    if gdf.empty:
        write_csv([], output_csv, TILE_COLUMNS)
        return []

    filename_column = filename_column or _first_existing_column(gdf.columns, FILENAME_COLUMNS)
    if not filename_column:
        columns = ", ".join(str(column) for column in gdf.columns)
        raise ValueError(
            "Could not detect the footprint filename column. "
            f"Pass --filename-column explicitly. Available columns: {columns}"
        )
    if filename_column not in gdf.columns:
        raise ValueError(f"Filename column {filename_column!r} does not exist in {footprint_path}.")

    size_column = size_column or _first_existing_column(gdf.columns, SIZE_COLUMNS)
    if size_column and size_column not in gdf.columns:
        raise ValueError(f"Size column {size_column!r} does not exist in {footprint_path}.")

    rows = [
        tile_row_from_footprint(feature, dataset_prefix, filename_column, size_column)
        for _, feature in gdf.iterrows()
        if feature.geometry is not None and not feature.geometry.is_empty
    ]
    write_csv(rows, output_csv, TILE_COLUMNS)
    if gpkg:
        write_gpkg(rows, gpkg)
    return rows


def _write_tile_index_rows(
    objects: list[S3Object],
    output_csv: Path,
    with_pdal: bool,
    resume: bool,
    progress_ui: Any,
    advance: Callable[[Any, int], None],
    update_current: Callable[[Any, str], None],
) -> None:
    done = _indexed_keys(output_csv) if resume else set()
    remaining = [obj for obj in objects if obj.key not in done]

    task = None
    if progress_ui:
        task = progress_ui.add_task(
            "Building tile index",
            total=len(objects),
            completed=len(objects) - len(remaining),
            current=f"resuming, {len(remaining)} left" if done else "",
        )

    for obj in remaining:
        if task is not None:
            update_current(task, obj.key)
        append_csv_row(tile_row(obj, with_pdal=with_pdal), output_csv, TILE_COLUMNS)
        if task is not None:
            advance(task, 1)


def write_gpkg(rows: list[dict[str, Any]], output: str | Path) -> None:
    try:
        import geopandas as gpd
        from shapely.geometry import box
    except ImportError as exc:
        raise RuntimeError("Install geopandas and shapely to write GeoPackage output.") from exc

    features = []
    for row in rows:
        if all(row.get(name) not in (None, "") for name in ("minx", "miny", "maxx", "maxy")):
            feature = dict(row)
            feature["geometry"] = box(float(row["minx"]), float(row["miny"]), float(row["maxx"]), float(row["maxy"]))
            features.append(feature)
    gpd.GeoDataFrame(features, geometry="geometry").to_file(output, driver="GPKG")


def _geojson_bbox(path: str | Path) -> tuple[float, float, float, float]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if "bbox" in data:
        bbox = data["bbox"]
        return float(bbox[0]), float(bbox[1]), float(bbox[2]), float(bbox[3])

    values: list[tuple[float, float]] = []

    def collect(coords: Any) -> None:
        if isinstance(coords, list) and coords and isinstance(coords[0], (int, float)):
            values.append((float(coords[0]), float(coords[1])))
        elif isinstance(coords, list):
            for item in coords:
                collect(item)

    if data.get("type") == "FeatureCollection":
        for feature in data["features"]:
            collect(feature["geometry"]["coordinates"])
    elif data.get("type") == "Feature":
        collect(data["geometry"]["coordinates"])
    else:
        collect(data["coordinates"])

    xs = [value[0] for value in values]
    ys = [value[1] for value in values]
    return min(xs), min(ys), max(xs), max(ys)


def _bbox_intersects(a: tuple[float, float, float, float], b: tuple[float, float, float, float]) -> bool:
    return a[0] <= b[2] and a[2] >= b[0] and a[1] <= b[3] and a[3] >= b[1]


def filter_aoi(tile_csv: str | Path, aoi_geojson: str | Path, output_csv: str | Path) -> list[dict[str, str]]:
    aoi_bbox = _geojson_bbox(aoi_geojson)
    rows = []
    for row in read_csv(tile_csv):
        if not all(row.get(name) for name in ("minx", "miny", "maxx", "maxy")):
            continue
        tile_bbox = (float(row["minx"]), float(row["miny"]), float(row["maxx"]), float(row["maxy"]))
        if _bbox_intersects(tile_bbox, aoi_bbox):
            rows.append(row)
    write_csv(rows, output_csv, TILE_COLUMNS)
    return rows


def download_tiles(tile_csv: str | Path, output_dir: str | Path, s3: Any | None = None, *, dry_run: bool = False) -> int:
    output_dir = Path(output_dir)
    if dry_run:
        return len(read_csv(tile_csv))
    output_dir.mkdir(parents=True, exist_ok=True)
    s3 = s3 or unsigned_s3_client()
    count = 0
    for row in read_csv(tile_csv):
        key = row["key"]
        target = output_dir / key
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            s3.download_file(DEFAULT_BUCKET, key, str(target))
        count += 1
    return count
