"""
Alembic environment — MASI Trading Bot.

Ce fichier est exécuté par Alembic lors de la génération et de l'application
des migrations.  Il configure le moteur de base de données et les métadonnées
SQLAlchemy à partir des settings de l'application.

Deux modes de migration sont pris en charge :
  - **offline** : génère le SQL sans connexion réelle (``--sql``).
  - **online**  : se connecte à la DB et applique les migrations directement.

Le mode async (``asyncpg``) est géré via :func:`run_async_migrations`.
"""

from __future__ import annotations

import asyncio
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context

# ── Chargement de la configuration Alembic ────────────────────────────────────

config = context.config

# Activer la configuration des logs définie dans alembic.ini
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# ── Métadonnées SQLAlchemy ────────────────────────────────────────────────────

# Importer tous les modèles pour qu'ils s'enregistrent sur Base.metadata
# AVANT de passer target_metadata à Alembic.
import app.models  # noqa: F401, E402 — import de côté pour enregistrer les tables

from app.models.base import Base  # noqa: E402

target_metadata = Base.metadata

# ── URL dynamique depuis Settings ─────────────────────────────────────────────


def _get_url() -> str:
    """Retourne l'URL de connexion depuis les settings de l'application.

    La valeur dans alembic.ini est utilisée comme fallback uniquement.
    """
    try:
        from app.core.config import settings

        url = settings.DATABASE_URL
        # Garantit le driver asyncpg
        if url.startswith("postgresql://"):
            url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
        elif url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql+asyncpg://", 1)
        return url
    except Exception:
        return config.get_main_option("sqlalchemy.url", "")


# ── Mode offline ──────────────────────────────────────────────────────────────


def run_migrations_offline() -> None:
    """Exécute les migrations en mode offline (génération SQL uniquement).

    Dans ce mode, Alembic n'ouvre pas de connexion réelle.  Il écrit le SQL
    généré sur stdout ou dans un fichier, selon la configuration.
    """
    url = _get_url()
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()


# ── Mode online (async) ───────────────────────────────────────────────────────


def do_run_migrations(connection: Connection) -> None:
    """Configure Alembic et applique les migrations sur une connexion existante.

    Args:
        connection: Connexion SQLAlchemy synchrone issue de ``run_sync``.
    """
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Crée un moteur async et exécute les migrations.

    Utilise :func:`async_engine_from_config` pour instancier un moteur
    asyncpg puis délègue à :func:`do_run_migrations` via ``run_sync``.
    """
    configuration = config.get_section(config.config_ini_section, {})
    configuration["sqlalchemy.url"] = _get_url()

    connectable = async_engine_from_config(
        configuration,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Point d'entrée synchrone pour le mode online.

    Lance la coroutine :func:`run_async_migrations` dans une boucle asyncio.
    """
    asyncio.run(run_async_migrations())


# ── Dispatch offline / online ─────────────────────────────────────────────────

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
