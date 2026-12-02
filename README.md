# Nutri+

Plataforma de acompanhamento nutricional desenvolvida como projeto de conclusão de curso, com backend FastAPI, frontend React e persistência em PostgreSQL.

## Funcionalidades

- **Administração:** gestão de usuários, bloqueio de contas e aprovação do cadastro de nutricionistas.
- **Autenticação:** JWT, renovação de sessão, controle de acesso por perfil e recuperação e alteração de senha.
- **Atendimento nutricional:** vínculo com pacientes, anamnese, histórico clínico, medidas, evolução e metas de peso.
- **Planos alimentares:** criação, edição, publicação, encerramento, histórico e exportação em PDF.
- **Agenda e comunicação:** gerenciamento de consultas e mensagens entre paciente e nutricionista na plataforma.
- **Portal do paciente:** acesso ao plano alimentar, evolução, preferências e mensagens.
- **WhatsApp via UazAPI:** conexão por QR Code, conversas, envio de texto e mídia e recebimento por webhook.

## Tecnologias e estrutura

| Camada | Tecnologias |
| --- | --- |
| Frontend | React 19, TypeScript, Vite e React Router |
| Backend | Python 3.14+, FastAPI e Pydantic |
| Banco de dados | PostgreSQL, SQLAlchemy assíncrono, psycopg e Alembic |
| Segurança | JWT, Argon2 e criptografia Fernet |
| Qualidade | pytest, Ruff e testes do frontend com Node.js e jsdom |

```text
backend/
  app/
    care/         # Atendimento, planos, consultas e comunicação
    users/        # Domínio, casos de uso, repositórios e rotas de usuários
    uazapi/       # Integração WhatsApp utilizada pela interface
    whatsapp/     # Piloto anterior da Meta e infraestrutura compartilhada
    security/     # Autenticação e controle de requisições
    cli/          # Comandos administrativos
  migrations/
  tests/
frontend/
  src/
    features/     # Funcionalidades por perfil
    components/   # Componentes compartilhados
    routes/       # Proteção de rotas
  tests/
```

## Requisitos

- Python 3.14 ou superior e uv.
- PostgreSQL disponível e um banco criado para a aplicação.
- Node.js 22 LTS com npm compatível.
- Servidor SMTP para os fluxos que enviam e-mails.

## Configuração

```bash
cd backend
cp .env.example .env
uv sync --dev
```

Configure `backend/.env` antes de iniciar:

- `DATABASE_URL`: conexão com o PostgreSQL.
- `JWT_SECRET`: segredo próprio com pelo menos 32 caracteres.
- `OUTBOX_ENCRYPTION_KEY`: chave Fernet para a fila de e-mails e tokens UazAPI.
- `SMTP_*`: servidor, remetente e autenticação de e-mail.
- `CORS_ORIGINS`: origens permitidas do frontend.
- `INVITATION_URL` e `PASSWORD_RESET_URL`: URLs de primeiro acesso e redefinição de senha.

Gere a chave uma vez e salve o resultado em `OUTBOX_ENCRYPTION_KEY`:

```bash
uv run python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Não versione credenciais nem o `.env`. Guarde uma cópia protegida da chave de criptografia.

Aplique as migrações e inicie a API:

```bash
uv run alembic upgrade head
uv run uvicorn app.main:app --reload --reload-dir app
```

Documentação: [Swagger](http://127.0.0.1:8000/docs). Disponibilidade: [health](http://127.0.0.1:8000/health).

Em outro terminal, execute o worker responsável pela fila de e-mails:

```bash
cd backend
uv run python -m app.care.email_worker
```

## Frontend

Em outro terminal:

```bash
cd frontend
cp .env.example .env
npm ci
npm run dev
```

Aplicação: [Nutri+](http://localhost:5173/login).

Configure `VITE_API_URL` em `frontend/.env` para a API, por padrão `http://localhost:8000/api/v1`. O endereço do frontend deve constar em `CORS_ORIGINS`.

O cadastro público cria contas de pacientes.
Em **Sou nutricionista**, o profissional envia nome, e-mail, CPF e CRN para análise
em **Administração → Solicitações de cadastro**. Na aprovação,
o sistema usa a fila de e-mail existente para enviar o link de primeiro acesso.
O profissional confirma o CPF cadastrado e define a senha nesse link.
Recuperação de senha depende de SMTP configurado.

Validação do frontend:

```bash
cd frontend
npm test
npm run typecheck
npm run build
```

## Testes e qualidade

```bash
cd backend
uv run pytest
uv run ruff check .
uv run ruff format --check .
```

Os testes de integração dependem de PostgreSQL. Use um banco exclusivo de testes e confira `DATABASE_URL` antes de executar. A configuração padrão está em `backend/tests/conftest.py`.

## Primeiro administrador

Defina `ADMIN_NAME`, `ADMIN_EMAIL` e `ADMIN_PASSWORD` no ambiente e execute:

```bash
cd backend
uv run python -m app.cli.create_admin
```

