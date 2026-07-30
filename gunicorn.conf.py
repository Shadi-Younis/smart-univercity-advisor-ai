"""Gunicorn configuration for the Smart University Advisor API.

Run with:  gunicorn --config gunicorn.conf.py app.main:app

This file resolves a conflict between two requirements that pull in opposite
directions. Both are real; neither is given up.

1. The JWT boot ID must be identical in every worker.
   app/auth/server_boot.py generates _PROCESS_BOOT_ID once per process, and a
   token signed under one boot ID is rejected under another. If each worker
   imported the app independently, every worker would hold a different boot ID
   and the same valid token would be accepted or rejected depending on which
   worker happened to answer -- intermittent, near-undebuggable 401s.
   => preload_app = True, so the app is imported once in the master and every
      worker inherits that single boot ID through fork().

2. No PostgreSQL socket may be created before fork().
   preload_app means create_app() runs in the master. A connection pool opened
   there would be inherited by all workers as the *same* file descriptors;
   concurrent workers would interleave traffic on one socket, corrupting
   responses. This is the classic "shared connection across fork" bug.
   => the master is kept connection-free and each worker opens its own pool in
      post_fork, after the fork boundary.

The two are wired together by the environment flag set below.
"""

import os

# Gunicorn imports this config module *before* it imports the application, so
# setting the flag here is what app.main.create_app() sees during preload. It
# makes create_app() skip pool initialization in the master; post_fork below
# then owns pool startup for every worker. Without this flag the app would be
# doing the right thing for a plain `flask run` and the wrong thing here.
os.environ["ADVISOR_DEFER_POOL_INIT"] = "1"

# Same port the project has always exposed, on all interfaces so Docker can
# publish it.
bind = "0.0.0.0:5000"

# Four sync workers is a sane default for a small advising API. Overridable so
# the value can be tuned without editing the image.
workers = int(os.getenv("GUNICORN_WORKERS", "4"))

# See rationale 1 above: this is what keeps the JWT boot ID stable.
preload_app = True

# --- PostgreSQL connection budget -------------------------------------------
# Every worker owns a separate pool, so the ceiling is workers x maxconn.
# PostgreSQL in this image reports max_connections=100 with
# superuser_reserved_connections=3, leaving 97 for the application.
#
# The pool default in app/database/connection.py is maxconn=10, which would
# make the ceiling 4 x 10 = 40 of 97 -- safe today, but it scales with the
# worker count: GUNICORN_WORKERS=16 would ask for 160 and exhaust the server.
#
# The sync worker serves one request at a time, and repositories acquire and
# release a connection per call, so a worker never holds more than one
# connection at once. maxconn here is headroom, not demand; capping it keeps
# the worst case inside the budget at any sane worker count:
#   4 workers  x 5 =  20 of 97
#   16 workers x 5 =  80 of 97
# Observed steady state is workers x minconn = 4 idle connections.
POSTGRES_MAX_POOL_PER_WORKER = 5

# Recycle workers periodically so a slow leak can never accumulate; the jitter
# stops all workers from restarting at the same instant.
max_requests = 1000
max_requests_jitter = 100

# A student request may wait on Gemini, which is slower than a database call.
timeout = 120
graceful_timeout = 30

accesslog = "-"
errorlog = "-"
loglevel = os.getenv("GUNICORN_LOG_LEVEL", "info")


def post_fork(server, worker):
    """Give each worker its own connection pool, created after the fork.

    Imported lazily so that merely loading this config file does not pull the
    database layer into the master process.
    """
    from app.database.connection import init_connection_pool

    init_connection_pool(minconn=1, maxconn=POSTGRES_MAX_POOL_PER_WORKER)
    server.log.info(
        "worker %s initialized its own connection pool (max %s connections)",
        worker.pid,
        POSTGRES_MAX_POOL_PER_WORKER,
    )


def worker_exit(server, worker):
    """Return this worker's connections to PostgreSQL on the way out.

    Workers are usually stopped by a signal, so relying on atexit alone would
    leave connections lingering until PostgreSQL times them out.
    """
    from app.database.connection import close_connection_pool

    close_connection_pool()
    server.log.info("worker %s closed its connection pool", worker.pid)
