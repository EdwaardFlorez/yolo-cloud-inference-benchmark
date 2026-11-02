resource "azurerm_resource_group" "this" {

  name     = local.resource_group_name
  location = var.location

  tags = local.common_tags
}


module "network" {

  source = "../../modules/network"

  project_name        = var.project_name
  resource_group_name = azurerm_resource_group.this.name
  location            = azurerm_resource_group.this.location

  tags = local.common_tags
}


module "registry" {

  source = "../../modules/registry"

  registry_name       = local.acr_name
  resource_group_name = azurerm_resource_group.this.name
  location            = azurerm_resource_group.this.location

  tags = local.common_tags
}


module "storage" {

  source = "../../modules/storage"

  storage_account_name = local.storage_account_name

  resource_group_name = azurerm_resource_group.this.name
  location            = azurerm_resource_group.this.location

  tags = local.common_tags
}


module "observability" {

  source = "../../modules/observability"

  project_name        = var.project_name
  resource_group_name = azurerm_resource_group.this.name
  location            = azurerm_resource_group.this.location

  tags = local.common_tags
}


module "identity" {

  source = "../../modules/identity"

  project_name        = var.project_name
  resource_group_name = azurerm_resource_group.this.name
  location            = azurerm_resource_group.this.location

  container_registry_id = module.registry.id

  tags = local.common_tags
}