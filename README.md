# openlidar

Small Python 3.11+ CLI/package for querying Open LiDAR Data at:

```text
s3://open-lidar-data/data/
```

The bucket is public. S3 access uses unsigned boto3 clients, so credentials are not required.

## Install

```bash
pip install -e .
```

Optional GeoPackage support:

```bash
pip install -e ".[geo]"
```

## Commands

```bash
openlidar catalogue --readme open_lidar_README.md --output open_lidar_catalogue.csv
openlidar list s3://open-lidar-data/data/PL/GUGiK/Skaning_laserowy_2023/copc --output tiles.csv
openlidar estimate-size data/PL/GUGiK/Skaning_laserowy_2023/copc
openlidar build-tile-index data/PL/GUGiK/Skaning_laserowy_2023/copc --output tile_index.csv --gpkg tile_index.gpkg
openlidar build-tile-index-from-shp indexes/poland_2023_shp/files_bbox_Skaning_laserowy_2023.shp --dataset-prefix s3://open-lidar-data/data/PL/GUGiK/Skaning_laserowy_2023/copc/ --output poland_2023.csv
openlidar filter-aoi --tiles tile_index.csv --aoi aoi.geojson --output selected_tiles.csv
openlidar sample-tiles --tiles selected_tiles.csv --count 50 --output selected_tiles_sampled.csv --seed 42
openlidar estimate-size --tiles selected_tiles_sampled.csv
openlidar download --tiles selected_tiles_sampled.csv --output-dir downloads --dry-run
openlidar download --tiles selected_tiles_sampled.csv --output-dir downloads
```

`build-tile-index` runs `pdal info --summary` against each COPC HTTPS URL. Use `--no-pdal` when you only need S3 object names and sizes.

AOI filtering uses tile bounding boxes in the tile index. The AOI GeoJSON should be in the same coordinate reference system as the tile bounds.

## Safe AOI Download Flow

Use sampled manifests and dry runs before downloading:

```bash
openlidar sample-tiles --plan notebooks/sample_plan.csv --seed 42
openlidar enrich-sizes --tiles notebooks/selected_tiles_sampled/PL_SOUTHERN_FOOTHILLS_MIXED_sample_50_tiles.csv --output notebooks/selected_tiles_sampled/PL_SOUTHERN_FOOTHILLS_MIXED_sample_50_tiles_sized.csv
openlidar estimate-size --tiles notebooks/selected_tiles_sampled/SI_MURA_PREKMURJE_RIPARIAN_sample_50_tiles.csv
openlidar download --tiles notebooks/selected_tiles_sampled/SI_MURA_PREKMURJE_RIPARIAN_sample_50_tiles.csv --output-dir downloads/SI_MURA_PREKMURJE_RIPARIAN --dry-run
```

`enrich-sizes` uses S3 metadata requests only. It does not download COPC data.
