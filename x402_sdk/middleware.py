"""
Core x402 payment verification middleware for Solana.
Framework-agnostic payment verification and logging.
"""
import asyncio
import json
import time
from dataclasses import dataclass, field
from threading import Lock
from typing import Dict, Optional, Set
import httpx
from solders.pubkey import Pubkey
from solana.rpc.async_api import AsyncClient
from solana.rpc.commitment import Confirmed


@dataclass
class X402Config:
    """Configuration for x402 payment verification."""
    recipient: str  # Solana pubkey
    rpc_url: str = "https://api.mainnet-beta.solana.com"
    payment_validity_seconds: int = 300
    log_file: Optional[str] = None  # Optional JSONL payment log
    
    def __post_init__(self):
        """Validate configuration on initialization."""
        try:
            Pubkey.from_string(self.recipient)
        except Exception as e:
            raise ValueError(f"Invalid recipient pubkey: {e}")


class X402Verifier:
    """Thread-safe x402 payment verifier with replay protection."""
    
    def __init__(self, config: X402Config):
        self.config = config
        self._used_signatures: Dict[str, float] = {}
        self._lock = Lock()
        self._client: Optional[AsyncClient] = None
    
    def _get_client(self) -> AsyncClient:
        """Get or create async Solana RPC client."""
        if self._client is None:
            self._client = AsyncClient(self.config.rpc_url)
        return self._client
    
    async def verify_payment(self, signature: str, expected_amount_sol: float) -> Optional[str]:
        """
        Verify a Solana payment signature.
        
        Returns:
            str: Payer pubkey if valid
            None: If payment is invalid
        """
        # Check for replay attack
        with self._lock:
            if signature in self._used_signatures:
                return None
        
        try:
            client = self._get_client()
            
            # Get transaction details
            response = await client.get_transaction(
                signature, 
                commitment=Confirmed,
                max_supported_transaction_version=0
            )
            
            if not response.value:
                return None
            
            tx = response.value
            if not tx.meta or tx.meta.err:
                return None
            
            # Check transaction age
            block_time = tx.block_time
            if not block_time:
                return None
                
            if time.time() - block_time > self.config.payment_validity_seconds:
                return None
            
            # Parse transaction for SOL transfer to our recipient
            recipient_pubkey = Pubkey.from_string(self.config.recipient)
            
            # Check pre/post balances for SOL transfers
            pre_balances = tx.meta.pre_balances
            post_balances = tx.meta.post_balances
            account_keys = tx.transaction.message.account_keys
            
            # Find recipient account index
            recipient_index = None
            for i, key in enumerate(account_keys):
                if key == recipient_pubkey:
                    recipient_index = i
                    break
            
            if recipient_index is None:
                return None
            
            # Calculate amount received by recipient
            if len(pre_balances) <= recipient_index or len(post_balances) <= recipient_index:
                return None
                
            amount_lamports = post_balances[recipient_index] - pre_balances[recipient_index]
            amount_sol = amount_lamports / 1_000_000_000  # Convert lamports to SOL
            
            if amount_sol < expected_amount_sol:
                return None
            
            # Find the payer (first account that lost SOL)
            payer_pubkey = None
            for i, (pre, post) in enumerate(zip(pre_balances, post_balances)):
                if pre > post and i < len(account_keys):
                    payer_pubkey = str(account_keys[i])
                    break
            
            if not payer_pubkey:
                return None
            
            # Mark signature as used
            with self._lock:
                self._used_signatures[signature] = time.time()
            
            return payer_pubkey
            
        except Exception:
            return None
    
    def payment_required_response(self, amount_sol: float, endpoint: str = "") -> dict:
        """Generate standard 402 Payment Required response."""
        return {
            "error": "Payment Required",
            "code": 402,
            "message": f"This endpoint requires a payment of {amount_sol} SOL",
            "payment": {
                "amount_sol": amount_sol,
                "recipient": self.config.recipient,
                "instructions": [
                    f"1. Send {amount_sol} SOL to {self.config.recipient}",
                    "2. Include the transaction signature in X-Payment-Signature header",
                    f"3. Retry your request to {endpoint}"
                ]
            }
        }
    
    def log_payment(self, endpoint: str, signature: str, payer: str, amount_sol: float):
        """Log successful payment to JSONL file."""
        if not self.config.log_file:
            return
        
        log_entry = {
            "timestamp": time.time(),
            "endpoint": endpoint,
            "signature": signature,
            "payer": payer,
            "amount_sol": amount_sol,
            "recipient": self.config.recipient
        }
        
        try:
            with open(self.config.log_file, "a") as f:
                f.write(json.dumps(log_entry) + "\n")
        except Exception:
            pass  # Don't fail requests due to logging issues
    
    def cleanup_used_signatures(self):
        """Remove expired signatures from replay cache."""
        cutoff_time = time.time() - self.config.payment_validity_seconds
        
        with self._lock:
            expired_sigs = [
                sig for sig, timestamp in self._used_signatures.items()
                if timestamp < cutoff_time
            ]
            
            for sig in expired_sigs:
                del self._used_signatures[sig]