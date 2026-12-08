from decimal import Decimal
from uuid import UUID

from psycopg.rows import tuple_row
from psycopg.sql import SQL

from app.domain.models import Order, OrderItem, OrderStatus, OrderStatusChange, UserRole
from app.repository.postgres.base import PostgresRepository, page_parameters

ORDER_COLUMNS = "id, customer_id, restaurant_id, courier_id, status, delivery_address, created_at, updated_at"
ITEM_COLUMNS = "id, order_id, menu_item_id, quantity, unit_price"
HISTORY_COLUMNS = "id, order_id, changed_by, old_status, new_status, created_at"


class PostgresOrderRepository(PostgresRepository[Order]):
    model = Order

    def create(self, *, customer_id: UUID, restaurant_id: UUID, delivery_address: str) -> Order:
        return self._one(
            f"""
            INSERT INTO orders (customer_id, restaurant_id, delivery_address)
            VALUES (%s, %s, %s)
            RETURNING {ORDER_COLUMNS}
            """,
            (customer_id, restaurant_id, delivery_address),
        )

    def get_by_id(self, order_id: UUID | str, *, for_update: bool = False) -> Order:
        query = f"SELECT {ORDER_COLUMNS} FROM orders WHERE id = %s"
        if for_update:
            query += " FOR UPDATE"
        return self._one(query, (order_id,))

    def list(
        self, limit: int, offset: int, *, customer_id: UUID | None = None,
        restaurant_id: UUID | None = None, courier_id: UUID | None = None,
        status: OrderStatus | None = None, owner_id: UUID | None = None,
    ) -> list[Order]:
        filters = (
            (SQL("customer_id = %s"), customer_id),
            (SQL("restaurant_id = %s"), restaurant_id),
            (SQL("courier_id = %s"), courier_id),
            (SQL("status = %s"), status.value if status is not None else None),
            (
                SQL("restaurant_id IN (SELECT id FROM restaurants WHERE owner_id = %s)"),
                owner_id,
            ),
        )
        conditions = [predicate for predicate, value in filters if value is not None]
        parameters = tuple(value for _, value in filters if value is not None)
        where = SQL(" WHERE ") + SQL(" AND ").join(conditions) if conditions else SQL("")
        query = SQL(
            "SELECT {columns} FROM orders{where} ORDER BY created_at, id LIMIT %s OFFSET %s"
        ).format(columns=SQL(ORDER_COLUMNS), where=where)
        return self._many(query, (*parameters, *page_parameters(limit, offset)))

    def update_status(self, order_id: UUID, status: OrderStatus) -> None:
        self._write(
            "UPDATE orders SET status = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s",
            (status.value, order_id),
        )

    def assign_courier(self, order_id: UUID, courier_id: UUID) -> None:
        self._write(
            "UPDATE orders SET courier_id = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s",
            (courier_id, order_id),
        )

    def has_open_orders(self, user_id: UUID, role: UserRole) -> bool:
        participant = SQL("customer_id") if role == UserRole.USER else SQL("courier_id")
        query = SQL("""
            SELECT EXISTS (
                SELECT 1 FROM orders WHERE {} = %s AND status NOT IN ('CANCELLED', 'DELIVERED')
            )
        """).format(participant)
        with self._cursor() as cursor:
            cursor.row_factory = tuple_row
            cursor.execute(query, (user_id,))
            return cursor.fetchone()[0]


class PostgresOrderItemRepository(PostgresRepository[OrderItem]):
    model = OrderItem

    def create(
        self, *, order_id: UUID, menu_item_id: UUID, quantity: int, unit_price: Decimal,
    ) -> OrderItem:
        return self._one(
            f"""
            INSERT INTO order_items (order_id, menu_item_id, quantity, unit_price)
            VALUES (%s, %s, %s, %s)
            RETURNING {ITEM_COLUMNS}
            """,
            (order_id, menu_item_id, quantity, unit_price),
        )

    def list_by_order(self, order_id: UUID) -> list[OrderItem]:
        return self._many(
            f"SELECT {ITEM_COLUMNS} FROM order_items WHERE order_id = %s ORDER BY id",
            (order_id,),
        )


class PostgresOrderStatusHistoryRepository(PostgresRepository[OrderStatusChange]):
    model = OrderStatusChange

    def create(
        self, *, order_id: UUID, changed_by: UUID, old_status: OrderStatus | None,
        new_status: OrderStatus,
    ) -> OrderStatusChange:
        return self._one(
            f"""
            INSERT INTO order_status_history (order_id, changed_by, old_status, new_status)
            VALUES (%s, %s, %s, %s)
            RETURNING {HISTORY_COLUMNS}
            """,
            (order_id, changed_by, old_status.value if old_status is not None else None, new_status.value),
        )

    def list_by_order(self, order_id: UUID) -> list[OrderStatusChange]:
        return self._many(
            f"SELECT {HISTORY_COLUMNS} FROM order_status_history WHERE order_id = %s ORDER BY created_at, id",
            (order_id,),
        )
