from app.routes.auth_routes import auth_bp
from app.routes.condominio_routes import condominio_bp
from app.routes.unidade_routes import unidade_bp
from app.routes.comunicacao_routes import comunicacao_bp
from app.routes.financeiro_routes import financeiro_bp
from app.routes.porteiro_routes import porteiro_bp               
from app.routes.portaria_operacao_routes import portaria_operacao_dp

__all__ = ["auth_bp", "condominio_bp", "unidade_bp", "comunicacao_bp", "financeiro_bp", 'porteiro_bp', 'portaria_operacao_dp']
