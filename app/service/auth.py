from secrets import token_bytes
from time import time
from uuid import UUID

import bcrypt
import jwt

from app.domain.actor import Actor
from app.domain.errors import ErrAlreadyExists, ErrConflict, ErrNotFound, ErrUnauthorized
from app.domain.models import User, UserRole
from app.repository.interfaces import Repositories, RepositoryTransaction

JWT_ALGORITHM = "HS256"


def verify_actor_role(actor: Actor, user: User) -> None:
    if user.role != actor.role:
        raise ErrUnauthorized("The account role has changed. Sign in again")


def lock_actor(repos: Repositories, actor: Actor, *account_ids: UUID) -> dict[UUID, User]:
    # Role changes and operations involving multiple accounts lock IDs in the same order.
    accounts = {
        account_id: repos.users.get_by_id(account_id, for_share=True)
        for account_id in sorted({actor.id, *account_ids})
    }
    verify_actor_role(actor, accounts[actor.id])
    return accounts


class AuthService:
    def __init__(
        self, repos: Repositories, transaction: RepositoryTransaction, secret: str, ttl: int,
    ) -> None:
        self.repos = repos
        self.transaction = transaction
        self.secret = secret
        self.ttl = ttl
        self.dummy_hash = bcrypt.hashpw(token_bytes(32), bcrypt.gensalt())

    def register(self, email: str, full_name: str, password: str) -> User:
        password_hash = bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("ascii")
        try:
            return self.repos.users.create(
                email=email, full_name=full_name.strip(), password_hash=password_hash,
            )
        except ErrAlreadyExists:
            raise ErrAlreadyExists("Email is already registered") from None

    def login(self, email: str, password: str) -> str:
        try:
            user = self.repos.users.get_by_email(email)
        except ErrNotFound:
            user = None
        try:
            valid = bcrypt.checkpw(
                password.encode("utf-8"),
                user.password_hash.encode("utf-8") if user else self.dummy_hash,
            )
        except ValueError:
            # Accounts from earlier labs may have placeholder password hashes.
            bcrypt.checkpw(password.encode("utf-8"), self.dummy_hash)
            valid = False
        if user is None or not valid:
            raise ErrUnauthorized("Invalid email or password")
        issued_at = int(time())
        return jwt.encode({
            "sub": str(user.id), "role": user.role.value, "iat": issued_at,
            "exp": issued_at + self.ttl,
        }, self.secret, algorithm=JWT_ALGORITHM)

    def authenticate(self, token: str) -> tuple[Actor, int]:
        try:
            claims = jwt.decode(
                token, self.secret, algorithms=[JWT_ALGORITHM],
                options={"require": ["sub", "role", "iat", "exp"]},
            )
            if (
                type(claims["iat"]) is not int or type(claims["exp"]) is not int
                or not 1 <= claims["exp"] - claims["iat"] <= self.ttl
            ):
                raise ValueError("Invalid token lifetime")
            actor = Actor(UUID(claims["sub"]), UserRole(claims["role"]))
        except (jwt.InvalidTokenError, ValueError, TypeError, OverflowError):
            raise ErrUnauthorized("Invalid or expired token") from None
        try:
            user = self.repos.users.get_by_id(actor.id)
        except ErrNotFound:
            raise ErrUnauthorized("Invalid or expired token") from None
        verify_actor_role(actor, user)
        return actor, claims["exp"]

    def update_role(self, actor: Actor, user_id: UUID, role: UserRole) -> User:
        actor.require_role(UserRole.ADMIN)
        with self.transaction() as repos:
            accounts = {
                account_id: repos.users.get_by_id(account_id, for_update=True)
                for account_id in sorted({actor.id, user_id})
            }
            verify_actor_role(actor, accounts[actor.id])
            user = accounts[user_id]
            if user.role == role:
                return user
            if user.role == UserRole.RESTAURANT:
                if repos.restaurants.list(1, 0, owner_id=user.id):
                    raise ErrConflict("The account still owns a restaurant")
            if user.role in {UserRole.USER, UserRole.COURIER}:
                if repos.orders.has_open_orders(user.id, user.role):
                    raise ErrConflict("The account still participates in open orders")
            return repos.users.update_role(user.id, role)
