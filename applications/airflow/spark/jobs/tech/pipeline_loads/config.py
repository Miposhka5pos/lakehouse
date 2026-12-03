
CATALOG = "demo"
NAMESPACE = "tech"
TABLE_NAME = "pipeline_loads"
TABLE = f"{CATALOG}.{NAMESPACE}.{TABLE_NAME}"

LAYERS = ("landing", "bronze", "silver", "gold")

COMPLETION_COLUMNS = {
    "landing": "landing_completed_at",
    "bronze": "bronze_completed_at",
    "silver": "silver_completed_at",
    "gold": "gold_completed_at",
}

PREVIOUS_LAYER = {
    "bronze": "landing",
    "silver": "bronze",
    "gold": "silver",
}


def validate_layer(layer):
    if layer not in LAYERS:
        raise ValueError(
            f"Unsupported layer: {layer}. "
            f"Expected one of: {', '.join(LAYERS)}"
        )


def ensure_table(spark):
    spark.sql(
        f"CREATE NAMESPACE IF NOT EXISTS {CATALOG}.{NAMESPACE}"
    )

    if not spark.catalog.tableExists(TABLE):
        spark.sql(f"""
            CREATE TABLE IF NOT EXISTS {TABLE} (
                load_id STRING,
                table_name STRING,
                landing_path STRING,
                is_empty BOOLEAN,
                row_count BIGINT,
                landing_completed_at TIMESTAMP,
                bronze_completed_at TIMESTAMP,
                silver_completed_at TIMESTAMP,
                gold_completed_at TIMESTAMP,
                created_at TIMESTAMP,
                updated_at TIMESTAMP,
                error_message STRING
            )
            USING iceberg
        """)

    if not spark.catalog.tableExists(TABLE):
        raise RuntimeError(
            f"Failed to create or locate Iceberg table: {TABLE}"
        )
