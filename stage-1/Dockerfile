# Dark Factory final service image. Organizer ruling (2026-12-04): the
# container BUILD must also run with no network — every dependency is
# vendored in this bundle, so the build is COPY-only (no pip, no apt).
# Build with: docker build --network none -t dark-factory-service .
#
# Reproducible build (Opus post-rehearsal review 2026-12-10): the base
# image is pinned by digest and SOURCE_DATE_EPOCH is fixed, so two
# builds from the same bundle produce the same image digest. Use
# scripts/build_reproducible.sh (normalizes context mtimes and builds
# with rewrite-timestamp) and verify with scripts/offline_smoke.sh.
FROM python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016
ARG SOURCE_DATE_EPOCH=1767225600
ENV SOURCE_DATE_EPOCH=${SOURCE_DATE_EPOCH}
WORKDIR /app
COPY --chown=10001:10001 service/ ./service/
COPY --chown=10001:10001 manifest.json ./
# SERVICE_PORT is the image default only: a runtime-injected PORT
# (Knative/Cloud Run contract) overrides it in app.py and in the
# HEALTHCHECK below, which resolve the port in the same order.
ENV SERVICE_HOST=0.0.0.0 SERVICE_PORT=18765
EXPOSE 18765
USER 10001:10001
HEALTHCHECK --interval=5s --timeout=3s --retries=3 \
    CMD ["python3", "-c", "import os,urllib.request; urllib.request.urlopen('http://127.0.0.1:'+(os.environ.get('PORT') or os.environ.get('SERVICE_PORT','18765'))+'/health', timeout=2)"]
CMD ["python3", "service/app.py"]
