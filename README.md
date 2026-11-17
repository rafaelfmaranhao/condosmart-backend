# CondoSmart - Backend API

Backend em Flask para o sistema de gestão de condomínios (CondoSmart), estruturado para projeto de TCC.
Utiliza Flask 3.1+, SQLAlchemy 2.0+ (Mapped/mapped_column), Flask-Migrate, Flask-JWT-Extended e PostgreSQL (Supabase) via psycopg2-binary.

---

## 🚀 Como Executar

### 1. Criar e Ativar Ambiente Virtual
```bash
# Linux / macOS:
python3 -m venv venv
source venv/bin/activate

# Windows:
python -m venv venv
venv\Scripts\activate
```

### 2. Instalar Dependências
```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### 3. Configurar Variáveis de Ambiente
Copie o arquivo `.env.example` para `.env` e preencha com suas credenciais do Supabase:
```bash
cp .env.example .env
```

Para gerar as chaves secretas:
```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

### 4. Executar Migrações do Banco de Dados
Certifique-se de que a `DATABASE_URL` no `.env` aponta para o seu banco no Supabase.
```bash
# 1. Inicializa o Alembic (apenas na primeira vez)
flask db init

# 2. Cria a versão da migração com os modelos modernos
flask db migrate -m "criacao_tabelas_iniciais_condosmart"

# 3. Aplica o schema no Supabase
flask db upgrade
```

### 5. Iniciar o Servidor
```bash
python run.py
```
A API estará acessível em: `http://127.0.0.1:5000`

---

## 📁 Estrutura de Pastas
- `app/`
  - `models/`: Entidades relacionais com UUID e SQLAlchemy 2.0 (Usuario, Condominio, Bloco, Unidade, Vinculos, Financeiro)
  - `services/`: Regras de negócio e transações isoladas das requisições HTTP
  - `routes/`: Endpoints e Blueprints REST (/api/auth, /api/condominios)
  - `extensions.py`: Instâncias desacopladas (db, migrate, jwt, cors)
  - `__init__.py`: Application Factory (`create_app`)
- `config.py`: Ambientes de desenvolvimento e produção
- `run.py`: Ponto de entrada da aplicação

## Executar com Docker

Esta opção executa somente a API. O banco continua no Supabase e o frontend continua sendo executado
separadamente. No Windows, inicie o Docker Desktop com containers Linux antes de executar os
comandos abaixo, sempre dentro de `backend/`.

### Configuração

Se ainda não existir um `.env`, copie o exemplo e preencha as credenciais:

```powershell
Copy-Item .env.example .env
```

Configure `DATABASE_URL`, `SECRET_KEY` e `JWT_SECRET_KEY`. Preencha também `MAIL_USERNAME`,
`MAIL_PASSWORD` e `GEMINI_API_KEY` para as funcionalidades correspondentes. O Compose carrega esse
arquivo apenas na execução; ele não é copiado para a imagem.

O container usa `FLASK_ENV=production`, mesmo quando o `.env` contém `dev`. Para o frontend web
local, a origem permitida por padrão é `http://localhost:8081`. Se necessário, adicione
`CORS_ORIGINS` ao `.env`, com origens separadas por vírgula, sem espaços.

### Iniciar e acompanhar

```powershell
docker compose up --build -d
docker compose ps
docker compose logs -f backend
```

A API fica disponível em `http://localhost:5000`. O container usa Python 3.13 e Gunicorn, instalado
por `requirements-docker.txt`, sem alterar as dependências do desenvolvimento local em Windows.
Consulte a
[documentação do Flask sobre Gunicorn](https://flask.palletsprojects.com/en/stable/deploying/gunicorn/).

No frontend, `EXPO_PUBLIC_API_URL` deve apontar para essa API. Em um celular físico, utilize o IP
local do computador, por exemplo `http://192.168.1.10:5000`, e permita o acesso à porta 5000 no
firewall.

### Migrations e manutenção

As migrations não são executadas automaticamente. Após revisar as versões pendentes e confirmar o
banco de destino, aplique as migrations existentes:

```powershell
docker compose run --rm backend flask --app run db upgrade
```

O diretório `migrations/` já está versionado; não execute `flask db init` novamente. Nenhuma
migration é necessária somente para adicionar o Docker.

Após alterar código ou dependências, reconstrua com `docker compose up --build -d`. Após alterar
somente o `.env`, use `docker compose up -d --force-recreate`. Para parar e remover o container,
execute `docker compose down`; o banco externo permanece no Supabase.
