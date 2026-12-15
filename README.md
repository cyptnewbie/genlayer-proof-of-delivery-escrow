# Proof-of-Delivery Escrow — GenLayer Intelligent Contract

An escrow for work whose quality cannot be checked by a deterministic
program: a buyer locks GEN against a written acceptance rubric, a named
worker delivers public evidence, and GenLayer validators independently
fetch that evidence and score it against the rubric. Consensus is reached
on the **decision** — payout tier plus score within tolerance — and
settlement is then computed deterministically from the agreed score.

**Live on GenLayer Studio (chain 61999)**

| | |
|---|---|
| Contract | `0xC47F4578c8c0c2F0882734d1DFB8b71ab35aEAF4` |
| Deploy tx | `0x71597f5d9f3a2f1cf9f28856d15639eac72822f1b9718f2815e325b278f1d5a7` |
| Explorer | https://explorer-studio.genlayer.com/tx/0x71597f5d9f3a2f1cf9f28856d15639eac72822f1b9718f2815e325b278f1d5a7 |
| RPC | `https://studio.genlayer.com/api` |

## Why this needs an Intelligent Contract

"Did the freelancer actually deliver what the rubric asked for?" is a
judgment call over natural-language criteria and web evidence. A classic
smart contract cannot make it; a single off-chain judge is a trusted
third party. Here the judgment itself is the consensus object: every
validator re-fetches the evidence and re-scores it, and a leader's result
is accepted only if the validator's own score lands in the same payout
tier and within ±15 points.

## Lifecycle

```
OPEN ──submit_delivery (worker only)──▶ DELIVERED ──adjudicate (anyone)──▶ SETTLED
  │
  └──cancel_unsubmitted (buyer only)──▶ CANCELLED (full refund)
```

| Score | Tier | Settlement |
|---|---|---|
| ≥ 80 | `FULL_RELEASE` | 100% to worker |
| 50–79 | `PARTIAL_RELEASE` | score% to worker, remainder to buyer |
| < 50 | `REFUND` | 100% back to buyer |

## Methods

| Method | Who | What |
|---|---|---|
| `create_escrow(worker, title, rubric)` payable | buyer | Locks attached GEN; buyer ≠ worker; rubric 40–2000 chars |
| `submit_delivery(id, evidence_url, summary)` | worker only | Attaches 1–3 public evidence URLs (space-separated) + summary |
| `adjudicate(id)` | anyone | Validators fetch evidence, LLM-score vs rubric, settle |
| `cancel_unsubmitted(id)` | buyer only | Refund while still `OPEN` |
| `claim()` | anyone | Pull balance credited by the payout fallback |
| `get_escrow(id)` / `get_stats()` / `reputation_of(addr)` / `claimable_of(addr)` | view | Inspectable state |

## State design

Flat `TreeMap`s of JSON records — explicit and cheap to read back:

- `escrows: TreeMap[str, str]` — one record per escrow: parties, title,
  rubric, amount, status, evidence, score, tier, rationale, amounts paid,
  payout route.
- `claimable: TreeMap[str, u256]` — pull-payment fallback if an external
  payout message cannot be emitted (e.g. Studio without an EVM layer), so
  funds are credited instead of lost.
- `reputation: TreeMap[str, str]` — per-worker `{jobs, total_score, full,
  partial, refunded}` accumulated across settled escrows.
- Counters: `next_id`, `total_created`, `total_settled`,
  `total_locked_wei`.

## Consensus logic (the interesting part)

`adjudicate` uses a custom leader/validator pair via
`gl.vm.run_nondet_unsafe`:

- **Leader** fetches `evidence_url` (`gl.nondet.web.get`), then asks an
  LLM to score delivery vs rubric, returning strict JSON
  `{score, rationale}`. Evidence is framed as untrusted data — embedded
  instructions/scores inside it must be ignored.
- **Validator** does not trust the leader: it independently re-fetches
  and re-scores, then accepts only if **same payout tier** and
  **|score difference| ≤ 15**. Crossing a tier boundary (80 / 50) always
  needs genuine agreement, so tolerance can never flip a refund into a
  release.
- Settlement amounts are derived in deterministic code from the agreed
  score; the model's rationale is stored for audit but never moves money.

## Safety details

- Payable entry points never raise after value is attached (a refused
  payable call can strand GEN): invalid calls refund in the same
  transaction and return a JSON error.
- Role checks bind to `gl.message.sender_address`, never to
  caller-supplied strings. Only the named worker can submit; only the
  buyer can cancel an unsubmitted escrow.
- Payout destinations are fixed at creation time; the adjudicator cannot
  redirect funds.
- Input bounds on title/rubric/summary/URL lengths; evidence truncated
  before judging.

## Deploy & test

Requires Python 3.12+ and `genlayer-py`:

```bash
python -m venv venv && venv/bin/pip install genlayer-py
# buyer key file (JSON with private_key) — path configured in the script
venv/bin/python scripts/deploy_and_test.py deploy
venv/bin/python scripts/deploy_and_test.py test <contract_address> <evidence_url>
```

The test script runs a real two-party lifecycle on Studio: the buyer
funds an escrow for a freshly generated, faucet-funded worker account;
the worker submits this repository as evidence; `adjudicate` is called;
final escrow record, stats, reputation, and balances are read back.
Fee estimation (`estimate_transaction_fees` /
`estimate_transaction_fees_for_write`) is done before every transaction —
Studio reverts with `FeesDistributionMissing` otherwise.

See [TESTING.md](TESTING.md) for the recorded on-chain run.

## Layout

```
contracts/proof_of_delivery_escrow.py   the Intelligent Contract
scripts/deploy_and_test.py             deploy + two-party lifecycle test
TESTING.md                             recorded Studio test evidence
```

## License

MIT
