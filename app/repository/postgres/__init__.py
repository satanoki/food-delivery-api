from collections.abc import Iterator
from contextlib import contextmanager

from psycopg_pool import ConnectionPool

from app.repository.interfaces import Repositories
from app.repository.postgres.base import ConnectionSource
from app.repository.postgres.catalog import (
    PostgresMenuItemRepository, PostgresRestaurantRepository, PostgresUserRepository,
)
from app.repository.postgres.orders import (
    PostgresOrderItemRepository, PostgresOrderRepository, PostgresOrderStatusHistoryRepository,
)


def create_repositories(source: ConnectionSource) -> Repositories:
    return Repositories(
        users=PostgresUserRepository(source),
        restaurants=PostgresRestaurantRepository(source),
        menu_items=PostgresMenuItemRepository(source),
        orders=PostgresOrderRepository(source),
        order_items=PostgresOrderItemRepository(source),
        order_status_history=PostgresOrderStatusHistoryRepository(source),
    )

@contextmanager
def repository_transaction(pool: ConnectionPool) -> Iterator[Repositories]:
    with pool.connection() as connection:
        yield create_repositories(connection)
