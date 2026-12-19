# Tableauteur Libre: the code only. Its data (the resources, the history, the counts, the choices made in the page)
# goes in the /data volume: each instance downloads and builds its own copy of each resource, from the page's
# resource manager. The image ships no third-party data.
#
# The final stage has no RUN, so the images for arm64 and arm/v7 build without emulation. The folder /data, owned
# by the user the server runs as, is made in a stage that runs on the build machine.

FROM --platform=$BUILDPLATFORM alpine:3 AS folders
RUN mkdir -p /out/data

FROM python:3.14-alpine
LABEL org.opencontainers.image.title="Tableauteur Libre" \
      org.opencontainers.image.description="Un mot français sous plusieurs angles, à partir de données libres installées sur votre machine." \
      org.opencontainers.image.licenses="AGPL-3.0-or-later" \
      org.opencontainers.image.source="https://github.com/AnkhSquirrel/tableauteur-libre"
COPY --from=folders --chown=1000:1000 /out/ /
WORKDIR /app
COPY LICENSE server.py ./
COPY tableauteur_libre ./tableauteur_libre
COPY web ./web
ENV TABLEAUTEUR_LIBRE_HOST=0.0.0.0 \
    TABLEAUTEUR_LIBRE_PORT=8000 \
    TABLEAUTEUR_LIBRE_DATA=/data \
    PYTHONDONTWRITEBYTECODE=1
USER 1000:1000
VOLUME /data
EXPOSE 8000
# Like Ctrl+C: as process 1, Python ignores the usual SIGTERM, and Docker would wait 10 s, then kill it. A job stopped
# either way shows as interrupted, and resumes on request.
STOPSIGNAL SIGINT
# The page, asked from inside the container: 127.0.0.1 always passes the Host check. No proxy, whatever the
# environment says. A long timeout: a small board can be busy building a resource.
HEALTHCHECK --interval=60s --timeout=10s --start-period=20s \
    CMD ["python3", "-c", "import os, urllib.request as r; r.build_opener(r.ProxyHandler({})).open('http://127.0.0.1:' + os.environ['TABLEAUTEUR_LIBRE_PORT'] + '/', timeout=8)"]
CMD ["python3", "-m", "tableauteur_libre", "--no-browser"]
