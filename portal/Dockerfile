# The image of hive-portal, the BFF of Hive's PWA (HIG-93): ghcr.io/jeremialcala/hive-portal. Built from the root of
# the monorepo, where `shared/` is:
#
#   docker build -f portal/Dockerfile .
#
# What goes into the context is said by portal/Dockerfile.dockerignore, which BuildKit uses instead of the root's.
# The base goes by digest, like the engine's: a tag moves, and the same line would give another image another day.
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
LABEL authors="Jeremi"

# The image lags behind Debian: on 2026-11-16 even its newest build still had zlib1g with two HIGH already fixed in
# trixie-security (CVE-2026-76844, CVE-2026-85091). What Debian has fixed comes in at build time.
RUN apt-get update \
 && apt-get upgrade -y --no-install-recommends \
 && rm -rf /var/lib/apt/lists/*

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

# Only what runs, from the lock and with hashes, and only wheels: nothing is resolved again, nor compiled. Then pip
# goes, in the same layer: nothing runs it once the image is built, and the base's had six CVEs on 2026-12-09
# (HIG-255). The base's own copy for ensurepip goes too.
COPY portal/requirements.lock /tmp/requirements.lock
RUN pip install --no-cache-dir --require-hashes --only-binary=:all: -r /tmp/requirements.lock \
 && pip uninstall --yes pip \
 && rm -rf /usr/local/lib/python3*/ensurepip/_bundled \
 && rm /tmp/requirements.lock

WORKDIR /usr/src/app

COPY portal/src/ ./src/
COPY shared/ ./shared/

# Without privileges, with the code read-only (root's). It writes nothing: the sessions are in Bifröst.
#
# Then what the base brings and nothing runs goes, as in the gateway's image, which says what and why (HIG-265).
RUN useradd --system --uid 10001 --no-create-home appuser \
 && dpkg --purge --force-remove-essential --force-remove-protected --force-depends \
      apt libapt-pkg7.0 sqv debconf adduser init-system-helpers perl-base \
      util-linux mount login bsdutils libmount1 libblkid1 libsmartcols1 liblastlog2-2 libuuid1 \
      libsystemd0 libudev1 libsqlite3-0 \
      bash libreadline8t64 readline-common libncursesw6 libtinfo6 ncurses-bin ncurses-base \
      dpkg
USER appuser

EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=3)"]

# One worker: the portal's DPoP key lives in its memory, and so would a second one's (ADR-0033). Without uvicorn's
# access log, as the gateway: the line of /auth/callback would carry the code of the login in its query.
CMD ["uvicorn", "--factory", "src.app:create_app", "--host", "0.0.0.0", "--port", "8080", "--workers", "1", \
     "--proxy-headers", "--forwarded-allow-ips", "*", "--no-access-log"]
