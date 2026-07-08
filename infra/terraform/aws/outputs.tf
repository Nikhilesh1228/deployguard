output "ecr_repository_url" {
  description = "ECR registry URL for DeployGuard images."
  value       = aws_ecr_repository.deployguard.repository_url
}

output "github_actions_role_arn" {
  description = "OIDC role consumed by GitHub Actions."
  value       = aws_iam_role.github_actions.arn
}

output "cloudwatch_log_group" {
  description = "CloudWatch log group used by the API runtime."
  value       = aws_cloudwatch_log_group.deployguard.name
}

