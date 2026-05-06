# Summary: Open LiDAR Data + Canopy Height Model Pipeline Planning

We are building a Python pipeline for creating canopy height model training data from public LiDAR data, mainly from the Open LiDAR Data S3 bucket.

The long-term goal is to support a satellite-based canopy height estimation model for the GridGuardian/SatGuard project, using LiDAR-derived CHM rasters as ground-truth labels and Sentinel imagery as input features.

## 1. Correct Open LiDAR Data bucket

The correct public S3 path is:

```bash
s3://open-lidar-data/data/
```

Not:

```bash
s3://open-lidar-datadata/
```

The bucket is public, so AWS CLI commands should use:

```bash
--no-sign-request
```

Example root listing:

```bash
aws s3 ls s3://open-lidar-data/data/ --no-sign-request
```

This shows country folders such as:

```text
BE/
CH/
DE/
DK/
EE/
ES/
FI/
FR/
IE/
LU/
LV/
NL/
PL/
SE/
SI/
UK/
US/
```

## 2. Archive size findings

We estimated the total size using:

```bash
aws s3 ls s3://open-lidar-data/data/ \
  --recursive \
  --no-sign-request \
| awk '
  {sum += $3; count += 1}
  END {
    printf "Objects: %d\n", count
    printf "Total: %.2f GiB\n", sum/1024/1024/1024
    printf "Total: %.2f GB\n", sum/1000/1000/1000
  }'
```

Result for full `data/` prefix:

```text
Objects: 3,284,373
Total: 246,352.25 GiB
Total: 264,518.71 GB
```

So the full archive is approximately:

```text
246 TiB / 264.5 TB
```

Poland alone was estimated as:

```text
Objects: 505,084
Total: 43,633.25 GiB
Total: 46,850.85 GB
```

So we must not download full countries. The workflow must be **query-first, download-selectively**.

## 3. File format decision: `.copc.laz` vs `.laz`

Recommendation:

```text
Use .copc.laz by default.
```

Reason:

* COPC is still LAZ-compressed point cloud data.
* COPC is spatially organized and better for remote metadata access and spatial filtering.
* PDAL can read remote COPC files over HTTPS.
* COPC allows us to inspect bounds and metadata without downloading the full file.

Use original `.laz` only if:

```text
- COPC is missing,
- the downstream tool cannot read COPC,
- original provider metadata/dimensions are needed,
- or there is evidence the COPC conversion changed something important.
```

## 4. Dataset selection

We decided to focus on **recent Slovenia and Poland datasets**, because they are reasonably similar to Hungarian/Central European vegetation and are recent.

Important catalogue facts used:

### Slovenia

```text
Dataset path:
s3://open-lidar-data/data/SI/GURS/CLSS_2024/copc/

EPSG:
3794

Dataset period:
2024-01-01 to 2024-12-12

Point density:
33.66 pts/m²
```

### Poland

```text
Dataset path:
s3://open-lidar-data/data/PL/GUGiK/Skaning_laserowy_2023/copc/

EPSG:
2180

Dataset period:
2023-01-01 to 2023-12-31

Point density:
21.3 pts/m²
```

Important principle:

```text
S3 LastModified date is not LiDAR acquisition date.
```

For acquisition date, use the dataset catalogue/provider metadata. For exact per-tile acquisition time, we may later inspect LAS/COPC GPS time fields, but that requires careful interpretation.

## 5. Remote COPC metadata access works

We tested:

```bash
pdal info --summary \
  "https://open-lidar-data.s3.eu-central-1.amazonaws.com/data/PL/GUGiK/Skaning_laserowy_2023/copc/77844_1383682_M-34-64-A-a-3-4-3-1.copc.laz" \
  | jq
```

Result:

```json
{
  "file_size": 90185508,
  "filename": "https://open-lidar-data.s3.eu-central-1.amazonaws.com/data/PL/GUGiK/Skaning_laserowy_2023/copc/77844_1383682_M-34-64-A-a-3-4-3-1.copc.laz",
  "pdal_version": "2.10.1",
  "reader": "readers.copc",
  "summary": {
    "bounds": {
      "maxx": 538416.47,
      "maxy": 266053.59,
      "maxz": 407.4,
      "minx": 537855.63,
      "miny": 265470.84,
      "minz": 340.76
    },
    "dimensions": "X, Y, Z, Intensity, ReturnNumber, NumberOfReturns, ScanDirectionFlag, EdgeOfFlightLine, Classification, Synthetic, KeyPoint, Withheld, Overlap, ScanAngleRank, UserData, PointSourceId, GpsTime, ScanChannel, Red, Green, Blue",
    "num_points": 11639210
  }
}
```

