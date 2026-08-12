import logging

from app.core.config import settings
from app.db.session import SessionLocal
from app.services.auth_service import create_seed_admin

logger = logging.getLogger(__name__)


def seed_initial_admin() -> None:
    """Create the configured first administrator once, without changing it later."""
    if not settings.seed_admin_email or not settings.seed_admin_password:
        logger.info("Admin seed skipped: SEED_ADMIN_EMAIL/PASSWORD are not configured")
        return

    if len(settings.seed_admin_password) < 12:
        raise ValueError("SEED_ADMIN_PASSWORD must contain at least 12 characters")

    with SessionLocal() as db:
        user, created = create_seed_admin(
            db,
            email=settings.seed_admin_email,
            password=settings.seed_admin_password,
            full_name=settings.seed_admin_full_name,
        )
        if created:
            logger.info("Created initial admin account")
