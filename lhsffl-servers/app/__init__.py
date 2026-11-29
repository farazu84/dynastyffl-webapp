import os
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from werkzeug.middleware.proxy_fix import ProxyFix


db = SQLAlchemy()
jwt = JWTManager()

def create_app(config=None):
    app = Flask(__name__)
    app.config.from_object(config)
    setup_db(app)
    db.init_app(app)
    jwt.init_app(app)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1, x_port=1)

    # Enable CORS for all routes and origins
    cors_origins = os.environ.get('CORS_ORIGINS', 'http://localhost:3000').split(',')
    CORS(app, 
         origins=[origin.strip() for origin in cors_origins],
         methods=['GET', 'POST', 'PUT', 'DELETE', 'OPTIONS'],
         allow_headers=['Content-Type', 'Authorization'],
         supports_credentials=True)

    from app.endpoints import (
        admin,
        auth,
        test,
        users,
        teams,
        articles,
        matchups,
        league,
        sync,
        transactions,
        superlatives,
        udfa,
        players,
    )

    app.register_blueprint(admin.admin, url_prefix='/v1')
    app.register_blueprint(auth.auth, url_prefix='/v1')
    app.register_blueprint(test.test, url_prefix='/v1')
    app.register_blueprint(users.users, url_prefix='/v1')
    app.register_blueprint(teams.teams, url_prefix='/v1')
    app.register_blueprint(articles.articles, url_prefix='/v1')
    app.register_blueprint(matchups.matchups, url_prefix='/v1')
    app.register_blueprint(league.league, url_prefix='/v1')
    app.register_blueprint(sync.sync, url_prefix='/v1')
    app.register_blueprint(transactions.transactions, url_prefix='/v1')
    app.register_blueprint(superlatives.superlatives, url_prefix='/v1')
    app.register_blueprint(udfa.udfa, url_prefix='/v1')
    app.register_blueprint(players.players, url_prefix='/v1')

    # Validate required env vars
    if not os.environ.get('LEAGUE_ID'):
        raise RuntimeError("LEAGUE_ID environment variable is required but not set")

    # Initialize and start the sync scheduler
    setup_scheduler(app)
    
    # Initialize global league state manager
    setup_league_state_manager(app)

    return app

def setup_db(app):
    try:
        server_user = os.environ['SQL_USER']
        password = os.environ['SQL_PASSWORD']
        host = os.environ['SQL_HOST']
        database = os.environ['DB_NAME']
        app.config['SQLALCHEMY_DATABASE_URI'] = f'mysql+pymysql://{server_user}:{password}@{host}/{database}'
        print(f"Database URI configured: mysql+pymysql://{server_user}:***@{host}/{database}")
    except KeyError as e:
        print(f"Missing environment variable: {e}")
        app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///fallback.db'  # Fallback for testing


def setup_scheduler(app):
    """Initialize and start the sync scheduler"""
    try:
        from app.scheduler import sync_scheduler
        
        # Store app instance in scheduler for context
        sync_scheduler.app = app
        
        # Start scheduler within app context
        with app.app_context():
            success = sync_scheduler.start()
            if success:
                print("Sync scheduler started successfully")
            else:
                print("Sync scheduler failed to start or is disabled")
                
        # Register cleanup function for graceful shutdown
        import atexit
        atexit.register(lambda: sync_scheduler.stop())
        
    except Exception as e:
        print(f"Error setting up scheduler: {e}")
        # Don't fail app startup if scheduler fails


def setup_league_state_manager(app):
    """Initialize the global league state manager"""
    try:
        from app.league_state_manager import league_state_manager
        
        # Initialize with app context
        with app.app_context():
            league_state_manager.initialize(app.app_context())
            
    except Exception as e:
        print(f"Error setting up league state manager: {e}")
