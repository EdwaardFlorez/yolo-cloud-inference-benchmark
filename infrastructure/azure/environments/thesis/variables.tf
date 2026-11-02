variable "subscription_id" {
  description = "Azure Subscription ID."
  type        = string
}

variable "project_name" {
  description = "Nombre lógico del proyecto."
  type        = string
  default     = "yolotesis"
}

variable "environment" {
  description = "Ambiente de despliegue."
  type        = string
  default     = "thesis"
}

variable "location" {
  description = "Región Azure."
  type        = string
  default     = "westus3"
}

# ==========================================================
# EXPERIMENTO
# ==========================================================

variable "cloud" {
  type    = string
  default = "azure"

  validation {
    condition     = contains(["azure", "aws", "gcp"], var.cloud)
    error_message = "cloud debe ser azure, aws o gcp."
  }
}

variable "architecture" {
  description = "Modelo de infraestructura."

  type    = string
  default = "iaas_gpu"

  validation {
    condition = contains([
      "iaas_gpu",
      "serverless_gpu",
      "managed_ml"
    ], var.architecture)

    error_message = "architecture debe ser iaas_gpu, serverless_gpu o managed_ml."
  }
}

variable "runtime" {
  description = "Runtime utilizado para servir inferencia."

  type    = string
  default = "fastapi"

  validation {
    condition = contains([
      "fastapi",
      "triton"
    ], var.runtime)

    error_message = "runtime debe ser fastapi o triton."
  }
}

variable "model" {
  type    = string
  default = "yolo11n"
}

variable "image_size" {
  type    = number
  default = 640

  validation {
    condition     = var.image_size > 0
    error_message = "image_size debe ser mayor a cero."
  }
}

variable "batching" {
  description = "Habilita batching en el runtime."
  type        = bool
  default     = false
}

variable "batch_size" {
  type    = number
  default = 1

  validation {
    condition     = var.batch_size >= 1
    error_message = "batch_size debe ser >= 1."
  }
}

variable "max_wait_ms" {
  description = "Tiempo máximo de espera para adaptive batching."
  type        = number
  default     = 10

  validation {
    condition     = var.max_wait_ms >= 0
    error_message = "max_wait_ms no puede ser negativo."
  }
}

variable "min_replicas" {
  type    = number
  default = 1
}

variable "max_replicas" {
  type    = number
  default = 3
}

variable "autoscaling_enabled" {
  type    = bool
  default = true
}

variable "target_concurrency" {
  type    = number
  default = 10
}

# ==========================================================
# ARTEFACTOS
# ==========================================================

variable "image_tag" {
  description = "Git SHA usado como versión de la imagen."
  type        = string

  default = "dev"
}

variable "ssh_public_key" {
  description = "Llave pública SSH. Nunca almacenar la privada en Terraform."
  type        = string
}