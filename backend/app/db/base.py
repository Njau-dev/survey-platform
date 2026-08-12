from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    pass


# Model modules are imported by app.models from migrations/env.py so Alembic can discover them.
