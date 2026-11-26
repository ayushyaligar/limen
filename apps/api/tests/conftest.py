import os

# Tests must not depend on your personal .env. A dummy URL lets Settings load;
# tests that don't open the pool never actually connect.
os.environ.setdefault("DATABASE_URL", "postgresql://test:test@localhost:5433/test")
