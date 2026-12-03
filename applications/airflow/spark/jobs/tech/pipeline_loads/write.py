
import argparse

from pyspark.sql import SparkSession

from config import (
    TABLE,
    COMPLETION_COLUMNS,
    PREVIOUS_LAYER,
    validate_layer,
    ensure_table,
)


def sql_value(value):
    if value is None:
        return "NULL"

    return "'" + str(value).replace("'", "''") + "'"


def register_landing(spark, args):
    if args.row_count < 0:
        raise ValueError("row_count cannot be negative")

    is_empty = args.row_count == 0

    if is_empty and args.landing_path is not None:
        raise ValueError("Empty load must not have landing_path")

    if not is_empty and not args.landing_path:
        raise ValueError("Non-empty load requires landing_path")

    existing = spark.sql(f"""
        SELECT table_name, landing_path, row_count, is_empty
        FROM {TABLE}
        WHERE load_id = {sql_value(args.load_id)}
    """).first()

    expected = (
        args.table_name,
        args.landing_path,
        args.row_count,
        is_empty,
    )

    if existing:
        actual = (
            existing["table_name"],
            existing["landing_path"],
            existing["row_count"],
            existing["is_empty"],
        )

        if actual != expected:
            raise ValueError(
                f"Load {args.load_id} already exists "
                "with different parameters"
            )

        print(f"Landing load already registered: {args.load_id}")
        return

    spark.sql(f"""
        INSERT INTO {TABLE}
        VALUES (
            {sql_value(args.load_id)},
            {sql_value(args.table_name)},
            {sql_value(args.landing_path)},
            {str(is_empty).lower()},
            {args.row_count},
            current_timestamp(),
            NULL,
            NULL,
            NULL,
            current_timestamp(),
            current_timestamp(),
            NULL
        )
    """)

    print(f"Landing load registered: {args.load_id}")


def complete_layer(spark, args):
    if args.layer == "landing":
        raise ValueError(
            "Use register action to complete Landing"
        )

    previous_layer = PREVIOUS_LAYER[args.layer]
    previous_column = COMPLETION_COLUMNS[previous_layer]
    current_column = COMPLETION_COLUMNS[args.layer]

    load = spark.sql(f"""
        SELECT is_empty, {previous_column}
        FROM {TABLE}
        WHERE load_id = {sql_value(args.load_id)}
    """).first()

    if not load:
        raise ValueError(f"Unknown load_id: {args.load_id}")

    if load["is_empty"]:
        raise ValueError(
            f"Empty load cannot be processed by {args.layer}"
        )

    if load[previous_column] is None:
        raise ValueError(
            f"Previous layer {previous_layer} "
            f"has not completed for {args.load_id}"
        )

    spark.sql(f"""
        UPDATE {TABLE}
        SET
            {current_column} =
                COALESCE({current_column}, current_timestamp()),
            updated_at = current_timestamp(),
            error_message = NULL
        WHERE load_id = {sql_value(args.load_id)}
    """)

    print(
        f"Layer {args.layer} completed for {args.load_id}"
    )


def record_error(spark, args):
    message = f"[{args.layer}] {args.message}"

    result = spark.sql(f"""
        SELECT load_id
        FROM {TABLE}
        WHERE load_id = {sql_value(args.load_id)}
    """).first()

    if not result:
        raise ValueError(f"Unknown load_id: {args.load_id}")

    spark.sql(f"""
        UPDATE {TABLE}
        SET
            error_message = {sql_value(message)},
            updated_at = current_timestamp()
        WHERE load_id = {sql_value(args.load_id)}
    """)

    print(f"Error recorded for {args.load_id}")


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--action",
        required=True,
        choices=("register", "complete", "error"),
    )
    parser.add_argument("--layer", required=True)
    parser.add_argument("--load-id", required=True)

    parser.add_argument("--table-name")
    parser.add_argument("--landing-path")
    parser.add_argument("--row-count", type=int)

    parser.add_argument("--message")

    args = parser.parse_args()
    validate_layer(args.layer)

    if args.action == "register":
        if args.layer != "landing":
            parser.error("register action requires --layer landing")

        if args.table_name is None or args.row_count is None:
            parser.error("register requires --table-name and --row-count")

    if args.action == "complete" and args.layer == "landing":
        parser.error("Use register action for Landing")

    if args.action == "error" and not args.message:
        parser.error("error action requires --message")

    spark = (
        SparkSession.builder
        .appName(f"write-pipeline-loads-{args.layer}")
        .getOrCreate()
    )

    try:
        ensure_table(spark)

        if args.action == "register":
            register_landing(spark, args)

        elif args.action == "complete":
            complete_layer(spark, args)

        elif args.action == "error":
            record_error(spark, args)

    finally:
        spark.stop()


if __name__ == "__main__":
    main()
