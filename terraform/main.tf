locals {
  name = "${var.project_name}-${var.environment}"
  tags = merge(
    {
      Project     = var.project_name
      Environment = var.environment
      ManagedBy   = "terraform"
    },
    var.tags,
  )
  raw_prefix          = "raw/"
  transformed_prefix  = "transformed/"
  scripts_prefix      = "scripts/"
  athena_prefix       = "athena-results/"
  mwaa_prefix         = "mwaa/"
  glue_script_key     = "${local.scripts_prefix}reddit_transform.py"
}

resource "random_id" "bucket_suffix" {
  count       = var.bucket_name == "" ? 1 : 0
  byte_length = 4
}

resource "aws_s3_bucket" "data" {
  count  = 1
  bucket = var.bucket_name != "" ? var.bucket_name : "${local.name}-${random_id.bucket_suffix[0].hex}"
  tags   = local.tags
}

resource "aws_s3_bucket_public_access_block" "data" {
  bucket                  = aws_s3_bucket.data[0].id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_s3_bucket_server_side_encryption_configuration" "data" {
  bucket = aws_s3_bucket.data[0].id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_versioning" "data" {
  bucket = aws_s3_bucket.data[0].id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_object" "prefixes" {
  for_each = toset([
    local.raw_prefix,
    local.transformed_prefix,
    local.scripts_prefix,
    local.athena_prefix,
    local.mwaa_prefix,
  ])
  bucket  = aws_s3_bucket.data[0].id
  key     = each.value
  content = ""
}

resource "aws_s3_object" "glue_script" {
  bucket = aws_s3_bucket.data[0].id
  key    = local.glue_script_key
  source = "${path.module}/../glue/reddit_transform.py"
  etag   = filemd5("${path.module}/../glue/reddit_transform.py")
}

# --- IAM: Glue ---

data "aws_iam_policy_document" "glue_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["glue.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "glue" {
  name               = "${local.name}-glue"
  assume_role_policy = data.aws_iam_policy_document.glue_assume.json
  tags               = local.tags
}

data "aws_iam_policy_document" "glue_data" {
  statement {
    sid = "S3Data"
    actions = [
      "s3:GetObject",
      "s3:PutObject",
      "s3:DeleteObject",
      "s3:ListBucket",
    ]
    resources = [
      aws_s3_bucket.data[0].arn,
      "${aws_s3_bucket.data[0].arn}/*",
    ]
  }
  statement {
    sid       = "Logs"
    actions   = ["logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["*"]
  }
}

resource "aws_iam_role_policy" "glue_data" {
  name   = "${local.name}-glue-data"
  role   = aws_iam_role.glue.id
  policy = data.aws_iam_policy_document.glue_data.json
}

resource "aws_iam_role_policy_attachment" "glue_service" {
  role       = aws_iam_role.glue.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSGlueServiceRole"
}

# --- Glue catalog / job / crawler ---

resource "aws_glue_catalog_database" "reddit" {
  name        = var.glue_database
  description = "Reddit pipeline Glue Data Catalog"
}

resource "aws_glue_job" "ess_transform" {
  name     = var.glue_job_name
  role_arn = aws_iam_role.glue.arn
  glue_version = "4.0"
  worker_type  = var.glue_worker_type
  number_of_workers = var.glue_number_of_workers
  command {
    name            = "glueetl"
    python_version  = "3"
    script_location = "s3://${aws_s3_bucket.data[0].id}/${local.glue_script_key}"
  }
  default_arguments = {
    "--job-language"                     = "python"
    "--enable-continuous-cloudwatch-log" = "true"
    "--SOURCE_S3"                        = "s3://${aws_s3_bucket.data[0].id}/${local.raw_prefix}"
    "--TARGET_S3"                        = "s3://${aws_s3_bucket.data[0].id}/${local.transformed_prefix}"
  }
  tags = local.tags
}

resource "aws_glue_crawler" "transformed" {
  name          = var.glue_crawler_name
  role          = aws_iam_role.glue.arn
  database_name = aws_glue_catalog_database.reddit.name
  s3_target {
    path = "s3://${aws_s3_bucket.data[0].id}/${local.transformed_prefix}"
  }
  schema_change_policy {
    delete_behavior = "LOG"
    update_behavior = "UPDATE_IN_DATABASE"
  }
  tags = local.tags
}

# --- Athena ---

resource "aws_athena_workgroup" "reddit" {
  name = "${local.name}-athena"
  configuration {
    enforce_workgroup_configuration    = true
    publish_cloudwatch_metrics_enabled = true
    result_configuration {
      output_location = "s3://${aws_s3_bucket.data[0].id}/${local.athena_prefix}"
      encryption_configuration {
        encryption_option = "SSE_S3"
      }
    }
  }
  tags = local.tags
}

# --- IAM: Lambda (event-driven) ---

data "aws_iam_policy_document" "lambda_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "lambda" {
  count              = var.enable_event_driven ? 1 : 0
  name               = "${local.name}-s3-glue-lambda"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
  tags               = local.tags
}

