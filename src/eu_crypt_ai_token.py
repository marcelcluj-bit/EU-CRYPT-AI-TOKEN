from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import time
from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Dict, List, Optional


class TokenType(str, Enum):
    ATTESTATION_SBT = "EIDAS2_ATTESTATION_SBT"     # Non-transferable identity/KYC proof
    RESEARCH_CREDIT = "RESEARCH_AUDIT_CREDIT"     # Open-source security/audit reward
    REGULATED_RWA = "MICA_REGULATED_RWA"          # Tokenized asset representation


@dataclass
class HybridKeyPair:
    """Simulated hybrid keypair (classical + post-quantum placeholder)."""
    key_id: str
    classical_pub: str
    pqc_pub_ml_kem_sim: str
    created_at: float = field(default_factory=time.time)

    @classmethod
    def generate(cls, label: str) -> "HybridKeyPair":
        seed = secrets.token_bytes(32)
        classical_pub = hashlib.sha3_256(b"CLASSIC:" + seed).hexdigest()
        pqc_pub = hashlib.sha3_512(b"PQC-ML-KEM-SIM:" + seed).hexdigest()
        key_id = hashlib.sha256(f"{label}:{classical_pub}".encode()).hexdigest()[:16]
        return cls(key_id=key_id, classical_pub=classical_pub, pqc_pub_ml_kem_sim=pqc_pub)


@dataclass
class TokenAsset:
    token_id: str
    token_type: TokenType
    issuer_did: str
    owner_did: str
    amount: float
    jurisdiction: str
    compliance_tag: str
    zk_kyc_commitment: str
    metadata: Dict[str, str] = field(default_factory=dict)


@dataclass
class AuditReport:
    tx_id: str
    risk_score: float       # 0.0 (safe) to 1.0 (high risk)
    flagged: bool
    reasons: List[str]


@dataclass
class LedgerBlock:
    index: int
    timestamp: float
    previous_hash: str
    payload: Dict
    hybrid_signature: str
    block_hash: str


class AIAuditEngine:
    """Lightweight heuristic/AI-style anomaly & compliance scorer for prototype testing."""

    def __init__(self, high_value_threshold: float = 1_000_000.0) -> None:
        self.high_value_threshold = high_value_threshold

    def score_transaction(self, token: TokenAsset, from_owner: str, to_owner: str) -> AuditReport:
        reasons: List[str] = []
        risk = 0.05

        if token.token_type == TokenType.ATTESTATION_SBT and from_owner != to_owner:
            risk += 0.90
            reasons.append("Non-transferable eIDAS 2.0 SBT transfer attempt")

        if token.amount <= 0:
            risk += 0.70
            reasons.append("Invalid non-positive token amount")

        if token.amount >= self.high_value_threshold:
            risk += 0.35
            reasons.append("High-value RWA transfer requires enhanced MiCA review")

        if not token.zk_kyc_commitment.startswith("zkp_"):
            risk += 0.50
            reasons.append("Missing valid ZK-KYC commitment prefix")

        if token.jurisdiction not in {"EU", "EEA", "DE", "FR", "RO", "NL", "ES", "IT"}:
            risk += 0.25
            reasons.append("Non-standard EEA jurisdiction tag")

        risk = min(1.0, round(risk, 3))
        flagged = risk >= 0.60
        return AuditReport(
            tx_id=f"tx_{secrets.token_hex(6)}",
            risk_score=risk,
            flagged=flagged,
            reasons=reasons,
        )


