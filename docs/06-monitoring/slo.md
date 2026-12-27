# SLI y SLO de Hive

* **Estado:** review
* **Fecha:** 2026-12-26
* **Decisores:** Jeremi Alcala
* **Fase AI-DLC:** 06-monitoring
* **Versión:** 1.2.0
* **Requisitos:** HIG-140 (Gate 5); reglas en `deploy/prometheus/rules/hive-slo.yml` de Yggdrasil

Qué se promete de Hive, cómo se mide y qué pasa cuando no se cumple.

## Qué se mide y por qué así

**Decisión de Jeremi del 2026-11-20:** los SLI salen de **sondas desde fuera**, y el objetivo de disponibilidad es
el **99,5 % en 30 días**.

- **Hive no expone métricas propias.** Las trazas sí cuentan cada petición, pero en los 7 días anteriores a la
  decisión Saga registró 60: 43 del gateway y 17 del webhook. Con ese tráfico, un SLO por peticiones es ruido: un
  solo error son 2 puntos.
- **La sonda da una muestra cada 15 s** por el mismo camino que los clientes y Meta: Cloudflare, el túnel y
  nidavellir. Mide si Hive se alcanza desde fuera, no si cada ruta funciona. Una ruta rota con `/health` sano no la
  detecta el SLO; la detectan las alertas de [eventos de seguridad](eventos-de-seguridad.md) (`HiveDependenciaFallando`)
  y el vigía.

```mermaid
sequenceDiagram
    participant B as Huginn y Muninn (midgard)
    participant CF as Cloudflare
    participant H as hive-api / hive-webhook (nidavellir)
    participant P as Mimir
    participant A as Gjallarhorn y Nornas
    loop cada 15 s
        P->>B: /probe?module=https_hive_salud
        B->>CF: GET https://hive-api.higerotech.com/health
        CF->>H: túnel
        H-->>B: 200 {"status":"ok"}
        B-->>P: probe_success, probe_duration_seconds
    end
    P->>P: hive:sonda_ok, sin los fallos de la conexión de midgard
    P->>P: error en 5 min, 30 min, 1 h y 6 h, y disponibilidad de 30 días
    P-->>A: HiveSLOQuemaRapida / HiveSLOQuemaLenta
```

*Comportamiento, fase 06: de la sonda al aviso.*

## Los SLO

| Componente | SLI | SLO (30 días) | Presupuesto |
|---|---|---|---|
| `hive-api` (gestión, `/oauth/token`) | Sondas a `/health` con 200 y `{"status":"ok"}` | 99,5 % | 3 h 36 min |
| `hive-webhook` (avisos de Meta) | Lo mismo | 99,5 % | 3 h 36 min |
| Los dos | De las sondas buenas, las que responden en menos de 1 s | 99 % | — |

- **La sonda exige el cuerpo de Hive,** no solo el 200: así no cuenta como buena una página que sirva Cloudflare en
  su lugar.
- **Cuando midgard no tiene ruta** (`hogar:ruta_up == 0`), las sondas no miden a Hive, y ese rato no cuenta ni a favor
  ni en contra. De eso ya avisa `HogarSinRuta`.
