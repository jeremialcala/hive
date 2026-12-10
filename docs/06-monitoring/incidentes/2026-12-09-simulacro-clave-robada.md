# Incidente 2026-12-09: simulacro de clave robada

* **Estado:** review
* **Fecha:** 2026-12-09
* **Decisores:** Jeremi Alcala
* **Fase AI-DLC:** 06-monitoring
* **Versión:** 1.0.0
* **Severidad:** SEV1 (simulado): la clave robada la usó otro
* **Detectado:** 02:04:44 UTC, por el aviso del cliente (simulado). **Contenido:** 02:04:54. **Recuperado:** 02:15:47
* **Impacto:** ninguno real. El cliente se creó para el simulacro y se borró al final. El operador, el bot de
  prueba y el resto de producción no se tocaron
* **Requisitos:** HIG-140, punto 5 ([runbook de incidentes](../runbook-incidentes.md#el-simulacro)); Gate 5

El simulacro ensaya el [escenario A](../runbook-incidentes.md#a-la-clave-de-firma-de-un-cliente-robada) del runbook,
la clave de firma de un cliente robada, en producción y de punta a punta: del robo a la baja del cliente.

## Cómo se hizo

**Las decisiones de Jeremi,** antes de empezar:
- **Un cliente nuevo para el simulacro** (`459f2f76`, `simulacro-clave-robada-20261209`). El bot de prueba es del
  cliente operador, y quitarle las claves a ese cliente dejaría al operador sin la API con la que se recupera.
- **No rotar la clave de firma del gateway** (paso 2 del escenario A en un SEV1). Se mide la ventana en la que el
  token robado sigue valiendo. La rotación se ensaya con el escenario E.
- **Borrar el cliente al final,** que ensaya también la baja.

**Quién hizo cada papel:**

| Papel | Dónde | Cómo |
|---|---|---|
| Operador | nidavellir | Un script por stdin en la imagen `hive-gateway:v0.22.0`, con la clave del operador montada de solo lectura para cada ejecución. No escribe nada en el servidor |
| Cliente y atacante | El PC de Jeremi | `ops.client` en la misma imagen, por `https://hive-api.higerotech.com`, como un cliente externo |

Las claves:
- **K1** es la del cliente, la que se roba;
- **K2**, la que el atacante añade con K1;
- **K3**, la nueva del cliente;
- **K5 y K6** son las de la segunda prueba (abajo).

Las claves privadas y los tokens se guardaron en ficheros de solo el dueño, nunca en pantalla, y se borraron al
terminar.

## Cronología

Horas UTC. Las del operador, de Loki y de Alertmanager son del servidor. Las del PC iban unos 2 s por detrás y están
corregidas.

| Hora | Qué |
|---|---|
| 02:03:55 | El operador da de alta el cliente con K1 |
| 02:04:11 | El cliente pide un token con K1 y lee `GET /keys`: opera |
| 02:04:25 | **Robo.** El atacante pide un token con su copia de K1 y lee `GET /keys` (200) |
| 02:04:30 | El atacante añade K2 con `POST /keys` (200). Queda un `WARNING` con el `kid` de K2, y en la auditoría del cliente, `add_my_key` hecho por K1 |
| 02:04:32 | El atacante pide un token con K2: tiene dos vías de entrada. **Ninguna alerta** |
| 02:04:44 | **Detectado:** el cliente avisa del robo. SEV1, registro abierto |
| 02:04:48 | El operador lista el cliente con `GET /clients`: K1 y K2. El cliente no reconoce ninguna |
| 02:04:54 | El operador quita K1 (02:04:51) y K2. **Contenido**, a los 10 s del aviso |
| 02:05:04 | El token que K2 emitió a las 02:04:32 sigue valiendo: `GET /keys` responde 200 |
| 02:05:06–02:05:28 | El atacante reintenta con K1 y K2: 10 rechazos (401 `invalid_client`) |
| 02:05:30 | A partir del décimo fallo, el gateway frena al origen (429) |
| 02:06:05 | El contador de seguridad cuenta 10 `token_rechazado` y 2 `token_frenado` |
| 02:06:37 | Disparan `HiveTokenRechazosRepetidos` y `HiveTokenFrenado`. Llegan por ntfy al móvil de Jeremi |
| 02:08:07 | El operador registra K3 para el cliente |
| 02:08:10 | El cliente pide un token con K3: 429. Sale por la misma IP que el atacante, y el freno es por origen |
| 02:14:12 | Última respuesta 200 del token robado, que K1 emitió a las 02:04:23. A las 02:14:34, 401: caducó. Siguió valiendo unos 9 min 30 s después de contener |
| 02:15:47 | El freno sale de su ventana de 10 min. El cliente opera con K3. **Recuperado** |
| 02:16:20–02:16:39 | **Segunda prueba:** persistencia tras contener (abajo) |
| 02:16:56 | El operador da de baja el cliente. K3 y K6 ya no consiguen tokens, y el token vivo de K6 recibe 404 |
| 02:17:05 | Producción vuelve a tener un solo cliente, el operador, con sus claves intactas |

### La segunda prueba: persistencia tras contener

Al medir la ventana se vio que el token robado seguía leyendo las claves del cliente, también la K3 nueva. Por eso
se probó si ese token servía también para escribir:

1. **02:16:20** El operador registra K5, que hace de clave robada, y el atacante pide un token con ella.
2. **02:16:25** El operador quita K5. Un token nuevo con K5 ya se rechaza (401).
3. **02:16:32** Con el token de K5, todavía vivo, el atacante registra **K6** con `POST /keys`: 200.
4. **02:16:35** K6 emite tokens nuevos. El atacante vuelve a tener acceso, y ya sin fecha de caducidad.

## Causa

Es un simulacro: la clave se robó a propósito. Lo que importa es qué dejó pasar el proceso.

- **Un token sobrevive a su clave.** La API valida los tokens sin consultar la base (ADR-0025), así que un token
  vale 10 minutos aunque se quite la clave que lo emitió (hueco 1 del runbook). Medido: unos 9 min 30 s tras contener.
- **Con ese token se pueden añadir claves.** `POST /keys` comprueba que el token es válido y que la clave nueva
  firma su prueba, pero no que la clave que emitió el token siga registrada. Cada token sirve para añadir una clave.
  Por eso el paso 1 del escenario A no contiene a un atacante que reacciona dentro de la ventana.

## Qué funcionó y qué no

**Funcionó:**
- **La contención** fue rápida: 10 s desde el aviso, con `GET /clients` y dos `DELETE`.
- **Los rechazos y el freno** son inmediatos: 401 en cuanto se quita la clave, y 429 al décimo fallo de un origen.
- **La cadena de avisos:** contador, Mimir, Gjallarhorn, Nornas y ntfy, unos 70 s después del décimo rechazo.
- **La evidencia** está en Loki con las consultas del runbook: el alta de K2 con su `kid`, las bajas y los rechazos.
- **La auditoría del cliente** (`GET /audit`) registra el alta de K2 y quién la hizo: la clave K1.
- **La baja del cliente** corta todo, también los tokens vivos (404).

**No funcionó:**
- **La contención no aguanta** si el atacante reacciona en los 10 min siguientes: vuelve a entrar con una clave suya
  (la segunda prueba). Es lo más grave del simulacro.
- **El robo es silencioso.** Usar la clave robada y añadir otra no dispara ninguna alerta. Las alertas llegaron
  después de contener, y solo porque el atacante siguió intentándolo. Sin el aviso del cliente, nada lo habría
  detectado.
- **Los logs no bastan para reconstruirlo:**
  - la baja de una clave no dice qué `kid` se quitó;
  - los rechazos de `/oauth/token` no dicen de qué cliente son, y el runbook decide el escenario A con eso;
  - el alta del cliente y el uso correcto de una clave son `INFO`, y no llegan a producción;
  - la consulta `Audit:` del runbook no devolvió nada de lo que hizo el operador;
  - la entrada de auditoría del alta de K2 dice quién la añadió, pero no qué clave.
- **El freno por origen alcanza al cliente legítimo** si comparte IP con el atacante: una oficina o un NAT. Tuvo que
  esperar casi 8 min para operar con K3.

## Acciones

| Acción | Fase a la que vuelve | Issue |
|---|---|---|
| Un token cuya clave ya se quitó no puede añadir ni quitar claves (`POST /keys`, `DELETE /keys/{kid}`), con su prueba de regresión | 03 y 04 | HIG-258 |
| Una alerta cuando un cliente añade una clave, con su evento en el contador y su prueba de promtool | 06 | HIG-259 |
| Los logs y la auditoría de las claves dicen qué clave y qué cliente, con la prueba de contrato del contador | 03 | HIG-260 |
| El runbook: volver a mirar las claves durante los 10 min siguientes a contener, la espera del freno al recuperar y dónde está la evidencia de verdad | 06 | Hecho en este cambio |
| La lista de revocados (hueco 1), ya pendiente: ahora con la ventana medida | 02 | [Feedback loop](../feedback-loop.md#de-este-runbook) |
