# Pinned by digest: python:3.12-slim is a moving tag, and the same line builds a different image on a different day.
# To refresh it:  docker buildx imagetools inspect python:3.12-slim --format '{{.Manifest.Digest}}'
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
LABEL authors="Jeremi"

# The image lags behind Debian: on 2026-11-16 even its newest build still had zlib1g with two HIGH already fixed in
# trixie-security (CVE-2026-76844, CVE-2026-85091). What Debian has fixed comes in at build time.
RUN apt-get update \
 && apt-get upgrade -y --no-install-recommends \
 && rm -rf /var/lib/apt/lists/*

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /usr/src/app

# Runtime dependencies only, from the lock and with hash verification: nothing is re-resolved at build time.
# Then pip goes, in the same layer: nothing runs it once the image is built, and the one the base brings had six
# CVEs on 2026-12-09 (HIG-255). The base's own copy for ensurepip goes too.
COPY requirements.lock ./
RUN pip install --no-cache-dir --require-hashes -r requirements.lock \
 && pip uninstall --yes pip \
 && rm -rf /usr/local/lib/python3*/ensurepip/_bundled

# Only the application code. config.env and certs/ live outside src/, and .dockerignore keeps them out of the
# build context as a second barrier.
COPY src/ ./
# And what it shares with the response engine (ADR-0023), importable as `shared`.
COPY shared/ ./shared/

# The app runs unprivileged and can only write the per-event keys under certs/.
#
# Then what the base brings and nothing runs once the image is built goes (HIG-265): the package manager (apt,
# dpkg, debconf and the perl they need), util-linux and its libraries, systemd's, bash with ncurses and readline, and
# sqlite. On 2026-12-22 they had 14 of the image's 16 HIGH, none with a fix in Debian. Python loses _sqlite3,
# _curses and readline, which neither Hive nor its dependencies import (tests/unit/test_image_packages.py keeps it
# so in Hive's code), and uuid works without _uuid. /bin/sh stays: it is dash. Left: glibc and libacl1 (coreutils).
RUN useradd --system --uid 10001 --no-create-home app \
 && mkdir certs \
 && chown app certs \
 && dpkg --purge --force-remove-essential --force-remove-protected --force-depends \
      apt libapt-pkg7.0 sqv debconf adduser init-system-helpers perl-base \
      util-linux mount login bsdutils libmount1 libblkid1 libsmartcols1 liblastlog2-2 libuuid1 \
      libsystemd0 libudev1 libsqlite3-0 \
      bash libreadline8t64 readline-common libncursesw6 libtinfo6 ncurses-bin ncurses-base \
      dpkg
USER app

EXPOSE 5002
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
    CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:5002/health', timeout=3)"]

# The number of workers comes from WEB_CONCURRENCY (one by default). No access log: it writes the query string of
# every request, and the application already logs each one without it.
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "5002", "--no-access-log"]
