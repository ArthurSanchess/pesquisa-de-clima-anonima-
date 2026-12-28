# Decisões

## 1. Como resolvi e por quê

O objetivo era criar uma pesquisa de clima para 300 funcionários com três regras: **uma resposta por pessoa**, **anonimato (inclusive contra a TI)** e **resultados por setor para o RH**.

### Stack
- **Backend:** Python + FastAPI (API leve e rápida).
- **Banco:** SQLite (`empresa.db`, já com os 300 funcionários).
- **Frontend:** HTML, CSS e JavaScript puro (sem bibliotecas externas).

### Banco de dados e anonimato
- Em vez de usar uma coluna `ja_respondeu` na mesma tabela das respostas, separei em duas tabelas sem vínculo:
  - `participacoes (matricula)`: guarda apenas quem já respondeu.
  - `respostas (id, setor, dados)`: guarda o setor e as respostas sem a matrícula.
- A tabela `respostas` usa `UUID` aleatório e `WITHOUT ROWID`, evitando numeração sequencial por ordem de chegada.
- As duas gravações ocorrem na mesma transação (`registrar()`): ou entram as duas, ou nenhuma.

### Setor vindo do cadastro (`q1` oculta)
- O setor já existe na tabela `funcionarios`.
- O sistema busca o setor pela matrícula no backend e oculta a pergunta `q1` no formulário, evitando erro de preenchimento ou distorção nos dados do RH.

### Segurança e privacidade adicionadas
- **Código por e-mail (`POST /api/codigo`):** impede que colegas respondam uns pelos outros sabendo apenas a matrícula.
- **Login do RH (`POST /api/rh/login`):** protege `/rh` e `/api/resultados` com senha (`RH_SENHA`).
- **Limiar mínimo (`MIN_RESPOSTAS_SETOR = 5`):** oculta resultados e comentários de setores com menos de 5 respostas.

---

## 2. O que ficou de fora ou eu faria diferente

- **Anonimato contra a TI:** quem controla o servidor ainda pode registrar requisições, alterar o código ou comparar o banco antes e depois de um envio. Em produção, seria necessário desacoplar a autenticação do envio (ex.: assinatura cega ou serviço separado).
- **Dedução por subtração:** mesmo ocultando setores com menos de 5 respostas, ainda é possível estimar valores subtraindo os setores visíveis do total geral.

---

## 3. Como usei a IA

- Definir a stack e tirar dúvidas sobre SQLite (`PRIMARY KEY`, `WITHOUT ROWID`, transações).
- Implementar o frontend (`index.html` e `rh.html`) com a identidade visual da CEDISA.
- Revisar brechas de segurança/anonimato, escrever os testes (`tests/test_app.py`) e estruturar a documentação.
