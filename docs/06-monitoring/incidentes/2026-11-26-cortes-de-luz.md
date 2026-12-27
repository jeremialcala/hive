# Incidente 2026-11-26: dos cortes de luz sin UPS

* **Estado:** review
* **Fecha:** 2026-12-26
* **Decisores:** Jeremi Alcala
* **Fase AI-DLC:** 06-monitoring
* **Versión:** 1.0.0
* **Severidad:** SEV1: Hive caído del todo
* **Detectado:** 17:47 UTC, por `HiveSLOQuemaRapida` y `ThorSinMetricas`. **Contenido:** no aplica.
  **Recuperado:** 00:40 UTC del 27
* **Impacto:** Hive caído unas 7 h 14 min, salvo unos minutos hacia las 22:15. El SLO contó 269 min, el 125 % del
  presupuesto de cada componente. No había clientes externos
* **Requisitos:** HIG-324

## Cronología

Horas UTC, de Mimir y del journal de los hosts.

| Hora | Qué |
|---|---|
| 17:26 | Se va la luz. midgard y nidavellir caen en seco |
| 17:42 | midgard vuelve. nidavellir, no. Las sondas empiezan a contar la caída |
| 17:47 | Disparan `ThorSinMetricas` de nidavellir y `HiveSLOQuemaRapida` |
| 22:14 | nidavellir arranca y Hive responde: 4 h 32 min después que midgard |
| 22:17 | Segundo corte: los dos hosts vuelven a caer |
| 00:39 | nidavellir arranca |
| 00:40 | El túnel de Hive registra sus conexiones. **Recuperado** |
| 00:48 | midgard vuelve a guardar métricas |

## Causa

- **Sin UPS,** cada corte apagaba los dos hosts en seco.
- **nidavellir no volvió con la luz.** midgard estaba en marcha a los 16 min, y nidavellir tardó 4 h 32 min más. Es
  más de la mitad de la caída. Los registros no dicen por qué no arrancó ni quién lo encendió: el journal de ese
  arranque se perdió en el segundo corte. Lo compatible con los datos es que su BIOS no lo encendiera sola.

## Qué funcionó y qué no

**Funcionó:**
- Las alertas dispararon a los pocos minutos de volver midgard.
- Hive arrancó solo en cuanto hubo host, las dos veces
  ([arranque tras un apagón](../../05-deployment/arranque-tras-apagon.md)).

**No funcionó:**
- **Nada encendió nidavellir,** y el aviso no bastó para acortar la caída.
- **El SLO contó de menos.** Con midgard apagado no hay sondas: de unas 7 h 14 min contó 4 h 29 min.
- **No se escribió este registro.** `HiveSLOPresupuestoAgotado` disparó ese día, y el postmortem llega un mes después,
  cuando las métricas de Mimir estaban a punto de caducar.

## Acciones

| Acción | Fase a la que vuelve | Issue |
|---|---|---|
| UPS para los dos hosts y la red. Habría cubierto el primer corte, de unos 16 min, pero no el segundo, de más de 2 h | 05 | Hecho el 2026-12-05 (ADR-0014 de Yggdrasil) |
| Encender nidavellir solo cuando vuelve la luz | 05 | HIG-263 (Wake-on-LAN, pendiente) y HIG-320 (desde la Raspberry Pi, cerrada; depende de la instalación física, HIG-312) |
| Que el SLO no pierda el tiempo en que midgard está apagado | 06 | Decidido: [se suma a mano](../slo.md#con-midgard-apagado) (HIG-325) |
| Que el presupuesto agotado abra el registro ese mismo día | 06 | Hecho con este registro: paso 5 del escenario F del [runbook](../runbook-incidentes.md#f-hive-caído-o-degradado) (HIG-324) |
