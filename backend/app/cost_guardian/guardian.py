"""
Cost Guardian — Surveillance des coûts API et protection contre les abus.

Features:
- Compteur de calls API par provider
- Seuils configurables (warn / stop)
- Auto-kill si dépassement
- Alertes Telegram automatiques
- Dashboard coûts temps réel
"""

import asyncio
from datetime import datetime, date
from typing import Dict, Optional
import structlog

from app.core.config import settings

logger = structlog.get_logger()


class CostGuardian:
    """
    Surveillant des coûts API.
    
    Usage:
        guardian = CostGuardian()
        
        # Enregistrer un appel API
        await guardian.record_call(provider="openai", cost=0.002)
        
        # Vérifier si un appel est autorisé
        if await guardian.is_allowed(provider="openai"):
            # faire l'appel
            pass
    """

    def __init__(self):
        self._daily_costs: Dict[str, float] = {}
        self._monthly_costs: Dict[str, float] = {}
        self._hourly_calls: Dict[str, int] = {}
        self._daily_calls: Dict[str, int] = {}
        self._killed_providers: set = set()
        self._last_reset_hour: Optional[int] = None
        self._last_reset_day: Optional[date] = None

    def _reset_if_needed(self):
        """Remet à zéro les compteurs si l'heure/jour a changé."""
        now = datetime.now()
        current_hour = now.hour
        current_day = now.date()

        if self._last_reset_hour != current_hour:
            self._hourly_calls = {}
            self._last_reset_hour = current_hour

        if self._last_reset_day != current_day:
            self._daily_costs = {}
            self._daily_calls = {}
            self._killed_providers = set()
            self._last_reset_day = current_day

    async def record_call(self, provider: str, cost: float = 0.0):
        """Enregistre un appel API et vérifie les seuils."""
        self._reset_if_needed()

        # Incrémenter les compteurs
        self._daily_costs[provider] = self._daily_costs.get(provider, 0) + cost
        self._monthly_costs[provider] = self._monthly_costs.get(provider, 0) + cost
        self._hourly_calls[provider] = self._hourly_calls.get(provider, 0) + 1
        self._daily_calls[provider] = self._daily_calls.get(provider, 0) + 1

        daily_total = self._daily_costs[provider]
        daily_calls = self._daily_calls[provider]
        hourly_calls = self._hourly_calls[provider]

        logger.debug(
            "API call recorded",
            provider=provider,
            cost=cost,
            daily_total=daily_total,
            daily_calls=daily_calls,
        )

        # Vérifier les seuils de coût
        if daily_total >= settings.COST_DAILY_STOP:
            await self._kill_provider(provider, reason=f"Coût journalier dépassé: ${daily_total:.2f}")
        elif daily_total >= settings.COST_DAILY_WARN:
            await self._warn(provider, f"⚠️ Coût journalier proche du seuil: ${daily_total:.2f}/${settings.COST_DAILY_STOP:.2f}")

        # Vérifier les seuils de calls
        if hourly_calls >= settings.COST_API_CALLS_PER_HOUR:
            await self._warn(provider, f"⚠️ Limite horaire atteinte: {hourly_calls} calls/h")

        if daily_calls >= settings.COST_API_CALLS_PER_DAY:
            await self._kill_provider(provider, reason=f"Limite journalière de calls atteinte: {daily_calls}")

    async def is_allowed(self, provider: str) -> bool:
        """Vérifie si un provider est autorisé à être appelé."""
        self._reset_if_needed()

        if provider in self._killed_providers:
            logger.warning("Provider bloqué par Cost Guardian", provider=provider)
            return False

        return True

    async def _kill_provider(self, provider: str, reason: str):
        """Bloque un provider et envoie une alerte CRITICAL."""
        if provider not in self._killed_providers:
            self._killed_providers.add(provider)
            logger.critical(
                "🛑 Provider tué par Cost Guardian",
                provider=provider,
                reason=reason,
            )
            await self._send_telegram_alert(
                f"🚨 CRITICAL — Cost Guardian\n"
                f"Provider: {provider}\n"
                f"Raison: {reason}\n"
                f"Action: Service ARRÊTÉ automatiquement"
            )

    async def _warn(self, provider: str, message: str):
        """Envoie une alerte d'avertissement."""
        logger.warning(message, provider=provider)
        await self._send_telegram_alert(f"⚠️ WARN — Cost Guardian\n{message}")

    async def _send_telegram_alert(self, message: str):
        """Envoie une alerte Telegram."""
        try:
            import httpx
            if settings.TELEGRAM_BOT_TOKEN and settings.TELEGRAM_CHAT_ID:
                async with httpx.AsyncClient() as client:
                    await client.post(
                        f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage",
                        json={
                            "chat_id": settings.TELEGRAM_CHAT_ID,
                            "text": message,
                            "parse_mode": "HTML",
                        },
                    )
        except Exception as e:
            logger.error("Échec envoi alerte Telegram", error=str(e))

    def get_stats(self) -> dict:
        """Retourne les statistiques actuelles."""
        return {
            "daily_costs": self._daily_costs,
            "monthly_costs": self._monthly_costs,
            "hourly_calls": self._hourly_calls,
            "daily_calls": self._daily_calls,
            "killed_providers": list(self._killed_providers),
            "limits": {
                "daily_warn": settings.COST_DAILY_WARN,
                "daily_stop": settings.COST_DAILY_STOP,
                "monthly_cap": settings.COST_MONTHLY_CAP,
                "calls_per_hour": settings.COST_API_CALLS_PER_HOUR,
                "calls_per_day": settings.COST_API_CALLS_PER_DAY,
            },
        }


# Singleton global
cost_guardian = CostGuardian()
