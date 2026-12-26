# Registro de incidentes

* **Estado:** review
* **Fecha:** 2026-12-26
* **Decisores:** Jeremi Alcala
* **Fase AI-DLC:** 06-monitoring
* **Versión:** 1.0.0
* **Requisitos:** HIG-324; [política del presupuesto](../slo.md#política-del-presupuesto) y
  [postmortem](../runbook-incidentes.md#5-postmortem)

Un fichero por incidente y por simulacro, con la plantilla del runbook.

| Fecha | Qué | Severidad | Registro |
|---|---|---|---|
| 2026-11-26 | Dos cortes de luz: Hive caído unas 7 h 14 min | SEV1 | [Registro](2026-11-26-cortes-de-luz.md) |
| 2026-12-02 | wan1 caída 16 h: el SLO descontó minutos que en su mayoría no eran de Hive | SEV3 | [Registro](2026-12-02-wan1-caida.md) |
| 2026-12-09 | Simulacro de clave robada | SEV1 (simulado) | [Registro](2026-12-09-simulacro-clave-robada.md) |
| 2026-12-21 | Apagón de 47 min con UPS: Hive caído 36 min | SEV1 | [Registro](2026-12-21-apagon-con-ups.md) |
| 2026-12-25 | El túnel se cortaba con cada atasco de wan1 | SEV2 | [Registro](2026-12-25-tunel-intermitente.md) |

## En qué se fue el presupuesto

Del 2026-11-26 15:44 al 2026-12-26 15:44 UTC, medido en Mimir minuto a minuto sobre `hive:sonda_ok`. El presupuesto
son 216 min por componente.

| Causa | `hive-api` | `hive-webhook` |
|---|---|---|
| Cortes de luz del 26-nov | 269,3 min | 269,3 min |
| wan1 caída el 2-dic | 178,2 min | 94,5 min |
| Túnel intermitente del 25 y el 26-dic | 56,4 min | 57,5 min |
| Apagados a mano (abajo) | 33,3 min | 33,3 min |
| Apagón del 21/22-dic | 32,5 min | 32,5 min |
| Despliegue de la v0.24.0 | 0,5 min | 0,8 min |
| Fallos sueltos de 1 a 4 min | 35,8 min | 29,3 min |
| **Total** | **606 min** (disponibilidad 98,60 %) | **517 min** (98,80 %) |

**Ninguna de las cuatro caídas la causó el código de Hive:** son la luz, las WAN y cómo se mide.

**Cuándo se recupera:** sin fallos nuevos, el 2027-01-01, hacia las 09 h UTC `hive-webhook` y las 15 h UTC
`hive-api`, cuando salga de la ventana la caída del 2-dic. Que salga la del 26-nov no basta.

## Apagados a mano

Trabajos en los hosts. No son incidentes, pero gastan presupuesto como cualquier caída.

| Fecha (UTC) | Qué | Perdido |
|---|---|---|
| 2026-12-05, de 16:41 a 17:18 | Los dos hosts apagados para ponerles el UPS y cambiar la fuente y la pila | 15,5 min medidos; con midgard apagado no hubo sondas durante unos 20 min más |
| 2026-12-19, de 12:47 a 12:55 | nidavellir apagado en orden; el journal no dice para qué | 8,8 min |
| 2026-12-23, de 20:30 a 20:34 | nidavellir, para instalar un disco | 5,0 min |
| 2026-12-24, de 04:03 a 04:05 | nidavellir, para retirar un disco | 2,2 min |
| 2026-12-24, de 06:03 a 06:04 | nidavellir reiniciado | 1,8 min |
