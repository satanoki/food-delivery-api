from __future__ import annotations

from decimal import Decimal
from uuid import UUID

from app.domain.models import MenuItem, Restaurant, User, UserRole
from app.repository.postgres.base import PostgresRepository, page_parameters

USER_COLUMNS = "id, email, password_hash, full_name, role, created_at, updated_at"
RESTAURANT_COLUMNS = "id, owner_id, name, description, address, is_active, created_at, updated_at"
MENU_COLUMNS = "id, restaurant_id, name, description, price, is_available, created_at, updated_at"


class PostgresUserRepository(PostgresRepository[User]):
    model = User

    def create(
        self, *, email: str, password_hash: str, full_name: str, role: UserRole = UserRole.USER
    ) -> User:
        return self._one(
            f"""
            INSERT INTO users (email, password_hash, full_name, role)
            VALUES (%s, %s, %s, %s)
            RETURNING {USER_COLUMNS}
            """,
            (email, password_hash, full_name, role.value),
        )

    def get_by_id(
        self, entity_id: UUID | str, *, for_share: bool = False, for_update: bool = False,
    ) -> User:
        query = f"SELECT {USER_COLUMNS} FROM users WHERE id = %s"
        if for_update:
            query += " FOR UPDATE"
        elif for_share:
            query += " FOR SHARE"
        return self._one(query, (entity_id,))

    def get_by_email(self, email: str) -> User:
        return self._one(f"SELECT {USER_COLUMNS} FROM users WHERE email = %s", (email,))

    def list(self, limit: int, offset: int) -> list[User]:
        return self._many(
            f"SELECT {USER_COLUMNS} FROM users ORDER BY created_at, id LIMIT %s OFFSET %s",
            page_parameters(limit, offset),
        )

    def update(self, entity: User) -> None:
        self._write(
            """
            UPDATE users
            SET email = %s, password_hash = %s, full_name = %s, role = %s,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = %s
            """,
            (entity.email, entity.password_hash, entity.full_name, entity.role.value, entity.id),
        )

    def delete(self, entity_id: UUID | str) -> None:
        self._write("DELETE FROM users WHERE id = %s", (entity_id,))

    def update_role(self, user_id: UUID, role: UserRole) -> User:
        return self._one(
            f"""
            UPDATE users SET role = %s, updated_at = CURRENT_TIMESTAMP
            WHERE id = %s RETURNING {USER_COLUMNS}
            """,
            (role.value, user_id),
        )


class PostgresRestaurantRepository(PostgresRepository[Restaurant]):
    model = Restaurant

    def create(
        self, *, owner_id: UUID, name: str, address: str, description: str = "",
        is_active: bool = True,
    ) -> Restaurant:
        return self._one(
            f"""
            INSERT INTO restaurants (owner_id, name, address, description, is_active)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING {RESTAURANT_COLUMNS}
            """,
            (owner_id, name, address, description, is_active),
        )

    def get_by_id(
        self, entity_id: UUID | str, *, for_share: bool = False, for_update: bool = False,
    ) -> Restaurant:
        query = f"SELECT {RESTAURANT_COLUMNS} FROM restaurants WHERE id = %s"
        if for_update:
            query += " FOR UPDATE"
        elif for_share:
            query += " FOR SHARE"
        return self._one(query, (entity_id,))

    def list(
        self, limit: int, offset: int, *, active_only: bool = False, owner_id: UUID | None = None,
    ) -> list[Restaurant]:
        return self._many(
            f"""
            SELECT {RESTAURANT_COLUMNS} FROM restaurants
            WHERE (NOT %s OR is_active) AND (%s::uuid IS NULL OR owner_id = %s)
            ORDER BY created_at, id LIMIT %s OFFSET %s
            """,
            (active_only, owner_id, owner_id, *page_parameters(limit, offset)),
        )

    def update(self, entity: Restaurant) -> None:
        self._write(
            """
            UPDATE restaurants
            SET owner_id = %s, name = %s, description = %s, address = %s, is_active = %s,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = %s
            """,
            (entity.owner_id, entity.name, entity.description, entity.address, entity.is_active, entity.id),
        )

    def delete(self, entity_id: UUID | str) -> None:
        self._write("DELETE FROM restaurants WHERE id = %s", (entity_id,))


class PostgresMenuItemRepository(PostgresRepository[MenuItem]):
    model = MenuItem

    def create(
        self, *, restaurant_id: UUID, name: str, description: str | None, price: Decimal,
        is_available: bool = True,
    ) -> MenuItem:
        return self._one(
            f"""
            INSERT INTO menu_items (restaurant_id, name, description, price, is_available)
            VALUES (%s, %s, %s, %s, %s)
            RETURNING {MENU_COLUMNS}
            """,
            (restaurant_id, name, description, price, is_available),
        )

    def get_by_id(self, entity_id: UUID | str, *, for_share: bool = False) -> MenuItem:
        query = f"SELECT {MENU_COLUMNS} FROM menu_items WHERE id = %s"
        if for_share:
            query += " FOR SHARE"
        return self._one(query, (entity_id,))

    def list(self, limit: int, offset: int) -> list[MenuItem]:
        return self._many(
            f"SELECT {MENU_COLUMNS} FROM menu_items ORDER BY created_at, id LIMIT %s OFFSET %s",
            page_parameters(limit, offset),
        )

    def list_by_restaurant(
        self, restaurant_id: UUID, limit: int, offset: int, *, available_only: bool = False,
    ) -> list[MenuItem]:
        return self._many(
            f"""
            SELECT {MENU_COLUMNS} FROM menu_items
            WHERE restaurant_id = %s AND (NOT %s OR is_available)
            ORDER BY created_at, id LIMIT %s OFFSET %s
            """,
            (restaurant_id, available_only, *page_parameters(limit, offset)),
        )

    def update(self, entity: MenuItem) -> None:
        self._write(
            """
            UPDATE menu_items
            SET name = %s, description = %s, price = %s, is_available = %s,
                updated_at = CURRENT_TIMESTAMP
            WHERE id = %s
            """,
            (entity.name, entity.description, entity.price, entity.is_available, entity.id),
        )

    def delete(self, entity_id: UUID | str) -> None:
        self._write("DELETE FROM menu_items WHERE id = %s", (entity_id,))
