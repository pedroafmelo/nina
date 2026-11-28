# Serve só a página estática; o Railway passa a porta em $PORT.
FROM caddy:2-alpine
COPY index.html /srv/index.html
CMD caddy file-server --root /srv --listen :${PORT:-8080}
