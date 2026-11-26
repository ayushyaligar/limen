"""Database connection pool.

A pool keeps a few connections open and lends them out per request, instead of
paying the cost of a new TCP + auth handshake every time.
"""

from psycopg_pool import ConnectionPool

from app.config import settings

# open=False: we open it explicitly in the app's lifespan (see main.py),
# so importing this module never tries to reach the database.
pool = ConnectionPool(conninfo=settings.database_url, min_size=1, max_size=5, open=False)
