"""AWS Glue PySpark job: concat edited/spoiler/stickied into ess_updated.

Deploy this script to s3://<bucket>/scripts/reddit_transform.py (Terraform does
that when enable_glue_script_upload is true). Arguments:

  --SOURCE_S3   s3://bucket/raw/
  --TARGET_S3   s3://bucket/transformed/
"""

from __future__ import annotations

import sys

ESS_SOURCE_COLUMNS = ("edited", "spoiler", "stickied")
ESS_OUTPUT_COLUMN = "ess_updated"
ESS_SEPARATOR = ","


def transform_spark_df(dataframe):
    """Apply the ess_updated contract to a Spark DataFrame."""
    from pyspark.sql.functions import col, concat_ws

    missing = [name for name in ESS_SOURCE_COLUMNS if name not in dataframe.columns]
    if missing:
        raise ValueError(f"Source data missing columns: {missing}")
    return dataframe.withColumn(
        ESS_OUTPUT_COLUMN,
        concat_ws(ESS_SEPARATOR, *[col(name).cast("string") for name in ESS_SOURCE_COLUMNS]),
    ).drop(*ESS_SOURCE_COLUMNS)


def _glue_main() -> None:
    from awsglue.context import GlueContext
    from awsglue.job import Job
    from awsglue.utils import getResolvedOptions
    from pyspark.context import SparkContext

    args = getResolvedOptions(sys.argv, ["JOB_NAME", "SOURCE_S3", "TARGET_S3"])
    spark_context = SparkContext()
    glue_context = GlueContext(spark_context)
    spark = glue_context.spark_session
    job = Job(glue_context)
    job.init(args["JOB_NAME"], args)

    source = args["SOURCE_S3"]
    target = args["TARGET_S3"]
    raw = spark.read.option("header", "true").option("inferSchema", "true").csv(source)
    transformed = transform_spark_df(raw)
    (
        transformed.write.mode("overwrite")
        .option("compression", "snappy")
        .parquet(target)
    )
    job.commit()


if __name__ == "__main__":
    _glue_main()
