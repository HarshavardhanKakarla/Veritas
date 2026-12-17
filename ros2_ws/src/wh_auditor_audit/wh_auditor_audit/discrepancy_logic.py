from dataclasses import dataclass
from typing import List, Optional


@dataclass
class ObservedItemRecord:
    sku: str
    quantity: int
    detection_confidence: float
    id_confidence: float
    id_source: str


@dataclass
class DiscrepancyResult:
    slot_id: str
    discrepancy_type: str
    expected_sku: str
    observed_sku: str
    expected_qty: int
    observed_qty: int
    confidence: float


def evaluate_slot_discrepancies(
    slot_id: str,
    expected_sku: str,
    expected_qty: int,
    items: List[ObservedItemRecord],
    composite_confidence: float,
    confidence_threshold: float = 0.55,
) -> Optional[DiscrepancyResult]:
    """Classify inventory discrepancy for a single scanned shelf slot."""
    total_observed_qty = sum(i.quantity for i in items)

    if total_observed_qty > 0 and composite_confidence < confidence_threshold:
        primary_sku = items[0].sku or 'UNKNOWN'
        return DiscrepancyResult(
            slot_id=slot_id,
            discrepancy_type='LOW_CONFIDENCE_REVIEW',
            expected_sku=expected_sku,
            observed_sku=primary_sku,
            expected_qty=expected_qty,
            observed_qty=total_observed_qty,
            confidence=composite_confidence,
        )

    if expected_qty > 0 and total_observed_qty == 0:
        return DiscrepancyResult(
            slot_id=slot_id,
            discrepancy_type='MISSING_ITEM',
            expected_sku=expected_sku,
            observed_sku='NONE',
            expected_qty=expected_qty,
            observed_qty=0,
            confidence=max(composite_confidence, 0.85),
        )

    unidentified = [i for i in items if not i.sku]
    if unidentified and not any(i.sku == expected_sku for i in items):
        return DiscrepancyResult(
            slot_id=slot_id,
            discrepancy_type='UNIDENTIFIED_OBJECT',
            expected_sku=expected_sku,
            observed_sku='UNKNOWN',
            expected_qty=expected_qty,
            observed_qty=total_observed_qty,
            confidence=composite_confidence,
        )

    wrong_skus = [i for i in items if i.sku and i.sku != expected_sku]
    if wrong_skus:
        wrong = wrong_skus[0]
        return DiscrepancyResult(
            slot_id=slot_id,
            discrepancy_type='WRONG_PLACEMENT',
            expected_sku=expected_sku,
            observed_sku=wrong.sku,
            expected_qty=expected_qty,
            observed_qty=wrong.quantity,
            confidence=composite_confidence,
        )

    matched_qty = sum(i.quantity for i in items if i.sku == expected_sku)
    if matched_qty < expected_qty:
        return DiscrepancyResult(
            slot_id=slot_id,
            discrepancy_type='MISSING_ITEM',
            expected_sku=expected_sku,
            observed_sku=expected_sku,
            expected_qty=expected_qty,
            observed_qty=matched_qty,
            confidence=composite_confidence,
        )

    if matched_qty > expected_qty:
        return DiscrepancyResult(
            slot_id=slot_id,
            discrepancy_type='SURPLUS_ITEM',
            expected_sku=expected_sku,
            observed_sku=expected_sku,
            expected_qty=expected_qty,
            observed_qty=matched_qty,
            confidence=composite_confidence,
        )

    return None

