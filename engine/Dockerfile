# La imagen del motor de respuestas (ADR-0023 y ADR-0024 del gateway: ghcr.io/jeremialcala/hive-engine). Se construye desde
# la raíz del monorepo, que es donde está `shared/`:
#
#   docker build -f engine/Dockerfile .
#
# Lo que entra en el contexto lo dice engine/Dockerfile.dockerignore, que BuildKit usa en lugar del .dockerignore
# de la raíz (ese deja fuera engine/, para la imagen del gateway).
#
# Una sola imagen para los seis workers (ADR-0008): cada contenedor dice cuál es, con su orden
# (`python -m src.workers.<worker>`). Sin NeMo ni annoy no se compila nada, así que basta una etapa, sobre la base
# delgada. Va por digest: un tag es móvil y la misma línea daría otra imagen otro día. Para renovarla:
#   docker buildx imagetools inspect python:3.12-slim --format '{{.Manifest.Digest}}'
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
LABEL authors="Jeremi"

# La imagen va por detrás de Debian: el 2026-11-16, incluso su versión más nueva traía un zlib1g con dos HIGH ya
# arreglados en trixie-security (CVE-2026-76844, CVE-2026-85091). Lo que Debian ya arregló entra al construir.
RUN apt-get update \
 && apt-get upgrade -y --no-install-recommends \
 && rm -rf /var/lib/apt/lists/*

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Solo lo de ejecución, del lock y con hashes: nada se vuelve a resolver al construir. Solo ruedas: si algún día
# una dependencia pide compilarse, la construcción falla aquí en vez de traer un compilador a la imagen. Después se
# va pip, en la misma capa: nada lo ejecuta una vez hecha la imagen, y el de la base tenía seis CVE el 2026-12-09
# (HIG-255). También la copia que guarda la base para ensurepip.
COPY engine/requirements.lock /tmp/requirements.lock
RUN pip install --no-cache-dir --require-hashes --only-binary=:all: -r /tmp/requirements.lock \
 && pip uninstall --yes pip \
 && rm -rf /usr/local/lib/python3*/ensurepip/_bundled \
 && rm /tmp/requirements.lock

WORKDIR /usr/src/app

# Solo el código: ni las pruebas ni los docs, que además el .dockerignore deja fuera del contexto.
COPY engine/src/ ./src/
# Y lo que comparte con el gateway, importable como `shared`.
COPY shared/ ./shared/

# Corre sin privilegios, con el código de solo lectura (de root). El worker solo escribe su marca de vida en /tmp.
#
# Después se va lo que trae la base y nada ejecuta una vez hecha la imagen (HIG-265): el gestor de paquetes (apt,
# dpkg, debconf y el perl que necesitan), util-linux y sus bibliotecas, las de systemd, bash con ncurses y readline,
# y sqlite. El 2026-12-22 tenían 14 de los 16 HIGH de la imagen, ninguno con arreglo en Debian. Python pierde
# _sqlite3, _curses y readline, que ni Hive ni sus dependencias importan (tests/unit/test_image_packages.py lo
# vigila en el código de Hive), y uuid funciona sin _uuid. /bin/sh se queda: es dash. Quedan glibc y libacl1
# (coreutils).
RUN useradd --system --uid 10001 --no-create-home appuser \
 && dpkg --purge --force-remove-essential --force-remove-protected --force-depends \
      apt libapt-pkg7.0 sqv debconf adduser init-system-helpers perl-base \
      util-linux mount login bsdutils libmount1 libblkid1 libsmartcols1 liblastlog2-2 libuuid1 \
      libsystemd0 libudev1 libsqlite3-0 \
      bash libreadline8t64 readline-common libncursesw6 libtinfo6 ncurses-bin ncurses-base \
      dpkg
USER appuser

# El clasificador, si el contenedor no dice otro worker.
CMD ["python", "-m", "src.workers.classifier"]
