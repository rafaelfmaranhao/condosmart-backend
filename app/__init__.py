from flask import Flask
from config import config_by_name
from app.extensions import db, migrate, jwt, cors, mail
from app.routes.aviso_routes import aviso_bp
from app.routes.enquete_routes import enquete_bp
def create_app(config_name="development"):
    app = Flask(__name__)
    app.config.from_object(config_by_name.get(config_name))

    db.init_app(app)
    migrate.init_app(app, db)
    jwt.init_app(app)
    cors.init_app(app)
    mail.init_app(app)

    from app import models

    from app.routes.auth_routes import auth_bp
    from app.routes.condominio_routes import condominio_bp
    from app.routes.unidade_routes import unidade_bp
    from app.routes.financeiro_routes import financeiro_bp

    app.register_blueprint(auth_bp, url_prefix="/auth")
    app.register_blueprint(condominio_bp, url_prefix="/condominio")
    app.register_blueprint(unidade_bp, url_prefix="/condominio")
    app.register_blueprint(enquete_bp, url_prefiz="/enquetes")
    app.register_blueprint(aviso_bp, url_prefix="/aviso")
    app.register_blueprint(financeiro_bp, url_prefix="/financeiro")

    return app
