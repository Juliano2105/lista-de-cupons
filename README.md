# Lista diária de cupons do Mercado Livre

Precisa só do Python 3.10 ou mais novo. Não há nada para instalar além dele.

1. Abra o terminal nesta pasta.
2. Rode `python buscar_cupons.py` (no Mac, `python3 buscar_cupons.py`).
3. Abra `listas/painel.html` no navegador: cada cupom tem botão para copiar o código e o texto do post.
   Também ficam na pasta o `.md` do dia (lista e textos) e o `.csv`, que abre no Excel.

## Links de afiliado

Em `config.json`, preencha `link_padrao` ou um link por código:

    {"link_padrao": "https://...", "links": {"MELI12": "https://..."}}

## Como ler a lista

- **2 fontes**: dois sites publicaram o cupom. Não significa que ele foi testado.
- **1 fonte**: confira antes de divulgar.
- **conferir: fontes divergem**: as regras não batem, então o texto não é gerado.

## Limites

- Não testa cupons no carrinho, não faz login e não publica nada.
- Se um site mudar de formato ou não autorizar leitura automática, ele aparece em "Fontes sem resultado".
- Para mudar as fontes, edite `FONTES` no começo de `cupons_base.py`.
- Para rodar os testes: `python test_buscar_cupons.py`.

## Busca automática no GitHub

O arquivo `.github/workflows/lista-diaria.yml` roda a busca todo dia perto das 8h43 (Brasília) e guarda o resultado na pasta `listas`, incluindo o `painel.html`.
Para rodar na hora: aba **Actions** > **Lista diária de cupons** > **Run workflow**.
Se nenhuma fonte responder, a execução aparece com erro e nenhuma lista é gravada.
