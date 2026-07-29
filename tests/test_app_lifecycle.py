"""Behavioural tests for connection pool startup and shutdown wiring.

The pool must be opened deliberately -- eagerly for a normal run, and only
after fork() when gunicorn preloads the app. These tests patch the pool
functions, so none of them require a database.
"""

from __future__ import annotations

import os
import unittest
from pathlib import Path
from unittest.mock import patch

# Importing app.main builds a module-level app; keep that import database-free.
os.environ.setdefault("ADVISOR_DEFER_POOL_INIT", "1")

from app.main import (  # noqa: E402
    DEFER_POOL_INIT_ENV,
    create_app,
    pool_init_is_deferred,
)

ROOT = Path(__file__).resolve().parents[1]


class PoolStartupTests(unittest.TestCase):
    def test_normal_run_opens_the_pool_during_app_creation(self) -> None:
        """A bad DATABASE_URL must fail at boot, not on the first request."""
        with patch.dict(os.environ, {}, clear=True):
            with patch("app.main.init_connection_pool") as init_pool:
                create_app()

        init_pool.assert_called_once_with()

    def test_normal_run_registers_pool_shutdown(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            with patch("app.main.init_connection_pool"):
                with patch("app.main.atexit.register") as register:
                    create_app()

        from app.database.connection import close_connection_pool

        register.assert_called_once_with(close_connection_pool)

    def test_explicit_opt_out_never_touches_the_database(self) -> None:
        with patch("app.main.init_connection_pool") as init_pool:
            with patch("app.main.atexit.register") as register:
                create_app(initialize_pool=False)

        init_pool.assert_not_called()
        register.assert_not_called()

    def test_explicit_opt_in_wins_over_the_defer_flag(self) -> None:
        with patch.dict(os.environ, {DEFER_POOL_INIT_ENV: "1"}, clear=True):
            with patch("app.main.init_connection_pool") as init_pool:
                with patch("app.main.atexit.register"):
                    create_app(initialize_pool=True)

        init_pool.assert_called_once_with()

    def test_app_is_usable_without_a_pool(self) -> None:
        """Opting out must still produce a fully routed application."""
        client = create_app(initialize_pool=False).test_client()

        self.assertEqual(client.get("/definitely-not-a-route").status_code, 404)


class DeferFlagTests(unittest.TestCase):
    def test_flag_set_to_one_defers_pool_startup(self) -> None:
        with patch.dict(os.environ, {DEFER_POOL_INIT_ENV: "1"}, clear=True):
            self.assertTrue(pool_init_is_deferred())

    def test_absent_flag_means_eager_startup(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            self.assertFalse(pool_init_is_deferred())

    def test_other_values_do_not_defer(self) -> None:
        for value in ("", "0", "false", "no"):
            with self.subTest(value=value):
                with patch.dict(
                    os.environ, {DEFER_POOL_INIT_ENV: value}, clear=True
                ):
                    self.assertFalse(pool_init_is_deferred())

    def test_gunicorn_master_creates_no_pool(self) -> None:
        """With the flag set, app creation must leave the database alone.

        This is the master process under preload_app: any connection opened
        here would be inherited by every forked worker.
        """
        with patch.dict(os.environ, {DEFER_POOL_INIT_ENV: "1"}, clear=True):
            with patch("app.main.init_connection_pool") as init_pool:
                create_app()

        init_pool.assert_not_called()


class GunicornConfigTests(unittest.TestCase):
    """The config file is what makes preload safe; load and drive it."""

    @staticmethod
    def _load_config():
        import importlib.util

        spec = importlib.util.spec_from_file_location(
            "gunicorn_conf_under_test", ROOT / "gunicorn.conf.py"
        )
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_config_sets_the_defer_flag_for_the_master(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            self._load_config()

            self.assertTrue(pool_init_is_deferred())

    def test_config_enables_preload_and_binds_port_5000(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            config = self._load_config()

        self.assertTrue(config.preload_app)
        self.assertEqual(config.bind, "0.0.0.0:5000")
        self.assertGreaterEqual(config.workers, 1)

    def test_post_fork_opens_a_pool_in_the_worker(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            config = self._load_config()

        with patch(
            "app.database.connection.init_connection_pool"
        ) as init_pool:
            config.post_fork(_FakeServer(), _FakeWorker())

        init_pool.assert_called_once_with(
            minconn=1, maxconn=config.POSTGRES_MAX_POOL_PER_WORKER
        )

    def test_worker_pool_ceiling_stays_within_the_postgres_budget(self) -> None:
        """workers x maxconn must fit in max_connections minus the reserve.

        PostgreSQL allows 100 connections here and reserves 3, so 97 are
        available. The cap must hold even if GUNICORN_WORKERS is raised.
        """
        usable_connections = 97

        with patch.dict(os.environ, {"GUNICORN_WORKERS": "16"}, clear=True):
            config = self._load_config()

        ceiling = config.workers * config.POSTGRES_MAX_POOL_PER_WORKER

        self.assertEqual(config.workers, 16)
        self.assertLess(ceiling, usable_connections)

    def test_worker_exit_closes_the_pool(self) -> None:
        with patch.dict(os.environ, {}, clear=True):
            config = self._load_config()

        with patch(
            "app.database.connection.close_connection_pool"
        ) as close_pool:
            config.worker_exit(_FakeServer(), _FakeWorker())

        close_pool.assert_called_once_with()


class _FakeLog:
    def info(self, *args, **kwargs) -> None:
        return None


class _FakeServer:
    def __init__(self) -> None:
        self.log = _FakeLog()


class _FakeWorker:
    pid = 4242


if __name__ == "__main__":
    unittest.main()
