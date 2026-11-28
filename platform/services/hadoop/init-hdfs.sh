
#!/bin/bash
set -e

echo "Waiting for HDFS NameNode..."

for i in {1..30}; do
    if hdfs dfs -ls / >/dev/null 2>&1; then
        break
    fi

    if [ "$i" -eq 30 ]; then
        echo "NameNode is not available"
        exit 1
    fi

    sleep 2
done

echo "Creating Airflow home directory..."

hdfs dfs -mkdir -p /user/airflow
hdfs dfs -chown airflow:supergroup /user/airflow

echo "Verifying directory:"
hdfs dfs -ls -d /user/airflow

echo "HDFS initialization completed."
