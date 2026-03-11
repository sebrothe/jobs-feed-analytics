ARG AIRFLOW_VERSION=3.1.7
ARG PYTHON_VERSION=3.12

FROM apache/airflow:${AIRFLOW_VERSION}-python${PYTHON_VERSION}

ARG AIRFLOW_VERSION
ARG PYTHON_VERSION

COPY requirements.txt /opt/airflow/requirements.txt
COPY . /opt/airflow/jobs-feed-analytics

RUN pip install --no-cache-dir \
  -r /opt/airflow/requirements.txt \
  --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-${AIRFLOW_VERSION}/constraints-${PYTHON_VERSION}.txt"
