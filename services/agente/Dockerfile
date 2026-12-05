# O agente: cliente do Docker (com compose e buildx) e Python só com a biblioteca padrão.
FROM docker:29-cli
RUN apk add --no-cache python3
WORKDIR /agente
COPY agente ./agente
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
EXPOSE 8010
CMD ["python3", "-m", "agente"]
