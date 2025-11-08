#!/usr/bin/env python3
"""
Create a standalone HTML file with embedded school data

This script generates a self-contained HTML file that includes all school data
embedded directly in the HTML, eliminating the need for external JSON files
or a web server.

Output: school_finder.html
"""

import os
import json
import logging
import pandas as pd

# Configure logging
logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


def load_cache_files(
    crime_cache_file="crime_cache.json", geocoding_cache_file="geocoding_cache.json"
):
    """
    Load crime and geocoding cache files

    Args:
        crime_cache_file: Path to crime cache JSON
        geocoding_cache_file: Path to geocoding cache JSON

    Returns:
        tuple: (crime_cache dict, geocoding_cache dict)
    """
    crime_cache = {}
    geocoding_cache = {}

    # Load crime cache
    if os.path.exists(crime_cache_file):
        try:
            with open(crime_cache_file, "r") as f:
                crime_cache = json.load(f)
            # Remove metadata entries
            crime_cache = {
                k: v for k, v in crime_cache.items() if not k.startswith("_")
            }
            logger.info(f"Loaded {len(crime_cache)} crime cache entries")
        except Exception as e:
            logger.warning(f"Failed to load crime cache: {e}")

    # Load geocoding cache
    if os.path.exists(geocoding_cache_file):
        try:
            with open(geocoding_cache_file, "r") as f:
                geocoding_cache = json.load(f)
            logger.info(f"Loaded {len(geocoding_cache)} geocoding cache entries")
        except Exception as e:
            logger.warning(f"Failed to load geocoding cache: {e}")

    return crime_cache, geocoding_cache


def get_html_template():
    """Return the HTML template as a string"""
    template_string = """"""
    with open("template.html", "r") as f:
        template_string = f.read()
    return template_string


