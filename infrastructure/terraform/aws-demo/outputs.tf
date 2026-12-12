output "instance_id" {
  description = "SSM managed instance target; null if demo provisioning is disabled."
  value       = var.enable_demo ? aws_instance.demo[0].id : null
}
