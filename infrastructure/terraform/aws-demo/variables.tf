variable "region" {
  description = "AWS region; availability and cost must be reviewed before apply."
  type        = string
  default     = "ap-southeast-1"
}

variable "instance_type" {
  description = "Single-node demo; adjust memory for selected Compose services."
  type        = string
  default     = "t3.medium"
}

variable "enable_demo" {
  description = "Explicit opt-in to provisioning billable infrastructure."
  type        = bool
  default     = false
}
