"""Deterministic USDC payment normalization for hosted authorization flows.

This module does not broadcast transactions or custody funds. It converts a
customer request into a canonical, integer-denominated payment description
that the existing authorization and enforcement layers can bind to an exact
recipient, token contract, network, and amount.
"""
from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import re
from typing import Any, Mapping


USDC_DECIMALS = 6
_EVM_ADDRESS = re.compile(r"^0x[0-9a-fA-F]{40}$")
_TX_HASH = re.compile(r"^0x[0-9a-fA-F]{64}$")

# The mapping is deliberately small and explicit. Operators can add a chain
# only by configuring its canonical USDC contract; an arbitrary token address
# is never accepted merely because the network name is known.
SUPPORTED_NETWORKS: dict[str, int] = {
    "ethereum": 1,
    "sepolia": 11155111,
    "base": 8453,
    "base-sepolia": 84532,
    "arbitrum-one": 42161,
    "arbitrum-sepolia": 421614,
    "polygon": 137,
    "polygon-amoy": 80002,
}


class UsdcValidationError(ValueError):
    """Raised when a payment is not safe to authorize."""


@dataclass(frozen=True)
class UsdcPayment:
    """Canonical payment facts committed into an ActionIntent."""

    network: str
    chain_id: int
    token_contract: str
    payee: str
    amount_units: int
    amount: str
    asset: str = "USDC"
    decimals: int = USDC_DECIMALS

    def as_dict(self) -> dict[str, Any]:
        return {
            "asset": self.asset,
            "network": self.network,
            "chain_id": self.chain_id,
            "token_contract": self.token_contract,
            "payee": self.payee,
            "amount": self.amount,
            "amount_units": str(self.amount_units),
            "decimals": self.decimals,
        }


def _require_text(value: Any, field: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise UsdcValidationError(f"{field} must be a non-empty string")
    return value.strip()


def _address(value: Any, field: str) -> str:
    value = _require_text(value, field)
    if not _EVM_ADDRESS.fullmatch(value):
        raise UsdcValidationError(f"{field} must be a 20-byte EVM address")
    return value.lower()


def amount_to_units(value: Any) -> tuple[str, int]:
    """Convert a decimal USDC amount to exactly six integer units.

    Floats are rejected to prevent binary rounding from changing the amount
    that is signed and later enforced. String/Decimal input is required.
    """
    if isinstance(value, bool) or isinstance(value, float):
        raise UsdcValidationError("amount must be a decimal string or Decimal")
    if not isinstance(value, (str, Decimal, int)):
        raise UsdcValidationError("amount must be a decimal string or Decimal")
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError) as exc:
        raise UsdcValidationError("amount must be a valid decimal") from exc
    if not amount.is_finite() or amount <= 0:
        raise UsdcValidationError("amount must be finite and positive")
    scaled = amount * (Decimal(10) ** USDC_DECIMALS)
    if scaled != scaled.to_integral_value():
        raise UsdcValidationError("amount has more than six decimal places")
    units = int(scaled)
    return format(amount, "f"), units


def normalize_usdc_payment(
    *,
    network: str,
    token_contract: str,
    payee: str,
    amount: Any,
    expected_token_contracts: Mapping[str, str] | None = None,
) -> UsdcPayment:
    """Validate and canonicalize one USDC payment request.

    ``expected_token_contracts`` is required in hosted/production use. The
    network is not a substitute for an explicit token-contract allowlist.
    """
    network = _require_text(network, "network").lower()
    chain_id = SUPPORTED_NETWORKS.get(network)
    if chain_id is None:
        raise UsdcValidationError("unsupported USDC network")
    token_contract = _address(token_contract, "token_contract")
    payee = _address(payee, "payee")
    if expected_token_contracts is None:
        raise UsdcValidationError("expected_token_contracts is required")
    expected = expected_token_contracts.get(network)
    if expected is None or token_contract != _address(expected, "configured token_contract"):
        raise UsdcValidationError("token contract is not allowlisted for network")
    amount_text, amount_units = amount_to_units(amount)
    return UsdcPayment(
        network=network,
        chain_id=chain_id,
        token_contract=token_contract,
        payee=payee,
        amount_units=amount_units,
        amount=amount_text,
    )


def validate_transaction_hash(value: Any) -> str:
    """Validate a transaction reference before it becomes evidence."""
    value = _require_text(value, "transaction_hash")
    if not _TX_HASH.fullmatch(value):
        raise UsdcValidationError("transaction_hash must be a 32-byte hash")
    return value.lower()
