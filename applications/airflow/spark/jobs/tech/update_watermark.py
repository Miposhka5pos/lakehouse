
import argparse
import logging
import uuid

from datetime import datetime, timezone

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

    parser.add_argument(
        "--table-name",
        required=True,
    )

    parser.add_argument(
        "--updated-at",
        required=True,
    )

    parser.add_argument(
        "--load-id",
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


def update_watermark(
    spark,
    table_name,
    updated_at,
    load_id,
):
    schema = StructType([
        StructField("table_name", StringType(), False),
        StructField("updated_at", TimestampType(), False),
        StructField("load_id", StringType(), False),
    ])

    source = spark.createDataFrame(
        [(table_name, updated_at, load_id)],
        schema=schema,
    )

    view_name = f"watermark_source_{uuid.uuid4().hex}"

    source.createOrReplaceTempView(view_name)

    try:
        spark.sql(f"""
            MERGE INTO {TARGET_TABLE} AS target
            USING {view_name} AS source
            ON target.table_name = source.table_name

            WHEN MATCHED
                 AND source.updated_at >= target.updated_at
            THEN UPDATE SET
                target.updated_at = source.updated_at,
                target.modified_at = current_timestamp(),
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
                current_timestamp(),
                current_timestamp(),
                source.load_id
            )
        """)

    finally:
        spark.catalog.dropTempView(view_name)


def main():
    args = parse_args()

    updated_at = datetime.fromisoformat(args.updated_at)

    spark = (
        SparkSession.builder
        .appName("update-watermark")
        .getOrCreate()
    )

    try:
        logger.info(
            "Updating watermark for table: %s",
            args.table_name,
        )

        create_watermarks_table(spark)

        update_watermark(
            spark=spark,
            table_name=args.table_name,
            updated_at=updated_at,
            load_id=args.load_id,
        )

        logger.info("Watermark updated successfully")

    except Exception:
        logger.exception("Failed to update watermark")
        raise

    finally:
        spark.stop()


if __name__ == "__main__":
    main()
