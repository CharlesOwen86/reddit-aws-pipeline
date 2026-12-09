output "s3_bucket" {
  value       = aws_s3_bucket.data[0].id
  description = "Data lake bucket (raw/, transformed/, scripts/, athena-results/)"
}

output "glue_database" {
  value = aws_glue_catalog_database.reddit.name
}

output "glue_job_name" {
  value = aws_glue_job.ess_transform.name
}

output "glue_crawler_name" {
  value = aws_glue_crawler.transformed.name
}

output "glue_role_arn" {
  value = aws_iam_role.glue.arn
}

output "athena_workgroup" {
  value = aws_athena_workgroup.reddit.name
}

output "athena_output" {
  value = "s3://${aws_s3_bucket.data[0].id}/athena-results/"
}

output "redshift_iam_role_arn" {
  value       = aws_iam_role.redshift.arn
  description = "Attach this role to COPY statements / the Serverless namespace"
}

output "redshift_workgroup" {
  value       = try(aws_redshiftserverless_workgroup.this[0].workgroup_name, null)
  description = "Null unless enable_redshift is true"
}

output "lambda_function_name" {
  value = try(aws_lambda_function.s3_glue[0].function_name, null)
}

output "mwaa_webserver_url" {
  value = try(aws_mwaa_environment.this[0].webserver_url, null)
}
