
import json
import uuid
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import psycopg2
import requests

from airflow.sdk import DAG
from airflow.sdk.bases.hook import BaseHook
from airflow.providers.standard.operators.python import PythonOperator
from airflow.providers.apache.spark.operators.spark_submit import SparkSubmitOperator
from airflow.utils.task_group import TaskGroup


SPARK_PACKAGES = (
    "org.apache.iceberg:iceberg-spark-runtime-3.5_2.12:1.10.2"
)

SPARK_CONF = {
    # YARN
    "spark.hadoop.yarn.resourcemanager.hostname": "resourcemanager",
    "spark.hadoop.yarn.resourcemanager.address": "resourcemanager:8032",
    "spark.yarn.submit.waitAppCompletion": "true",
    "spark.yarn.stagingDir": "hdfs://namenode:9000/tmp/spark-staging",

    # Resources
    "spark.executor.instances": "1",
    "spark.executor.cores": "1",
    "spark.executor.memory": "1g",
    "spark.driver.cores": "1",
    "spark.driver.memory": "1g",

    # HDFS
    "spark.hadoop.fs.defaultFS": "hdfs://namenode:9000",
    "spark.hadoop.dfs.client.use.datanode.hostname": "true",

    # Iceberg REST Catalog
    "spark.sql.extensions": (
        "org.apache.iceberg.spark.extensions.IcebergSparkSessionExtensions"
    ),
    "spark.sql.catalog.demo": "org.apache.iceberg.spark.SparkCatalog",
    "spark.sql.catalog.demo.type": "rest",
    "spark.sql.catalog.demo.uri": "http://rest:8181",
    "spark.sql.catalog.demo.io-impl": "org.apache.iceberg.hadoop.HadoopFileIO",
    "spark.sql.catalog.demo.warehouse": "hdfs://namenode:9000/warehouse",
    "spark.sql.defaultCatalog": "demo",

    # Spark event logs
    "spark.eventLog.enabled": "true",
    "spark.eventLog.dir": "hdfs://namenode:9000/spark-events",
}

TABLES = ["customers", "products", "orders", "order_items"]

SPARK_JOBS = "/opt/airflow/spark/jobs/tech"

PIPELINE_LOADS_PATH = f"{SPARK_JOBS}/pipeline_loads"
PIPELINE_LOADS_WRITE = f"{PIPELINE_LOADS_PATH}/write.py"
PIPELINE_LOADS_CONFIG = f"{PIPELINE_LOADS_PATH}/config.py"

HDFS_URL = "http://namenode:9870"
HDFS_LANDING_PATH = "/warehouse/landing/source_incremental"
HDFS_WATERMARK_PATH = "/warehouse/tech/watermark_results"

CONFIG_PATH = Path(__file__).with_name("config.json")


def load_config():
    if not CONFIG_PATH.exists():
        return {table: "incremental" for table in TABLES}

    with open(CONFIG_PATH, encoding="utf-8") as file:
        config = json.load(file)
        config = config.get("tables", {})

        if set(config) != set(TABLES):
            raise ValueError(
                "config.json must contain exactly all four tables"
            )

        if any(mode not in ("full", "incremental") for mode in config.values()):
            raise ValueError("Mode must be 'full' or 'incremental'")

        return config


