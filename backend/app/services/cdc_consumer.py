"""CDC Consumer - reads Debezium-emitted Kafka events.

Architecture:
  Postgres WAL → Debezium → Kafka topics → THIS consumer → handlers

Topics consumed (matches debezium/register-postgres-connector.json table.include.list):
  - nutrition.public.meal_logs
  - nutrition.public.foods
  - nutrition.public.user_profiles
  - nutrition.public.custom_foods

The ExtractNewRecordState transform is applied at Debezium level, so message
payload is the new row directly (with metadata fields prefixed by __):
  {
    "id": 3,
    "user_id": 1,
    "calories": 100.0,
    ...,
    "__op": "c",        // c=create, u=update, d=delete
    "__source_ts_ms": 1714545729655
  }

Handlers are best-effort: errors are logged, never crash the consumer loop.
"""
from __future__ import annotations

import asyncio
import json
from collections import deque
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable

from aiokafka import AIOKafkaConsumer
from loguru import logger

from app.core.config import settings


TOPIC_MEAL_LOGS = "nutrition.public.meal_logs"
TOPIC_FOODS = "nutrition.public.foods"
TOPIC_USER_PROFILES = "nutrition.public.user_profiles"
TOPIC_CUSTOM_FOODS = "nutrition.public.custom_foods"

ALL_TOPICS = (TOPIC_MEAL_LOGS, TOPIC_FOODS, TOPIC_USER_PROFILES, TOPIC_CUSTOM_FOODS)


# Type alias for handler functions
EventHandler = Callable[[dict[str, Any]], Awaitable[None]]


class CDCEvent:
    """Parsed CDC event with normalized fields.

    Handles two Debezium output formats:
      A) value.converter.schemas.enable=true:  {"schema": {...}, "payload": {...row...}}
      B) value.converter.schemas.enable=false: {...row...} directly

    We unwrap (A) to a (B)-shaped dict before reading metadata.
    """
    __slots__ = ("topic", "op", "source_ts", "payload", "received_at")

    def __init__(self, topic: str, raw: dict[str, Any]) -> None:
        # Unwrap schema envelope if present (Debezium with schemas=true)
        if isinstance(raw, dict) and "payload" in raw and "schema" in raw:
            row = raw["payload"]
        else:
            row = raw

        self.topic = topic
        self.op = row.get("__op", "?")              # c / u / d / r (read=snapshot)
        self.source_ts = row.get("__source_ts_ms")
        # Strip Debezium metadata to keep payload clean
        self.payload = {k: v for k, v in row.items() if not k.startswith("__")}
        self.received_at = datetime.now(timezone.utc).isoformat()

    def to_dict(self) -> dict[str, Any]:
        return {
            "topic": self.topic,
            "op": self.op,
            "source_ts": self.source_ts,
            "received_at": self.received_at,
            "payload": self.payload,
        }


