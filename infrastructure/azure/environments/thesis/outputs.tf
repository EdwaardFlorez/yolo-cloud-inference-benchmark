output "resource_group_name" {
  value = azurerm_resource_group.this.name
}

output "acr_name" {
  value = module.registry.name
}

output "acr_login_server" {
  value = module.registry.login_server
}

output "compute_subnet_id" {
  value = module.network.compute_subnet_id
}

output "log_analytics_workspace_id" {
  value = module.observability.workspace_id
}

output "storage_account_name" {
  value = module.storage.name
}

output "workload_identity_id" {
  value = module.identity.id
}

output "experiment_configuration" {
  value = local.experiment
}