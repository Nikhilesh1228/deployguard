variable "aws_region" {
  description = "AWS region for DeployGuard resources."
  type        = string
  default     = "ap-south-1"
}

variable "github_repository" {
  description = "GitHub owner/repository allowed to publish images."
  type        = string
  default     = "Nikhilesh1228/deployguard"
}

variable "github_oidc_provider_arn" {
  description = "ARN of the account's existing GitHub Actions OIDC provider."
  type        = string
}

variable "image_retention_count" {
  description = "Number of tagged images retained in ECR."
  type        = number
  default     = 20
}