def extract_and_save(table_name, **context):
    config = load_config()
    mode = config[table_name]

    watermark = None

    if mode == "incremental":
        response = requests.get(
            f"{HDFS_URL}/webhdfs/v1"
            f"{HDFS_WATERMARK_PATH}/{table_name}.json",
            params={"op": "OPEN"},
            allow_redirects=True,
        )
        response.raise_for_status()

        watermark_data = response.json()
        watermark = watermark_data.get("updated_at")

    load_id = str(uuid.uuid4())

    connection = BaseHook.get_connection("source_postgres")

    with psycopg2.connect(
        host=connection.host,
        port=connection.port,
        dbname=connection.schema,
        user=connection.login,
        password=connection.password,
    ) as conn:
        with conn.cursor() as cursor:
            if mode == "full" or not watermark:
                cursor.execute(
                    f"""
                    SELECT *
                    FROM source_incremental.{table_name}
                    ORDER BY updated_at
                    """
                )
            else:
                cursor.execute(
                    f"""
                    SELECT *
                    FROM source_incremental.{table_name}
                    WHERE updated_at > %s
                    ORDER BY updated_at
                    """,
                    (watermark,),
                )

            rows = cursor.fetchall()
            columns = [desc[0] for desc in cursor.description]

    if not rows:
        return {
            "table_name": table_name,
            "load_id": load_id,
            "row_count": 0,
            "landing_path": None,
            "updated_at": watermark,
        }

    table = pa.Table.from_pylist([
        dict(zip(columns, row))
        for row in rows
    ])

    local_path = f"/tmp/{load_id}.parquet"
    pq.write_table(table, local_path)

    hdfs_path = (
        f"{HDFS_LANDING_PATH}/{table_name}/"
        f"load_id={load_id}/data.parquet"
    )

    with open(local_path, "rb") as file:
        response = requests.put(
            f"{HDFS_URL}/webhdfs/v1{hdfs_path}",
            params={
                "op": "CREATE",
                "overwrite": "false",
                "user.name": "airflow",
            },
            allow_redirects=True,
            data=file,
        )
        response.raise_for_status()

    max_updated_at = max(
        row[columns.index("updated_at")]
        for row in rows
    )

    return {
        "table_name": table_name,
        "load_id": load_id,
        "row_count": len(rows),
        "landing_path": hdfs_path,
        "updated_at": max_updated_at.isoformat(),
    }


def build_table_group(table_name):
    with TaskGroup(group_id=table_name) as group:

        get_watermark = SparkSubmitOperator(
            task_id="get_watermark",
            application=f"{SPARK_JOBS}/get_watermark.py",
            conn_id="spark_default",
            conf=SPARK_CONF,
            packages=SPARK_PACKAGES,
            application_args=[
                "--table-name", table_name,
                "--output-path",
                f"{HDFS_WATERMARK_PATH}/{table_name}.json",
            ],
            name=f"get-watermark-{table_name}",
            deploy_mode="cluster",
        )

        extract = PythonOperator(
            task_id="extract_and_save",
            python_callable=extract_and_save,
            op_kwargs={"table_name": table_name},
        )

        register_landing = SparkSubmitOperator(
            task_id="register_landing_load",
            application=PIPELINE_LOADS_WRITE,
            conn_id="spark_default",
            conf=SPARK_CONF,
            packages=SPARK_PACKAGES,
            py_files=PIPELINE_LOADS_CONFIG,
            application_args=[
                "--action", "register",
                "--layer", "landing",
                "--load-id",
                "{{ ti.xcom_pull(task_ids='" +
                table_name + ".extract_and_save')['load_id'] }}",
                "--table-name", table_name,
                "--row-count",
                "{{ ti.xcom_pull(task_ids='" +
                table_name + ".extract_and_save')['row_count'] }}",
                "--landing-path",
                "{{ ti.xcom_pull(task_ids='" +
                table_name + ".extract_and_save')['landing_path'] or '__EMPTY__' }}",
            ],
            name=f"register-landing-{table_name}",
            deploy_mode="cluster",
        )

        update_watermark = SparkSubmitOperator(
            task_id="update_watermark",
            application=f"{SPARK_JOBS}/update_watermark.py",
            conn_id="spark_default",
            conf=SPARK_CONF,
            packages=SPARK_PACKAGES,
            application_args=[
                "--table-name", table_name,
                "--updated-at",
                "{{ ti.xcom_pull(task_ids='" +
                table_name + ".extract_and_save')['updated_at'] }}",
                "--load-id",
                "{{ ti.xcom_pull(task_ids='" +
                table_name + ".extract_and_save')['load_id'] }}",
            ],
            name=f"update-watermark-{table_name}",
            deploy_mode="cluster",
        )

        get_watermark >> extract >> register_landing >> update_watermark

    return group


with DAG(
    dag_id="source_incremental_landing",
    schedule=None,
    catchup=False,
    tags=["source", "incremental", "landing"],
) as dag:

    groups = [
        build_table_group(table)
        for table in TABLES
    ]

    for current_group, next_group in zip(groups, groups[1:]):
        current_group >> next_group
