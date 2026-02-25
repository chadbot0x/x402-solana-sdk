"""
Express.js middleware code generator for x402 Solana payments.
This generates Node.js/Express middleware code as strings for copy-paste.
"""

def generate_express_middleware(recipient_pubkey: str, rpc_url: str = "https://api.mainnet-beta.solana.com") -> str:
    """Generate Express.js middleware code for x402 payments."""
    
    return f'''// x402 Solana Payment Middleware for Express.js
// Copy this code into your Express.js application

const {{ Connection, PublicKey }} = require('@solana/web3.js');
const connection = new Connection('{rpc_url}');

// Configuration
const X402_CONFIG = {{
    recipient: '{recipient_pubkey}',
    paymentValiditySeconds: 300
}};

// In-memory signature cache (use Redis in production)
const usedSignatures = new Map();

// Cleanup expired signatures periodically
setInterval(() => {{
    const cutoff = Date.now() - (X402_CONFIG.paymentValiditySeconds * 1000);
    for (const [sig, timestamp] of usedSignatures.entries()) {{
        if (timestamp < cutoff) {{
            usedSignatures.delete(sig);
        }}
    }}
}}, 60000); // Cleanup every minute

// Payment verification middleware
function requiresPayment(amountSol, options = {{}}) {{
    return async (req, res, next) => {{
        try {{
            // Check for API key bypass
            const authHeader = req.headers.authorization;
            if (authHeader && authHeader.startsWith('Bearer ')) {{
                // API key provided, skip payment check
                req.payer = null;
                return next();
            }}

            // Check for payment signature
            const signature = req.headers['x-payment-signature'];
            if (!signature) {{
                return res.status(402).json({{
                    error: "Payment Required",
                    code: 402,
                    message: `This endpoint requires a payment of ${{amountSol}} SOL`,
                    payment: {{
                        amount_sol: amountSol,
                        recipient: X402_CONFIG.recipient,
                        instructions: [
                            `1. Send ${{amountSol}} SOL to ${{X402_CONFIG.recipient}}`,
                            "2. Include the transaction signature in X-Payment-Signature header",
                            `3. Retry your request to ${{req.originalUrl}}`
                        ]
                    }}
                }});
            }}

            // Check for replay attack
            if (usedSignatures.has(signature)) {{
                return res.status(402).json({{
                    error: "Invalid Payment",
                    message: "Payment signature already used"
                }});
            }}

            // Verify payment on-chain
            const transaction = await connection.getTransaction(signature, {{
                commitment: 'confirmed',
                maxSupportedTransactionVersion: 0
            }});

            if (!transaction || !transaction.meta || transaction.meta.err) {{
                return res.status(402).json({{
                    error: "Invalid Payment",
                    message: "Transaction not found or failed"
                }});
            }}

            // Check transaction age
            const blockTime = transaction.blockTime;
            if (!blockTime || (Date.now() / 1000) - blockTime > X402_CONFIG.paymentValiditySeconds) {{
                return res.status(402).json({{
                    error: "Invalid Payment",
                    message: "Payment is too old"
                }});
            }}

            // Verify SOL transfer to recipient
            const recipientPubkey = new PublicKey(X402_CONFIG.recipient);
            const {{ message }} = transaction.transaction;
            const accountKeys = message.accountKeys;

            // Find recipient index
            const recipientIndex = accountKeys.findIndex(key => 
                key.equals(recipientPubkey)
            );

            if (recipientIndex === -1) {{
                return res.status(402).json({{
                    error: "Invalid Payment",
                    message: "Payment not sent to correct recipient"
                }});
            }}

            // Check amount
            const preBalance = transaction.meta.preBalances[recipientIndex];
            const postBalance = transaction.meta.postBalances[recipientIndex];
            const amountLamports = postBalance - preBalance;
            const actualAmountSol = amountLamports / 1_000_000_000;

            if (actualAmountSol < amountSol) {{
                return res.status(402).json({{
                    error: "Invalid Payment",
                    message: `Insufficient payment amount. Expected ${{amountSol}} SOL, got ${{actualAmountSol}} SOL`
                }});
            }}

            // Find payer
            let payer = null;
            for (let i = 0; i < transaction.meta.preBalances.length; i++) {{
                const pre = transaction.meta.preBalances[i];
                const post = transaction.meta.postBalances[i];
                if (pre > post && i < accountKeys.length) {{
                    payer = accountKeys[i].toString();
                    break;
                }}
            }}

            if (!payer) {{
                return res.status(402).json({{
                    error: "Invalid Payment",
                    message: "Could not identify payer"
                }});
            }}

            // Mark signature as used
            usedSignatures.set(signature, Date.now());

            // Log payment (optional)
            console.log(`Payment received: ${{actualAmountSol}} SOL from ${{payer}} for ${{req.originalUrl}}`);

            // Store payment info in request
            req.payer = payer;
            req.paymentAmount = actualAmountSol;

            next();

        }} catch (error) {{
            console.error('Payment verification error:', error);
            return res.status(402).json({{
                error: "Payment Verification Failed",
                message: "Could not verify payment"
            }});
        }}
    }};
}}

// Route-based pricing middleware
function x402Middleware(pricing) {{
    return async (req, res, next) => {{
        const path = req.path;
        let amountSol = null;

        // Find matching pricing rule
        for (const [routePattern, price] of Object.entries(pricing)) {{
            if (path.startsWith(routePattern)) {{
                amountSol = price;
                break;
            }}
        }}

        // If no pricing rule matches, proceed normally
        if (amountSol === null) {{
            return next();
        }}

        // Apply payment requirement
        const paymentMiddleware = requiresPayment(amountSol);
        return paymentMiddleware(req, res, next);
    }};
}}

// Usage examples:

// Per-route pricing:
// app.get('/premium-data', requiresPayment(0.001), (req, res) => {{
//     res.json({{ data: 'premium content', payer: req.payer }});
// }});

// Global pricing middleware:
// const pricing = {{
//     '/api/v1/premium': 0.001,
//     '/api/v1/data': 0.0005
// }};
// app.use(x402Middleware(pricing));

module.exports = {{
    requiresPayment,
    x402Middleware,
    X402_CONFIG
}};'''


