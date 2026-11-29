
import argparse
import logging
from datetime import datetime

from pyspark.sql import SparkSession
from pyspark.sql.types import (
    StructType,
    StructField,
    StringType,
    TimestampType,
)


TARGET_TABLE = "demo.tech.watermarks"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)

logger = logging.getLogger(__name__)


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--table-name", required=True)
    parser.add_argument("--updated-at", required=True)
    parser.add_argument("--load-id", required=True)
    return parser.parse_args()


def create_watermarks_table(spark):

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


def update_watermark(spark, table_name, updated_at, load_id):
    if updated_at in ("None", "null", ""):
        logger.info("No watermark to update for %s", table_name)
        return

    timestamp = datetime.fromisoformat(updated_at)
    now = datetime.now()

    schema = StructType([
        StructField("table_name", StringType(), False),
        StructField("updated_at", TimestampType(), False),
        StructField("load_id", StringType(), False),
        StructField("created_at", TimestampType(), False),
        StructField("modified_at", TimestampType(), False),
    ])

    source = spark.createDataFrame(
        [(
            table_name,
            timestamp,
            load_id,
            now,
            now,
        )],
        schema,
    )

    source.createOrReplaceTempView("watermark_source")

    spark.sql(f"""
        MERGE INTO {TARGET_TABLE} AS target
        USING watermark_source AS source
        ON target.table_name = source.table_name

        WHEN MATCHED AND source.updated_at >= target.updated_at
        THEN UPDATE SET
            target.updated_at = source.updated_at,
            target.modified_at = source.modified_at,
            target.load_id = source.load_id

        WHEN NOT MATCHED
        THEN INSERT (
            table_name,
            updated_at,
            created_at,
            modified_at,
            load_id
        )
        VALUES (
            source.table_name,
            source.updated_at,
            source.created_at,
            source.modified_at,
            source.load_id
        )
    """)

    logger.info("Watermark updated for %s", table_name)


def main():
    args = parse_args()

    spark = (
        SparkSession.builder
        .appName("update-watermark")
        .getOrCreate()
    )

    try:
        create_watermarks_table(spark)

        update_watermark(
            spark,
            args.table_name,
            args.updated_at,
            args.load_id,
        )

    except Exception:
        logger.exception("Failed to update watermark")
        raise

    finally:
        spark.stop()


if __name__ == "__main__":
    main()
