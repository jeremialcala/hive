# Incidente 2026-12-21: apagón de 47 min con UPS

* **Estado:** review
* **Fecha:** 2026-12-26
* **Decisores:** Jeremi Alcala
* **Fase AI-DLC:** 06-monitoring
* **Versión:** 1.0.0
* **Severidad:** SEV1: Hive caído del todo
* **Detectado:** 23:38 UTC del 21, por `CorrienteCaida`. **Contenido:** 00:02 del 22, con nidavellir apagado en orden.
  **Recuperado:** 00:39
* **Impacto:** Hive caído 36 min. El SLO contó 32,5 min, el 15 % del presupuesto. No había clientes externos
* **Requisitos:** HIG-324

## Cronología

Horas UTC, del journal de los dos hosts y de HIG-263.

| Hora | Qué |
|---|---|
| 22:09 | Un corte de 5 min. El UPS lo cubre |
| 23:35 | Se va la luz. Los dos hosts lo detectan y siguen con el UPS: Hive responde |
| 23:40 | nidavellir registra que se apagaría. No lo hace: el detector está en modo observar |
| 00:02 | Se apaga nidavellir a mano, para alargar la batería. **Hive cae** |
| 00:21 | El UPS se agota y midgard cae en seco |
| 00:22 | Vuelve la luz y midgard arranca solo |
| 00:26 | midgard registra que despertaría a nidavellir. No lo hace, por el mismo modo |
| 00:38 | nidavellir arranca, encendido a mano |
| 00:39 | El túnel de Hive conecta. **Recuperado** |

## Causa

Un apagón más largo que la batería. El UPS duró unos 46 min: 27 con los dos hosts y 19 solo con midgard y la red.

La caída tiene dos partes: 20 min sin luz con nidavellir ya apagado, y 16 min con luz y nidavellir sin encender. La
segunda era evitable.

## Qué funcionó y qué no

**Funcionó:**
- **El UPS** mantuvo Hive en pie los primeros 27 min. El corte de las 22:09 no se notó.
- **La detección** fue correcta en los dos hosts, y el apagado de nidavellir, limpio.
- **Los arranques:** midgard volvió solo, y Hive también en cuanto nidavellir estuvo en marcha.

**No funcionó:**
- **Nadie despertó a nidavellir al volver la luz.** Es el mismo fallo del [26-nov](2026-11-26-cortes-de-luz.md).
- **Apagar nidavellir a los 5 min, como prevé el modo actuar, habría alargado la caída de Hive.** Habría empezado a las
  23:40 y, con el despertar de las 00:26, durado unos 48 min en vez de 36. A cambio, midgard quizá no se habría quedado
  sin batería. Con 46 min medidos, los 5 min pensados para una autonomía de 10 a 20 se quedan cortos.

## Acciones

| Acción | Fase a la que vuelve | Issue |
|---|---|---|
| Despertar a nidavellir al volver la luz | 05 | HIG-263 |
| Revisar a los cuántos minutos se apaga nidavellir, con la autonomía medida y contando lo que le cuesta a Hive | 02 y 05 | HIG-263 |
