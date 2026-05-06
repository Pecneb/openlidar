# Open LiDAR Data S3 Download Guide

This guide shows how to inspect, estimate, and download data from the public Open LiDAR Data S3 bucket.

## 1. Correct bucket path

Use:

```bash
s3://open-lidar-data/data/
```

Common typo to avoid:

```bash
s3://open-lidar-datadata/
```

The bucket is public, so most AWS CLI commands should include:

```bash
--no-sign-request
```

## 2. Basic setup

Check that AWS CLI works:

```bash
aws --version
```

Test access:

```bash
aws s3 ls s3://open-lidar-data/data/ --no-sign-request
```

You should see country folders such as:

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

## 3. Explore the dataset hierarchy

List countries:

```bash
aws s3 ls s3://open-lidar-data/data/ --no-sign-request
```

List one country, for example Poland:

```bash
aws s3 ls s3://open-lidar-data/data/PL/ --no-sign-request
```

List one dataset provider/folder:

```bash
aws s3 ls s3://open-lidar-data/data/PL/GUGiK/ --no-sign-request
```

List a COPC folder:

```bash
aws s3 ls s3://open-lidar-data/data/PL/GUGiK/Skaning_laserowy_2023/copc/ \
  --no-sign-request
```

Recursive listing:

```bash
aws s3 ls s3://open-lidar-data/data/PL/GUGiK/Skaning_laserowy_2023/copc/ \
  --recursive \
  --no-sign-request
```

## 4. Check whether a specific file exists

Example:

```bash
aws s3 ls \
  s3://open-lidar-data/data/SI/GURS/CLSS_2024/copc/GKOT_541_130.copc.laz \
  --no-sign-request
```

If nothing is returned, inspect parent folders:

```bash
aws s3 ls s3://open-lidar-data/data/SI/GURS/ --no-sign-request
aws s3 ls s3://open-lidar-data/data/SI/GURS/CLSS_2024/ --no-sign-request
aws s3 ls s3://open-lidar-data/data/SI/GURS/CLSS_2024/copc/ --no-sign-request
```

## 5. Estimate download size before downloading

### Entire country

```bash
aws s3 ls s3://open-lidar-data/data/PL/ \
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

### One dataset folder

```bash
aws s3 ls s3://open-lidar-data/data/PL/GUGiK/Skaning_laserowy_2023/copc/ \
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

### Only COPC LAZ files

```bash
aws s3 ls s3://open-lidar-data/data/PL/ \
  --recursive \
  --no-sign-request \
| awk '
  /\.copc\.laz$/ {sum += $3; count += 1}
  END {
    printf "COPC objects: %d\n", count
    printf "COPC total: %.2f GiB\n", sum/1024/1024/1024
    printf "COPC total: %.2f GB\n", sum/1000/1000/1000
  }'
```

## 6. Download one exact file

```bash
aws s3 cp \
  s3://open-lidar-data/data/PL/GUGiK/Skaning_laserowy_2023/copc/77844_1383682_M-34-64-A-a-3-4-3-1.copc.laz \
  ./downloads/ \
  --no-sign-request
```

## 7. Download all COPC LAZ files from one folder

Be careful: this can be huge.

```bash
aws s3 sync \
  s3://open-lidar-data/data/PL/GUGiK/Skaning_laserowy_2023/copc/ \
  ./downloads/PL/GUGiK/Skaning_laserowy_2023/copc/ \
  --no-sign-request \
  --exclude "*" \
  --include "*.copc.laz"
```

## 8. Download only a tile family / pattern

Example: download only files matching `M-34-64-A-a-3-4`.

```bash
aws s3 sync \
  s3://open-lidar-data/data/PL/GUGiK/Skaning_laserowy_2023/copc/ \
  ./downloads/PL_selected_tiles/ \
  --no-sign-request \
  --exclude "*" \
  --include "*M-34-64-A-a-3-4*.copc.laz"
```

## 9. Save a file inventory

For later querying:

