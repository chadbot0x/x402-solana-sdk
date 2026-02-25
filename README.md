# x402 Solana SDK

Universal Python SDK for adding x402 Solana micropayment gates to web APIs. The x402 protocol enables pay-per-request APIs using Solana transactions, allowing developers to monetize their endpoints with sub-cent payments verified on-chain.

## Installation

```bash
# Basic installation
pip install x402-solana-sdk

# With FastAPI support
pip install "x402-solana-sdk[fastapi]"

# With Flask support  
pip install "x402-solana-sdk[flask]"

# With all framework support
pip install "x402-solana-sdk[all]"
```

## Quick Start - FastAPI

```python
from fastapi import FastAPI, Depends
from x402_sdk import X402Config, fastapi_requires_payment

app = FastAPI()

# Configure your Solana recipient address
config = X402Config(
    recipient="YOUR_SOLANA_PUBKEY_HERE",
    payment_validity_seconds=300,  # 5 minutes
    log_file="payments.jsonl"      # Optional payment logging
)

@app.get("/premium-data")
async def get_premium_data(
    payer: str = Depends(fastapi_requires_payment(0.001, config))
):
    """Endpoint requiring 0.001 SOL payment."""
    return {
        "data": "This is premium content",
        "payer": payer,  # Solana pubkey of the payer
        "message": "Payment verified on-chain"
    }
```

## Quick Start - Flask

```python
from flask import Flask, g, jsonify
from x402_sdk import X402Config, flask_requires_payment

app = Flask(__name__)

config = X402Config(
    recipient="YOUR_SOLANA_PUBKEY_HERE",
    payment_validity_seconds=300,
    log_file="payments.jsonl"
)

@app.route('/premium-data')
@flask_requires_payment(0.001, config)
def get_premium_data():
    """Endpoint requiring 0.001 SOL payment."""
    return jsonify({
        "data": "This is premium content", 
        "payer": g.payer,  # Payer's Solana pubkey
        "amount_paid": g.payment_amount
    })
```

## Configuration Options

```python
from x402_sdk import X402Config

config = X402Config(
    recipient="YOUR_SOLANA_PUBKEY_HERE",          # Required: Your Solana address
    rpc_url="https://api.mainnet-beta.solana.com", # Solana RPC endpoint
    payment_validity_seconds=300,                  # Payment expiry (5 minutes)
    log_file="payments.jsonl"                      # Optional: JSONL payment log
)
```

## Payment Flow

```
Client Request Lifecycle:

1. [Client] GET /premium-data
   ↓
2. [Server] Returns 402 Payment Required
   {
     "error": "Payment Required",
     "payment": {
       "amount_sol": 0.001,
       "recipient": "ABC123...",
       "instructions": [...]
     }
   }
   ↓
3. [Client] Sends 0.001 SOL to recipient address
   ↓
4. [Client] Retries request with X-Payment-Signature header
   GET /premium-data
   X-Payment-Signature: 5KJ2...signature
   ↓
5. [Server] Verifies payment on-chain:
   ✓ Signature exists and succeeded
   ✓ Payment sent to correct recipient
   ✓ Amount >= required amount
   ✓ Transaction not expired
   ✓ Signature not previously used (replay protection)
   ↓
6. [Server] Returns protected content
```

## Middleware Pattern (Route-Based Pricing)

### FastAPI Middleware

```python
from fastapi import FastAPI
from x402_sdk import X402Config, fastapi_x402_middleware

app = FastAPI()

config = X402Config(recipient="YOUR_SOLANA_PUBKEY_HERE")

# Define pricing for different route patterns
pricing = {
    "/api/v1/premium": 0.001,   # 0.001 SOL for premium endpoints
    "/api/v1/data": 0.0005,     # 0.0005 SOL for data endpoints
    "/api/v1/analytics": 0.002,  # 0.002 SOL for analytics
}

fastapi_x402_middleware(app, pricing, config)

# All routes matching the patterns will require payment
@app.get("/api/v1/premium/content")
async def premium_content():
    return {"data": "premium content"}  # Costs 0.001 SOL

@app.get("/api/v1/data/prices")  
async def price_data():
    return {"prices": [...]}  # Costs 0.0005 SOL
```

### Flask Middleware

```python
from flask import Flask
from x402_sdk import X402Config, flask_x402_middleware

app = Flask(__name__)

config = X402Config(recipient="YOUR_SOLANA_PUBKEY_HERE")

pricing = {
    "/api/v1/premium": 0.001,
    "/api/v1/data": 0.0005,
}

flask_x402_middleware(app, pricing, config)

@app.route("/api/v1/premium/content")
def premium_content():
    return {"data": "premium content"}
```

## API Key Bypass

The SDK automatically checks for API keys in the `Authorization` header and bypasses payment requirements:

