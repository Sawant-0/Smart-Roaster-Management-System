from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.core.deps import get_current_user
from app.database.session import get_db
from app.models import User
from app.services.report_exporter import export_conflicts_csv, export_roster_csv, export_roster_excel

router = APIRouter(prefix="/api/reports", tags=["Reports & Exports"])


@router.get("/rosters/{roster_id}/csv")
def download_roster_csv(
    roster_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    try:
        filename, content = export_roster_csv(db, roster_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return Response(
        content=content,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/rosters/{roster_id}/conflicts-csv")
def download_conflicts_csv(
    roster_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    try:
        filename, content = export_conflicts_csv(db, roster_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return Response(
        content=content,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/rosters/{roster_id}/excel")
def download_roster_excel(
    roster_id: int,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    try:
        filename, content = export_roster_excel(db, roster_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
    return Response(
        content=content,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
