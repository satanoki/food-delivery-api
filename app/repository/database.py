from time import sleep

from psycopg import OperationalError
from psycopg_pool import ConnectionPool, PoolTimeout

from app.config import Settings

STARTUP_ATTEMPTS = 3


def connect_database(settings: Settings) -> ConnectionPool:
    if settings.db_password is None:
        raise ValueError("Database credentials are required")

    attempts_left = STARTUP_ATTEMPTS
    while True:
        pool = ConnectionPool(
            kwargs={
                "host": settings.db_host,
                "port": settings.db_port,
                "user": settings.db_user,
                "password": settings.db_password.get_secret_value(),
                "dbname": settings.db_name,
                "connect_timeout": 3,
                "options": "-c statement_timeout=2000",
            },
            min_size=1,
            max_size=settings.db_max_conns,
            timeout=2,
            open=False,
        )
        try:
            pool.open(wait=True, timeout=4)
        except PoolTimeout as error:
            pool.close()
            attempts_left -= 1
            if not attempts_left:
                raise RuntimeError(
                    f"PostgreSQL unavailable after {STARTUP_ATTEMPTS} startup attempts"
                ) from error
            sleep(1)
        else:
            return pool


def database_is_available(pool: ConnectionPool) -> bool:
    try:
        with pool.connection() as connection, connection.cursor() as cursor:
            cursor.execute("SELECT 1")
            return cursor.fetchone() == (1,)
    except (OperationalError, PoolTimeout):
        return False
