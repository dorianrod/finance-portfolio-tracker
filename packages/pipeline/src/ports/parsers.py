"""Port for the broker/account loaders consumed by IngestPortfolioUseCase."""

from abc import abstractmethod
from typing import Protocol

import pandas as pd

from src.domain.models import Operation, Position


class BrokerLoader(Protocol):
    """Loads one broker/account export into (operations, positions).

    Each loader receives ticker_map and asset_prices. Loaders can fill
    missing instrument metadata from the allocation workbook. Valuations
    use the supplied value and invested amounts directly.

    Concrete loaders subclass this explicitly rather than just duck-typing
    it, so the contract is visible at the class declaration and
    instantiating an incomplete implementation fails immediately instead
    of only when a type checker happens to look.
    """

    @property
    def price_account(self) -> str | None:
        """Account whose private quotes to use, or None for shared prices."""
        return None

    label: str  # for logging and error reporting, e.g. "boursorama_pea"

    @abstractmethod
    def load(
        self,
        ticker_map: dict[str, dict],
        asset_prices: pd.DataFrame,
    ) -> tuple[list[Operation], list[Position]]: ...


class BrokerLoaderSource(Protocol):
    """Discovers the broker loaders available for one pipeline run.

    File-system conventions and concrete parser selection belong to an
    infrastructure implementation.  The application layer only needs the
    resulting loaders.
    """

    @abstractmethod
    def discover(self) -> list[BrokerLoader]: ...
