import os
from decimal import Decimal
from uuid import UUID, uuid4

import pytest
from fastapi.encoders import jsonable_encoder
from psycopg import errors

from app.config import Settings
from app.domain.errors import ErrAlreadyExists, ErrConflict, ErrInvalidInput, ErrNotFound
from app.domain.models import OrderStatus, UserRole
from app.repository.database import connect_database
from app.repository.postgres import create_repositories


@pytest.fixture(scope="session")
def pool():
    test_database = os.getenv("TEST_DB_NAME")
    if not test_database:
        pytest.skip("Set TEST_DB_NAME to a separate migrated PostgreSQL database")

    settings = Settings()
    if test_database == settings.db_name:
        pytest.fail("TEST_DB_NAME must differ from DB_NAME")
    if not settings.db_host:
        pytest.fail("PostgreSQL connection settings are required")
    test_settings = settings.model_copy(update={
        "db_host": "127.0.0.1",
        "db_port": settings.db_host_port,
        "db_name": test_database,
    })
    database_pool = connect_database(test_settings)
    try:
        yield database_pool
    finally:
        database_pool.close()


@pytest.fixture
def connection(pool):
    with pool.connection() as connection, connection.transaction(force_rollback=True):
        yield connection


@pytest.fixture
def repositories(connection):
    return create_repositories(connection)


@pytest.fixture
def user(repositories):
    return repositories.users.create(
        email=f"owner-{uuid4()}@example.test",
        password_hash="fixture-hash",
        full_name="Restaurant owner",
        role=UserRole.RESTAURANT,
    )


@pytest.fixture
def restaurant(repositories, user):
    return repositories.restaurants.create(owner_id=user.id, name="Cafe", address="1 Main St")


@pytest.fixture
def menu_item(repositories, restaurant):
    return repositories.menu_items.create(
        restaurant_id=restaurant.id, name="Soup", description="Tomato soup", price=Decimal("12.34")
    )


def test_create_and_read_generated_fields(repositories, user, restaurant, menu_item):
    for repo, entity in [
        (repositories.users, user),
        (repositories.restaurants, restaurant),
        (repositories.menu_items, menu_item),
    ]:
        assert isinstance(entity.id, UUID)
        assert entity.created_at.utcoffset() is not None
        assert entity.updated_at == entity.created_at
        assert repo.get_by_id(entity.id) == entity
    assert repositories.users.get_by_email(user.email) == user
    assert user.role is UserRole.RESTAURANT
    assert user.password_hash == "fixture-hash"
    assert "password_hash" not in jsonable_encoder(user)
    assert menu_item.price == Decimal("12.34")
    assert repositories.menu_items.list_by_restaurant(restaurant.id, 10, 0) == [menu_item]


def test_missing_record_using_pool(pool):
    repositories = create_repositories(pool)
    with pytest.raises(ErrNotFound):
        repositories.users.get_by_id(uuid4())


def test_duplicate_email(repositories, user):
    with pytest.raises(ErrAlreadyExists) as caught:
        repositories.users.create(email=user.email, password_hash="fixture-hash", full_name="Duplicate")
    assert caught.value.__cause__.sqlstate == "23505"


def test_pagination_is_stable_and_limit_is_capped(repositories):
    users = repositories.users
    prefix = uuid4()
    records = [
        users.create(email=f"{prefix}-{index}@example.test", password_hash="fixture-hash", full_name="Paged")
        for index in range(105)
    ]
    expected = sorted(records, key=lambda record: (record.created_at, record.id))
    assert users.list(150, 0) == expected[:100]
    assert users.list(10, 100) == expected[100:]
    assert users.list(10, 105) == []
    with pytest.raises(ErrInvalidInput):
        users.list(10, -1)


def test_delete_and_read_again(repositories, user, restaurant, menu_item):
    for repo, entity in [
        (repositories.menu_items, menu_item),
        (repositories.restaurants, restaurant),
        (repositories.users, user),
    ]:
        repo.delete(entity.id)
        with pytest.raises(ErrNotFound):
            repo.get_by_id(entity.id)
        with pytest.raises(ErrNotFound):
            repo.delete(entity.id)


def test_get_by_email_treats_sql_syntax_as_data(repositories, user):
    users = repositories.users
    quoted_email = f"o'connor-{uuid4()}@example.test"
    record = users.create(email=quoted_email, password_hash="fixture-hash", full_name="Quoted")
    assert users.get_by_email(quoted_email) == record
    with pytest.raises(ErrNotFound):
        users.get_by_email("select 'email' from users")
    assert users.get_by_email(user.email) == user


