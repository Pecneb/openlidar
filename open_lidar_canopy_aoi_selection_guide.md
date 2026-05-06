# Open LiDAR Data AOI Selection Guide for Canopy Height Modelling

## Purpose

This document gives a practical first AOI plan for building a **canopy height model (CHM)** pipeline from Open LiDAR Data COPC/LAZ files, with a focus on landscapes that are useful analogues for Hungary.

The goal is **not** to download full countries. The goal is to select small, representative AOIs that let you:

1. test the technical pipeline,
2. generate reliable CHM labels,
3. avoid false canopy predictions over agriculture, buildings, vineyards, orchards, and industrial surfaces,
4. prepare training data for Sentinel-based canopy height estimation.

The recommended starting countries are:

- **Slovenia**, especially lowland eastern/northeastern regions, because the 2024 LiDAR dataset is recent and dense.
- **Poland**, especially agricultural-forest mosaics and lowland/foothill areas, because the 2023 dataset is recent and broad.

---

## Source datasets

### Open LiDAR Data access

Base S3 bucket:

```bash
s3://open-lidar-data/data/
```

Base HTTPS URL:

```text
https://open-lidar-data.s3.eu-central-1.amazonaws.com/data/
```

The AWS Open Data registry lists `open-lidar-data` as a public S3 bucket in `eu-central-1`, accessible without an AWS account using `--no-sign-request`.

The Open LiDAR Data catalogue states that datasets are organized into paths such as:

```text
.../copc
.../overview
.../shp
```

and that datasets are stored in original LAS/LAZ format and in COPC format.

### Recommended dataset rows from the catalogue

| Country | Dataset path | EPSG | Start | End | Density |
|---|---:|---:|---:|---:|---:|
| Slovenia | `data/SI/GURS/CLSS_2024/copc` | 3794 | 2024-01-01 | 2024-12-12 | 33.66 pts/m² |
| Poland | `data/PL/GUGiK/Skaning_laserowy_2023/copc` | 2180 | 2023-01-01 | 2023-12-31 | 21.3 pts/m² |

Use `.copc.laz` first. COPC is still LAZ-compressed point cloud data, but spatially organized for cloud/range access and easier selective processing. Use original `.laz` only if COPC is missing or if a downstream tool cannot handle COPC.

---

## Why these AOI types matter

For your previous satellite canopy-height experiments, the major risk was that the model learned forest-like spectral patterns and predicted height in non-forest regions. Therefore, the AOI set must include both:

- **positive canopy AOIs**: riparian forest, lowland forest, mixed forest, dense forest;
- **negative/control AOIs**: agriculture, urban areas, industrial surfaces, vineyards/orchards, sparse vegetation.

A useful first dataset is not “only forest.” It is a balanced sample of:

```text
forest
riparian woodland
field-boundary trees
tree rows
agriculture
urban trees
buildings
roads
industrial surfaces
orchards/vineyards
sparse low vegetation
```

---

## Recommended first experiment size

Do not start with national downloads.

Start with:

```text
6–8 AOIs
5 km × 5 km or 10 km × 10 km each
10–50 COPC tiles total
roughly 2–10 GB if possible
```

Before download:

1. build or use a remote tile index,
2. intersect tile bounds with the AOI polygons,
3. estimate total GB,
4. then download selected tiles only.

---

## AOI coordinate convention

All AOIs below are given as **approximate WGS84 bounding boxes**:

```text
[lon_min, lat_min, lon_max, lat_max]
```

They are intentionally rough starting boxes. Before using them for production training, inspect each AOI in QGIS, Sentinel Hub EO Browser, Copernicus Browser, or another map viewer and adjust the polygons.

When filtering COPC tiles, remember:

- Slovenia CLSS 2024 native CRS: **EPSG:3794**
- Poland 2023 native CRS: **EPSG:2180**
- Your AOI GeoJSON can be stored in **EPSG:4326 / WGS84**, but you must reproject to the dataset CRS before intersecting with native COPC bounds.

---

# Positive AOIs

## 1. SI_MURA_PREKMURJE_RIPARIAN

**Priority:** 1  
**Country:** Slovenia  
**Dataset:** `s3://open-lidar-data/data/SI/GURS/CLSS_2024/copc/`  
**Dataset CRS:** EPSG:3794  
**Dataset period:** 2024-01-01 → 2024-12-12  
**Density:** 33.66 pts/m²  

