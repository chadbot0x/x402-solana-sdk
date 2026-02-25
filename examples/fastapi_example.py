"""
FastAPI example using x402 Solana payments.

Run with:
    pip install "x402-solana-sdk[fastapi]" uvicorn
    python examples/fastapi_example.py

Test with:
    curl http://localhost:8000/
    curl http://localhost:8000/premium-data
    curl -H "X-Payment-Signature: YOUR_TX_SIGNATURE" http://localhost:8000/premium-data
"""
import os
from fastapi import FastAPI, Depends, HTTPException
from x402_sdk import X402Config, fastapi_requires_payment, fastapi_x402_middleware

# Configuration - use environment variables in production
RECIPIENT = os.getenv("SOLANA_RECIPIENT", "11111111111111111111111111111112")  # Example pubkey
RPC_URL = os.getenv("SOLANA_RPC_URL", "https://api.devnet.solana.com")  # Use devnet for testing

app = FastAPI(
    title="x402 Payment API Example",
    description="Example API with Solana micropayments",
    version="1.0.0"
)

# Payment configuration
config = X402Config(
    recipient=RECIPIENT,
    rpc_url=RPC_URL,
    payment_validity_seconds=600,  # 10 minutes for testing
    log_file="payments.jsonl"      # Log all payments
)

# Example 1: Per-endpoint payment requirements
@app.get("/")
async def root():
    """Free endpoint - no payment required."""
    return {
        "message": "x402 Solana Payment API",
        "recipient": RECIPIENT,
        "endpoints": {
            "/": "FREE",
            "/premium-data": "0.001 SOL", 
            "/expensive-analysis": "0.01 SOL",
            "/api/v1/data": "0.0005 SOL (via middleware)",
            "/api/v1/analytics": "0.002 SOL (via middleware)"
        },
        "usage": {
            "1": f"Send payment to {RECIPIENT}",
            "2": "Include transaction signature in X-Payment-Signature header",
            "3": "Or use Authorization: Bearer <api-key> to bypass payment"
        }
    }

@app.get("/premium-data")
async def get_premium_data(
    payer: str = Depends(fastapi_requires_payment(0.001, config))
):
    """Premium endpoint requiring 0.001 SOL payment."""
    return {
        "data": "This is premium content that costs 0.001 SOL",
        "payer": payer,
        "message": "Payment verified on Solana blockchain",
        "timestamp": "2024-01-01T00:00:00Z"
    }

@app.get("/expensive-analysis")  
async def get_expensive_analysis(
    payer: str = Depends(fastapi_requires_payment(0.01, config))
):
    """Expensive endpoint requiring 0.01 SOL payment."""
    return {
        "analysis": {
            "market_sentiment": "bullish",
            "price_prediction": "$100k BTC by EOY",
            "confidence": 0.85,
            "methodology": "Advanced AI analysis (very expensive)"
        },
        "payer": payer,
        "cost": "0.01 SOL",
        "note": "This analysis cost 10x more than regular data"
    }

# Example 2: Middleware-based pricing for API routes
pricing_rules = {
    "/api/v1/data": 0.0005,      # Basic data endpoints
    "/api/v1/analytics": 0.002,   # Analytics endpoints
    "/api/v1/premium": 0.005      # Premium services
}

fastapi_x402_middleware(app, pricing_rules, config)

# API routes that will use middleware pricing
@app.get("/api/v1/data/prices")
async def get_price_data():
    """Get price data - costs 0.0005 SOL via middleware."""
    return {
        "btc_price": 50000,
        "eth_price": 3000,
        "sol_price": 100,
        "timestamp": "2024-01-01T00:00:00Z"
    }

@app.get("/api/v1/analytics/market")
async def get_market_analytics():
    """Get market analytics - costs 0.002 SOL via middleware."""
    return {
        "market_cap": "2.5T",
        "volume_24h": "150B", 
        "fear_greed_index": 75,
        "trend": "bullish"
    }

@app.get("/api/v1/premium/signals")
async def get_trading_signals():
    """Get premium trading signals - costs 0.005 SOL via middleware."""
    return {
        "signals": [
            {"asset": "BTC", "action": "BUY", "confidence": 0.9},
            {"asset": "ETH", "action": "HOLD", "confidence": 0.7},
            {"asset": "SOL", "action": "BUY", "confidence": 0.85}
        ],
        "generated_at": "2024-01-01T00:00:00Z"
    }

# Health check endpoint (always free)
@app.get("/health")
async def health_check():
    """Health check endpoint - always free."""
    return {"status": "healthy", "payment_recipient": RECIPIENT}

# Error handler for payment failures
@app.exception_handler(HTTPException)
async def payment_exception_handler(request, exc):
    """Custom error handler to provide better payment error messages."""
    if exc.status_code == 402:
        return {
            "error": "Payment Required",
            "details": exc.detail,
            "help": {
                "devnet_faucet": "https://faucet.solana.com/",
                "solana_cli": f"solana transfer {RECIPIENT} 0.001 --allow-unfunded-recipient",
                "api_key": "Use 'Authorization: Bearer <key>' to bypass payments"
            }
        }
    raise exc

if __name__ == "__main__":
    import uvicorn
    
    print(f"Starting x402 payment API server...")
    print(f"Payment recipient: {RECIPIENT}")
    print(f"RPC URL: {RPC_URL}")
    print(f"Payment validity: {config.payment_validity_seconds} seconds")
    print(f"Payment log: {config.log_file}")
    print()
    print("Test endpoints:")
    print("  curl http://localhost:8000/")
    print("  curl http://localhost:8000/premium-data")
    print("  curl -H 'Authorization: Bearer test-key' http://localhost:8000/premium-data")
    print()
    
    uvicorn.run(app, host="0.0.0.0", port=8000)