data "aws_iam_policy_document" "lambda" {
  count = var.enable_event_driven ? 1 : 0
  statement {
    actions = [
      "glue:StartCrawler",
      "glue:StartJobRun",
      "glue:GetCrawler",
      "glue:GetJobRun",
    ]
    resources = ["*"]
  }
  statement {
    actions   = ["logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents"]
    resources = ["*"]
  }
}

resource "aws_iam_role_policy" "lambda" {
  count  = var.enable_event_driven ? 1 : 0
  name   = "${local.name}-s3-glue-lambda"
  role   = aws_iam_role.lambda[0].id
  policy = data.aws_iam_policy_document.lambda[0].json
}

data "archive_file" "lambda" {
  count       = var.enable_event_driven ? 1 : 0
  type        = "zip"
  source_file = "${path.module}/../lambda/s3_glue_trigger.py"
  output_path = "${path.module}/build/s3_glue_trigger.zip"
}

resource "aws_lambda_function" "s3_glue" {
  count            = var.enable_event_driven ? 1 : 0
  function_name    = "${local.name}-s3-glue-trigger"
  role             = aws_iam_role.lambda[0].arn
  handler          = "s3_glue_trigger.handler"
  runtime          = "python3.11"
  filename         = data.archive_file.lambda[0].output_path
  source_code_hash = data.archive_file.lambda[0].output_base64sha256
  timeout          = 60
  environment {
    variables = {
      GLUE_JOB_NAME     = var.glue_job_name
      GLUE_CRAWLER_NAME = var.glue_crawler_name
      SOURCE_S3         = "s3://${aws_s3_bucket.data[0].id}/${local.raw_prefix}"
      TARGET_S3         = "s3://${aws_s3_bucket.data[0].id}/${local.transformed_prefix}"
    }
  }
  tags = local.tags
}

resource "aws_lambda_permission" "allow_s3" {
  count         = var.enable_event_driven ? 1 : 0
  statement_id  = "AllowS3Invoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.s3_glue[0].function_name
  principal     = "s3.amazonaws.com"
  source_arn    = aws_s3_bucket.data[0].arn
}

resource "aws_s3_bucket_notification" "raw_to_lambda" {
  count  = var.enable_event_driven ? 1 : 0
  bucket = aws_s3_bucket.data[0].id
  lambda_function {
    lambda_function_arn = aws_lambda_function.s3_glue[0].arn
    events              = ["s3:ObjectCreated:*"]
    filter_prefix       = local.raw_prefix
  }
  depends_on = [aws_lambda_permission.allow_s3]
}

# --- IAM: Redshift COPY ---

data "aws_iam_policy_document" "redshift_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["redshift.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "redshift" {
  name               = "${local.name}-redshift-copy"
  assume_role_policy = data.aws_iam_policy_document.redshift_assume.json
  tags               = local.tags
}

data "aws_iam_policy_document" "redshift_s3" {
  statement {
    actions = ["s3:GetObject", "s3:ListBucket"]
    resources = [
      aws_s3_bucket.data[0].arn,
      "${aws_s3_bucket.data[0].arn}/*",
    ]
  }
}

resource "aws_iam_role_policy" "redshift_s3" {
  name   = "${local.name}-redshift-s3"
  role   = aws_iam_role.redshift.id
  policy = data.aws_iam_policy_document.redshift_s3.json
}

resource "aws_security_group" "redshift" {
  count       = var.enable_redshift ? 1 : 0
  name        = "${local.name}-redshift"
  description = "Redshift Serverless workgroup"
  vpc_id      = var.vpc_id
  ingress {
    from_port   = 5439
    to_port     = 5439
    protocol    = "tcp"
    cidr_blocks = ["10.0.0.0/8"]
    description = "Allow VPC-local SQL clients; tighten in production"
  }
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
  tags = local.tags
}

