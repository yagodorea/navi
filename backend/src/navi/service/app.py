"""FastAPI application factory for service mode."""

import time
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request

from .auth import APIKeyInfo
from .jwt_service import JWTService
from .routes import router
from .session import SessionManager
from .repositories import (
    Database,
    SessionRepository,
    OrganizationRepository,
    UserRepository,
    ApiKeyRepository,
    PositionRepository,
)
from .repositories.api_key import hash_api_key
from ..config import Config
from ..utils.logger import get_logger

logger = get_logger(__name__)


async def reload_api_keys(app: FastAPI) -> None:
    """
    Reload API keys from database into app.state.api_keys.

    This function loads all API keys from the database and merges them
    with config-based keys (config takes precedence for conflicts).
    """
    api_key_repo = getattr(app.state, "api_key_repo", None)
    config = app.state.config

    # Start with empty dict
    new_keys: dict[str, APIKeyInfo] = {}

    # Load from database if available
    if api_key_repo and api_key_repo.enabled:
        db_keys = await api_key_repo.list_all()
        for db_key in db_keys:
            # Use value_hash as lookup key (incoming tokens will be hashed)
            new_keys[db_key.value_hash] = APIKeyInfo(
                key=db_key.value_hash,
                name=db_key.name or db_key.user_id,
                rate_limit=db_key.rate_limit
            )
        logger.info(f"Loaded {len(db_keys)} API keys from database")

    # Merge with config keys (config takes precedence)
    # Config keys are hashed for lookup consistency
    if config.service.auth.enabled:
        for key_config in config.service.auth.api_keys:
            key_hash = hash_api_key(key_config.key)
            new_keys[key_hash] = APIKeyInfo(
                key=key_hash,
                name=key_config.name,
                rate_limit=key_config.rate_limit
            )

    app.state.api_keys = new_keys
    logger.info(f"Total API keys available: {len(new_keys)}")


def create_app(config: Config) -> FastAPI:
    """
    Create and configure the FastAPI application.

    Args:
        config: Application configuration

    Returns:
        Configured FastAPI application
    """
    # Initialize database (if enabled)
    database = Database(config.service.supabase)

    # Initialize session manager with database
    session_manager = SessionManager(config, database=database)

    # Initialize auth state (build API key lookup dict)
    # Keys are hashed for secure storage and lookup
    auth_enabled = config.service.auth.enabled
    api_keys: dict[str, APIKeyInfo] = {}
    if auth_enabled:
        for key_config in config.service.auth.api_keys:
            key_hash = hash_api_key(key_config.key)
            api_keys[key_hash] = APIKeyInfo(
                key=key_hash,
                name=key_config.name,
                rate_limit=key_config.rate_limit
            )

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        """Lifespan context manager for startup/shutdown."""
        try:
            # Startup
            logger.info("Navi Service starting...")
            logger.info(f"Max sessions: {config.service.max_sessions}")
            logger.info(f"Transcription engine: {config.transcription.engine}")
            logger.info(f"LLM analysis enabled: {config.analysis.enabled}")
            logger.info(f"Authentication enabled: {auth_enabled}")
            if auth_enabled:
                logger.info(f"Configured API keys: {len(api_keys)}")

            # Connect to Supabase
            logger.info(f"Supabase config - enabled: {config.service.supabase.enabled}")
            if config.service.supabase.enabled:
                logger.info("Initiating Supabase connection...")
                await database.connect()
                logger.info(f"✓ Supabase connection initialized")

                # Initialize repositories with Supabase client
                session_repo = SessionRepository(database.client)
                app.state.session_repo = session_repo
                app.state.org_repo = OrganizationRepository(database.client)
                app.state.user_repo = UserRepository(database.client)
                app.state.api_key_repo = ApiKeyRepository(database.client)
                app.state.position_repo = PositionRepository(database.client)

                # Update session manager with repository
                session_manager.session_repo = session_repo
            else:
                logger.info("Supabase persistence disabled by configuration")
                # Create disabled repositories
                session_repo = SessionRepository(None)
                app.state.session_repo = session_repo
                app.state.org_repo = OrganizationRepository(None)
                app.state.user_repo = UserRepository(None)
                app.state.api_key_repo = ApiKeyRepository(None)
                app.state.position_repo = PositionRepository(None)

                # Update session manager with repository
                session_manager.session_repo = session_repo

            # Load API keys from database (merges with config-based keys)
            await reload_api_keys(app)

            logger.info("✓ Startup complete")

            yield

            # Shutdown
            logger.info("Navi Service shutting down...")
            # Complete all active sessions
            for session_id in list(session_manager.sessions.keys()):
                await session_manager.complete_session(session_id)
            logger.info("All sessions completed")

            # Disconnect from Supabase
            if database.enabled:
                await database.disconnect()
        except Exception as e:
            logger.error(f"FATAL ERROR during startup: {type(e).__name__}: {e}")
            import traceback
            logger.error(f"Traceback:\n{traceback.format_exc()}")
            raise

    app = FastAPI(
        title="Navi - Interview Copilot",
        description="Live transcription and analysis service for interviews",
        version="1.0.0",
        lifespan=lifespan
    )

    # Initialize JWT service (if auth enabled and secret configured)
    jwt_service = None
    if auth_enabled and config.service.auth.jwt_secret:
        jwt_service = JWTService(
            secret=config.service.auth.jwt_secret,
            expiry_hours=config.service.auth.jwt_expiry_hours,
        )
        logger.info(f"JWT service initialized (expiry: {config.service.auth.jwt_expiry_hours}h)")
    elif auth_enabled:
        logger.warning("Auth enabled but JWT_SECRET not configured - JWT auth will not work")

    # Store in app state for access in routes
    app.state.session_manager = session_manager
    app.state.database = database
    app.state.config = config
    app.state.auth_enabled = auth_enabled
    app.state.api_keys = api_keys
    app.state.reload_api_keys = reload_api_keys
    app.state.jwt_service = jwt_service

    # Include routes
    app.include_router(router)

    @app.middleware("http")
    async def log_request_duration(request: Request, call_next):
        """Log request duration for all HTTP requests."""
        start_time = time.perf_counter()
        response = await call_next(request)
        duration_ms = (time.perf_counter() - start_time) * 1000
        logger.info(
            f"{request.method} {request.url.path} - {response.status_code} - {duration_ms:.2f}ms"
        )
        return response

    return app
