
import argparse

from pyspark.sql import SparkSession

from config import (
    TABLE,
    COMPLETION_COLUMNS,
    PREVIOUS_LAYER,
    validate_layer,
    ensure_table,
)


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--layer", required=True)
    parser.add_argument("--output-path", required=True)

    args = parser.parse_args()
    validate_layer(args.layer)

    spark = (
        SparkSession.builder
        .appName(f"read-pipeline-loads-{args.layer}")
        .getOrCreate()
    )

    try:
        ensure_table(spark)

        current_column = COMPLETION_COLUMNS[args.layer]

        if args.layer == "landing":
            condition = (
                "landing_completed_at IS NOT NULL"
            )
            order_column = "landing_completed_at"
        else:
            previous_layer = PREVIOUS_LAYER[args.layer]
            previous_column = COMPLETION_COLUMNS[previous_layer]

            condition = f"""
                {previous_column} IS NOT NULL
                AND {current_column} IS NULL
                AND is_empty = false
            """
            order_column = previous_column

        loads = spark.sql(f"""
            SELECT
                load_id,
                table_name,
                landing_path,
                is_empty,
                row_count
            FROM {TABLE}
            WHERE {condition}
            ORDER BY {order_column}, created_at
        """)

        (
            loads
            .toJSON()
            .coalesce(1)
            .write
            .mode("overwrite")
            .text(args.output_path)
        )

        print(
            f"Pending loads for {args.layer}: "
            f"{loads.count()}"
        )

    finally:
        spark.stop()


if __name__ == "__main__":
    main()
