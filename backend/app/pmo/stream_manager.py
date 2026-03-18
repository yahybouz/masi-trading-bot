"""
StreamManager — Gestion des streams de développement PMO
MASI Trading Bot
"""

import logging
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Dict, List, Optional

logger = logging.getLogger(__name__)


class StreamStatus(str, Enum):
    PLANNED = "planned"
    ACTIVE = "active"
    BLOCKED = "blocked"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


@dataclass
class AgentAssignment:
    """Assignation d'un agent à un stream."""
    agent_role: str
    assigned_at: datetime = field(default_factory=datetime.utcnow)
    active: bool = True


@dataclass
class Stream:
    """
    Représente un stream de développement (ex: data-ingestion, ml-models, etc.).
    """
    name: str
    budget_mad: float
    agents: List[str] = field(default_factory=list)
    status: StreamStatus = StreamStatus.PLANNED
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    spent_mad: float = 0.0
    description: str = ""
    milestones_total: int = 0
    milestones_done: int = 0
    assignments: List[AgentAssignment] = field(default_factory=list)

    @property
    def remaining_budget_mad(self) -> float:
        return self.budget_mad - self.spent_mad

    @property
    def budget_consumption_rate(self) -> float:
        if self.budget_mad == 0:
            return 0.0
        return self.spent_mad / self.budget_mad

    @property
    def milestone_completion_rate(self) -> float:
        if self.milestones_total == 0:
            return 0.0
        return self.milestones_done / self.milestones_total

    @property
    def active_agents(self) -> List[str]:
        return [a.agent_role for a in self.assignments if a.active]

    def to_dict(self) -> Dict:
        return {
            "name": self.name,
            "status": self.status.value,
            "budget_mad": self.budget_mad,
            "spent_mad": round(self.spent_mad, 2),
            "remaining_budget_mad": round(self.remaining_budget_mad, 2),
            "budget_consumption_rate": round(self.budget_consumption_rate, 4),
            "agents": self.agents,
            "active_agents": self.active_agents,
            "description": self.description,
            "milestones_total": self.milestones_total,
            "milestones_done": self.milestones_done,
            "milestone_completion_rate": round(self.milestone_completion_rate, 4),
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
        }


