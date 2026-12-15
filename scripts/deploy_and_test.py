#!/usr/bin/env python3
"""Deploy ProofOfDeliveryEscrow to GenLayer Studio and run a real two-party
escrow lifecycle against it: buyer funds -> worker delivers -> validators
adjudicate -> settlement + reputation read back.

Usage:
  deploy_and_test.py deploy
  deploy_and_test.py test <contract_address> <evidence_url>

The buyer key is read from the agent-wallet secret file (path only, never
printed). The worker is an ephemeral account generated per run and funded
from the Studio faucet, so buyer/worker separation is genuinely exercised.
"""
import json
import sys
import time

from genlayer_py import create_account, create_client, studionet

WALLET = "0x9847B0d2c22196e6d47cD9fb36d2509FF55cbD1f"
SECRET_PATH = "/home/hatch/workspace/genlayer/agent-wallet.secret.json"
CONTRACT_PATH = (
    "/home/hatch/workspace/genlayer/ic-01/contracts/proof_of_delivery_escrow.py"
)
GEN = 10**18


def load_buyer():
    with open(SECRET_PATH) as f:
        secret = json.load(f)
    key = None
    for field in ("private_key", "privateKey", "key", "secret", "pk"):
        if isinstance(secret, dict) and secret.get(field):
            key = secret[field]
            break
    if key is None and isinstance(secret, str):
        key = secret
    account = create_account(key)
    assert account.address.lower() == WALLET.lower(), account.address
    return account


def client_for(account):
    return create_client(chain=studionet, account=account)


def wait(client, tx_hash, label):
    print(f"  {label} tx={tx_hash}", flush=True)
    receipt = client.wait_for_transaction_receipt(
        tx_hash, wait_until="decided", interval=5000, retries=120
    )
    print(f"  {label} decided: {str(receipt)[:800]}", flush=True)
    return receipt


def write(client, address, method, args, value=0):
    try:
        fees = client.estimate_transaction_fees_for_write(
            address=address, function_name=method, args=args, value=value
        )
    except Exception as e:
        # Simulation-based estimation cannot execute nondet adjudication;
        # fall back to the policy-based generic estimate.
        print(f"  fee sim failed for {method} ({e}); using generic estimate")
        fees = client.estimate_transaction_fees()
    tx_hash = client.write_contract(
        address=address, function_name=method, args=args, value=value, fees=fees
    )
    return wait(client, tx_hash, method), tx_hash


def read(client, address, method, args):
    result = client.read_contract(address=address, function_name=method, args=args)
    print(f"  read {method}{args} -> {str(result)[:1000]}", flush=True)
    return result


def deploy():
    buyer = load_buyer()
    client = client_for(buyer)
    print(f"buyer={buyer.address} balance_wei={client.get_balance(buyer.address)}")
    with open(CONTRACT_PATH) as f:
        code = f.read()
    schema = client.get_contract_schema_for_code(code)
    print(f"schema ok: {str(schema)[:500]}", flush=True)
    fees = client.estimate_transaction_fees()
    print(f"deploy fees estimated: {str(fees)[:300]}", flush=True)
    tx_hash = client.deploy_contract(code=code, args=[], fees=fees)
    receipt = wait(client, tx_hash, "deploy")
    print("DEPLOY_TX", tx_hash)
    print("RECEIPT_JSON", json.dumps(receipt, default=str)[:3000])


def test(address, evidence_url):
    buyer = load_buyer()
    buyer_client = client_for(buyer)
    worker = create_account()
    worker_client = client_for(worker)
    print(f"buyer={buyer.address}")
    print(f"worker(ephemeral)={worker.address}")
    print(f"contract={address} evidence={evidence_url}")
    print(f"buyer balance_wei={buyer_client.get_balance(buyer.address)}")

    fund_tx = worker_client.fund_account(worker.address, 2 * GEN)
    print(f"fund worker tx={fund_tx}", flush=True)
    for _ in range(30):
        bal = worker_client.get_balance(worker.address)
        if bal > 0:
            break
        time.sleep(3)
    print(f"worker balance_wei={worker_client.get_balance(worker.address)}")

    rubric = (
        "The delivered repository must contain: (1) a GenLayer Intelligent "
        "Contract in Python implementing an escrow with buyer/worker roles; "
        "(2) validator adjudication that fetches evidence and scores it "
        "against a rubric; (3) a README explaining state design, payout "
        "tiers, and how to deploy and test on GenLayer Studio."
    )
    _, create_tx = write(
        buyer_client,
        address,
        "create_escrow",
        [worker.address, "Build a proof-of-delivery escrow Intelligent Contract", rubric],
        value=GEN // 10,
    )
    stats = json.loads(read(buyer_client, address, "get_stats", []))
    escrow_id = str(stats["next_id"] - 1)
    print(f"escrow_id={escrow_id} create_tx={create_tx}")
    read(buyer_client, address, "get_escrow", [escrow_id])

    summary = (
        "Delivered the Proof-of-Delivery Escrow Intelligent Contract: "
        "payable create_escrow with buyer/worker separation, worker-only "
        "submit_delivery with public evidence URL, adjudicate() where "
        "validators independently fetch evidence and LLM-score it against "
        "the rubric with tier+tolerance consensus, deterministic payout "
        "tiers, claimable fallback, reputation tracking, and a README "
        "with deploy/test instructions. Evidence is the public repo."
    )
    _, submit_tx = write(
        worker_client, address, "submit_delivery", [escrow_id, evidence_url, summary]
    )
    print(f"submit_tx={submit_tx}")
    read(buyer_client, address, "get_escrow", [escrow_id])

    _, adjudicate_tx = write(buyer_client, address, "adjudicate", [escrow_id])
    print(f"adjudicate_tx={adjudicate_tx}")
    final = read(buyer_client, address, "get_escrow", [escrow_id])
    read(buyer_client, address, "get_stats", [])
    read(buyer_client, address, "reputation_of", [worker.address])
    read(buyer_client, address, "claimable_of", [worker.address])
    read(buyer_client, address, "claimable_of", [buyer.address])
    print(f"worker balance_wei_after={worker_client.get_balance(worker.address)}")
    print(f"buyer balance_wei_after={buyer_client.get_balance(buyer.address)}")
    print("FINAL_ESCROW", final)
    print(
        "TXS",
        json.dumps(
            {
                "create": str(create_tx),
                "submit": str(submit_tx),
                "adjudicate": str(adjudicate_tx),
                "worker": worker.address,
                "escrow_id": escrow_id,
            }
        ),
    )


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "deploy":
        deploy()
    elif len(sys.argv) == 4 and sys.argv[1] == "test":
        test(sys.argv[2], sys.argv[3])
    else:
        print(__doc__)
        sys.exit(2)
