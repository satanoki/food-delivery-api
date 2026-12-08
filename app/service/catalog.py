from decimal import Decimal
from uuid import UUID

from app.domain.actor import Actor
from app.domain.errors import ErrForbidden, ErrInvalidInput, ErrNotFound
from app.domain.models import MenuItem, Restaurant, UserRole
from app.repository.interfaces import Repositories, RepositoryTransaction
from app.service.auth import lock_actor


class CatalogService:
    def __init__(self, repos: Repositories, transaction: RepositoryTransaction) -> None:
        self.repos = repos
        self.transaction = transaction

    def list_public_restaurants(self, limit: int, offset: int) -> list[Restaurant]:
        return self.repos.restaurants.list(limit, offset, active_only=True)

    def list_public_menu(self, restaurant_id: UUID, limit: int, offset: int) -> list[MenuItem]:
        with self.transaction() as repos:
            restaurant = repos.restaurants.get_by_id(restaurant_id, for_share=True)
            if not restaurant.is_active:
                raise ErrNotFound("Restaurant not found")
            return repos.menu_items.list_by_restaurant(
                restaurant_id, limit, offset, available_only=True
            )

    def list_restaurants(self, actor: Actor, limit: int, offset: int) -> list[Restaurant]:
        actor.require_role(UserRole.ADMIN, UserRole.RESTAURANT)
        owner_id = actor.id if actor.role == UserRole.RESTAURANT else None
        return self.repos.restaurants.list(limit, offset, owner_id=owner_id)

    def get_restaurant(self, actor: Actor, restaurant_id: UUID) -> Restaurant:
        return self._managed_restaurant(self.repos, actor, restaurant_id)

    def create_restaurant(
        self, actor: Actor, *, owner_id: UUID, name: str, address: str,
        description: str, is_active: bool,
    ) -> Restaurant:
        actor.require_role(UserRole.ADMIN)
        with self.transaction() as repos:
            self._check_owner(lock_actor(repos, actor, owner_id)[owner_id].role)
            return repos.restaurants.create(
                owner_id=owner_id, name=name.strip(), address=address.strip(),
                description=description, is_active=is_active,
            )

    def update_restaurant(
        self, actor: Actor, restaurant_id: UUID, *, owner_id: UUID | None = None,
        name: str | None = None, address: str | None = None, description: str | None = None,
        is_active: bool | None = None,
    ) -> Restaurant:
        actor.require_role(UserRole.ADMIN)
        changes = {
            field: value for field, value in {
                "owner_id": owner_id,
                "name": name.strip() if name is not None else None,
                "address": address.strip() if address is not None else None,
                "description": description, "is_active": is_active,
            }.items() if value is not None
        }
        if not changes:
            raise ErrInvalidInput("Provide at least one restaurant field")
        with self.transaction() as repos:
            if owner_id is not None:
                self._check_owner(lock_actor(repos, actor, owner_id)[owner_id].role)
            else:
                lock_actor(repos, actor)
            restaurant = repos.restaurants.get_by_id(restaurant_id, for_update=True)
            updated = restaurant.model_copy(update=changes)
            repos.restaurants.update(updated)
            return repos.restaurants.get_by_id(restaurant_id)

    def list_menu(self, actor: Actor, restaurant_id: UUID, limit: int, offset: int) -> list[MenuItem]:
        with self.transaction() as repos:
            self._managed_restaurant(repos, actor, restaurant_id, for_share=True)
            return repos.menu_items.list_by_restaurant(restaurant_id, limit, offset)

    def get_menu_item(self, actor: Actor, restaurant_id: UUID, item_id: UUID) -> MenuItem:
        with self.transaction() as repos:
            self._managed_restaurant(repos, actor, restaurant_id, for_share=True)
            return self._menu_item(repos, restaurant_id, item_id)

    def create_menu_item(
        self, actor: Actor, restaurant_id: UUID, *, name: str, price: Decimal,
        description: str | None, is_available: bool,
    ) -> MenuItem:
        with self.transaction() as repos:
            lock_actor(repos, actor)
            self._managed_restaurant(repos, actor, restaurant_id, for_share=True)
            return repos.menu_items.create(
                restaurant_id=restaurant_id, name=name.strip(), price=price,
                description=description, is_available=is_available,
            )

    def replace_menu_item(
        self, actor: Actor, restaurant_id: UUID, item_id: UUID, *, name: str, price: Decimal,
        description: str | None, is_available: bool,
    ) -> MenuItem:
        with self.transaction() as repos:
            lock_actor(repos, actor)
            self._managed_restaurant(repos, actor, restaurant_id, for_share=True)
            item = self._menu_item(repos, restaurant_id, item_id)
            repos.menu_items.update(item.model_copy(update={
                "name": name.strip(), "price": price, "description": description,
                "is_available": is_available,
            }))
            return repos.menu_items.get_by_id(item_id)

    def delete_menu_item(self, actor: Actor, restaurant_id: UUID, item_id: UUID) -> None:
        with self.transaction() as repos:
            lock_actor(repos, actor)
            self._managed_restaurant(repos, actor, restaurant_id, for_share=True)
            self._menu_item(repos, restaurant_id, item_id)
            repos.menu_items.delete(item_id)

    @staticmethod
    def _check_owner(role: UserRole) -> None:
        if role != UserRole.RESTAURANT:
            raise ErrInvalidInput("The owner must have the restaurant role")

    @staticmethod
    def _managed_restaurant(
        repos: Repositories, actor: Actor, restaurant_id: UUID, *, for_share: bool = False,
    ) -> Restaurant:
        actor.require_role(UserRole.ADMIN, UserRole.RESTAURANT)
        restaurant = repos.restaurants.get_by_id(restaurant_id, for_share=for_share)
        if actor.role == UserRole.RESTAURANT and restaurant.owner_id != actor.id:
            raise ErrForbidden("This restaurant belongs to another account")
        return restaurant

    @staticmethod
    def _menu_item(repos: Repositories, restaurant_id: UUID, item_id: UUID) -> MenuItem:
        item = repos.menu_items.get_by_id(item_id)
        if item.restaurant_id != restaurant_id:
            raise ErrNotFound("Menu item not found")
        return item