class StreamManager:
    """
    Gestionnaire des streams de développement du projet MASI Trading Bot.

    Orchestre les streams actifs, les assignations d'agents, et calcule
    les KPIs globaux du projet.
    """

    def __init__(self):
        self.streams: Dict[str, Stream] = {}

    # ------------------------------------------------------------------
    # Stream lifecycle
    # ------------------------------------------------------------------

    def create_stream(
        self,
        name: str,
        budget: float,
        agents: Optional[List[str]] = None,
        description: str = "",
        milestones_total: int = 0,
    ) -> Stream:
        """
        Crée un nouveau stream de développement.

        Args:
            name: Identifiant unique du stream
            budget: Budget alloué en MAD
            agents: Liste des rôles d'agents initiaux
            description: Description courte du stream
            milestones_total: Nombre de milestones planifiés

        Returns:
            Stream créé

        Raises:
            ValueError: Si un stream avec ce nom existe déjà ou paramètres invalides
        """
        if name in self.streams:
            raise ValueError(f"Stream '{name}' existe déjà.")
        if budget < 0:
            raise ValueError(f"Le budget ne peut pas être négatif: {budget}")

        stream = Stream(
            name=name,
            budget_mad=budget,
            agents=agents or [],
            description=description,
            milestones_total=milestones_total,
        )
        self.streams[name] = stream
        logger.info("Stream créé: '%s' — %.2f MAD", name, budget)
        return stream

    def get_stream_status(self, name: str) -> Dict:
        """
        Retourne le statut complet d'un stream.

        Args:
            name: Nom du stream

        Returns:
            Dict avec le statut détaillé

        Raises:
            KeyError: Si le stream n'existe pas
        """
        if name not in self.streams:
            raise KeyError(f"Stream '{name}' introuvable.")
        return self.streams[name].to_dict()

    def update_stream_status(self, name: str, status: StreamStatus) -> Stream:
        """Met à jour le statut d'un stream."""
        if name not in self.streams:
            raise KeyError(f"Stream '{name}' introuvable.")
        stream = self.streams[name]
        stream.status = status
        stream.updated_at = datetime.utcnow()
        logger.info("Stream '%s' → statut: %s", name, status.value)
        return stream

    def record_stream_expense(self, name: str, amount: float) -> Stream:
        """Enregistre une dépense sur un stream."""
        if name not in self.streams:
            raise KeyError(f"Stream '{name}' introuvable.")
        if amount < 0:
            raise ValueError(f"Montant invalide: {amount}")
        stream = self.streams[name]
        stream.spent_mad += amount
        stream.updated_at = datetime.utcnow()
        return stream

    def complete_milestone(self, name: str) -> Stream:
        """Marque un milestone comme terminé."""
        if name not in self.streams:
            raise KeyError(f"Stream '{name}' introuvable.")
        stream = self.streams[name]
        if stream.milestones_done >= stream.milestones_total:
            raise ValueError(
                f"Tous les milestones sont déjà terminés pour '{name}'."
            )
        stream.milestones_done += 1
        stream.updated_at = datetime.utcnow()
        return stream

    # ------------------------------------------------------------------
    # Agent allocation
    # ------------------------------------------------------------------

    def allocate_agent(self, agent_role: str, stream: str) -> AgentAssignment:
        """
        Assigne un agent à un stream.

        Args:
            agent_role: Rôle de l'agent (ex: 'data-engineer', 'ml-engineer')
            stream: Nom du stream cible

        Returns:
            AgentAssignment créée

        Raises:
            KeyError: Si le stream n'existe pas
            ValueError: Si l'agent est déjà assigné activement
        """
        if stream not in self.streams:
            raise KeyError(f"Stream '{stream}' introuvable.")

        s = self.streams[stream]

        # Vérifier doublon actif
        existing = next(
            (a for a in s.assignments if a.agent_role == agent_role and a.active),
            None,
        )
        if existing:
            raise ValueError(
                f"Agent '{agent_role}' déjà assigné activement au stream '{stream}'."
            )

        assignment = AgentAssignment(agent_role=agent_role)
        s.assignments.append(assignment)
        if agent_role not in s.agents:
            s.agents.append(agent_role)
        s.updated_at = datetime.utcnow()

        logger.info("Agent '%s' assigné au stream '%s'", agent_role, stream)
        return assignment

    def deallocate_agent(self, agent_role: str, stream: str) -> bool:
        """Désassigne un agent d'un stream (soft deactivation)."""
        if stream not in self.streams:
            raise KeyError(f"Stream '{stream}' introuvable.")

        s = self.streams[stream]
        for assignment in s.assignments:
            if assignment.agent_role == agent_role and assignment.active:
                assignment.active = False
                s.updated_at = datetime.utcnow()
                logger.info("Agent '%s' désassigné du stream '%s'", agent_role, stream)
                return True
        return False

    # ------------------------------------------------------------------
    # KPIs
    # ------------------------------------------------------------------

    def get_kpis(self) -> Dict:
        """
        Calcule les KPIs globaux de tous les streams.

        Returns:
            Dict avec KPIs globaux et par stream
        """
        total_budget = sum(s.budget_mad for s in self.streams.values())
        total_spent = sum(s.spent_mad for s in self.streams.values())
        total_milestones = sum(s.milestones_total for s in self.streams.values())
        total_done = sum(s.milestones_done for s in self.streams.values())

        by_status: Dict[str, int] = {status.value: 0 for status in StreamStatus}
        all_agents: set = set()

        for s in self.streams.values():
            by_status[s.status.value] += 1
            all_agents.update(s.active_agents)

        return {
            "summary": {
                "total_streams": len(self.streams),
                "streams_by_status": by_status,
                "active_streams": by_status[StreamStatus.ACTIVE.value],
                "total_budget_mad": round(total_budget, 2),
                "total_spent_mad": round(total_spent, 2),
                "total_remaining_mad": round(total_budget - total_spent, 2),
                "global_budget_consumption_rate": round(
                    total_spent / total_budget, 4
                ) if total_budget else 0,
                "total_milestones": total_milestones,
                "milestones_completed": total_done,
                "global_milestone_rate": round(
                    total_done / total_milestones, 4
                ) if total_milestones else 0,
                "unique_active_agents": len(all_agents),
                "active_agent_roles": sorted(all_agents),
            },
            "streams": {
                name: stream.to_dict()
                for name, stream in self.streams.items()
            },
            "generated_at": datetime.utcnow().isoformat(),
        }

    def list_streams(self) -> List[Dict]:
        """Retourne la liste de tous les streams."""
        return [s.to_dict() for s in self.streams.values()]