Approximate WGS84 bbox:

```json
[16.05, 46.50, 16.35, 46.70]
```

Why this AOI matters:

This is the best Hungary-like starter AOI. It is a lowland, Pannonian-like landscape with the Mura River corridor, agricultural fields, field-boundary vegetation, tree rows, villages, and riparian woodland. This is closer to western/southwestern Hungary than Alpine Slovenia.

Expected land cover:

```text
riparian forest
field-boundary trees
agricultural mosaic
lowland villages
tree rows and windbreaks
```

Use this as a core positive AOI.

---

## 2. SI_DRAVA_MARIBOR_MIXED

**Priority:** 2  
**Country:** Slovenia  
**Dataset:** `s3://open-lidar-data/data/SI/GURS/CLSS_2024/copc/`  
**Dataset CRS:** EPSG:3794  

Approximate WGS84 bbox:

```json
[15.55, 46.45, 15.85, 46.65]
```

Why this AOI matters:

This area gives a useful transition between riverine vegetation, urban-edge trees, agricultural fields, orchards/vineyards, and foothill vegetation. It helps the model learn that urban-edge and agricultural-edge vegetation can be real canopy, but buildings and impervious surfaces must not become canopy labels.

Expected land cover:

```text
Drava river corridor
urban-edge trees
orchards/vineyards
mixed lowland/foothill vegetation
settlement vegetation
```

---

## 3. SI_KRAKOVSKI_GOZD_LOWLAND_FOREST

**Priority:** 3  
**Country:** Slovenia  
**Dataset:** `s3://open-lidar-data/data/SI/GURS/CLSS_2024/copc/`  
**Dataset CRS:** EPSG:3794  

Approximate WGS84 bbox:

```json
[15.28, 45.82, 15.47, 45.95]
```

Why this AOI matters:

This is a useful lowland forest candidate. It is not alpine, and it can provide forest-edge, wetland/riparian, and flat-terrain woodland cases. This type of area is useful for Hungary-like lowland forest training because terrain effects are less dominant than in mountain regions.

Expected land cover:

```text
lowland forest
wetland/riparian woodland
agricultural edges
flat terrain forest patches
```

---

## 4. PL_OPOLE_SILESIA_AGRI_FOREST_MOSAIC

**Priority:** 4  
**Country:** Poland  
**Dataset:** `s3://open-lidar-data/data/PL/GUGiK/Skaning_laserowy_2023/copc/`  
**Dataset CRS:** EPSG:2180  
**Dataset period:** 2023-01-01 → 2023-12-31  
**Density:** 21.3 pts/m²  

Approximate WGS84 bbox:

```json
[17.50, 50.35, 18.10, 50.75]
```

Why this AOI matters:

This is a Central European agricultural-forest mosaic. It is useful for DSO-style vegetation monitoring because it includes forest patches, settlements, fields, roads, and edge vegetation. It is likely more relevant to infrastructure monitoring than an uninterrupted protected forest.

Expected land cover:

```text
forest patches
agricultural land
settlements
roads
field-boundary vegetation
```

---

## 5. PL_SOUTHERN_FOOTHILLS_MIXED

**Priority:** 5  
**Country:** Poland  
**Dataset:** `s3://open-lidar-data/data/PL/GUGiK/Skaning_laserowy_2023/copc/`  
**Dataset CRS:** EPSG:2180  

Approximate WGS84 bbox:

```json
[20.60, 49.65, 21.10, 49.95]
```

Why this AOI matters:

This is useful for hilly terrain and mixed forest-agriculture transitions. It is not the best lowland Hungary analogue, but it helps generalization to hilly Hungarian regions such as Transdanubia and North Hungary.

Expected land cover:

```text
hilly mixed forest
agricultural clearings
forest edges
settlements in valleys
terrain-induced reflectance variation
```

---

## 6. SI_KOCEVJE_DENSE_MIXED_FOREST

**Priority:** 6  
**Country:** Slovenia  
**Dataset:** `s3://open-lidar-data/data/SI/GURS/CLSS_2024/copc/`  
**Dataset CRS:** EPSG:3794  

Approximate WGS84 bbox:

```json
[14.70, 45.55, 15.05, 45.80]
```

