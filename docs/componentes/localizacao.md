# Localização

Extensão `apps/localizacao` (ADR 022/025): recebe a trilha do [Overland](https://overland.p3k.app/) (iOS),
calcula onde a pessoa parou e cruza com os Gastos. **Ainda não testada com um aparelho real**: o protocolo
segue a documentação do Overland.

## Ligar o telefone

1. Em `/dispositivos/`, crie um token para a entrada "Overland". O endereço e o token aparecem **uma vez**.
2. No Overland, informe o endereço como URL do servidor, o token como *Access Token* e um *Device ID*.
3. O telefone precisa alcançar o portal (ver `docs/deploy.md`). Sem alcance, o app guarda a fila e envia depois.

Mantenha desligada a opção do iOS que aceita qualquer resposta 2xx: o IA responde `{"result": "ok"}` só
depois de gravar, e é isso que faz o app apagar o lote.

## O que é guardado

| O quê | Onde | Observação |
|---|---|---|
| Corpo bruto de cada envio | bucket `inteligencia-aberta-entrada` | fonte da verdade |
| `LoteRecebido`, `Ponto` | banco | projeção do bruto |
| `Permanencia` | banco | calculada ao abrir as telas |
| Nomes de lugares e "foi aqui" | alegações `loc:` | decisões da pessoa, sem artefato |

Viagens (`type: "trip"`) ficam só no corpo bruto. Registro inválido é contado em `ignorados`.

## Privacidade

Confidencial. As telas mostram a cada pessoa **só a própria trilha**, mesmo numa organização com vários
membros, e cada abertura grava `AuditLog`. Isso vale para as telas: banco, alegações e blobs são da
instância, e quem a administra tem acesso. Prefira usar sua organização pessoal. Nada de coordenada vai para
serviço externo, LLM ou diário de eventos.

## Permanências

Pontos a até 120 m do centro, por pelo menos 5 minutos; precisão pior que 100 m é descartada; silêncio de até
24 h entre pontos próximos conta como "continuou ali". Se o telefone ficou calado até você já estar longe, a
permanência termina antes da saída real.

## Onde gastei

`/localizacao/gastos/`. O lançamento tem **data, não hora**: são mostrados os lugares em que você ficou naquele
dia, e você escolhe. A escolha vale como sugestão nas próximas compras do mesmo estabelecimento. Compra pela
internet e fatura cuja data difere da data da compra não são detectadas. Compra parcelada aparece uma vez (na
primeira parcela).

## Comandos

```bash
manage.py reconstruir_localizacao
manage.py apagar_localizacao --usuario ana --organizacao <slug> --de 2026-01-01 --ate 2026-01-31 [--confirmar]
```

Apagar remove os lotes inteiros que tocam o período (pode ir um pouco além das datas). Os nomes de lugares
permanecem.
