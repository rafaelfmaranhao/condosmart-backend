import os
from flask import Flask
from config import config_by_name
from app.extensions import db, migrate, jwt, cors, mail
from dotenv import load_dotenv
def create_app(config_name="development"):
    app = Flask(__name__)
    app.config.from_object(config_by_name.get(config_name or "production", config_by_name["production"]))
    load_dotenv()
    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    cors.init_app(
        app,
        resources={r"/*": {"origins": app.config.get("CORS_ORIGINS")}},
        allow_headers=["Content-Type", "Authorization"],
        methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        supports_credentials=True
    )
    mail.init_app(app)

    from app import models

    from app.routes.auth_routes import auth_bp
    from app.routes.condominio_routes import condominio_bp
    from app.routes.unidade_routes import unidade_bp
    from app.routes.financeiro_routes import financeiro_bp
    from app.routes.comunicacao_routes import comunicacao_bp
    from app.routes.reserva_routes import reserva_bp
    from app.routes.porteiro_routes import porteiro_bp
    from app.routes.portaria_operacao_routes import portaria_operacao_dp

    app.register_blueprint(portaria_operacao_dp) 
    app.register_blueprint(porteiro_bp)
    app.register_blueprint(auth_bp, url_prefix="/auth")
    app.register_blueprint(condominio_bp, url_prefix="/condominio")
    app.register_blueprint(unidade_bp, url_prefix="/condominio")
    app.register_blueprint(financeiro_bp, url_prefix="/financeiro")
    app.register_blueprint(comunicacao_bp, url_prefix="/comunicacao")
    app.register_blueprint(comunicacao_bp, url_prefix="", name="comunicacao_direta")
    app.register_blueprint(reserva_bp, url_prefix="/reservas")

    return app
