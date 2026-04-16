from __future__ import annotations

from chromadb.telemetry.product import ProductTelemetryClient, ProductTelemetryEvent
from overrides import override


class NoOpProductTelemetryClient(ProductTelemetryClient):
    """Disable Chroma product telemetry to avoid noisy startup errors."""

    @override
    def capture(self, event: ProductTelemetryEvent) -> None:
        return None