This confirms that the pipeline can remotely extract:

```text
file_size
bounds
num_points
dimensions
CRS/reader metadata
```

without downloading full point clouds.

## 6. Desired pipeline architecture

We want Codex to build a Python package/CLI for this.

Suggested repo structure:

```text
lidar-chm-pipeline/
  README.md
  pyproject.toml
  configs/
    example_aoi.yaml
  data/
    inventories/
    downloads/
    outputs/
  src/
    open_lidar/
      catalogue.py
      s3_inventory.py
      copc_metadata.py
      aoi_filter.py
      downloader.py
      chm_pipeline.py
      raster_tools.py
      cli.py
  scripts/
    build_catalogue_csv.py
    build_tile_inventory.py
    download_matching_tiles.py
    generate_chm.py
  tests/
```

## 7. First pipeline milestone

Do **not** start with the CHM algorithm first. First build the safe data-selection pipeline.

Milestone 1:

```text
Given:
- Open LiDAR dataset prefix
- AOI GeoJSON

Produce:
- dataset catalogue CSV
- tile inventory CSV
- selected/intersecting tiles CSV
- estimated download size
- optional download script/command
```

CLI commands should eventually include:

```bash
openlidar catalogue
openlidar list
openlidar estimate-size
openlidar build-tile-index
openlidar filter-aoi
openlidar download
```

## 8. Later CHM generation milestone

Once selective downloading works, implement CHM generation.

Input:

```text
local .copc.laz or .laz files
output resolution
target CRS
classification settings
```

Output:

```text
DTM_1m.tif
DSM_p95_1m.tif
CHM_p95_1m.tif
CHM_p95_5m.tif
CHM_p95_10m.tif
canopy_cover_fraction_10m.tif
processing_report.json
```

For Sentinel-based training, the most useful target is likely:

```text
CHM_p95_10m.tif
```

because Sentinel-2 has 10 m bands and p95 height is more robust than raw max height.

## 9. CHM logic

For each tile/AOI:

```text
1. Read COPC/LAZ
2. Check CRS and metadata
3. Extract ground points, usually Classification == 2
4. Build DTM from ground points
5. Normalize point heights above ground
6. Build DSM/canopy surface from high non-ground / vegetation points
7. Compute CHM = DSM - DTM
8. Remove unrealistic heights/outliers
9. Aggregate to 1 m, 5 m, and 10 m rasters
10. Save GeoTIFF outputs and processing report
```

Important dimensions/classes:

```text
X, Y, Z
Classification
ReturnNumber
NumberOfReturns
GpsTime
RGB if available
```

Classification codes may vary, but typically:

```text
2 = ground
3 = low vegetation
4 = medium vegetation
5 = high vegetation
```

Do not blindly trust vegetation classes in every dataset. Some datasets may only reliably classify ground/non-ground.

## 10. AOI strategy

We created candidate AOIs for Slovenia and Poland, including positive canopy AOIs and negative/control AOIs.

The idea is to avoid training a model that predicts trees everywhere. We need:

```text
positive examples:
- riparian forest
- lowland forest
- mixed forest
- field-boundary trees
- tree rows

negative/confusion examples:
- agriculture
- urban areas
- buildings
- roads
- industrial surfaces
- vineyards/orchards
- sparse low vegetation
```

## 11. Candidate AOIs and hit results

A script was run:

```bash
sh scripts/filter_all_reprojected_aois.sh
```

It filtered reprojected AOIs against COPC tile inventories.

Results:

