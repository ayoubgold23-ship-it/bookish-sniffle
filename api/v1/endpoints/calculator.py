from fastapi import APIRouter, Body
from pydantic import BaseModel

router = APIRouter(prefix="/calculator", tags=["calculator"])


class ReferenceRequest(BaseModel):
    bids: list[float]
    owner_estimate: float
    lower_threshold: float = 0.75
    upper_threshold: float = 1.25


class BestOfferRequest(BaseModel):
    bidders: list[dict]  # [{name, price, quality_score}]
    price_weight: float = 0.7
    quality_weight: float = 0.3


@router.post("/reference-price")
async def calculate_reference_price(req: ReferenceRequest):
    """
    Per Decree 2-12-349 Art. 40:
    1. Mean of all bids M
    2. Reference price PR = (M + E) / 2
    3. Eliminate bids outside [PR * lower, PR * upper]
    4. Recompute with remaining bids
    """
    bids = req.bids
    if not bids:
        return {"error": "No bids provided"}

    M = sum(bids) / len(bids)
    PR = (M + req.owner_estimate) / 2

    admitted = [b for b in bids if req.lower_threshold * PR <= b <= req.upper_threshold * PR]
    if admitted:
        M2 = sum(admitted) / len(admitted)
        PR_final = (M2 + req.owner_estimate) / 2
    else:
        admitted = bids
        PR_final = PR

    winner = min(admitted)
    return {
        "mean_all": round(M, 2),
        "reference_price_initial": round(PR, 2),
        "admitted_bids": [round(b, 2) for b in sorted(admitted)],
        "reference_price_final": round(PR_final, 2),
        "winner_bid": round(winner, 2),
        "eliminated": [round(b, 2) for b in sorted(set(bids) - set(admitted))],
    }


@router.post("/best-offer")
async def calculate_best_offer(req: BestOfferRequest):
    """Weighted score: score = price_weight * (min_price/price) + quality_weight * normalized_quality"""
    bidders = req.bidders
    if not bidders:
        return {"error": "No bidders provided"}

    prices = [b["price"] for b in bidders]
    min_price = min(prices)

    quality_scores = [b.get("quality_score", 0) for b in bidders]
    max_q = max(quality_scores) if quality_scores else 1

    results = []
    for b in bidders:
        price_score = min_price / b["price"]
        q_score = (b.get("quality_score", 0) / max_q) if max_q else 0
        total = req.price_weight * price_score + req.quality_weight * q_score
        results.append({**b, "total_score": round(total, 4)})

    results.sort(key=lambda x: x["total_score"], reverse=True)
    for i, r in enumerate(results):
        r["rank"] = i + 1

    return {"ranking": results, "winner": results[0]["name"] if results else None}
