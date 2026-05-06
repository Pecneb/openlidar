from __future__ import annotations

import argparse

from .core import (
    CATALOGUE_COLUMNS,
    catalogue_from_readme,
    build_tile_index,
    build_tile_index_from_shp,
    download_tiles,
    enrich_tile_sizes,
    estimate_csv_size,
    estimate_size,
    filter_aoi,
    list_copc_files,
    read_csv,
    sample_tiles,
    sample_tiles_from_plan,
    tile_row,
    write_csv,
)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="openlidar")
    sub = parser.add_subparsers(dest="command", required=True)

    catalogue = sub.add_parser("catalogue", help="Parse README catalogue into CSV.")
    catalogue.add_argument("--readme", default="open_lidar_README.md")
    catalogue.add_argument("--output", default="open_lidar_catalogue.csv")

    list_cmd = sub.add_parser("list", help="List .copc.laz files below a dataset prefix.")
    list_cmd.add_argument("prefix")
    list_cmd.add_argument("--output")

    estimate = sub.add_parser("estimate-size", help="Estimate COPC size from a dataset prefix or selected tile CSV.")
    estimate.add_argument("prefix", nargs="?")
    estimate.add_argument("--tiles", help="Selected tile CSV to estimate.")

    index = sub.add_parser("build-tile-index", help="Build a tile inventory CSV and optional GeoPackage.")
    index.add_argument("prefix")
    index.add_argument("--output", required=True)
    index.add_argument("--gpkg")
    index.add_argument("--no-pdal", action="store_true", help="Skip pdal info calls and only write S3 metadata.")
    index.add_argument("--no-resume", action="store_true", help="Overwrite any existing tile index instead of resuming.")
    index.add_argument("--no-progress", action="store_true", help="Disable Rich progress output.")

    index_shp = sub.add_parser(
        "build-tile-index-from-shp",
        help="Build a tile inventory CSV from provider tile footprint shapefile/vector data.",
    )
    index_shp.add_argument("footprints", help="Local shapefile, GeoPackage, or other geopandas-readable vector file.")
    index_shp.add_argument("--dataset-prefix", required=True, help="COPC dataset prefix used to build output S3/HTTPS URLs.")
    index_shp.add_argument("--output", required=True)
    index_shp.add_argument("--gpkg")
    index_shp.add_argument("--filename-column", help="Column containing tile filename/path. Required if auto-detection fails.")
    index_shp.add_argument("--size-column", help="Optional column containing file size in bytes.")

    aoi = sub.add_parser("filter-aoi", help="Filter tile inventory by AOI GeoJSON bounding box.")
    aoi.add_argument("--tiles", required=True)
    aoi.add_argument("--aoi", required=True)
    aoi.add_argument("--output", required=True)

    enrich = sub.add_parser("enrich-sizes", help="Fetch missing selected-tile sizes with S3 head_object.")
    enrich.add_argument("--tiles", required=True)
    enrich.add_argument("--output", required=True)
    enrich.add_argument("--no-progress", action="store_true", help="Disable Rich progress output.")

    sample = sub.add_parser("sample-tiles", help="Sample selected tile CSVs.")
    sample_source = sample.add_mutually_exclusive_group(required=True)
    sample_source.add_argument("--tiles", help="Selected tile CSV to sample.")
    sample_source.add_argument("--plan", help="CSV plan with tiles_csv,count,output_csv columns.")
    sample.add_argument("--count", type=int, help="Number of rows to sample when using --tiles.")
    sample.add_argument("--output", help="Output CSV when using --tiles.")
    sample.add_argument("--seed", type=int, default=42)

    download = sub.add_parser("download", help="Download tiles from a selected tile inventory CSV.")
    download.add_argument("--tiles", required=True)
    download.add_argument("--output-dir", required=True)
    download.add_argument("--dry-run", action="store_true", help="Print planned download summary without downloading.")

    args = parser.parse_args(argv)

    if args.command == "catalogue":
        rows = catalogue_from_readme(args.readme)
        write_csv(rows, args.output, CATALOGUE_COLUMNS)
        print(f"Wrote {len(rows)} datasets to {args.output}")
        return 0

    if args.command == "list":
        rows = [tile_row(obj, with_pdal=False) for obj in list_copc_files(args.prefix)]
        if args.output:
            write_csv(rows, args.output, list(rows[0].keys()) if rows else ["key", "s3_url", "https_url"])
        else:
            for row in rows:
                print(row["s3_url"])
        return 0

    if args.command == "estimate-size":
        if args.tiles:
            size = estimate_csv_size(args.tiles)
            print(f"Files: {size['count']}")
            print(f"Missing or zero-size files: {size['missing_count']}")
            print(f"Total bytes: {size['bytes']}")
            print(f"Total: {size['gb']:.2f} GB")
            print(f"Total: {size['gib']:.2f} GiB")
            if size["count"] and size["missing_count"] == size["count"]:
                print("WARNING: all selected rows have missing/zero sizes. Run openlidar enrich-sizes for a reliable estimate.")
            elif size["missing_count"]:
                print("WARNING: some selected rows have missing/zero sizes. Estimate is incomplete.")
            return 0
        if not args.prefix:
            parser.error("estimate-size requires either a prefix or --tiles.")
        size = estimate_size(list_copc_files(args.prefix))
        print(f"Files: {size['count']}")
        print(f"Total bytes: {size['bytes']}")
        print(f"Total: {size['gb']:.2f} GB")
        print(f"Total: {size['gib']:.2f} GiB")
        return 0

    if args.command == "build-tile-index":
        rows = build_tile_index(
            args.prefix,
            args.output,
            args.gpkg,
            with_pdal=not args.no_pdal,
            resume=not args.no_resume,
            progress=not args.no_progress,
        )
        print(f"Wrote {len(rows)} tiles to {args.output}")
        return 0

    if args.command == "build-tile-index-from-shp":
        rows = build_tile_index_from_shp(
            args.footprints,
            args.dataset_prefix,
            args.output,
            args.gpkg,
            filename_column=args.filename_column,
            size_column=args.size_column,
        )
        print(f"Wrote {len(rows)} tiles to {args.output}")
        return 0

    if args.command == "filter-aoi":
        rows = filter_aoi(args.tiles, args.aoi, args.output)
        print(f"Wrote {len(rows)} selected tiles to {args.output}")
        return 0

    if args.command == "enrich-sizes":
        rows = enrich_tile_sizes(args.tiles, args.output, progress=not args.no_progress)
        size = estimate_csv_size(args.output)
        print(f"Wrote {len(rows)} tiles to {args.output}")
        print(f"Total bytes: {size['bytes']}")
        print(f"Total: {size['gb']:.2f} GB")
        print(f"Total: {size['gib']:.2f} GiB")
        return 0

    if args.command == "sample-tiles":
        if args.plan:
            results = sample_tiles_from_plan(args.plan, seed=args.seed)
            for result in results:
                print(f"Wrote {result['sampled']} of {result['available']} tiles to {result['output_csv']}")
            return 0
        if args.count is None or not args.output:
            parser.error("sample-tiles with --tiles requires --count and --output.")
        rows = sample_tiles(args.tiles, args.output, args.count, seed=args.seed)
        available = len(read_csv(args.tiles))
        print(f"Wrote {len(rows)} of {available} tiles to {args.output}")
        return 0

    if args.command == "download":
        if args.dry_run:
            size = estimate_csv_size(args.tiles)
            print(f"Files: {size['count']}")
            print(f"Missing or zero-size files: {size['missing_count']}")
            print(f"Total bytes: {size['bytes']}")
            print(f"Total: {size['gb']:.2f} GB")
            print(f"Total: {size['gib']:.2f} GiB")
            print(f"Output directory: {args.output_dir}")
            if size["missing_count"]:
                print("WARNING: run openlidar enrich-sizes for rows with missing/zero sizes before downloading.")
            print("Dry run: no files downloaded.")
            return 0
        count = download_tiles(args.tiles, args.output_dir)
        print(f"Downloaded {count} tiles to {args.output_dir}")
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())
