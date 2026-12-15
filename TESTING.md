# On-chain test evidence — GenLayer Studio (chain 61999)

All runs below were executed against the live Studio network
(`https://studio.genlayer.com/api`) with `genlayer-py`, fee estimation
before every transaction. Buyer: `0x9847B0d2c22196e6d47cD9fb36d2509FF55cbD1f`.
Workers were freshly generated ephemeral accounts funded from the Studio
faucet, so buyer/worker role separation was genuinely exercised.

## Current contract

| | |
|---|---|
| Contract | `0xC47F4578c8c0c2F0882734d1DFB8b71ab35aEAF4` |
| Deploy tx | [`0x71597f5d…f1d5a7`](https://explorer-studio.genlayer.com/tx/0x71597f5d9f3a2f1cf9f28856d15639eac72822f1b9718f2815e325b278f1d5a7) |

### Full lifecycle — FULL_RELEASE (score 95)

Escrow #1: buyer locked 0.1 GEN for worker
`0x3668233B0DA032aad517D72E955d6E5c92a9CfF2` against a 3-item rubric
(contract with buyer/worker roles; validator adjudication fetching
evidence and scoring vs rubric; README with state design, payout tiers,
deploy/test). Worker submitted the raw contract + README URLs as
evidence; validators fetched and scored them.

| Step | Tx |
|---|---|
| `create_escrow` (payable, 0.1 GEN) | [`0x515cbe30…639d8`](https://explorer-studio.genlayer.com/tx/0x515cbe30dbd602a687e1e5c4708c63556959e5345b44bdf29a9c5937bc2639d8) |
| `submit_delivery` (worker) | [`0x61d71697…0d77`](https://explorer-studio.genlayer.com/tx/0x61d716979396fff13c5d97cca1622c1265058fed3754f5ec3a907e968cae0d77) |
| `adjudicate` attempt 1 | [`0xcbd86e48…a807b`](https://explorer-studio.genlayer.com/tx/0xcbd86e4817052b557ce05bb3e6903aa0990557752ae0ffdae28d62dddb7a807b) — leader scored 40 (REFUND), validators disagreed (`MAJORITY_DISAGREE`), state unchanged: consensus refusing a verdict it could not corroborate |
| `adjudicate` attempt 2 | [`0xb9a53865…cc9e3`](https://explorer-studio.genlayer.com/tx/0xb9a538659dd63a2a9b4302434c737c29b79d8d3067cbf2e40f0972a14d5cc9e3) — **SETTLED, score 95, FULL_RELEASE** |

Final on-chain record (read back via `get_escrow("1")`):

```json
{"id": "1", "status": "SETTLED", "score": 95, "tier": "FULL_RELEASE",
 "rationale": "Repository fully meets rubric: complete GenLayer Python contract with buyer/worker roles, payable create/submit, validator adjudication fetching evidence + LLM rubric scoring with tier+tolerance consensus and deterministic payouts; README covers state design, payout tiers, deployment on Studio with tx/explorer details and test methods.",
 "worker_paid_wei": "100000000000000000", "buyer_paid_wei": "0",
 "payout_route": "worker:transfer"}
```

`get_stats()` → `{"total_created": 1, "total_settled": 1, "total_locked_wei": "0", "next_id": 2}`
`reputation_of(worker)` → `{"jobs": 1, "total_score": 95, "full": 1, "partial": 0, "refunded": 0}`

## Earlier iterations (same design, proven refund path)

Contract `0x127FEe976ED5c418C4DFE3DF5dF2534e753B9321` settled two escrows
where the evidence genuinely did not prove the rubric, and the judge
refunded the buyer both times (`payout_route: "buyer:transfer"`):

- Escrow #1 — evidence was the GitHub repo page (HTML boilerplate only):
  score **0**, REFUND. Adjudicate tx
  [`0xbdd87df0…4444`](https://explorer-studio.genlayer.com/tx/0xbdd87df08bb83d2b64bea51d1d61f7896a7b5076088abcdd42b3224d464c4444).
- Escrow #2 — evidence was the raw README only (no source): score **40**,
  REFUND, rationale explicitly noting items 1–2 unproven. Adjudicate tx
  [`0xfa96f5f0…9002`](https://explorer-studio.genlayer.com/tx/0xfa96f5f0e6fb75ad5b3d58fcd0e99c6da5848ae9427d28ea57d7d9acd70b9002).

These runs drove two improvements in the current version: up to 3
evidence URLs per delivery, and hardened judge-reply parsing.

## Reproduce

```bash
venv/bin/python scripts/deploy_and_test.py deploy
venv/bin/python scripts/deploy_and_test.py test <contract_address> "<evidence_url> [more urls]"
```
