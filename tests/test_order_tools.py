import json
from datetime import datetime, timezone
from decimal import Decimal
from types import SimpleNamespace
from typing import cast
from uuid import uuid4

from sqlalchemy.ext.asyncio import AsyncSession

from src.nexacx.tools.executor import execute_tool_call
from src.nexacx.tools.order_tools import GetOrderInput, get_order_tool


class FakeResult:
    def __init__(self, orders):
        self.orders = orders

    def scalars(self):
        return self

    def all(self):
        return self.orders

    def first(self):
        return self.orders[0] if self.orders else None


class FakeSession:
    def __init__(self, orders):
        self.orders = orders
        self.statement = None

    async def execute(self, statement):
        self.statement = statement
        return FakeResult(self.orders)


def make_order(order_id):
    return SimpleNamespace(
        id=order_id,
        status="shipped",
        total_amount=Decimal("12.50"),
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )


def test_get_order_input_allows_missing_order_id():
    assert GetOrderInput().order_id is None


async def test_get_order_without_id_returns_three_most_recent_orders():
    customer_id = uuid4()
    tenant_id = uuid4()
    orders = [make_order(uuid4()) for _ in range(3)]
    db = FakeSession(orders)

    result = await get_order_tool(None, customer_id, tenant_id, cast(AsyncSession, db))

    assert len(result["orders"]) == 3
    assert [order["order_id"] for order in result["orders"]] == [
        str(order.id) for order in orders
    ]
    statement = str(db.statement)
    assert "ORDER BY orders.created_at DESC NULLS LAST" in statement
    assert "LIMIT" in statement


async def test_get_order_with_id_returns_the_matching_order():
    customer_id = uuid4()
    tenant_id = uuid4()
    order = make_order(uuid4())
    db = FakeSession([order])

    result = await get_order_tool(
        order.id, customer_id, tenant_id, cast(AsyncSession, db)
    )

    assert result["order_id"] == str(order.id)
    assert result["status"] == "shipped"


async def test_executor_accepts_dict_arguments_for_recent_orders():
    customer_id = uuid4()
    tenant_id = uuid4()
    db = FakeSession([make_order(uuid4())])

    result = await execute_tool_call(
        "get_order", {}, tenant_id, customer_id, cast(AsyncSession, db)
    )

    assert len(json.loads(result)["orders"]) == 1