```bash
# This request bypasses payment
curl -H "Authorization: Bearer YOUR_API_KEY" \
     https://api.example.com/premium-data

# This request requires payment  
curl -H "X-Payment-Signature: 5KJ2...signature" \
     https://api.example.com/premium-data
```

## Express.js Support

Generate Express.js middleware code:

```python
from x402_sdk import generate_express_middleware, generate_express_example

# Generate middleware code for copy-paste
middleware_code = generate_express_middleware("YOUR_SOLANA_PUBKEY_HERE")
print(middleware_code)

# Generate complete example app
example_code = generate_express_example("YOUR_SOLANA_PUBKEY_HERE")
with open("express-example.js", "w") as f:
    f.write(example_code)
```

## Signature Verification Details

The SDK performs comprehensive on-chain verification:

1. **Transaction Existence**: Confirms transaction exists on Solana
2. **Transaction Success**: Verifies transaction completed without errors  
3. **Recipient Match**: Ensures payment sent to your configured address
4. **Amount Verification**: Confirms amount >= required payment
5. **Freshness Check**: Rejects payments older than `payment_validity_seconds`
6. **Replay Protection**: Prevents signature reuse with in-memory cache
7. **Payer Identification**: Returns the payer's Solana pubkey

## Revenue Tracking

Enable payment logging to track revenue:

```python
config = X402Config(
    recipient="YOUR_SOLANA_PUBKEY_HERE",
    log_file="payments.jsonl"  # JSONL format for easy analysis
)
```

Log format:
```json
{"timestamp": 1703275200, "endpoint": "/api/data", "signature": "5KJ2...", "payer": "ABC123...", "amount_sol": 0.001, "recipient": "YOUR_PUBKEY"}
{"timestamp": 1703275260, "endpoint": "/api/premium", "signature": "8ML5...", "payer": "DEF456...", "amount_sol": 0.002, "recipient": "YOUR_PUBKEY"}
```

Analyze revenue:
```bash
# Total revenue
jq -s 'map(.amount_sol) | add' payments.jsonl

# Revenue by endpoint
jq -r '[.endpoint, .amount_sol] | @csv' payments.jsonl | sort | uniq -c

# Top payers
jq -r '.payer' payments.jsonl | sort | uniq -c | sort -nr
```

## Testing & Debugging

### Development Configuration

```python
# Use devnet for testing
config = X402Config(
    recipient="YOUR_DEVNET_PUBKEY",
    rpc_url="https://api.devnet.solana.com",
    payment_validity_seconds=3600,  # 1 hour for easier testing
)
```

### Manual Testing

```bash
# 1. Test payment required response
curl https://your-api.com/premium-data

# 2. Send test payment on devnet
solana transfer YOUR_DEVNET_PUBKEY 0.001 --allow-unfunded-recipient

# 3. Test with signature
curl -H "X-Payment-Signature: YOUR_TX_SIGNATURE" \
     https://your-api.com/premium-data

# 4. Test API key bypass
curl -H "Authorization: Bearer test-key" \
     https://your-api.com/premium-data
```

### Common Issues

**"Transaction not found"**: Payment too new, wait a few seconds for confirmation
**"Payment is too old"**: Transaction older than `payment_validity_seconds`
**"Signature already used"**: Replay protection triggered, need fresh payment
**"Invalid recipient"**: Check your `recipient` pubkey configuration
**"Insufficient amount"**: Payment amount less than required

## Background Tasks

Clean up expired signatures periodically:

```python
# FastAPI with APScheduler
from apscheduler.schedulers.asyncio import AsyncIOScheduler

scheduler = AsyncIOScheduler()
scheduler.add_job(
    lambda: _get_verifier(config).cleanup_used_signatures(),
    'interval',
    minutes=10
)
scheduler.start()

# Flask
from x402_sdk import flask_cleanup_signatures
import threading

def cleanup_task():
    while True:
        time.sleep(600)  # 10 minutes
        flask_cleanup_signatures(config)

threading.Thread(target=cleanup_task, daemon=True).start()
```

## Security Best Practices

- **Never hardcode private keys** in your application
- **Use environment variables** for sensitive configuration
- **Validate API keys** properly when using bypass functionality  
- **Monitor payment logs** for unusual patterns
- **Set reasonable payment validity** windows (5-15 minutes)
- **Use HTTPS** in production to protect headers
- **Rate limit** your endpoints to prevent abuse

## License

MIT License - see LICENSE file for details.

## Contributing

1. Fork the repository
2. Create a feature branch  
3. Add tests for new functionality
4. Ensure all tests pass
5. Submit a pull request

## Support

- GitHub Issues: Report bugs and request features
- Documentation: This README and code comments
- Examples: See `examples/` directory for complete applications