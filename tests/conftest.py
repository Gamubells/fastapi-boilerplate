import os


os.environ.setdefault("POSTGRES_USER", "local_user")
os.environ.setdefault("POSTGRES_PASSWORD", "local_password")
os.environ.setdefault("POSTGRES_DB", "local_db")
os.environ.setdefault(
    "DATABASE_URL",
    os.getenv(
        "TEST_DATABASE_URL",
        "postgresql+asyncpg://local_user:local_password@localhost:5432/local_db",
    ),
)
os.environ.setdefault("SECRET_KEY", "local-dev-8f2a91c6b4d73e0a59c8f1d2e6a4b9c7")
os.environ.setdefault("JWT_SECRET_KEY", "local-jwt-3d91a8f6c0b42e75a19f8c6d4b0e2a5f")
os.environ.setdefault("TESTING", "True")
