resource "azurerm_user_assigned_identity" "workload" {

  name                = "id-${var.project_name}-workload"
  resource_group_name = var.resource_group_name
  location            = var.location

  tags = var.tags
}

resource "azurerm_role_assignment" "acr_pull" {

  scope = var.container_registry_id

  role_definition_name = "AcrPull"

  principal_id = azurerm_user_assigned_identity.workload.principal_id

  principal_type = "ServicePrincipal"
}