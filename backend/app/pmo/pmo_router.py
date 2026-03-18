"""
PMO Router — API FastAPI pour le module PMO
MASI Trading Bot
"""

from datetime import datetime
from typing import Any, Dict, Optional

from fastapi import APIRouter, Body, Depends, HTTPException, status
from pydantic import BaseModel, Field

from .budget_manager import BudgetManager
from .stream_manager import StreamManager, StreamStatus
from .config import BUDGET_CONFIG

router = APIRouter(prefix="/pmo", tags=["PMO"])

# ---------------------------------------------------------------------------
# Dependency injection — singletons partagés
# ---------------------------------------------------------------------------

_budget_manager: Optional[BudgetManager] = None
_stream_manager: Optional[StreamManager] = None


def get_budget_manager() -> BudgetManager:
    global _budget_manager
    if _budget_manager is None:
        _budget_manager = BudgetManager()
    return _budget_manager


def get_stream_manager() -> StreamManager:
    global _stream_manager
    if _stream_manager is None:
        _stream_manager = StreamManager()
    return _stream_manager


# ---------------------------------------------------------------------------
# Request / Response schemas
# ---------------------------------------------------------------------------

class ExpenseRequest(BaseModel):
    category: str = Field(..., example="infrastructure")
    amount: float = Field(..., gt=0, example=150.0)
    description: str = Field(..., example="AWS EC2 instance mensuelle")


class AllocationRequest(BaseModel):
    from_category: str = Field(..., example="reserve")
    to_category: str = Field(..., example="external_apis")
    amount: float = Field(..., gt=0, example=500.0)


class CreateStreamRequest(BaseModel):
    name: str = Field(..., example="data-ingestion")
    budget_mad: float = Field(..., ge=0, example=2000.0)
    agents: list[str] = Field(default_factory=list, example=["data-engineer"])
    description: str = Field(default="", example="Stream ingestion données marché")
    milestones_total: int = Field(default=0, ge=0, example=5)


class AllocateAgentRequest(BaseModel):
    agent_role: str = Field(..., example="ml-engineer")
    stream: str = Field(..., example="ml-models")


class UpdateStreamStatusRequest(BaseModel):
    status: StreamStatus


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@router.get("/budget", summary="État du budget mensuel")
def get_budget(
    bm: BudgetManager = Depends(get_budget_manager),
) -> Dict[str, Any]:
    """Retourne l'état complet du budget PMO pour le mois en cours."""
    return bm.get_summary()


@router.post("/budget/expense", status_code=status.HTTP_201_CREATED,
             summary="Enregistrer une dépense")
def record_expense(
    req: ExpenseRequest,
    bm: BudgetManager = Depends(get_budget_manager),
) -> Dict[str, Any]:
    """Enregistre une dépense dans une catégorie budgétaire."""
    try:
        expense = bm.record_expense(req.category, req.amount, req.description)
        return {
            "status": "recorded",
            "expense": {
                "category": expense.category,
                "amount": expense.amount,
                "description": expense.description,
                "timestamp": expense.timestamp.isoformat(),
            },
            "alloc_after": bm.get_summary()["categories"].get(req.category),
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/budget/allocate", summary="Transférer du budget entre catégories")
def negotiate_allocation(
    req: AllocationRequest,
    bm: BudgetManager = Depends(get_budget_manager),
) -> Dict[str, Any]:
    """Transfère un montant d'une catégorie budgétaire à une autre (négociation)."""
    try:
        new_allocs = bm.negotiate_allocation(
            req.from_category, req.to_category, req.amount
        )
        return {
            "status": "transferred",
            "amount_mad": req.amount,
            "new_allocations": new_allocs,
        }
    except (ValueError, PermissionError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/budget/forecast", summary="Prévision fin de mois")
def budget_forecast(
    bm: BudgetManager = Depends(get_budget_manager),
) -> Dict[str, Any]:
    """Retourne la prévision de consommation à la fin du mois courant."""
    return bm.forecast_end_of_month()


@router.get("/streams", summary="Liste tous les streams")
def list_streams(
    sm: StreamManager = Depends(get_stream_manager),
) -> Dict[str, Any]:
    """Retourne la liste de tous les streams de développement."""
    return {"streams": sm.list_streams(), "total": len(sm.streams)}


@router.post("/streams", status_code=status.HTTP_201_CREATED,
             summary="Créer un stream")
def create_stream(
    req: CreateStreamRequest,
    sm: StreamManager = Depends(get_stream_manager),
) -> Dict[str, Any]:
    """Crée un nouveau stream de développement."""
    try:
        stream = sm.create_stream(
            name=req.name,
            budget=req.budget_mad,
            agents=req.agents,
            description=req.description,
            milestones_total=req.milestones_total,
        )
        return {"status": "created", "stream": stream.to_dict()}
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc))


