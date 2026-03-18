"""
BudgetManager — Gestion du budget mensuel PMO
MASI Trading Bot
"""

import os
import logging
from dataclasses import dataclass, field
from datetime import datetime, date
from typing import Dict, List, Optional
import httpx

from .config import BUDGET_CONFIG, TELEGRAM_CONFIG

logger = logging.getLogger(__name__)


@dataclass
class Expense:
    """Représente une dépense enregistrée."""
    category: str
    amount: float
    description: str
    timestamp: datetime = field(default_factory=datetime.utcnow)


@dataclass
class BudgetAllocation:
    """Allocation budgétaire pour une catégorie."""
    category: str
    allocated_mad: float          # Montant alloué en MAD
    spent_mad: float = 0.0        # Montant dépensé
    expenses: List[Expense] = field(default_factory=list)

    @property
    def remaining_mad(self) -> float:
        return self.allocated_mad - self.spent_mad

    @property
    def consumption_rate(self) -> float:
        """Taux de consommation (0.0 → 1.0)."""
        if self.allocated_mad == 0:
            return 0.0
        return self.spent_mad / self.allocated_mad

    @property
    def is_over_alert_threshold(self) -> bool:
        return self.consumption_rate >= BUDGET_CONFIG["alert_threshold"]


class BudgetManager:
    """
    Gestionnaire de budget mensuel.

    Gère les allocations par catégorie (infrastructure, external_apis, reserve),
    enregistre les dépenses, calcule le burn rate et envoie des rapports Telegram.
    """

    def __init__(self, config: Optional[Dict] = None):
        self.config = config or BUDGET_CONFIG
        self.total_monthly_mad: float = self.config["total_monthly_mad"]
        self.alert_threshold: float = self.config["alert_threshold"]
        self.negotiation_enabled: bool = self.config.get("negotiation_enabled", True)
        self.month_start: date = date.today().replace(day=1)

        # Initialiser les allocations depuis la config
        self.allocations: Dict[str, BudgetAllocation] = {}
        for category, ratio in self.config["allocations"].items():
            self.allocations[category] = BudgetAllocation(
                category=category,
                allocated_mad=round(self.total_monthly_mad * ratio, 2),
            )

    # ------------------------------------------------------------------
    # Core operations
    # ------------------------------------------------------------------

    def record_expense(self, category: str, amount: float, description: str) -> Expense:
        """
        Enregistre une dépense dans une catégorie budgétaire.

        Args:
            category: Catégorie (ex: 'infrastructure', 'external_apis', 'reserve')
            amount: Montant en MAD (doit être positif)
            description: Description de la dépense

        Returns:
            Expense créée

        Raises:
            ValueError: Si la catégorie est inconnue ou le montant invalide
        """
        if category not in self.allocations:
            raise ValueError(
                f"Catégorie inconnue: '{category}'. "
                f"Catégories valides: {list(self.allocations.keys())}"
            )
        if amount <= 0:
            raise ValueError(f"Le montant doit être positif, reçu: {amount}")

        expense = Expense(category=category, amount=amount, description=description)
        alloc = self.allocations[category]
        alloc.spent_mad += amount
        alloc.expenses.append(expense)

        logger.info(
            "Dépense enregistrée: %.2f MAD [%s] — %s",
            amount, category, description,
        )

        # Alerte automatique si > seuil
        if alloc.is_over_alert_threshold:
            self._trigger_alert(alloc)

        return expense

    def get_burn_rate(self) -> Dict[str, float]:
        """
        Calcule le taux de consommation mensuel par catégorie.

        Returns:
            Dict {category: burn_rate_daily_mad} — consommation quotidienne moyenne
        """
        today = date.today()
        days_elapsed = max((today - self.month_start).days, 1)

        burn_rates = {}
        for cat, alloc in self.allocations.items():
            burn_rates[cat] = round(alloc.spent_mad / days_elapsed, 4)

        total_spent = sum(a.spent_mad for a in self.allocations.values())
        burn_rates["total"] = round(total_spent / days_elapsed, 4)

        return burn_rates

    def forecast_end_of_month(self) -> Dict[str, float]:
        """
        Prévision de consommation à la fin du mois.

        Returns:
            Dict {category: forecast_mad} — montant prévu consommé à fin de mois
        """
        today = date.today()
        import calendar
        days_in_month = calendar.monthrange(today.year, today.month)[1]
        days_elapsed = max((today - self.month_start).days, 1)
        days_remaining = days_in_month - (today - self.month_start).days

        burn_rates = self.get_burn_rate()
        forecast = {}

        for cat, alloc in self.allocations.items():
            daily_rate = burn_rates.get(cat, 0.0)
            projected_total = alloc.spent_mad + (daily_rate * days_remaining)
            forecast[cat] = {
                "current_spend": round(alloc.spent_mad, 2),
                "projected_total": round(projected_total, 2),
                "allocated": alloc.allocated_mad,
                "projected_overage": round(
                    max(0, projected_total - alloc.allocated_mad), 2
                ),
                "days_remaining": days_remaining,
            }

        total_spent = sum(a.spent_mad for a in self.allocations.values())
        total_daily = burn_rates.get("total", 0.0)
        forecast["total"] = {
            "current_spend": round(total_spent, 2),
            "projected_total": round(total_spent + total_daily * days_remaining, 2),
            "allocated": self.total_monthly_mad,
            "days_remaining": days_remaining,
        }

        return forecast

    def negotiate_allocation(
        self, from_cat: str, to_cat: str, amount: float
    ) -> Dict[str, float]:
        """
        Transfère un montant d'une catégorie à une autre.

        Args:
            from_cat: Catégorie source
            to_cat: Catégorie destination
            amount: Montant à transférer (MAD)

        Returns:
            Nouvelles allocations {from_cat: new_alloc, to_cat: new_alloc}

        Raises:
            PermissionError: Si la négociation est désactivée
            ValueError: Si les paramètres sont invalides
        """
        if not self.negotiation_enabled:
            raise PermissionError("La négociation budgétaire est désactivée.")

        for cat, label in [(from_cat, "source"), (to_cat, "destination")]:
            if cat not in self.allocations:
                raise ValueError(f"Catégorie {label} inconnue: '{cat}'")

        if amount <= 0:
            raise ValueError(f"Le montant de transfert doit être positif: {amount}")

        source = self.allocations[from_cat]
        if source.remaining_mad < amount:
            raise ValueError(
                f"Solde insuffisant dans '{from_cat}': "
                f"{source.remaining_mad:.2f} MAD disponible, "
                f"{amount:.2f} MAD demandé."
            )

        source.allocated_mad -= amount
        self.allocations[to_cat].allocated_mad += amount

        logger.info(
            "Transfert budgétaire: %.2f MAD de '%s' vers '%s'",
            amount, from_cat, to_cat,
        )

        return {
            from_cat: self.allocations[from_cat].allocated_mad,
            to_cat: self.allocations[to_cat].allocated_mad,
        }

    def get_summary(self) -> Dict:
        """Retourne un résumé complet du budget."""
        total_spent = sum(a.spent_mad for a in self.allocations.values())
        return {
            "month": self.month_start.strftime("%Y-%m"),
            "total_monthly_mad": self.total_monthly_mad,
            "total_spent_mad": round(total_spent, 2),
            "total_remaining_mad": round(self.total_monthly_mad - total_spent, 2),
            "global_consumption_rate": round(
                total_spent / self.total_monthly_mad, 4
            ) if self.total_monthly_mad else 0,
            "categories": {
                cat: {
                    "allocated_mad": alloc.allocated_mad,
                    "spent_mad": round(alloc.spent_mad, 2),
                    "remaining_mad": round(alloc.remaining_mad, 2),
                    "consumption_rate": round(alloc.consumption_rate, 4),
                    "alert": alloc.is_over_alert_threshold,
                    "expenses_count": len(alloc.expenses),
                }
                for cat, alloc in self.allocations.items()
            },
            "burn_rate": self.get_burn_rate(),
        }

    # ------------------------------------------------------------------
    # Reporting
    # ------------------------------------------------------------------

    def send_weekly_report(self) -> bool:
        """
        Envoie un rapport hebdomadaire Telegram.

        Returns:
            True si envoyé avec succès, False sinon.
        """
        bot_token = os.environ.get("TELEGRAM_BOT_TOKEN", TELEGRAM_CONFIG["bot_token"])
        chat_id = os.environ.get("TELEGRAM_CHAT_ID", TELEGRAM_CONFIG["chat_id"])

        if not bot_token or not chat_id:
            logger.warning(
                "TELEGRAM_BOT_TOKEN ou TELEGRAM_CHAT_ID non configuré — rapport non envoyé."
            )
            return False

        summary = self.get_summary()
        forecast = self.forecast_end_of_month()

        lines = [
            "📊 *Rapport PMO Hebdomadaire — MASI Trading Bot*",
            f"📅 Mois: `{summary['month']}`",
            "",
            f"💰 Budget total: `{summary['total_monthly_mad']:,.0f} MAD`",
            f"📉 Dépensé: `{summary['total_spent_mad']:,.2f} MAD` "
            f"({summary['global_consumption_rate']*100:.1f}%)",
            f"💵 Restant: `{summary['total_remaining_mad']:,.2f} MAD`",
            "",
            "*Détail par catégorie:*",
        ]

        for cat, data in summary["categories"].items():
            alert_icon = "🔴" if data["alert"] else "🟢"
            lines.append(
                f"{alert_icon} `{cat}`: {data['spent_mad']:,.2f}/{data['allocated_mad']:,.0f} MAD "
                f"({data['consumption_rate']*100:.1f}%)"
            )

        lines += [
            "",
            "*Prévisions fin de mois (total):*",
            f"📈 Projeté: `{forecast['total']['projected_total']:,.2f} MAD`",
        ]

        overage = forecast["total"]["projected_total"] - self.total_monthly_mad
        if overage > 0:
            lines.append(f"⚠️ Dépassement prévu: `{overage:,.2f} MAD`")

        message = "\n".join(lines)

        try:
            url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
            resp = httpx.post(
                url,
                json={"chat_id": chat_id, "text": message, "parse_mode": "Markdown"},
                timeout=10,
            )
            resp.raise_for_status()
            logger.info("Rapport Telegram envoyé avec succès.")
            return True
        except Exception as exc:
            logger.error("Échec d'envoi Telegram: %s", exc)
            return False

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _trigger_alert(self, alloc: BudgetAllocation) -> None:
        """Déclenche une alerte de dépassement de seuil."""
        msg = (
            f"⚠️ ALERTE BUDGET [{alloc.category.upper()}]: "
            f"{alloc.consumption_rate*100:.1f}% consommé "
            f"({alloc.spent_mad:.2f}/{alloc.allocated_mad:.2f} MAD)"
        )
        logger.warning(msg)

        bot_token = os.environ.get("TELEGRAM_BOT_TOKEN", TELEGRAM_CONFIG["bot_token"])
        chat_id = os.environ.get("TELEGRAM_CHAT_ID", TELEGRAM_CONFIG["chat_id"])

        if bot_token and chat_id:
            try:
                url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
                httpx.post(
                    url,
                    json={
                        "chat_id": chat_id,
                        "text": msg,
                        "parse_mode": "Markdown",
                    },
                    timeout=5,
                )
            except Exception as exc:
                logger.error("Alerte Telegram échouée: %s", exc)
