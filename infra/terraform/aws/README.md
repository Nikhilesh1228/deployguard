# AWS foundation

This Terraform module creates an encrypted, immutable ECR repository, image lifecycle
policy, CloudWatch log group, and a least-privilege GitHub Actions OIDC role. It does not
store long-lived AWS credentials.

The AWS account must already contain the GitHub Actions OIDC identity provider. Copy
`terraform.tfvars.example` to an untracked `terraform.tfvars`, replace the provider ARN,
then run:

```bash
terraform init
terraform fmt -check
terraform validate
terraform plan
```

Apply only after reviewing the plan and expected AWS cost. Remote state, locking, and
production network/cluster modules should be configured for a real environment.
