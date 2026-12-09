variable "project_name" {
  type        = string
  description = "Name prefix for AWS resources"
  default     = "reddit-pipeline"
}

variable "environment" {
  type        = string
  description = "Environment tag (dev, staging, prod)"
  default     = "dev"
}

variable "aws_region" {
  type        = string
  description = "AWS region for all resources"
  default     = "us-east-1"
}

variable "bucket_name" {
  type        = string
  description = "Optional S3 bucket name. Leave empty to generate a unique name."
  default     = ""
}

variable "glue_database" {
  type        = string
  default     = "reddit_catalog"
}

variable "glue_job_name" {
  type        = string
  default     = "reddit-ess-transform"
}

variable "glue_crawler_name" {
  type        = string
  default     = "reddit-transformed-crawler"
}

variable "glue_worker_type" {
  type        = string
  default     = "G.1X"
}

variable "glue_number_of_workers" {
  type        = number
  default     = 2
}

variable "enable_event_driven" {
  type        = bool
  description = "Create the S3 -> Lambda -> Glue trigger (event-driven path)"
  default     = true
}

variable "enable_redshift" {
  type        = bool
  description = "Create Redshift Serverless namespace + workgroup (needs VPC/subnets)"
  default     = false
}

variable "enable_mwaa" {
  type        = bool
  description = "Create an Amazon MWAA environment (needs two private subnets)"
  default     = false
}

variable "vpc_id" {
  type        = string
  description = "VPC for Redshift Serverless and/or MWAA"
  default     = ""
}

variable "subnet_ids" {
  type        = list(string)
  description = "Subnets for Redshift Serverless (at least 2 AZs recommended)"
  default     = []
}

variable "mwaa_subnet_ids" {
  type        = list(string)
  description = "Two private subnets in different AZs for MWAA"
  default     = []
}

variable "redshift_database" {
  type        = string
  default     = "analytics"
}

variable "redshift_admin_username" {
  type        = string
  default     = "redditadmin"
}

variable "redshift_admin_password" {
  type        = string
  description = "Required when enable_redshift is true. Do not commit this value."
  default     = ""
  sensitive   = true
}

variable "redshift_base_capacity" {
  type        = number
  description = "Redshift Serverless RPU base capacity"
  default     = 8
}

variable "mwaa_environment_class" {
  type        = string
  default     = "mw1.small"
}

variable "tags" {
  type        = map(string)
  default     = {}
}
