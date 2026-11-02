locals {

  subscription_suffix = substr(
    md5(var.subscription_id),
    0,
    6
  )

  project_slug = lower(
    replace(
      var.project_name,
      "-",
      ""
    )
  )

  resource_group_name = "rg-${var.project_name}-${var.environment}"

  acr_name = substr(
    "acr${local.project_slug}${local.subscription_suffix}",
    0,
    50
  )

  storage_account_name = substr(
    "st${local.project_slug}${local.subscription_suffix}",
    0,
    24
  )

  common_tags = {
    project      = var.project_name
    environment  = var.environment
    cloud        = var.cloud
    architecture = var.architecture
    runtime      = var.runtime
    model        = var.model

    managed_by = "terraform"

    purpose = "engineering-thesis"
  }

  experiment = {
    cloud              = var.cloud
    architecture       = var.architecture
    runtime            = var.runtime
    model              = var.model
    image_size         = var.image_size
    batching           = var.batching
    batch_size         = var.batch_size
    max_wait_ms        = var.max_wait_ms
    min_replicas       = var.min_replicas
    max_replicas       = var.max_replicas
    autoscaling        = var.autoscaling_enabled
    target_concurrency = var.target_concurrency
    image_tag          = var.image_tag
  }
}