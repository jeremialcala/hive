# Incidente 2026-12-25: el túnel se corta con cada atasco de wan1

* **Estado:** review
* **Fecha:** 2026-12-26
* **Decisores:** Jeremi Alcala
* **Fase AI-DLC:** 06-monitoring
* **Versión:** 1.0.0
* **Severidad:** SEV2: Hive degradado, con cortes intermitentes
* **Detectado:** 09:37 UTC, por `HiveSLOQuemaRapida`. Los primeros fallos son de las 03:03. **Contenido:** no.
  **Recuperado:** 13:13, sin intervenir
* **Impacto:** 53 min perdidos el 25 y 4 el 26, el 26 % del presupuesto. No había clientes externos
* **Requisitos:** HIG-324

**Sigue abierto:** la causa no está arreglada. El 26 volvió a pasar entre las 12:30 y las 12:57.

## Cronología

Horas UTC, de Mimir, del log de `hive-tunel` y del balanceador de midgard.

| Hora | Qué |
|---|---|
| 03:03–04:17 | Tres fallos sueltos de 1 a 4 min. wan1 lleva desde las 02 h con atascos |
| 09:28–09:38 | 10 min con más de la mitad de las sondas fallando. El túnel corta 17 conexiones |
| 09:37 | Dispara `HiveSLOQuemaRapida` |
| 11:58–12:22 | Cortes a ratos. El balanceador saca y mete las dos WAN cada pocos minutos |
| 12:32–13:13 | Lo peor: 27 min perdidos de 41. Entre las 12 y las 13 h, wan1 se atasca 40 veces |
| 13:13 | Las sondas dejan de fallar solas |
| 26-dic, 12:30–12:57 | Se repite a menor escala: unos 4 min perdidos |

## Causa

1. **El adaptador de red de wan1 se atasca.** Va por USB en una tarjeta que da errores de protocolo, y en cada
   atasco wan1 pasa unos segundos sin transmitir (HIG-264). El 25-dic fueron 133 hasta las 14 h; el 24, 11. wan2
   tampoco estaba bien ese día, y a ratos salieron las dos del reparto.
2. **Un atasco de segundos tira el túnel entero.** `cloudflared` mantiene cuatro conexiones con Cloudflare, pero las
   cuatro salen de la casa por la misma VPN. Se pierden a la vez («timeout: no recent network activity») y tardan
   entre 10 y 40 s en volver.

| Medida del 25-dic | Valor |
|---|---|
| Cortes de conexión del túnel | 306, frente a unos 11 en un día normal |
| Minutos perdidos de `hive-api` | 52,9 |
| Minutos perdidos de `www.gstatic.com` desde midgard | 2,5 |

Al revés que el [2-dic](2026-12-02-wan1-caida.md), el destino ajeno respondía y el túnel se cortaba: esta vez sí era
el camino a Hive.

## Qué funcionó y qué no

**Funcionó:**
- El túnel se reconectó solo cada vez, y la casa no perdió internet.

**No funcionó:**
- **Las cuatro conexiones no dan redundancia:** comparten camino.
- **El aviso llegó 6 h y media después del primer fallo.** Hasta las 09:28 eran demasiado cortos para las
  ventanas del SLO.
- **Nada vigila los cortes del túnel,** que son la señal más directa.

## Acciones

| Acción | Fase a la que vuelve | Issue |
|---|---|---|
| Sacar wan1 del USB con una tarjeta de red PCIe | 05 | HIG-264, pendiente de la compra |
| Que un atasco corto de una WAN no tire Hive: otra réplica del túnel por otro camino, u otro protocolo | 02 y 05 | HIG-326 |
| Avisar de los cortes del túnel | 06 | HIG-326 |