class EUCryptAITokenLedger:
    """Auditable tokenization ledger with hybrid HMAC-SHA3 signing (prototype)."""

    def __init__(self, signing_secret: Optional[bytes] = None) -> None:
        self._secret = signing_secret or secrets.token_bytes(32)
        self.tokens: Dict[str, TokenAsset] = {}
        self.audit_engine = AIAuditEngine()
        self.chain: List[LedgerBlock] = []
        self._create_genesis_block()

    def _compute_hash(self, data: Dict) -> str:
        canonical = json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
        return hashlib.sha3_256(canonical).hexdigest()

    def _sign_hybrid(self, payload_hash: str) -> str:
        # Prototype dual-domain MAC simulating classical + PQC defense-in-depth
        mac_classic = hmac.new(self._secret, f"C:{payload_hash}".encode(), hashlib.sha256).hexdigest()
        mac_pqc_sim = hmac.new(self._secret, f"Q:{payload_hash}".encode(), hashlib.sha3_512).hexdigest()
        return f"{mac_classic[:32]}:{mac_pqc_sim[:32]}"

    def _create_genesis_block(self) -> None:
        payload = {"event": "GENESIS", "framework": "EU-CRYPT-AI-TOKEN", "version": "0.1.0"}
        prev_hash = "0" * 64
        payload_hash = self._compute_hash(payload)
        sig = self._sign_hybrid(payload_hash)
        block_hash = self._compute_hash({
            "index": 0,
            "previous_hash": prev_hash,
            "payload_hash": payload_hash,
            "sig": sig,
        })
        self.chain.append(
            LedgerBlock(
                index=0,
                timestamp=time.time(),
                previous_hash=prev_hash,
                payload=payload,
                hybrid_signature=sig,
                block_hash=block_hash,
            )
        )

    def _append_block(self, payload: Dict) -> LedgerBlock:
        prev = self.chain[-1]
        payload_hash = self._compute_hash(payload)
        sig = self._sign_hybrid(payload_hash)
        block_data = {
            "index": prev.index + 1,
            "previous_hash": prev.block_hash,
            "payload_hash": payload_hash,
            "sig": sig,
        }
        block = LedgerBlock(
            index=prev.index + 1,
            timestamp=time.time(),
            previous_hash=prev.block_hash,
            payload=payload,
            hybrid_signature=sig,
            block_hash=self._compute_hash(block_data),
        )
        self.chain.append(block)
        return block

    @staticmethod
    def create_zk_kyc_commitment(subject_salt: str, compliance_level: str) -> str:
        digest = hashlib.sha3_256(f"{subject_salt}|{compliance_level}".encode()).hexdigest()[:24]
        return f"zkp_{digest}"

    def mint_token(
        self,
        token_type: TokenType,
        issuer_did: str,
        owner_did: str,
        amount: float,
        jurisdiction: str,
        compliance_tag: str,
        zk_kyc_commitment: str,
        metadata: Optional[Dict[str, str]] = None,
    ) -> TokenAsset:
        token_id = f"tok_{secrets.token_hex(8)}"
        token = TokenAsset(
            token_id=token_id,
            token_type=token_type,
            issuer_did=issuer_did,
            owner_did=owner_did,
            amount=amount,
            jurisdiction=jurisdiction,
            compliance_tag=compliance_tag,
            zk_kyc_commitment=zk_kyc_commitment,
            metadata=metadata or {},
        )
        report = self.audit_engine.score_transaction(token, issuer_did, owner_did)
        if report.flagged:
            raise ValueError(f"Mint blocked by AI Audit Engine: {report.reasons}")

        self.tokens[token_id] = token
        self._append_block({
            "event": "MINT",
            "token": asdict(token),
            "audit": asdict(report),
        })
        return token

    def transfer_token(self, token_id: str, from_owner: str, to_owner: str, amount: float) -> LedgerBlock:
        if token_id not in self.tokens:
            raise KeyError(f"Unknown token: {token_id}")
        token = self.tokens[token_id]
        if token.owner_did != from_owner:
            raise PermissionError("Sender is not current token owner")
        if amount <= 0 or amount > token.amount:
            raise ValueError("Invalid transfer amount")

        report = self.audit_engine.score_transaction(token, from_owner, to_owner)
        if report.flagged:
            raise ValueError(f"Transfer blocked by AI Audit Engine: {report.reasons}")

        token.owner_did = to_owner
        token.amount = round(token.amount - amount, 6) if token.token_type == TokenType.REGULATED_RWA else token.amount

        return self._append_block({
            "event": "TRANSFER",
            "token_id": token_id,
            "from": from_owner,
            "to": to_owner,
            "amount": amount,
            "audit": asdict(report),
        })

    def verify_chain(self) -> bool:
        for i in range(1, len(self.chain)):
            curr = self.chain[i]
            prev = self.chain[i - 1]
            if curr.previous_hash != prev.block_hash:
                return False
            payload_hash = self._compute_hash(curr.payload)
            expected_sig = self._sign_hybrid(payload_hash)
            if curr.hybrid_signature != expected_sig:
                return False
        return True


def run_demo() -> Dict:
    issuer_keys = HybridKeyPair.generate("EU-REG-ISSUER")
    ledger = EUCryptAITokenLedger()

    zk_proof = ledger.create_zk_kyc_commitment(secrets.token_hex(16), "eIDAS2-LOA-HIGH")

    sbt = ledger.mint_token(
        token_type=TokenType.ATTESTATION_SBT,
        issuer_did="did:eu:eudi:issuer:01",
        owner_did="did:eu:citizen:demo01",
        amount=1.0,
        jurisdiction="RO",
        compliance_tag="eIDAS-2.0",
        zk_kyc_commitment=zk_proof,
        metadata={"role": "verified_builder"},
    )

    rwa = ledger.mint_token(
        token_type=TokenType.REGULATED_RWA,
        issuer_did="did:eu:mica:grid-pool:01",
        owner_did="did:eu:citizen:demo01",
        amount=250_000.0,
        jurisdiction="EU",
        compliance_tag="MiCA-RWA-PILOT",
        zk_kyc_commitment=zk_proof,
        metadata={"asset_class": "grid_storage_bond_sim"},
    )

    ledger.transfer_token(
        token_id=rwa.token_id,
        from_owner="did:eu:citizen:demo01",
        to_owner="did:eu:institution:pilot02",
        amount=50_000.0,
    )

    blocked_sbt_transfer = None
    try:
        ledger.transfer_token(sbt.token_id, "did:eu:citizen:demo01", "did:eu:institution:pilot02", 1.0)
    except ValueError as exc:
        blocked_sbt_transfer = str(exc)

    return {
        "issuer_key_id": issuer_keys.key_id,
        "chain_valid": ledger.verify_chain(),
        "blocks_count": len(ledger.chain),
        "blocked_sbt_transfer": blocked_sbt_transfer,
        "rwa_remaining_owner": ledger.tokens[rwa.token_id].owner_did,
        "rwa_remaining_amount": ledger.tokens[rwa.token_id].amount,
    }


if __name__ == "__main__":
    result = run_demo()
    print(json.dumps(result, indent=2))
