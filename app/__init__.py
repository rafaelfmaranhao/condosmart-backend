from flask import Flask
from config import config_by_name
from app.extensions import db, migrate, jwt, cors

def create_app(config_name="development"):
    app = Flask(__name__)
    app.config.from_object(config_by_name.get(config_name, config_by_name["development"]))

    # Inicializacao das extensoes
    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    cors.init_app(app)

    # Importacao dos modelos para registro no catalogo do SQLAlchemy / Alembic
    from app import models

    # Registro de Blueprints
    from app.routes.auth_routes import auth_bp
    from app.routes.condominio_routes import condominio_bp

    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(condominio_bp, url_prefix="/api/condominios")

    return app
