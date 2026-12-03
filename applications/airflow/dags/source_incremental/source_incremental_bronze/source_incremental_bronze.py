
from datetime import datetime

from airflow import DAG
from airflow.providers.apache.spark.operators.spark_submit import (
    SparkSubmitOperator,
)


SPARK_JOB = "/opt/airflow/spark/jobs/bronze/bronze.py"

PIPELINE_LOADS = (
    "/opt/airflow/spark/jobs/tech/pipeline_loads/pipeline_loads.py"
)


with DAG(
    dag_id="bronze",
    description="Load new Landing data into Iceberg Bronze",
    # start_date=datetime(2026, 1, 1),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    tags=["lakehouse", "bronze", "iceberg"],
) as dag:

    process_bronze = SparkSubmitOperator(
        task_id="process_bronze",
        conn_id="spark_default",
        application=SPARK_JOB,
        py_files=PIPELINE_LOADS,
        name="lakehouse-bronze",
        verbose=True,
        conf={
            "spark.yarn.submit.waitAppCompletion": "true",
        },
    )
