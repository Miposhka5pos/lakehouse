
import argparse
import json
import logging

from pyspark.sql import SparkSession


TARGET_TABLE = "demo.tech.watermarks"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)

logger = logging.getLogger(__name__)


def parse_args():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--table-name",
        required=True,
    )

    return parser.parse_args()


def create_watermarks_table(spark):
    spark.sql("CREATE NAMESPACE IF NOT EXISTS demo.tech")

    spark.sql(f"""
        CREATE TABLE IF NOT EXISTS {TARGET_TABLE} (
            table_name STRING,
            updated_at TIMESTAMP,
            created_at TIMESTAMP,
            modified_at TIMESTAMP,
            load_id STRING
        )
        USING iceberg
        TBLPROPERTIES ('format-version' = '2')
    """)

    logger.info("Watermarks table is ready")


def get_watermark(spark, table_name):
    result = (
        spark.table(TARGET_TABLE)
        .filter(f"table_name = '{table_name.replace(chr(39), chr(39) * 2)}'")
        .select("updated_at")
        .first()
    )

    return result["updated_at"] if result else None


def main():
    args = parse_args()
    spark = (
        SparkSession.builder
        .appName("get-watermark")
        .getOrCreate()
    )

    try:
        logger.info("Getting watermark for table: %s", args.table_name)

        create_watermarks_table(spark)

        watermark = get_watermark(spark, args.table_name)

        result = {
            "table_name": args.table_name,
            "updated_at": watermark.isoformat() if watermark else None,
        }

        # Machine-readable result for the caller.
        print("WATERMARK_RESULT=" + json.dumps(result))

        logger.info("Watermark retrieval completed")

    except Exception:
        logger.exception("Failed to get watermark")
        raise

    finally:
        spark.stop()


if __name__ == "__main__":
    main()
