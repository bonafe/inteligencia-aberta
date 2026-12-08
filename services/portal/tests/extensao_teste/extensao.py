"""Manifesto da extensão de teste: um vocabulário (`tst:`) e dois tipos com piso, sem modelos nem rotas."""
from apps.extensoes.contrato import Entrada, Extensao, TipoDado, Vocabulario

EXTENSAO = Extensao(
    nome="teste",
    rotulo="Teste",
    versao="1",
    entradas=(Entrada("teste.entrada", "Entrada de teste", "tests.extensao_teste.entrada.receber",
                      entregar="tests.extensao_teste.entrada.entregar"),),
    vocabulario=Vocabulario(prefixo="tst", uri="https://w3id.org/inteligencia-aberta/teste/v1#"),
    tipos=(
        TipoDado("tst:Registro", "Registro de teste", piso="restrito", predicados=("tst:data", "tst:valor")),
        TipoDado("tst:Lugar", "Lugar de teste", piso="interno", predicados=("tst:nome",)),
    ),
)