```text
PL_BIALOWIEZA_DENSE_FOREST_STRESS_epsg2180
Wrote 0 selected tiles

PL_CENTRAL_POLAND_AGRICULTURE_NEGATIVE_epsg2180
Wrote 0 selected tiles

PL_OPOLE_AGRICULTURE_NEGATIVE_epsg2180
Wrote 0 selected tiles

PL_OPOLE_SILESIA_AGRI_FOREST_MOSAIC_epsg2180
Wrote 0 selected tiles

PL_SOUTHERN_FOOTHILLS_MIXED_epsg2180
Wrote 1075 selected tiles

PL_UPPER_SILESIA_URBAN_INDUSTRIAL_NEGATIVE_epsg2180
Wrote 0 selected tiles

SI_DRAVA_MARIBOR_MIXED_epsg3794
Wrote 576 selected tiles

SI_DRAVSKO_POLJE_AGRICULTURE_NEGATIVE_epsg3794
Wrote 408 selected tiles

SI_KOCEVJE_DENSE_MIXED_FOREST_epsg3794
Wrote 0 selected tiles

SI_KRAKOVSKI_GOZD_LOWLAND_FOREST_epsg3794
Wrote 0 selected tiles

SI_MARIBOR_URBAN_EDGE_NEGATIVE_epsg3794
Wrote 110 selected tiles

SI_MURA_PREKMURJE_RIPARIAN_epsg3794
Wrote 570 selected tiles

SI_PTUJ_ORCHARD_VINEYARD_CONFUSION_epsg3794
Wrote 320 selected tiles
```

Interpretation:

The following AOIs are usable immediately:

```text
PL_SOUTHERN_FOOTHILLS_MIXED: 1075 tiles
SI_DRAVA_MARIBOR_MIXED: 576 tiles
SI_DRAVSKO_POLJE_AGRICULTURE_NEGATIVE: 408 tiles
SI_MARIBOR_URBAN_EDGE_NEGATIVE: 110 tiles
SI_MURA_PREKMURJE_RIPARIAN: 570 tiles
SI_PTUJ_ORCHARD_VINEYARD_CONFUSION: 320 tiles
```

The zero-hit AOIs should be dropped or redesigned for now. They may be outside the actual dataset coverage or outside the inventory used.

## 12. Revised first download plan

Do **not** download all selected tiles. The selected AOIs total:

```text
1075 + 576 + 408 + 110 + 570 + 320 = 3059 tiles
```

That is too much for the first experiment.

Recommended first sample:

```text
SI_MARIBOR_URBAN_EDGE_NEGATIVE: 10–20 tiles
SI_DRAVSKO_POLJE_AGRICULTURE_NEGATIVE: 20–30 tiles
SI_MURA_PREKMURJE_RIPARIAN: 30–50 tiles
SI_PTUJ_ORCHARD_VINEYARD_CONFUSION: 20–30 tiles
SI_DRAVA_MARIBOR_MIXED: 30–50 tiles
PL_SOUTHERN_FOOTHILLS_MIXED: 30–50 tiles
```

This gives:

```text
urban hard negative
agricultural negative
riparian/lowland canopy
orchard/vineyard confusion
mixed river/urban/foothill vegetation
hilly forest-agriculture generalization
```

Revised priority order:

```text
1. SI_MARIBOR_URBAN_EDGE_NEGATIVE
2. SI_DRAVSKO_POLJE_AGRICULTURE_NEGATIVE
3. SI_MURA_PREKMURJE_RIPARIAN
4. SI_PTUJ_ORCHARD_VINEYARD_CONFUSION
5. SI_DRAVA_MARIBOR_MIXED
6. PL_SOUTHERN_FOOTHILLS_MIXED
```

## 13. Sampling selected tile CSVs

Use something like this to create smaller sampled manifests:

```bash
python - <<'PY'
from pathlib import Path
import pandas as pd

selected_dir = Path("notebooks/selected_tiles")
out_dir = Path("notebooks/selected_tiles_sampled")
out_dir.mkdir(parents=True, exist_ok=True)

sample_plan = {
    "SI_MARIBOR_URBAN_EDGE_NEGATIVE_epsg3794_tiles.csv": 20,
    "SI_DRAVSKO_POLJE_AGRICULTURE_NEGATIVE_epsg3794_tiles.csv": 30,
    "SI_MURA_PREKMURJE_RIPARIAN_epsg3794_tiles.csv": 50,
    "SI_PTUJ_ORCHARD_VINEYARD_CONFUSION_epsg3794_tiles.csv": 30,
    "SI_DRAVA_MARIBOR_MIXED_epsg3794_tiles.csv": 50,
    "PL_SOUTHERN_FOOTHILLS_MIXED_epsg2180_tiles.csv": 50,
}

for name, n in sample_plan.items():
    path = selected_dir / name
    if not path.exists():
        print(f"Missing: {path}")
        continue

    df = pd.read_csv(path)

    if len(df) == 0:
        print(f"Skipping empty: {name}")
        continue

    sampled = df.sample(n=min(n, len(df)), random_state=42)
    out_path = out_dir / name.replace("_tiles.csv", f"_sample_{len(sampled)}_tiles.csv")
    sampled.to_csv(out_path, index=False)

    print(f"Wrote {len(sampled)} tiles -> {out_path}")
PY
```