def generate_package_json(name: str = "x402-express-example") -> str:
    """Generate package.json for Express.js x402 integration."""
    
    return '''{
  "name": "''' + name + '''",
  "version": "1.0.0",
  "description": "Express.js application with x402 Solana payments",
  "main": "index.js",
  "dependencies": {
    "express": "^4.18.0",
    "@solana/web3.js": "^1.78.0"
  },
  "scripts": {
    "start": "node index.js",
    "dev": "nodemon index.js"
  },
  "devDependencies": {
    "nodemon": "^2.0.0"
  }
}'''


def generate_express_example(recipient_pubkey: str) -> str:
    """Generate a complete Express.js example application."""
    
    return f'''// Complete Express.js example with x402 Solana payments
const express = require('express');
const {{ requiresPayment, x402Middleware }} = require('./x402-middleware');

const app = express();
app.use(express.json());

// Example 1: Per-route payment requirement
app.get('/premium-data', requiresPayment(0.001), (req, res) => {{
    res.json({{
        data: 'This is premium content',
        payer: req.payer,
        amount_paid: req.paymentAmount
    }});
}});

// Example 2: Global pricing middleware
const pricing = {{
    '/api/v1/premium': 0.001,
    '/api/v1/data': 0.0005,
    '/api/v1/analytics': 0.002
}};

app.use('/api', x402Middleware(pricing));

// API routes that will use the pricing middleware
app.get('/api/v1/premium', (req, res) => {{
    res.json({{ message: 'Premium API endpoint', payer: req.payer }});
}});

app.get('/api/v1/data', (req, res) => {{
    res.json({{ message: 'Data API endpoint', payer: req.payer }});
}});

app.get('/api/v1/analytics', (req, res) => {{
    res.json({{ message: 'Analytics API endpoint', payer: req.payer }});
}});

// Free endpoints
app.get('/health', (req, res) => {{
    res.json({{ status: 'ok' }});
}});

app.get('/', (req, res) => {{
    res.json({{
        message: 'x402 Solana Payment API',
        recipient: '{recipient_pubkey}',
        endpoints: {{
            '/premium-data': '0.001 SOL',
            '/api/v1/premium': '0.001 SOL',
            '/api/v1/data': '0.0005 SOL',
            '/api/v1/analytics': '0.002 SOL',
            '/health': 'FREE'
        }}
    }});
}});

const PORT = process.env.PORT || 3000;
app.listen(PORT, () => {{
    console.log(`x402 API server running on port ${{PORT}}`);
    console.log(`Payment recipient: {recipient_pubkey}`);
}});'''