Why this AOI matters:

Use this as a dense forest stress test, not as the first Hungary-like core AOI. It is useful for testing whether the CHM pipeline handles high, closed-canopy forest and whether the Sentinel-based model saturates at high canopy values.

Expected land cover:

```text
dense mature forest
closed canopy
high biomass forest
upper-range canopy height
```

---

## 7. PL_BIALOWIEZA_DENSE_FOREST_STRESS

**Priority:** 7  
**Country:** Poland  
**Dataset:** `s3://open-lidar-data/data/PL/GUGiK/Skaning_laserowy_2023/copc/`  
**Dataset CRS:** EPSG:2180  

Approximate WGS84 bbox:

```json
[23.65, 52.60, 24.05, 52.85]
```

Why this AOI matters:

This is a stress-test / out-of-distribution forest AOI. It can help test performance on structurally complex mature forests, but it is not the best first training region for Hungary-like landscapes because it may bias the model toward dense northern forest conditions.

Expected land cover:

```text
dense forest
mature stands
high canopy variability
complex vertical structure
```

---

# Negative and confusion-control AOIs

Negative samples are not optional. They are essential for avoiding false canopy predictions.

## 8. SI_DRAVSKO_POLJE_AGRICULTURE_NEGATIVE

**Priority:** 1 negative  
**Country:** Slovenia  
**Dataset:** `s3://open-lidar-data/data/SI/GURS/CLSS_2024/copc/`  
**Dataset CRS:** EPSG:3794  

Approximate WGS84 bbox:

```json
[15.55, 46.30, 15.85, 46.45]
```

Why this AOI matters:

This is a flat agricultural negative/control AOI. It should help the model learn that agricultural fields, bare soil, crops, roads, and villages usually have low or zero canopy height.

Expected land cover:

```text
large agricultural fields
sparse trees
roads
villages
low vegetation
```

---

## 9. SI_MARIBOR_URBAN_EDGE_NEGATIVE

**Priority:** 2 negative  
**Country:** Slovenia  
**Dataset:** `s3://open-lidar-data/data/SI/GURS/CLSS_2024/copc/`  
**Dataset CRS:** EPSG:3794  

Approximate WGS84 bbox:

```json
[15.60, 46.52, 15.72, 46.60]
```

Why this AOI matters:

This is a hard negative/control area for urban structures. Buildings and industrial objects can be high in LiDAR, but they are not canopy. The CHM generation and training-label preparation must prevent rooftops from becoming tree-height labels.

Expected land cover:

```text
buildings
roads
urban trees
parks
industrial/settlement surfaces
```

---

## 10. SI_PTUJ_ORCHARD_VINEYARD_CONFUSION

**Priority:** 3 negative/confusion  
**Country:** Slovenia  
**Dataset:** `s3://open-lidar-data/data/SI/GURS/CLSS_2024/copc/`  
**Dataset CRS:** EPSG:3794  

Approximate WGS84 bbox:

```json
[15.75, 46.35, 16.00, 46.48]
```

Why this AOI matters:

Orchards and vineyards can look woody in optical satellite data but have a very different height profile from natural forest. This AOI is useful for preventing the model from treating all woody/agricultural patterns as tall canopy.

Expected land cover:

```text
vineyards
orchards
low woody crops
field edges
small settlements
```

---

## 11. PL_OPOLE_AGRICULTURE_NEGATIVE

**Priority:** 4 negative  
**Country:** Poland  
**Dataset:** `s3://open-lidar-data/data/PL/GUGiK/Skaning_laserowy_2023/copc/`  
**Dataset CRS:** EPSG:2180  

Approximate WGS84 bbox:

```json
[17.75, 50.45, 18.05, 50.60]
```

Why this AOI matters:

This pairs well with the positive Opole/Silesia mosaic AOI. It gives local negative examples from the same regional conditions, which is better than using a negative area from an entirely different climate/terrain context.

Expected land cover:

```text
fields
roads
villages
sparse windbreaks
tree rows
```

---

## 12. PL_CENTRAL_POLAND_AGRICULTURE_NEGATIVE

**Priority:** 5 negative  
**Country:** Poland  
**Dataset:** `s3://open-lidar-data/data/PL/GUGiK/Skaning_laserowy_2023/copc/`  
**Dataset CRS:** EPSG:2180  

