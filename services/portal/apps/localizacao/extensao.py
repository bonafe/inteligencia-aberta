"""Manifesto da Localização (ADR 022/025): recebe a trilha do Overland, calcula onde a pessoa parou e
cruza com os Gastos."""

from apps.extensoes.contrato import Entrada, Extensao, ItemMenu, TipoDado, Vocabulario

ENTRADA_OVERLAND = "localizacao.overland"

EXTENSAO = Extensao(
    nome="localizacao",
    rotulo="Localização",
    versao="1",
    requer_api=6,
    dependencias=("financeiro",),          # o cruzamento lê os movimentos dos Gastos
    vocabulario=Vocabulario(prefixo="loc", uri="https://w3id.org/inteligencia-aberta/loc/v1#"),
    urls="apps.localizacao.urls",
    prefixo_url="localizacao/",
    tipos=(
        # Onde a pessoa esteve revela casa, rotina, saúde e crença: sempre confidencial.
        TipoDado("loc:Lugar", "Lugar frequentado", piso="confidencial",
                 predicados=("loc:nome", "loc:lugarDoDescritor")),
    ),
    entradas=(
        Entrada(ENTRADA_OVERLAND, "Overland (localização do telefone)", "apps.localizacao.recebimento.receber"),
    ),
    menu=(ItemMenu("Localização", "localizacao:permanencias"),),
)
