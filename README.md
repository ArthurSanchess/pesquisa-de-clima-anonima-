# Pesquisa de Clima Anônima

## O que é
Uma aplicação web em FastAPI + SQLite para aplicar uma pesquisa de clima anônima com bloqueio de respostas duplicadas por matrícula e painel de resultados consolidados (geral e por setor) para o RH.

## Como rodar

1. **Instalar as dependências** (dentro da pasta `desafio_cedisa`):
   ```bash
   pip install -r requirements.txt
   ```
2. **Iniciar o servidor**:
   ```bash
   uvicorn app.main:app --reload
   ```
3. **Usar a aplicação**:
   - Responder à pesquisa: abra `http://127.0.0.1:8000/` no navegador, informe uma matrícula válida, clique em **Enviar código** (em ambiente local sem SMTP, o código de 6 dígitos aparece no terminal do servidor), preencha o código e envie o formulário.
   - Ver resultados do RH: abra `http://127.0.0.1:8000/rh` no navegador, informe a senha do RH (padrão local: `cedisa123`, configurável via `RH_SENHA`) e filtre por setor ou visualize o resultado geral.

## O que esperar ver
- Na página inicial (`/`), o formulário exibe o campo de matrícula e as perguntas do questionário (sem a pergunta de setor, pois ele é obtido pelo cadastro). Ao enviar, aparece a confirmação de registro; se tentar enviar novamente com a mesma matrícula, aparece um erro informando que você já respondeu.
- Na página do RH (`/rh`), aparecem o total de respostas e o resumo por pergunta (média e distribuição nas escalas, contagem nas opções de escolha e lista de comentários), podendo alternar entre **Geral** e qualquer setor.

## Onde está o arquivo de dados a ser inspecionado
- `desafio_cedisa/empresa.db` (banco SQLite contendo as tabelas `funcionarios`, `participacoes`, `respostas` e `codigos`).
