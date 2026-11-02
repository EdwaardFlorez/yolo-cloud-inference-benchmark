# AWS Serverless GPU

## Estado

No implementado.

## Justificación

Este módulo representa conceptualmente la categoría de ejecución
Serverless/CaaS con aceleración GPU utilizada en la investigación.

Durante el desarrollo del estudio, AWS Fargate no proporciona soporte
para recursos GPU.

Por esta razón, no se sustituye Fargate por Amazon SageMaker ni por
ECS sobre EC2, ya que estos servicios pertenecen a modelos
arquitectónicos diferentes.

La ausencia de una implementación AWS en esta categoría se considera
una característica de la oferta del proveedor y será documentada como
parte de los resultados de la investigación.

## Comparación

Azure:
- Azure Container Apps GPU

AWS:
- No disponible mediante AWS Fargate

Google Cloud:
- Cloud Run GPU