Approximate WGS84 bbox:

```json
[19.25, 51.55, 19.65, 51.85]
```

Why this AOI matters:

This is a broader flat-agriculture control AOI. It should help prevent false positive canopy predictions in open land.

Expected land cover:

```text
flat agricultural fields
villages
roads
limited canopy
```

---

## 13. PL_UPPER_SILESIA_URBAN_INDUSTRIAL_NEGATIVE

**Priority:** 6 negative  
**Country:** Poland  
**Dataset:** `s3://open-lidar-data/data/PL/GUGiK/Skaning_laserowy_2023/copc/`  
**Dataset CRS:** EPSG:2180  

Approximate WGS84 bbox:

```json
[18.85, 50.20, 19.15, 50.38]
```

Why this AOI matters:

This is a hard negative AOI. Industrial areas, rooftops, and engineered structures create high surfaces in LiDAR and distinctive spectral/radar patterns. The model must not confuse those with tree canopy.

Expected land cover:

```text
buildings
industrial areas
roads
urban trees
sparse vegetation
```

---

# Ready-to-use GeoJSON and CSV

This package includes:

```text
open_lidar_canopy_aoi_candidates.geojson
open_lidar_canopy_aoi_candidates.csv
```

The GeoJSON stores all AOIs as WGS84 polygon bounding boxes with properties:

```text
id
country
role
priority
dataset_prefix
dataset_epsg
dataset_start
dataset_end
density_pts_m2
center_hint
expected_land_cover
why
```

You can load the GeoJSON directly into QGIS, inspect each polygon, and manually refine the box boundaries before using them for tile selection.

---

# Workflow to go from AOI to selected COPC tiles

## Step 1 — save AOIs as GeoJSON

Use:

```text
open_lidar_canopy_aoi_candidates.geojson
```

or manually draw better AOI polygons in QGIS and export as GeoJSON in EPSG:4326.

## Step 2 — list candidate COPC files

Example for Slovenia 2024:

```bash
aws s3 ls s3://open-lidar-data/data/SI/GURS/CLSS_2024/copc/ \
  --recursive \
  --no-sign-request \
| awk '{print $4}' \
| grep '\.copc\.laz$' \
> SI_CLSS_2024_copc_files.txt
```

Example for Poland 2023:

```bash
aws s3 ls s3://open-lidar-data/data/PL/GUGiK/Skaning_laserowy_2023/copc/ \
  --recursive \
  --no-sign-request \
| awk '{print $4}' \
| grep '\.copc\.laz$' \
> PL_2023_copc_files.txt
```

## Step 3 — extract remote tile metadata

Example for one tile:

```bash
pdal info --summary \
  "https://open-lidar-data.s3.eu-central-1.amazonaws.com/data/PL/GUGiK/Skaning_laserowy_2023/copc/77844_1383682_M-34-64-A-a-3-4-3-1.copc.laz" \
| jq
```

Useful fields:

```text
file_size
summary.bounds.minx
summary.bounds.miny
summary.bounds.maxx
summary.bounds.maxy
summary.num_points
summary.dimensions
```

Your tested tile returned:

```text
file_size: 90,185,508 bytes
num_points: 11,639,210
bounds native CRS:
  minx: 537855.63
  miny: 265470.84
  maxx: 538416.47
  maxy: 266053.59
dimensions include:
  X, Y, Z, Classification, GpsTime, Red, Green, Blue, etc.
```

## Step 4 — reproject AOIs to dataset CRS

Because PDAL tile bounds are in native dataset CRS, reproject AOIs:

```python
import geopandas as gpd

aois = gpd.read_file("open_lidar_canopy_aoi_candidates.geojson")

# Slovenia AOIs
si = aois[aois["country"] == "Slovenia"].to_crs("EPSG:3794")
si.to_file("slovenia_aois_epsg3794.geojson", driver="GeoJSON")

# Poland AOIs
pl = aois[aois["country"] == "Poland"].to_crs("EPSG:2180")
pl.to_file("poland_aois_epsg2180.geojson", driver="GeoJSON")
```

## Step 5 — intersect AOIs with tile bounds

Build a tile index with native bounds and intersect against the reprojected AOI polygons.

The tile inventory should contain:

