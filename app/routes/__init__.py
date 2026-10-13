from app.routes.auth_routes import auth_bp
from app.routes.condominio_routes import condominio_bp
from app.routes.unidade_routes import unidade_bp
from app.routes.comunicacao_routes import comunicacao_bp
from app.routes.financeiro_routes import financeiro_bp

__all__ = ["auth_bp", "condominio_bp", "unidade_bp", "comunicacao_bp", "financeiro_bp"]
