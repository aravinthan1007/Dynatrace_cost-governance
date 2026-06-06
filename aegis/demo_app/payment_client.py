"""Payment dependency client without timeout or retry hardening."""

from __future__ import annotations

import httpx

from .chaos import apply_payment_to_store_chaos


class PaymentClient:
    def __init__(self, base_url: str) -> None:
        self._client = httpx.AsyncClient(base_url=base_url.rstrip("/"), timeout=None)

    async def fetch_store_inventory(self, order_id: str) -> dict:
        await apply_payment_to_store_chaos()
        response = await self._client.get("/store/inventory", params={"order_id": order_id})
        response.raise_for_status()
        return response.json()

    async def aclose(self) -> None:
        await self._client.aclose()