```text
key
s3_uri
https_url
country
dataset
epsg
file_size_bytes
num_points
minx
miny
maxx
maxy
dimensions
```

Then select tiles whose bounding boxes intersect your AOI polygon.

## Step 6 — estimate download size before downloading

```bash
awk -F, '
NR > 1 {sum += $6; count += 1}
END {
  printf "Selected tiles: %d\n", count
  printf "Total: %.2f GiB\n", sum/1024/1024/1024
  printf "Total: %.2f GB\n", sum/1000/1000/1000
}' matching_tiles.csv
```

Adjust the column number depending on where `file_size_bytes` is in your CSV.

## Step 7 — download only matching tiles

```bash
mkdir -p selected_tiles

tail -n +2 matching_tiles.csv | cut -d, -f2 | while read s3_uri; do
  aws s3 cp "$s3_uri" selected_tiles/ --no-sign-request
done
```

---

# Recommended training split logic

Do not randomly split by pixels. Split by AOI or by spatial blocks.

Suggested split:

| Split | AOIs |
|---|---|
| Training | SI_MURA_PREKMURJE_RIPARIAN, SI_DRAVSKO_POLJE_AGRICULTURE_NEGATIVE, PL_OPOLE_SILESIA_AGRI_FOREST_MOSAIC, PL_OPOLE_AGRICULTURE_NEGATIVE |
| Validation | SI_DRAVA_MARIBOR_MIXED, SI_PTUJ_ORCHARD_VINEYARD_CONFUSION |
| Test | SI_KRAKOVSKI_GOZD_LOWLAND_FOREST, PL_SOUTHERN_FOOTHILLS_MIXED |
| Stress/OOD test | SI_KOCEVJE_DENSE_MIXED_FOREST, PL_BIALOWIEZA_DENSE_FOREST_STRESS, PL_UPPER_SILESIA_URBAN_INDUSTRIAL_NEGATIVE |

This avoids overly optimistic results caused by nearby pixels from the same tile appearing in both training and testing.

---

# Recommended CHM products

For each AOI, generate:

```text
DTM_1m.tif
DSM_p95_1m.tif
CHM_p95_1m.tif
CHM_p95_5m.tif
CHM_p95_10m.tif
canopy_cover_fraction_10m.tif
processing_report.json
```

For Sentinel-based training, the most useful target is usually:

```text
CHM_p95_10m.tif
```

because Sentinel-2 has 10 m bands and `p95` height is more robust than raw maximum height.

---

# Practical warnings

1. **Do not use S3 LastModified as LiDAR acquisition date.** It is only upload/conversion time.
2. **Use catalogue Start/End as dataset-level acquisition period.**
3. **Use COPC metadata for tile bounds.**
4. **Inspect AOIs visually before downloading.**
5. **Use negative AOIs deliberately.** They are essential for preventing false forest predictions.
6. **Do not start with full country downloads.** Your previous estimates showed full Open LiDAR `data/` is roughly hundreds of TB.
7. **Keep all AOIs small at first.** One good 10 km × 10 km AOI can already produce plenty of training pixels after rasterization.

---

# Suggested first download order

1. `SI_MURA_PREKMURJE_RIPARIAN`
2. `SI_DRAVSKO_POLJE_AGRICULTURE_NEGATIVE`
3. `SI_DRAVA_MARIBOR_MIXED`
4. `SI_PTUJ_ORCHARD_VINEYARD_CONFUSION`
5. `PL_OPOLE_SILESIA_AGRI_FOREST_MOSAIC`
6. `PL_OPOLE_AGRICULTURE_NEGATIVE`
7. `SI_KRAKOVSKI_GOZD_LOWLAND_FOREST`
8. `PL_SOUTHERN_FOOTHILLS_MIXED`

Only after this works, add dense forest stress AOIs:

```text
SI_KOCEVJE_DENSE_MIXED_FOREST
PL_BIALOWIEZA_DENSE_FOREST_STRESS
```

---

# Sources

- Open LiDAR Data catalogue and README: https://github.com/flai-ai/open-lidar-data
- Open LiDAR Data AWS registry: https://registry.opendata.aws/open-lidar-data/
- Open LiDAR Data public S3 bucket: `s3://open-lidar-data/`
- Open LiDAR Data HTTPS pattern: `https://open-lidar-data.s3.eu-central-1.amazonaws.com/...`