@router.get("/streams/{name}", summary="Statut d'un stream")
def get_stream(
    name: str,
    sm: StreamManager = Depends(get_stream_manager),
) -> Dict[str, Any]:
    """Retourne le statut détaillé d'un stream spécifique."""
    try:
        return sm.get_stream_status(name)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.patch("/streams/{name}/status", summary="Mettre à jour le statut d'un stream")
def update_stream_status(
    name: str,
    req: UpdateStreamStatusRequest,
    sm: StreamManager = Depends(get_stream_manager),
) -> Dict[str, Any]:
    """Met à jour le statut d'un stream (planned/active/blocked/completed/cancelled)."""
    try:
        stream = sm.update_stream_status(name, req.status)
        return {"status": "updated", "stream": stream.to_dict()}
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc))


@router.post("/streams/agent/allocate", summary="Assigner un agent à un stream")
def allocate_agent(
    req: AllocateAgentRequest,
    sm: StreamManager = Depends(get_stream_manager),
) -> Dict[str, Any]:
    """Assigne un agent (par rôle) à un stream de développement."""
    try:
        assignment = sm.allocate_agent(req.agent_role, req.stream)
        return {
            "status": "assigned",
            "agent_role": assignment.agent_role,
            "stream": req.stream,
            "assigned_at": assignment.assigned_at.isoformat(),
        }
    except (KeyError, ValueError) as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.get("/kpis", summary="KPIs globaux")
def get_kpis(
    sm: StreamManager = Depends(get_stream_manager),
    bm: BudgetManager = Depends(get_budget_manager),
) -> Dict[str, Any]:
    """Retourne les KPIs globaux du projet (streams + budget)."""
    kpis = sm.get_kpis()
    kpis["budget"] = bm.get_summary()
    return kpis


@router.get("/report", summary="Générer un rapport PMO complet")
def generate_report(
    bm: BudgetManager = Depends(get_budget_manager),
    sm: StreamManager = Depends(get_stream_manager),
) -> Dict[str, Any]:
    """Génère un rapport PMO complet (budget + streams + KPIs + prévisions)."""
    return {
        "report_date": datetime.utcnow().isoformat(),
        "budget": bm.get_summary(),
        "forecast": bm.forecast_end_of_month(),
        "burn_rate": bm.get_burn_rate(),
        "streams": sm.list_streams(),
        "kpis": sm.get_kpis()["summary"],
    }


@router.post("/report/send", summary="Envoyer le rapport hebdomadaire Telegram")
def send_weekly_report(
    bm: BudgetManager = Depends(get_budget_manager),
) -> Dict[str, Any]:
    """Envoie le rapport PMO hebdomadaire via Telegram."""
    success = bm.send_weekly_report()
    if success:
        return {"status": "sent", "message": "Rapport Telegram envoyé avec succès."}
    raise HTTPException(
        status_code=503,
        detail="Échec d'envoi Telegram. Vérifiez TELEGRAM_BOT_TOKEN et TELEGRAM_CHAT_ID.",
    )
