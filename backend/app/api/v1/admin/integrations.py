from fastapi import APIRouter, Depends, Request

from app.api.deps import get_current_admin_user, get_tvet_prime_client
from app.integrations.tvet_prime_client import TvetPrimeClient
from app.schemas.integration import IntegrationHealthData, IntegrationHealthResponse


router = APIRouter(
    prefix="/integrations",
    tags=["admin integrations"],
    dependencies=[Depends(get_current_admin_user)],
)


@router.get("/tvet-prime/health", response_model=IntegrationHealthResponse)
def tvet_prime_health(
    request: Request,
    client: TvetPrimeClient = Depends(get_tvet_prime_client),
) -> IntegrationHealthResponse:
    health = client.health(request_id=request.state.request_id)
    return IntegrationHealthResponse(
        data=IntegrationHealthData(status=health.status),
        request_id=request.state.request_id,
    )
