from uuid import UUID

from fastapi import APIRouter, Request, Response

from app.controller.dependencies import Auth, CurrentActor
from app.controller.errors import ERROR_RESPONSES
from app.controller.json_route import JsonRoute
from app.dto.auth import LoginRequest, RegisterRequest, TokenResponse, UpdateUserRoleRequest, UserResponse

router = APIRouter(prefix="/api/v1", route_class=JsonRoute, responses=ERROR_RESPONSES)


@router.post(
    "/auth/register", status_code=201, response_model=UserResponse,
    tags=["Auth"], operation_id="registerUser",
)
def register(body: RegisterRequest, service: Auth, request: Request, response: Response) -> UserResponse:
    user = service.register(body.email, body.full_name, body.password)
    response.headers["Location"] = request.url_for("update_user_role", userId=user.id).path
    return UserResponse.model_validate(user)


@router.post("/auth/login", response_model=TokenResponse, tags=["Auth"], operation_id="loginUser")
def login(body: LoginRequest, service: Auth) -> TokenResponse:
    return TokenResponse(access_token=service.login(body.email, body.password), expires_in=service.ttl)


@router.patch(
    "/users/{userId}", response_model=UserResponse, tags=["Users"], operation_id="updateUserRole",
)
def update_user_role(
    userId: UUID, body: UpdateUserRoleRequest, actor: CurrentActor, service: Auth,
) -> UserResponse:
    return UserResponse.model_validate(service.update_role(actor, userId, body.role))
