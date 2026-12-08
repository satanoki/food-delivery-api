from collections.abc import Iterator
from contextlib import contextmanager, nullcontext
from typing import Generic, TypeVar

from psycopg import Connection, Cursor, Error
from psycopg.abc import Query
from psycopg.rows import class_row
from psycopg_pool import ConnectionPool

from app.domain.errors import ErrAlreadyExists, ErrConflict, ErrInvalidInput, ErrNotFound

Entity = TypeVar("Entity")
ConnectionSource = ConnectionPool | Connection

DATABASE_ERRORS = {
    "23505": ErrAlreadyExists,
    "23503": ErrConflict,
    "23514": ErrInvalidInput,
    "22P02": ErrInvalidInput,
}


def page_parameters(limit: int, offset: int) -> tuple[int, int]:
    if limit < 1 or offset < 0:
        raise ErrInvalidInput("limit must be positive and offset must be non-negative")
    # PostgreSQL parses OFFSET as bigint; larger offsets also denote an empty page.
    return min(limit, 100), min(offset, 2**63 - 1)


class PostgresRepository(Generic[Entity]):
    model: type[Entity]

    def __init__(self, source: ConnectionSource) -> None:
        self._source = source

    @contextmanager
    def _cursor(self) -> Iterator[Cursor[Entity]]:
        # A caller-supplied connection keeps ownership of its transaction.
        context = (
            self._source.connection()
            if isinstance(self._source, ConnectionPool)
            else nullcontext(self._source)
        )
        try:
            with context as connection, connection.cursor(row_factory=class_row(self.model)) as cursor:
                yield cursor
        except Error as error:
            domain_error = DATABASE_ERRORS.get(error.sqlstate)
            if domain_error is not None:
                raise domain_error() from error
            raise RuntimeError("PostgreSQL repository operation failed") from error

    def _one(self, query: Query, parameters: tuple) -> Entity:
        with self._cursor() as cursor:
            cursor.execute(query, parameters)
            entity = cursor.fetchone()
            if entity is None:
                raise ErrNotFound()
            return entity

    def _many(self, query: Query, parameters: tuple) -> list[Entity]:
        with self._cursor() as cursor:
            cursor.execute(query, parameters)
            return cursor.fetchall()

    def _write(self, query: Query, parameters: tuple) -> None:
        with self._cursor() as cursor:
            cursor.execute(query, parameters)
            if cursor.rowcount == 0:
                raise ErrNotFound()
