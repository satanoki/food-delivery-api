from dataclasses import dataclass
from uuid import UUID

from app.domain.errors import ErrForbidden
from app.domain.models import UserRole


@dataclass(frozen=True)
class Actor:
    id: UUID
    role: UserRole

    def require_role(self, *roles: UserRole) -> None:
        if self.role not in roles:
            raise ErrForbidden("This operation is unavailable for the current role")