def test_update_and_missing_update(repositories, user, restaurant, menu_item):
    changes = [
        (repositories.users, user, {"full_name": "Updated"}),
        (repositories.restaurants, restaurant, {"is_active": False}),
        (repositories.menu_items, menu_item, {"price": Decimal("12.35"), "is_available": False}),
    ]
    for repo, entity, fields in changes:
        updated = entity.model_copy(update=fields)
        repo.update(updated)
        stored = repo.get_by_id(entity.id)
        assert stored.created_at == entity.created_at
        assert stored.updated_at >= entity.updated_at
        for field, value in fields.items():
            assert getattr(stored, field) == value
        with pytest.raises(ErrNotFound):
            repo.update(updated.model_copy(update={"id": uuid4()}))
    assert repositories.restaurants.list(10, 0) == [repositories.restaurants.get_by_id(restaurant.id)]
    assert repositories.menu_items.list(10, 0) == [repositories.menu_items.get_by_id(menu_item.id)]


def test_foreign_key_conflict(repositories, user, restaurant):
    with pytest.raises(ErrConflict) as caught:
        repositories.users.delete(user.id)
    assert caught.value.__cause__.sqlstate == "23503"


def test_invalid_price(repositories, restaurant):
    with pytest.raises(ErrInvalidInput) as caught:
        repositories.menu_items.create(
            restaurant_id=restaurant.id, name="Soup", description="Tomato soup", price=Decimal("-1")
        )
    assert caught.value.__cause__.sqlstate == "23514"


def test_invalid_uuid(repositories):
    with pytest.raises(ErrInvalidInput) as caught:
        repositories.users.get_by_id("not-a-uuid")
    assert caught.value.__cause__.sqlstate == "22P02"


def test_unexpected_postgres_error_retains_cause(repositories, restaurant):
    with pytest.raises(RuntimeError, match="PostgreSQL repository operation failed") as caught:
        repositories.menu_items.create(
            restaurant_id=restaurant.id, name="Soup", description="Tomato soup",
            price=Decimal("10000000000.00"),
        )
    assert isinstance(caught.value.__cause__, errors.NumericValueOutOfRange)


def test_order_data_uses_shared_transaction(connection, repositories, user, restaurant, menu_item):
    with connection.transaction(force_rollback=True):
        assert repositories.restaurants.get_by_id(restaurant.id, for_share=True) == restaurant
        assert repositories.menu_items.get_by_id(menu_item.id, for_share=True) == menu_item
        orders = repositories.orders
        order = orders.create(
            customer_id=user.id, restaurant_id=restaurant.id, delivery_address="4 Main St"
        )
        assert order.status is OrderStatus.PENDING and order.courier_id is None
        line = repositories.order_items.create(
            order_id=order.id, menu_item_id=menu_item.id, quantity=2, unit_price=menu_item.price
        )
        history = repositories.order_status_history
        initial = history.create(
            order_id=order.id, changed_by=user.id, old_status=None, new_status=order.status
        )
        assert orders.get_by_id(order.id, for_update=True) == order
        orders.update_status(order.id, OrderStatus.CONFIRMED)
        courier = repositories.users.create(
            email=f"courier-{uuid4()}@example.test", password_hash="fixture-hash",
            full_name="Courier", role=UserRole.COURIER,
        )
        orders.assign_courier(order.id, courier.id)
        transition = history.create(
            order_id=order.id, changed_by=user.id, old_status=order.status,
            new_status=OrderStatus.CONFIRMED,
        )

        assert repositories.order_items.list_by_order(order.id) == [line]
        assert history.list_by_order(order.id) == [initial, transition]
        updated = orders.get_by_id(order.id)
        assert updated.status is OrderStatus.CONFIRMED and updated.courier_id == courier.id
        assert orders.list(
            10, 0, customer_id=user.id, restaurant_id=restaurant.id, courier_id=courier.id,
            status=OrderStatus.CONFIRMED,
        ) == [updated]
        assert orders.list(10, 0, customer_id=uuid4()) == []

    with pytest.raises(ErrNotFound):
        repositories.orders.get_by_id(order.id)
    assert repositories.order_items.list_by_order(order.id) == []
    assert repositories.order_status_history.list_by_order(order.id) == []