## Vincular WhatsApp UazAPI

Cada nutricionista usa uma instância existente. Após aplicar as migrações do
backend, configure `UAZAPI_BASE_URL` e `OUTBOX_ENCRYPTION_KEY` no backend.
Mantenha uma cópia protegida da chave: ela é necessária para ler os tokens
armazenados.

```bash
cd backend
uv run python -m app.cli.link_uazapi UUID_DO_NUTRICIONISTA
```

O comando pede o token sem exibi-lo e consulta apenas o status da instância
para confirmar seu ID. Para importar a instância do piloto já configurada no
ambiente, acrescente `--from-env`. Repita para cada profissional com o token
da respectiva instância. O nutricionista usa **Mensagens → WhatsApp** para
parear. O QR e o status usam o vínculo salvo no banco.

### Vincular automaticamente pelo QR Code

Para habilitar a criação automática, configure `UAZAPI_ADMIN_TOKEN` com o
token administrativo do mesmo servidor de `UAZAPI_BASE_URL`. Mantenha essa
credencial no backend. Depois, cada nutricionista abre **Mensagens → WhatsApp**,
clica em **Conectar WhatsApp** e escaneia o QR Code. O botão usa a instância
salva quando já existe vínculo.

Para configurar automaticamente o webhook nas instâncias novas, preencha
`UAZAPI_WEBHOOK_BASE_URL` com a URL HTTPS pública do backend, sem `/api/v1`.
Se a criação expirar, a próxima tentativa consulta a instância reservada.
Se a consulta ainda não encontrar a instância, o backend aguarda pelo menos
cinco minutos desde a última tentativa antes de solicitar uma nova criação.

### Receber mensagens

O comando de vínculo exibe o caminho do webhook para a conexão. Acrescente-o
ao domínio HTTPS do backend e configure essa URL no webhook da instância UazAPI.
Selecione os eventos `messages` e `messages_update` e mantenha
`addUrlEvents` e `addUrlTypesMessages` desativados. Use o webhook por instância
e inclua eventos de mensagens enviadas pela API para que o backend possa
reconciliar envios sem confirmação.

O backend confere o token do evento com o token criptografado do vínculo.
Cada mensagem recebida é gravada com sua conversa e remetente. Repetições
do mesmo ID na mesma conexão recebem sucesso sem criar novos registros.
Mensagens recebidas exibem imagens, áudio e prévia de PDF na conversa.
O PDF também pode ser aberto ou baixado. A mídia é solicitada à UazAPI
quando a conversa é aberta.
O envio aceita arquivos de até 10 MiB, com limite próprio para o JSON em
base64 nessa rota; não é necessário aumentar `MAX_REQUEST_BYTES` globalmente.
O download aceita até 20 MiB e interrompe respostas excessivas durante a
transferência, antes de interpretar o JSON.

Em **Mensagens → WhatsApp**, abra uma conversa recebida para consultar o
histórico e responder com texto. A tela recebe atualizações via WebSocket autenticado, com consultas periódicas de contingência enquanto está visível. O histórico começa com as mensagens recebidas
pelo webhook e as enviadas pelo +Saúde.

Cada envio tem um identificador reservado no banco antes da chamada à
UazAPI. Se o resultado da chamada for incerto, o sistema exibe **Envio sem
confirmação** e aguarda a confirmação do provedor sem reenviar
automaticamente. O mesmo identificador sempre consulta a tentativa já
registrada.

A UazAPI informa que falhas de entrega HTTP não são reenviadas automaticamente.
Acompanhe os erros de entrega no provedor.

### Abrir uma conversa

Em **Mensagens → WhatsApp**, use **Nova conversa** para selecionar um paciente ativo vinculado e informar seu número confirmado, com DDI e DDD, somente com dígitos. A conversa abre no compositor para envio da primeira mensagem.

### Infraestrutura do tempo real

O proxy deve permitir WebSocket em `/api/v1/whatsapp/uazapi/realtime`. A conexão com o PostgreSQL deve suportar `LISTEN`, sem pool em modo transação. A autenticação usa um ticket enviado no primeiro frame, sem credenciais na URL.

A integração UazAPI não depende da ativação de `WHATSAPP_ENABLED` e `WHATSAPP_SENDS_ENABLED`, utilizadas pelo piloto anterior da Meta.

## Publicação

Configure `APP_ENV=production`, `DEBUG=false`, segredos próprios, `METRICS_TOKEN`, SMTP com STARTTLS e as URLs públicas. Aplique as migrações, mantenha o worker de e-mails em execução e sirva o build do frontend com suporte às rotas da aplicação.

Use HTTPS, configure CORS e WebSocket no proxy e mantenha backups do PostgreSQL e da chave de criptografia. Execute a API com supervisão de processos, sem `--reload`.

Testes locais não comprovam o funcionamento de SMTP, webhook público ou entrega de mensagens no ambiente hospedado. Essas integrações devem ser verificadas no ambiente de destino.