resource "aws_redshiftserverless_namespace" "this" {
  count                = var.enable_redshift ? 1 : 0
  namespace_name       = "${local.name}-ns"
  db_name              = var.redshift_database
  admin_username       = var.redshift_admin_username
  admin_user_password  = var.redshift_admin_password
  iam_roles            = [aws_iam_role.redshift.arn]
  tags                 = local.tags
}

resource "aws_redshiftserverless_workgroup" "this" {
  count                = var.enable_redshift ? 1 : 0
  workgroup_name       = "${local.name}-wg"
  namespace_name       = aws_redshiftserverless_namespace.this[0].namespace_name
  base_capacity        = var.redshift_base_capacity
  publicly_accessible  = false
  subnet_ids           = var.subnet_ids
  security_group_ids   = [aws_security_group.redshift[0].id]
  tags                 = local.tags
}

# --- MWAA (optional) ---

data "aws_iam_policy_document" "mwaa_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["airflow-env.amazonaws.com", "airflow.amazonaws.com"]
    }
  }
}

resource "aws_iam_role" "mwaa" {
  count              = var.enable_mwaa ? 1 : 0
  name               = "${local.name}-mwaa"
  assume_role_policy = data.aws_iam_policy_document.mwaa_assume.json
  tags               = local.tags
}

data "aws_iam_policy_document" "mwaa" {
  count = var.enable_mwaa ? 1 : 0
  statement {
    actions = [
      "airflow:PublishMetrics",
      "s3:GetObject*",
      "s3:GetBucket*",
      "s3:List*",
      "s3:PutObject*",
      "logs:CreateLogStream",
      "logs:CreateLogGroup",
      "logs:PutLogEvents",
      "logs:GetLogEvents",
      "logs:GetLogRecord",
      "logs:GetLogGroupFields",
      "logs:GetQueryResults",
      "logs:DescribeLogGroups",
      "cloudwatch:PutMetricData",
      "sqs:ChangeMessageVisibility",
      "sqs:DeleteMessage",
      "sqs:GetQueueAttributes",
      "sqs:GetQueueUrl",
      "sqs:ReceiveMessage",
      "sqs:SendMessage",
      "kms:Decrypt",
      "kms:DescribeKey",
      "kms:GenerateDataKey*",
      "kms:Encrypt",
      "glue:*",
      "athena:*",
      "redshift-data:*",
      "redshift-serverless:GetCredentials",
    ]
    resources = ["*"]
  }
}

resource "aws_iam_role_policy" "mwaa" {
  count  = var.enable_mwaa ? 1 : 0
  name   = "${local.name}-mwaa"
  role   = aws_iam_role.mwaa[0].id
  policy = data.aws_iam_policy_document.mwaa[0].json
}

resource "aws_security_group" "mwaa" {
  count       = var.enable_mwaa ? 1 : 0
  name        = "${local.name}-mwaa"
  description = "MWAA environment"
  vpc_id      = var.vpc_id
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
  tags = local.tags
}

resource "aws_security_group_rule" "mwaa_self" {
  count             = var.enable_mwaa ? 1 : 0
  type              = "ingress"
  from_port         = 0
  to_port           = 0
  protocol          = "-1"
  security_group_id = aws_security_group.mwaa[0].id
  self              = true
}

resource "aws_mwaa_environment" "this" {
  count               = var.enable_mwaa ? 1 : 0
  name                = "${local.name}-mwaa"
  airflow_version     = "2.9.2"
  environment_class   = var.mwaa_environment_class
  execution_role_arn  = aws_iam_role.mwaa[0].arn
  source_bucket_arn   = aws_s3_bucket.data[0].arn
  dag_s3_path         = "mwaa/dags"
  requirements_s3_path = "mwaa/requirements.txt"
  network_configuration {
    security_group_ids = [aws_security_group.mwaa[0].id]
    subnet_ids         = var.mwaa_subnet_ids
  }
  logging_configuration {
    dag_processing_logs {
      enabled   = true
      log_level = "INFO"
    }
    scheduler_logs {
      enabled   = true
      log_level = "INFO"
    }
    task_logs {
      enabled   = true
      log_level = "INFO"
    }
    webserver_logs {
      enabled   = true
      log_level = "INFO"
    }
    worker_logs {
      enabled   = true
      log_level = "INFO"
    }
  }
  tags = local.tags
}
