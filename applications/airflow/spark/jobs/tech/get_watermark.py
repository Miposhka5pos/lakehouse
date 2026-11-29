
import argparse
import json
import logging

from pyspark.sql import SparkSession
from pyspark.sql.functions import col


TARGET_TABLE = "demo.tech.watermarks"

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(message)s",
)

logger = logging.getLogger(__name__)


def parse_args():
    parser = argparse.ArgumentParser()
    parser.add_argument("--table-name", required=True)
    parser.add_argument("--output-path", required=True)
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


def get_watermark(spark, table_name):
    result = (
        spark.table(TARGET_TABLE)
        .filter(col("table_name") == table_name)
        .select("updated_at")
        .first()
    )

    return result["updated_at"] if result else None


def write_json(spark, output_path, result):
    path = spark._jvm.org.apache.hadoop.fs.Path(output_path)
    fs = path.getFileSystem(spark._jsc.hadoopConfiguration())

    parent = path.getParent()
    if parent is not None:
        fs.mkdirs(parent)

    output = fs.create(path, True)

    try:
        data = json.dumps(result).encode("utf-8")
        output.write(bytearray(data))
        output.hflush()
    finally:
        output.close()


def main():
    args = parse_args()

    spark = (
        SparkSession.builder
        .appName("get-watermark")
        .getOrCreate()
    )

    try:
        logger.info("Getting watermark for %s", args.table_name)

        create_watermarks_table(spark)

        watermark = get_watermark(spark, args.table_name)

        result = {
            "table_name": args.table_name,
            "updated_at": watermark.isoformat() if watermark else None,
        }

        write_json(spark, args.output_path, result)

        logger.info("Watermark saved to %s", args.output_path)

    except Exception:
        logger.exception("Failed to get watermark")
        raise

    finally:
        spark.stop()


if __name__ == "__main__":
    main()
