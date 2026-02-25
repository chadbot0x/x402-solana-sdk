"""
Flask example using x402 Solana payments.

Run with:
    pip install "x402-solana-sdk[flask]"
    python examples/flask_example.py

Test with:
    curl http://localhost:5000/
    curl http://localhost:5000/premium-data
    curl -H "X-Payment-Signature: YOUR_TX_SIGNATURE" http://localhost:5000/premium-data
"""
import os
import threading
import time
from flask import Flask, jsonify, g
from x402_sdk import X402Config, flask_requires_payment, flask_x402_middleware, flask_cleanup_signatures

# Configuration
RECIPIENT = os.getenv("SOLANA_RECIPIENT", "11111111111111111111111111111112")
RPC_URL = os.getenv("SOLANA_RPC_URL", "https://api.devnet.solana.com")

app = Flask(__name__)

# Payment configuration
config = X402Config(
    recipient=RECIPIENT,
    rpc_url=RPC_URL,
    payment_validity_seconds=600,
    log_file="flask_payments.jsonl"
)

# Setup middleware for API routes
pricing_rules = {
    "/api/v1/data": 0.0005,
    "/api/v1/analytics": 0.002,
}

flask_x402_middleware(app, pricing_rules, config)

@app.route("/")
def root():
    """Free endpoint - no payment required."""
    return jsonify({
        "message": "x402 Flask Payment API",
        "recipient": RECIPIENT,
        "endpoints": {
            "/": "FREE",
            "/premium-data": "0.001 SOL",
            "/expensive-compute": "0.005 SOL", 
            "/api/v1/data/prices": "0.0005 SOL (via middleware)",
            "/api/v1/analytics/market": "0.002 SOL (via middleware)"
        },
        "usage": {
            "1": f"Send payment to {RECIPIENT}",
            "2": "Include signature in X-Payment-Signature header",
            "3": "Or use Authorization: Bearer <api-key> to bypass"
        }
    })

@app.route("/premium-data")
@flask_requires_payment(0.001, config)
def get_premium_data():
    """Premium endpoint requiring 0.001 SOL payment."""
    return jsonify({
        "data": "This is premium Flask content",
        "payer": g.payer,
        "amount_paid": g.payment_amount,
        "framework": "Flask",
        "message": "Payment verified on-chain"
    })

@app.route("/expensive-compute")
@flask_requires_payment(0.005, config)
def expensive_computation():
    """Expensive endpoint requiring 0.005 SOL payment."""
    # Simulate expensive computation
    result = sum(i**2 for i in range(10000))
    
    return jsonify({
        "computation_result": result,
        "payer": g.payer,
        "amount_paid": g.payment_amount,
        "note": "This required expensive server computation",
        "cost_justification": "0.005 SOL covers GPU time"
    })

# Middleware-protected API routes
@app.route("/api/v1/data/prices")
def get_price_data():
    """Price data via middleware - costs 0.0005 SOL."""
    return jsonify({
        "prices": {
            "BTC": 50000,
            "ETH": 3000,
            "SOL": 100
        },
        "payer": g.payer if hasattr(g, 'payer') else None,
        "source": "Flask middleware"
    })

@app.route("/api/v1/analytics/market") 
def get_market_analytics():
    """Market analytics via middleware - costs 0.002 SOL."""
    return jsonify({
        "analytics": {
            "trend": "bullish",
            "volatility": "medium",
            "sentiment": 0.75
        },
        "payer": g.payer if hasattr(g, 'payer') else None,
        "analysis_type": "real-time"
    })

@app.route("/health")
def health_check():
    """Health check - always free."""
    return jsonify({
        "status": "healthy",
        "framework": "Flask",
        "payment_recipient": RECIPIENT
    })

@app.route("/stats")
def payment_stats():
    """Show payment statistics - free endpoint."""
    try:
        with open(config.log_file, 'r') as f:
            lines = f.readlines()
            payment_count = len(lines)
    except FileNotFoundError:
        payment_count = 0
    
    return jsonify({
        "total_payments": payment_count,
        "log_file": config.log_file,
        "config": {
            "recipient": config.recipient,
            "validity_seconds": config.payment_validity_seconds,
            "rpc_url": config.rpc_url
        }
    })

# Error handlers
@app.errorhandler(402)
def payment_required(error):
    """Handle payment required errors with helpful info."""
    return jsonify({
        "error": "Payment Required",
        "framework": "Flask",
        "help": {
            "devnet_faucet": "https://faucet.solana.com/",
            "solana_cli": f"solana transfer {RECIPIENT} 0.001 --allow-unfunded-recipient",
            "bypass": "Use 'Authorization: Bearer <key>' header"
        }
    }), 402

@app.errorhandler(500)
def internal_error(error):
    """Handle internal server errors."""
    return jsonify({
        "error": "Internal Server Error",
        "message": "Something went wrong processing your payment"
    }), 500

def start_cleanup_task():
    """Background task to cleanup expired signatures."""
    def cleanup_loop():
        while True:
            time.sleep(300)  # Every 5 minutes
            try:
                flask_cleanup_signatures(config)
                print("Cleaned up expired payment signatures")
            except Exception as e:
                print(f"Error during signature cleanup: {e}")
    
    cleanup_thread = threading.Thread(target=cleanup_loop, daemon=True)
    cleanup_thread.start()
    print("Started signature cleanup background task")

if __name__ == "__main__":
    print(f"Starting Flask x402 payment API...")
    print(f"Payment recipient: {RECIPIENT}")
    print(f"RPC URL: {RPC_URL}")
    print(f"Payment log: {config.log_file}")
    print()
    print("Test endpoints:")
    print("  curl http://localhost:5000/")
    print("  curl http://localhost:5000/premium-data")
    print("  curl -H 'Authorization: Bearer test-key' http://localhost:5000/premium-data")
    print("  curl http://localhost:5000/stats")
    print()
    
    # Start background cleanup task
    start_cleanup_task()
    
    # Run the Flask app
    app.run(host="0.0.0.0", port=5000, debug=True, threaded=True)