def create_standalone_html(
    csv_file="processed_school_data.csv",
    output_file="school_finder.html",
    crime_cache_file="crime_cache.json",
    geocoding_cache_file="geocoding_cache.json",
):
    """
    Create standalone HTML file with embedded school data

    Args:
        csv_file: Path to processed school data CSV
        output_file: Path to output HTML file (default: school_finder.html)
        crime_cache_file: Path to crime cache JSON
        geocoding_cache_file: Path to geocoding cache JSON
    """
    logger.info("Creating standalone HTML application...")

    try:
        # Load cache files
        crime_cache, geocoding_cache = load_cache_files(
            crime_cache_file, geocoding_cache_file
        )

        # Read CSV
        df = pd.read_csv(csv_file, dtype={"TELNUM": str})
        logger.info(f"Loaded {len(df)} schools from CSV")

        # Prepare school data
        schools = []
        crime_counts = []
        school_crime_data = []

        for idx, row in df.iterrows():
            # Build full address for geocoding cache lookup (same logic as library)
            address_parts = []
            for field in ['ADDRESS1', 'TOWN', 'PCODE']:
                value = row[field]
                if pd.notna(value) and str(value).strip() and str(value).lower() != 'nan':
                    address_parts.append(str(value))
            full_address = ", ".join(address_parts) if address_parts else None

            # Get coordinates
            lat, lon = None, None
            if full_address and full_address in geocoding_cache:
                coords = geocoding_cache[full_address]
                if coords and len(coords) == 2:
                    lat, lon = coords[0], coords[1]

            # Fallback to CSV
            if lat is None and "Latitude" in row and pd.notna(row["Latitude"]):
                lat = float(row["Latitude"])
                lon = float(row["Longitude"])

            if lat is None:
                logger.warning(f"No coordinates for {row['SCHNAME']}")
                continue

            # Get crime stats
            crime_cache_key = f"{lat:.6f},{lon:.6f},3"
            crime_stats = crime_cache.get(crime_cache_key)

            crime_count = 0
            if crime_stats and "total_crimes" in crime_stats:
                crime_count = crime_stats["total_crimes"]

            crime_counts.append(crime_count)
            school_crime_data.append((crime_stats, crime_count))

            # Build school object (convert NaN to empty string for cleaner output)
            def clean_value(value, default=""):
                """Convert NaN/None to default value"""
                if pd.isna(value):
                    return default
                return str(value) if str(value).lower() != 'nan' else default

            school = {
                "SCHNAME": row["SCHNAME"],
                "ADDRESS1": clean_value(row["ADDRESS1"]),
                "TOWN": clean_value(row["TOWN"]),
                "PCODE": clean_value(row["PCODE"]),
                "TELNUM": clean_value(row["TELNUM"]),
                "ADMPOL_PT": clean_value(row["ADMPOL_PT"]),
                "GEND1618": clean_value(row["GEND1618"]),
                "AGERANGE": clean_value(row["AGERANGE"]),
                "TPUP1618": float(row["TPUP1618"]) if pd.notna(row["TPUP1618"]) else 0,
                "TALLPPE_ALEV_1618": float(row["TALLPPE_ALEV_1618"]) if pd.notna(row["TALLPPE_ALEV_1618"]) else 0,
                "TB3PTSE": float(row["TB3PTSE"]) if pd.notna(row["TB3PTSE"]) else 0,
                "YEAR_SCORES": clean_value(row.get("YEAR_SCORES")),
                "Latitude": lat,
                "Longitude": lon,
            }

            schools.append(school)

        # Calculate crime indices
        logger.info("Calculating crime indices...")
        crime_counts_series = pd.Series(crime_counts)
        crime_indices = crime_counts_series.rank(pct=True).tolist()

        # Add crime data
        for i, school in enumerate(schools):
            crime_stats, crime_count = school_crime_data[i]
            if crime_stats:
                school["crime_stats"] = crime_stats
                school["crime_count"] = crime_count
                school["crime_index"] = crime_indices[i]

        logger.info(f"Prepared {len(schools)} schools with data")

        # Convert schools data to JSON string
        schools_json = json.dumps(schools, indent=2, ensure_ascii=False)

        # Get HTML template and embed data
        html_content = get_html_template()
        html_content = html_content.replace("__SCHOOLS_DATA__", schools_json)

        # Write standalone HTML
        with open(output_file, "w", encoding="utf-8") as f:
            f.write(html_content)

        logger.info(f"Successfully created {output_file}")

        # File size info
        file_size_mb = os.path.getsize(output_file) / (1024 * 1024)
        logger.info(f"File size: {file_size_mb:.2f} MB")

        # Statistics
        schools_with_crime = sum(1 for s in schools if "crime_stats" in s)
        logger.info(
            f"Schools with crime data: {schools_with_crime} ({schools_with_crime / len(schools) * 100:.1f}%)"
        )

        logger.info(f"\n✓ Standalone app created successfully!")
        logger.info(f"✓ You can now:")
        logger.info(f"  - Open {output_file} directly in any browser")
        logger.info(f"  - Upload to S3/CDN for hosting")
        logger.info(f"  - Share as a single file")

        return schools

    except Exception as e:
        logger.error(f"Error creating standalone HTML: {e}")
        import traceback

        traceback.print_exc()
        return None


def main():
    """Main function"""
    import argparse

    parser = argparse.ArgumentParser(
        description="Create standalone HTML with embedded school data",
        epilog="""
Examples:
  # Create school_finder.html
  python create_standalone_app.py

  # Custom output filename
  python create_standalone_app.py --output my_schools.html

Notes:
  - Resulting file is self-contained (no external dependencies except CDN)
  - Can be opened directly in browser (file://)
  - Perfect for S3, GitHub Pages, or sharing via email
  - File size typically 0.2-0.5 MB depending on number of schools
        """,
    )

    parser.add_argument(
        "--input",
        default="processed_school_data.csv",
        help="Input CSV file (default: processed_school_data.csv)",
    )
    parser.add_argument(
        "--output",
        default="school_finder.html",
        help="Output HTML file (default: school_finder.html)",
    )
    parser.add_argument(
        "--crime-cache",
        default="crime_cache.json",
        help="Crime cache file (default: crime_cache.json)",
    )
    parser.add_argument(
        "--geocoding-cache",
        default="geocoding_cache.json",
        help="Geocoding cache file (default: geocoding_cache.json)",
    )

    args = parser.parse_args()

    create_standalone_html(
        csv_file=args.input,
        output_file=args.output,
        crime_cache_file=args.crime_cache,
        geocoding_cache_file=args.geocoding_cache,
    )


if __name__ == "__main__":
    main()