- **Tampoco cuenta la sonda que no salió de la casa** (HIG-325; [más abajo](#qué-fallos-no-son-de-hive)).
- **Con midgard apagado no hay sondas,** y ese rato no cuenta solo: [se suma a mano](#con-midgard-apagado).
- **El de latencia es una propuesta** que confirma Jeremi al aprobar este documento.

**De dónde salen los números,** medidos el 2026-11-20 por el mismo camino, con la sonda que ya tenía Zitadel:

| Medida | Valor |
|---|---|
| Disponibilidad, 7 días | 99,87 % |
| Disponibilidad, 30 días (incluye el apagón del 2026-10-30 y la mudanza a nidavellir) | 99,37 % |
| Sondas buenas en menos de 1 s, 30 días | 99,34 % |
| `/health` de Hive desde midgard (15 peticiones por componente) | 0,30 s de mediana, 0,45 s como máximo |

El 99,5 % lo cumple el estado actual; el mes pasado no lo cumplió, por la mudanza y el apagón. Para un solo host
con dos WAN es un objetivo razonable. Mimir guarda 30 días, así que mientras no los tenga, las cifras de 30 días
cuentan lo que haya desde el despliegue de las sondas.

## Qué fallos no son de Hive

Las sondas salen de midgard por las WAN de la casa. El [2026-12-02](incidentes/2026-12-02-wan1-caida.md) perdían
conexiones sin que la ruta cayera, y el SLO le cargó a Hive más de dos horas que en su mayoría no eran suyas. Un fallo
se descarta si cumple **las dos** condiciones:

1. **La sonda no llegó a conectar** (`probe_http_duration_seconds{phase="connect"}` a 0). Cuando falla Hive, su túnel o
   nidavellir, Cloudflare contesta con un 502 o un 530: hay conexión.
2. **En el último minuto falló otra conexión de la casa:** alguna de las 7 sondas TLS a destinos ajenos. Sin esta
   condición, un certificado caducado de Hive no contaría, porque la fase `connect` también vale 0 si falla el TLS.

Medido sobre el historial de Mimir, del 2026-11-27 al 2026-12-26:

| `hive-api` | Fallos que contaban | Con el criterio nuevo |
|---|---|---|
| 2026-12-02, wan1 caída | 717 | 6 |
| 2026-12-25, túnel intermitente | 208 | 208 |
| Los 30 días | 1534 (99,11 %) | 751 (99,56 %) |

- **Comparar solo con `www.gstatic.com` no bastaba:** de los 844 fallos sin conexión, solo 490 coincidían con uno
  suyo en 20 s.
- **Los fallos sin conexión y sin otro fallo en la casa siguen contando:** 61 en 30 días, 15 min de presupuesto. No se
  sabe de quién son.
- **Lo que no se mide se avisa.** `HiveSLOSondaCiega` salta si más de la mitad de las sondas de una hora no salieron de
  la casa: una caída de Hive en ese rato no se vería. En la peor hora del 2-dic fue el 29 %.
- **Lo ya grabado no se recalcula:** el 2-dic sale de la ventana de 30 días el 2027-01-01.

### Con midgard apagado

No hay sondas, y el SLO no cuenta ese rato ni a favor ni en contra. El
[2026-11-26](incidentes/2026-11-26-cortes-de-luz.md), Hive estuvo caído unas 7 h 14 min y contaron 4 h 29 min. La regla:

- **Lo que diga el registro del incidente manda sobre la cifra de Mimir.** Si Hive también estuvo caído, los minutos sin
  sondas se suman a mano al presupuesto gastado, con la hora de caída y de vuelta de nidavellir.
- **No se cuenta solo** porque midgard apagado no implica Hive caído, y la regla no puede distinguirlo.
- **Lo que lo arreglaría es una sonda fuera de la casa.** Se hace cuando llegue el primer cliente externo, o antes si
  vuelve a perderse así más de una hora en 30 días.

## Alertas del SLO

De ventana doble, como recomienda el capítulo 5 del *SRE workbook*: la ventana larga dice que el gasto es real, y
la corta, que sigue pasando.

| Alerta | Cuándo | Severidad |
|---|---|---|
| `HiveSLOQuemaRapida` | Más del 7,2 % de las sondas fallan en 1 h y en 5 min: a ese ritmo el presupuesto dura dos días. Una caída total avisa en unos 6 min | critical |
| `HiveSLOQuemaLenta` | Más del 3 % en 6 h y en 30 min: un fallo intermitente | warning |
| `HiveSLOPresupuestoAgotado` | La disponibilidad de 30 días baja del 99,5 % | warning |
| `HiveLatenciaFueraDeSLO` | Menos del 99 % de las sondas buenas en menos de 1 s, en 30 días | warning |
| `HiveSLOSinSondas` | Falta alguna de las dos sondas: sin ellas, el SLO parecería perfecto | warning |
| `HiveSLOSondaCiega` | Más de la mitad de las sondas de una hora no salieron de la casa | warning |

Las pruebas de promtool (`deploy/prometheus/tests/hive-slo.test.yml` de Yggdrasil) cubren cada una. Comprueban
también que no gastan presupuesto los fallos de la conexión de midgard, y que una caída no cuenta como lentitud. El tablero
«Hive · SLO» de Odín enseña la disponibilidad, el presupuesto que queda, la latencia y las ventanas de la quema.

## Política del presupuesto

- **Con presupuesto,** las releases salen como siempre ([releases](../05-deployment/releases.md)).
- **Agotado** (`HiveSLOPresupuestoAgotado`): solo salen releases que corrigen fiabilidad o seguridad, hasta que
  vuelva a haber presupuesto. Cada caída que lo gastó tiene su postmortem ([runbook](runbook-incidentes.md#5-postmortem)).
- **Un incidente de seguridad no se para por el presupuesto:** contener va antes que la disponibilidad.
- **Un despliegue o un reinicio planificado gasta presupuesto** como cualquier caída: un despliegue tarda unos 95 s
  ([runbook de despliegue](../05-deployment/runbook-despliegue-y-rollback.md)), menos del 1 % del presupuesto.

## Cuándo se revisa

- Llega el primer cliente externo: se monta la sonda desde fuera de la casa y, con tráfico real, se añaden SLI por petición (errores 5xx y latencia de
  `/oauth/token` y del webhook), y se revisa el objetivo con él.
- Tres meses seguidos muy por encima del objetivo: se sube, o se gasta en cambios con más riesgo.
- El objetivo se incumple dos meses seguidos por la infraestructura (host, WAN): se decide entre bajarlo o invertir
  en redundancia.
