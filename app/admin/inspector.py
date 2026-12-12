"""Admin and demo endpoints (AS-1, AS-2, AS-3 in docs/ui-screens.md & Appendix D).

All admin routes require `ADMIN_TOKEN` and are disabled when `DEMO_MODE` is false.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, status

from app.config import Settings, get_settings
from app.memory import space_for

router = APIRouter(prefix="/admin", tags=["admin"])


def require_admin(
    settings: Annotated[Settings, Depends(get_settings)],
    x_admin_token: Annotated[str | None, Header()] = None,
) -> Settings:
    """Verify DEMO_MODE is enabled and the caller supplied a valid ADMIN_TOKEN."""
    if not settings.demo_mode:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Admin endpoints are disabled when DEMO_MODE is false.",
        )
    if not settings.admin_token or x_admin_token != settings.admin_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing X-Admin-Token header.",
        )
    return settings


AdminSettings = Annotated[Settings, Depends(require_admin)]


@router.get("/farmers/{farmer_id}/memories")
def get_farmer_memories(
    farmer_id: str,
    _: AdminSettings,
) -> dict[str, object]:
    """AS-1 Memory inspector timeline stub."""
    return {
        "farmer_id": farmer_id,
        "space": space_for(farmer_id),
        "memories": [],
    }


@router.get("/farmers/{farmer_id}/trace")
def get_farmer_trace(
    farmer_id: str,
    _: AdminSettings,
) -> dict[str, object]:
    """AS-2 Turn trace inspector stub."""
    return {
        "farmer_id": farmer_id,
        "traces": [],
    }


@router.post("/demo/reset")
def demo_reset(
    farmer_id: str,
    _: AdminSettings,
) -> dict[str, object]:
    """AS-3 Reset a test farmer."""
    return {"status": "stub", "action": "reset", "farmer_id": farmer_id}


@router.post("/demo/followup-now")
def demo_followup_now(
    farmer_id: str,
    _: AdminSettings,
) -> dict[str, object]:
    """AS-3 Trigger a due follow-up immediately."""
    return {"status": "stub", "action": "followup-now", "farmer_id": farmer_id}


@router.post("/demo/alert")
def demo_alert(
    region: str,
    _: AdminSettings,
) -> dict[str, object]:
    """AS-3 Inject a simulated weather/cyclone alert."""
    return {"status": "stub", "action": "alert", "region": region, "simulated": True}
