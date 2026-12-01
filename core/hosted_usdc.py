"""Hosted USDC authorization preparation.

This is the commercial pilot seam between a customer-facing payment request
and Verigate's existing protocol-agnostic authorization engine. It performs
no signing and never broadcasts a transaction. The caller must pass the
returned ActionIntent through the normal policy/capability/identity path.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

from .models import ActionIntent
from .usdc import UsdcPayment, normalize_usdc_payment


@dataclass(frozen=True)
class HostedUsdcRequest:
    """Untrusted customer request for one USDC payment authorization."""

    agent_id: str
    network: str
    token_contract: str
    payee: str
    amount: str
    resource: str = ""
    purpose: str = ""
    constraints: Mapping[str, Any] | None = None
    declared_context: Mapping[str, Any] | None = None
    metadata: Mapping[str, Any] | None = None


@dataclass(frozen=True)
class HostedUsdcAction:
    payment: UsdcPayment
    intent: ActionIntent


def build_hosted_usdc_action(
    request: HostedUsdcRequest,
    *,
    expected_token_contracts: Mapping[str, str],
) -> HostedUsdcAction:
    """Normalize a hosted request and bind every payment fact to the intent.

    The canonical payment is duplicated into intent metadata and the exact
    amount is carried in ``amount_exact``. This keeps legacy policy code
    compatible while preventing a downstream caller from replacing the token,
    payee, network, or amount after authorization.
    """
    if not isinstance(request.agent_id, str) or not request.agent_id.strip():
        raise ValueError("agent_id must be a non-empty string")
    payment = normalize_usdc_payment(
        network=request.network,
        token_contract=request.token_contract,
        payee=request.payee,
        amount=request.amount,
        expected_token_contracts=expected_token_contracts,
    )
    payment_dict = payment.as_dict()
    metadata = dict(request.metadata or {})
    metadata["verigate_payment"] = payment_dict
    metadata["payment_amount_units"] = str(payment.amount_units)
    intent = ActionIntent(
        agent_id=request.agent_id.strip(),
        action_type="payment",
        target=payment.payee,
        resource=request.resource,
        amount_exact=payment.amount,
        asset="USDC",
        network=payment.network,
        purpose=request.purpose,
        declared_context=dict(request.declared_context or {}),
        constraints=dict(request.constraints or {}),
        metadata=metadata,
    )
    return HostedUsdcAction(payment=payment, intent=intent)
