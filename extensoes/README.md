# Extensões desta instância

Pasta montada, só leitura, em `/opt/ia-extensoes` (no `PYTHONPATH`) do portal, dos workers, do beat e do
bootstrap. Ponha aqui (ou aponte `EXTENSOES_DIR` no `.env` para outra pasta) os pacotes das extensões de domínio
e ligue cada uma pelo nome em `EXTENSOES` (ADR 023/024, `docs/deploy.md`). Nada aqui é versionado além deste
arquivo: as extensões vivem nos seus próprios repositórios.
