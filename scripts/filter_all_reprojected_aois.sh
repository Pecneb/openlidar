#!/usr/bin/env bash
set -euo pipefail

AOI_DIR="${AOI_DIR:-notebooks/aoi_reprojected}"
OUTPUT_DIR="${OUTPUT_DIR:-notebooks/selected_tiles}"
POLAND_INDEX="${POLAND_INDEX:-poland_2023.csv}"
SLOVENIA_INDEX="${SLOVENIA_INDEX:-slovenia_2024.csv}"

if ! command -v openlidar >/dev/null 2>&1; then
  echo "ERROR: openlidar command not found. Activate the environment where the package is installed." >&2
  exit 1
fi

if [[ ! -d "$AOI_DIR" ]]; then
  echo "ERROR: AOI directory not found: $AOI_DIR" >&2
  exit 1
fi

if [[ ! -f "$POLAND_INDEX" ]]; then
  echo "ERROR: Poland tile index not found: $POLAND_INDEX" >&2
  exit 1
fi

if [[ ! -f "$SLOVENIA_INDEX" ]]; then
  echo "ERROR: Slovenia tile index not found: $SLOVENIA_INDEX" >&2
  exit 1
fi

mkdir -p "$OUTPUT_DIR"

shopt -s nullglob
aois=("$AOI_DIR"/*.geojson)

if (( ${#aois[@]} == 0 )); then
  echo "ERROR: No GeoJSON AOIs found in $AOI_DIR" >&2
  exit 1
fi

for aoi in "${aois[@]}"; do
  name="$(basename "$aoi" .geojson)"

  case "$name" in
    PL_*_epsg2180)
      tiles="$POLAND_INDEX"
      ;;
    SI_*_epsg3794)
      tiles="$SLOVENIA_INDEX"
      ;;
    *)
      echo "Skipping unsupported AOI name: $name" >&2
      continue
      ;;
  esac

  output="$OUTPUT_DIR/${name}_tiles.csv"
  echo "Filtering $name"
  openlidar filter-aoi \
    --tiles "$tiles" \
    --aoi "$aoi" \
    --output "$output"
done

echo "Done. Selected tile CSVs written to $OUTPUT_DIR"
