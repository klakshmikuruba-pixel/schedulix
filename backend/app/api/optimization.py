from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.exceptions import NotFoundError
from app.database.session import get_db
from app.models import SchedulingJob
from app.optimization.optimizer import run_soft_optimization
from app.schemas.scheduling import OptimizationRequest

router = APIRouter(prefix="/api/optimization", tags=["Soft Optimization"])


@router.post("/run")
def run_optimization(payload: OptimizationRequest, db: Session = Depends(get_db)) -> dict:
    """Execute soft-constraint optimization on an existing valid timetable."""
    return run_soft_optimization(db, payload)


@router.get("/results/{job_id}")
def get_optimization_result(job_id: int, db: Session = Depends(get_db)) -> dict:
    """Fetch stored before-and-after optimization comparison for a job."""
    job = db.get(SchedulingJob, job_id)
    if not job or job.job_type != "optimize":
        raise NotFoundError("OptimizationResult", job_id)
    return {
        "job_id": job.id,
        "status": job.status,
        "solver_status": job.solver_status,
        "message": job.message,
        **(job.result_summary or {}),
    }
