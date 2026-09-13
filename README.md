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