class CDCConsumer:
    """Long-running background consumer.

    Lifecycle: `await start()` then create_task(consume_loop()).
    On shutdown: `await stop()`.
    """

    # Class-level event buffer (visible to admin endpoints)
    _RECENT_EVENTS: deque[dict[str, Any]] = deque(maxlen=50)
    _COUNTERS: dict[str, int] = {"total": 0}

    def __init__(self, group_id: str = "nutrition-backend-cdc") -> None:
        self.group_id = group_id
        self.consumer: AIOKafkaConsumer | None = None
        self._handlers: dict[str, EventHandler] = {
            TOPIC_MEAL_LOGS: _handle_meal_log_event,
            TOPIC_FOODS: _handle_food_event,
            TOPIC_USER_PROFILES: _handle_user_profile_event,
            TOPIC_CUSTOM_FOODS: _handle_custom_food_event,
        }
        self._stopping = False

    async def start(self) -> None:
        self.consumer = AIOKafkaConsumer(
            *ALL_TOPICS,
            bootstrap_servers=settings.KAFKA_BOOTSTRAP_SERVERS,
            group_id=self.group_id,
            auto_offset_reset="latest",   # only NEW events after backend start
            value_deserializer=lambda v: json.loads(v.decode("utf-8")) if v else None,
            enable_auto_commit=True,
        )
        await self.consumer.start()
        logger.success(f"📡 CDC consumer started, subscribed to {len(ALL_TOPICS)} topics")

    async def stop(self) -> None:
        self._stopping = True
        if self.consumer is not None:
            await self.consumer.stop()
            logger.info("📡 CDC consumer stopped")

    async def consume_loop(self) -> None:
        """Main loop. Runs until stop() is called."""
        assert self.consumer is not None, "Call start() first"
        try:
            async for msg in self.consumer:
                if self._stopping:
                    break
                await self._dispatch(msg.topic, msg.value)
        except asyncio.CancelledError:
            logger.info("CDC consume loop cancelled")
            raise
        except Exception as e:
            logger.exception(f"CDC consume loop crashed: {e}")
            raise

    async def _dispatch(self, topic: str, raw: dict[str, Any] | None) -> None:
        if raw is None:
            return
        try:
            event = CDCEvent(topic, raw)
        except Exception as e:
            logger.warning(f"Bad CDC payload on {topic}: {e}")
            return

        # Buffer for /admin/cdc/events
        self._RECENT_EVENTS.append(event.to_dict())
        self._COUNTERS["total"] += 1
        self._COUNTERS[topic] = self._COUNTERS.get(topic, 0) + 1
        self._COUNTERS[f"op_{event.op}"] = self._COUNTERS.get(f"op_{event.op}", 0) + 1

        handler = self._handlers.get(topic)
        if handler is None:
            return
        try:
            await handler(event.payload | {"__op": event.op})
        except Exception as e:
            logger.warning(f"CDC handler failed for {topic}: {e}")

    # ----- public introspection (used by admin endpoint) -----

    @classmethod
    def recent_events(cls, limit: int = 20) -> list[dict[str, Any]]:
        return list(cls._RECENT_EVENTS)[-limit:]

    @classmethod
    def counters(cls) -> dict[str, int]:
        return dict(cls._COUNTERS)


# ============================================================================
# Handlers — pure functions, no class state
# ============================================================================

async def _handle_meal_log_event(payload: dict[str, Any]) -> None:
    """A meal_log row was created/updated/deleted.

    Demo behaviour: log a structured event. In production, this is where you'd:
      - Push notification if user exceeded daily calorie target
      - Update materialized view of daily nutrition stats
      - Trigger weekly summary email
    """
    op = payload.get("__op", "?")
    user_id = payload.get("user_id")
    calories = payload.get("calories", 0)
    food_name = payload.get("food_name_snapshot", "?")
    if op == "c":
        logger.info(f"🍽️  CDC meal_log created: user={user_id} +{calories:.0f} cal ({food_name[:30]})")
    elif op == "d":
        logger.info(f"🗑️  CDC meal_log deleted: user={user_id}")


async def _handle_food_event(payload: dict[str, Any]) -> None:
    """A food row was created/updated/deleted - ml-worker FAISS may be stale.

    Demo behaviour: log. In production: emit a 'rebuild-rag' signal that
    ml-worker debounces (e.g. trigger /admin/retrain after N changes or T minutes).
    """
    op = payload.get("__op", "?")
    food_id = payload.get("id")
    if op in ("c", "u"):
        logger.info(f"🥗 CDC food {op}: id={food_id} (ml-worker FAISS may be stale)")


async def _handle_user_profile_event(payload: dict[str, Any]) -> None:
    """User profile changed - target_cal/BMR may need recompute.

    Demo behaviour: log. Note: backend already recomputes BMR/TDEE in the
    PUT /users/me/profile handler, so this CDC event is a confirmation,
    not the primary trigger.
    """
    op = payload.get("__op", "?")
    user_id = payload.get("user_id")
    target = payload.get("target_cal")
    if op in ("c", "u"):
        logger.info(f"👤 CDC user_profile {op}: user={user_id} target_cal={target}")


async def _handle_custom_food_event(payload: dict[str, Any]) -> None:
    op = payload.get("__op", "?")
    user_id = payload.get("user_id")
    name = payload.get("food_name", "?")
    if op == "c":
        logger.info(f"🆕 CDC custom_food created: user={user_id} '{name}'")