```bash
aws s3 ls s3://open-lidar-data/data/PL/ \
  --recursive \
  --no-sign-request \
  > PL_inventory.txt
```

Then search locally:

```bash
grep "\.copc\.laz$" PL_inventory.txt | head
grep "M-34-64-A-a-3-4" PL_inventory.txt
grep "GKOT_541_130" PL_inventory.txt
```

## 10. Create a simple CSV inventory

```bash
aws s3 ls s3://open-lidar-data/data/PL/ \
  --recursive \
  --no-sign-request \
| awk 'BEGIN {OFS=","; print "date,time,size_bytes,key"} {print $1,$2,$3,$4}' \
> PL_inventory.csv
```

Note: for keys containing spaces, use a Python parser instead of this simple `awk` version.

## 11. Safer multi-URL exact-file downloader

Create `s3_urls.txt`:

```text
s3://open-lidar-data/data/PL/GUGiK/Skaning_laserowy_2023/copc/77844_1383682_M-34-64-A-a-3-4-3-1.copc.laz
s3://open-lidar-data/data/SI/GURS/CLSS_2024/copc/GKOT_541_130.copc.laz
```

Create `download_exact_files.sh`:

```bash
#!/usr/bin/env bash
set -euo pipefail

URL_FILE="${1:-s3_urls.txt}"
OUT_DIR="${2:-./open_lidar_downloads}"

mkdir -p "$OUT_DIR"

while IFS= read -r uri || [ -n "$uri" ]; do
  uri="$(echo "$uri" | xargs)"

  [[ -z "$uri" || "$uri" == \#* ]] && continue

  # Fix common typo:
  uri="${uri/s3:\/\/open-lidar-datadata\//s3:\/\/open-lidar-data\/data\/}"

  # If bucket is correct but /data/ is missing:
  if [[ "$uri" =~ ^s3://open-lidar-data/[A-Z]{2}/ ]]; then
    uri="${uri/s3:\/\/open-lidar-data\//s3:\/\/open-lidar-data\/data\/}"
  fi

  rel="${uri#s3://open-lidar-data/data/}"
  dest="$OUT_DIR/$rel"

  mkdir -p "$(dirname "$dest")"

  echo "Downloading:"
  echo "  $uri"
  echo "  -> $dest"

  aws s3 cp "$uri" "$dest" --no-sign-request

done < "$URL_FILE"
```

Run:

```bash
chmod +x download_exact_files.sh
./download_exact_files.sh s3_urls.txt ./open_lidar_downloads
```

## 12. Use dry runs before large downloads

```bash
aws s3 sync \
  s3://open-lidar-data/data/PL/GUGiK/Skaning_laserowy_2023/copc/ \
  ./downloads/test/ \
  --no-sign-request \
  --exclude "*" \
  --include "*M-34-64-A-a-3-4*.copc.laz" \
  --dryrun
```

Remove `--dryrun` only when the planned files look correct.

## 13. Useful command summary

```bash
# List root
aws s3 ls s3://open-lidar-data/data/ --no-sign-request

# List country
aws s3 ls s3://open-lidar-data/data/PL/ --no-sign-request

# Recursive list
aws s3 ls s3://open-lidar-data/data/PL/ --recursive --no-sign-request

# Size estimate
aws s3 ls s3://open-lidar-data/data/PL/ --recursive --no-sign-request \
| awk '{sum += $3; count += 1} END {printf "Objects: %d\nTotal: %.2f GiB\nTotal: %.2f GB\n", count, sum/1024/1024/1024, sum/1000/1000/1000}'

# Exact file download
aws s3 cp s3://open-lidar-data/data/<path>/<file>.copc.laz ./downloads/ --no-sign-request

# Prefix download
aws s3 sync s3://open-lidar-data/data/<prefix>/ ./downloads/ --no-sign-request --exclude "*" --include "*.copc.laz"

# Dry run
aws s3 sync s3://open-lidar-data/data/<prefix>/ ./downloads/ --no-sign-request --exclude "*" --include "*.copc.laz" --dryrun
```
