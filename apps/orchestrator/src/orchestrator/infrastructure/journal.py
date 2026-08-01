"""Decisions journal — every strategy tick writes one row (holds included). This is the record
that lets us later evaluate whether the intelligence adds value (join decisions → orders → P&L).
Direct SQL, since analytics wants relational queries the Dapr KV API can't serve."""

from __future__ import annotations

import json

from returns.result import Failure, Result, Success

from orchestrator.domain.strategy import StrategyDecision
from orchestrator.infrastructure.db import connect


class DecisionsJournal:
    def __init__(self, dsn: str) -> None:
        self._dsn = dsn

    async def record(
        self,
        strategy: str,
        decision: StrategyDecision,
        order_id: str | None,
        outcome: str | None,
    ) -> Result[int, str]:
        inputs = json.dumps({"signal": decision.signal.model_dump()})
        try:
            conn = await connect(self._dsn)
            try:
                row_id: int = await conn.fetchval(
                    "INSERT INTO decisions "
                    "(strategy, symbol, action, notional, rationale, inputs, order_id, outcome) "
                    "VALUES ($1,$2,$3,$4,$5,$6,$7,$8) RETURNING id",
                    strategy, decision.symbol, decision.action, decision.notional,
                    decision.rationale, inputs, order_id, outcome,
                )
            finally:
                await conn.close()
        except Exception as exc:  # noqa: BLE001 — DB edge, surfaced as Result
            return Failure(f"journal insert: {exc}")
        return Success(row_id)

    async def recent(self, limit: int) -> Result[list[dict[str, object]], str]:
        try:
            conn = await connect(self._dsn)
            try:
                rows = await conn.fetch(
                    "SELECT ts, strategy, symbol, action, notional, rationale, order_id, outcome "
                    "FROM decisions ORDER BY id DESC LIMIT $1",
                    limit,
                )
            finally:
                await conn.close()
        except Exception as exc:  # noqa: BLE001
            return Failure(f"journal read: {exc}")
        return Success([{**dict(r), "ts": r["ts"].isoformat()} for r in rows])


class RebalanceJournal:
    """Beta-baseline paper trail: one row per rebalance tick (portfolio state + governor verdict,
    dry runs included) and one row per placed/failed order. This is the record the observation
    track evaluates — realized vs expected — before any live-money conversation."""

    def __init__(self, dsn: str) -> None:
        self._dsn = dsn

    async def record_tick(
        self,
        rebalance_id: str,
        mode: str,
        equity: str,
        peak_equity: str,
        drawdown: float,
        governor: str,
        gross: float | None,
        deployable: str | None,
        n_names: int,
        planned: int,
        placed: int,
        replayed: int,
        failed: int,
    ) -> Result[int, str]:
        try:
            conn = await connect(self._dsn)
            try:
                row_id: int = await conn.fetchval(
                    "INSERT INTO rebalance_ticks (rebalance_id, mode, equity, peak_equity, "
                    "drawdown, governor, gross, deployable, n_names, planned, placed, replayed, "
                    "failed) VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9,$10,$11,$12,$13) RETURNING id",
                    rebalance_id, mode, equity, peak_equity, drawdown, governor, gross,
                    deployable, n_names, planned, placed, replayed, failed,
                )
            finally:
                await conn.close()
        except Exception as exc:  # noqa: BLE001 — DB edge, surfaced as Result
            return Failure(f"tick journal insert: {exc}")
        return Success(row_id)

    async def record_order(
        self,
        rebalance_id: str,
        client_order_id: str,
        symbol: str,
        side: str,
        qty: str | None,
        notional: str | None,
        status: str,
        order_id: str | None,
        error: str | None,
    ) -> Result[int, str]:
        try:
            conn = await connect(self._dsn)
            try:
                row_id: int = await conn.fetchval(
                    "INSERT INTO rebalance_orders (rebalance_id, client_order_id, symbol, side, "
                    "qty, notional, status, order_id, error) "
                    "VALUES ($1,$2,$3,$4,$5,$6,$7,$8,$9) RETURNING id",
                    rebalance_id, client_order_id, symbol, side, qty, notional, status,
                    order_id, error,
                )
            finally:
                await conn.close()
        except Exception as exc:  # noqa: BLE001
            return Failure(f"order journal insert: {exc}")
        return Success(row_id)