## 14. Need size estimation per selected AOI

If selected tile CSVs contain a file-size column, estimate size with:

```bash
python - <<'PY'
from pathlib import Path
import pandas as pd

folder = Path("notebooks/selected_tiles")

for f in sorted(folder.glob("*_tiles.csv")):
    df = pd.read_csv(f)

    size_col = None
    for c in ["file_size_bytes", "file_size", "size_bytes", "ContentLength"]:
        if c in df.columns:
            size_col = c
            break

    print(f"\n=== {f.name} ===")
    print(f"tiles: {len(df)}")

    if size_col:
        total = df[size_col].sum()
        print(f"size: {total/1024**3:.2f} GiB")
        print(f"size: {total/1000**3:.2f} GB")
    else:
        print("size: no size column found")
        print("columns:", list(df.columns))
PY
```

If no size column exists, extend tile inventory generation to include:

```text
file_size_bytes
```

from `pdal info --summary` or S3 listing.

## 15. Important implementation requirements for Codex

Codex should build the pipeline with these constraints:

```text
- Python 3.11+
- CLI-first design
- no data download during tests
- support public S3 access without credentials
- use AWS CLI or boto3 for S3 listing/downloading
- use PDAL subprocess calls for remote COPC metadata
- use geopandas/shapely/pyproj for AOI filtering
- use pandas for inventories
- output CSV and optionally GeoPackage
- all downloads must support dry-run and size estimation
- all commands must avoid accidental full-country or full-bucket downloads
```

## 16. Key safety rules

```text
1. Never sync full s3://open-lidar-data/data/
2. Never sync full country prefixes without estimating size.
3. Always build tile inventory first.
4. Always filter by AOI before download.
5. Always estimate selected tile size before download.
6. Use .copc.laz first.
7. Use dataset catalogue Start/End for acquisition date.
8. Do not use S3 LastModified as acquisition date.
9. Include negative AOIs in training.
10. Split train/validation/test spatially, not randomly by pixels.
```

## 17. Recommended train/validation/test split

Possible split:

```text
Training:
- SI_MURA_PREKMURJE_RIPARIAN
- SI_DRAVSKO_POLJE_AGRICULTURE_NEGATIVE
- PL_SOUTHERN_FOOTHILLS_MIXED sampled subset

Validation:
- SI_DRAVA_MARIBOR_MIXED
- SI_PTUJ_ORCHARD_VINEYARD_CONFUSION

Test:
- SI_MARIBOR_URBAN_EDGE_NEGATIVE
- held-out tiles from SI_MURA_PREKMURJE_RIPARIAN
- held-out tiles from PL_SOUTHERN_FOOTHILLS_MIXED
```

Avoid pixel-level random splits because neighboring pixels/tiles are spatially autocorrelated.

## 18. Immediate next task for Codex

Best next task:

```text
Implement a robust Python CLI that:
1. reads selected AOI GeoJSON,
2. reads or builds COPC tile inventories,
3. filters intersecting tiles,
4. samples a controlled number of tiles per AOI,
5. estimates total download size,
6. downloads only sampled selected tiles.
```

Do not implement the full CHM raster generation until the selective downloader is validated.

Suggested Codex prompt:

```text
Build a Python CLI package for Open LiDAR Data AOI-based COPC selection and download.

Inputs:
- AOI GeoJSON in EPSG:4326
- dataset config containing country, EPSG, S3 prefix, HTTPS prefix
- optional existing tile inventory CSV

Commands:
- build-catalogue
- list-files
- build-tile-index
- filter-aoi
- sample-tiles
- estimate-size
- download

Requirements:
- Use AWS CLI or boto3 with unsigned public bucket access.
- Use pdal info --summary over HTTPS to extract COPC bounds and metadata.
- Store tile inventories as CSV.
- Store selected AOI tile outputs as CSV.
- Support dry-run.
- Never download by default.
- Add tests for URL normalization, AOI reprojection, bbox intersection, and sampling.
- No real S3 downloads in tests.
```

Final strategic direction:

```text
First build a safe Open LiDAR query/download pipeline.
Then build CHM generation on small downloaded samples.
Then aggregate CHM to 10 m Sentinel-compatible labels.
Then train satellite canopy-height model.
```
