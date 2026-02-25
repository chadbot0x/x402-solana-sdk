"""
Flask integration for x402 Solana payments.
Provides decorators and middleware for payment verification.
"""
import asyncio
from functools import wraps
from typing import Dict, Optional
from flask import Flask, request, jsonify, g
from .middleware import X402Config, X402Verifier


# Global verifiers cache
_verifiers: Dict[str, X402Verifier] = {}


def _get_verifier(config: X402Config) -> X402Verifier:
    """Get or create a verifier instance."""
    cache_key = config.recipient
    
    if cache_key not in _verifiers:
        _verifiers[cache_key] = X402Verifier(config)
    
    return _verifiers[cache_key]


def _run_async(coro):
    """Helper to run async functions in Flask sync context."""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


def requires_payment(amount_sol: float, config: Optional[X402Config] = None):
    """
    Decorator for Flask routes that require payment.
    
    Usage:
        @app.route('/premium-data')
        @requires_payment(0.001, config)
        def get_premium_data():
            # g.payer contains the payer pubkey
            return {'data': 'premium content'}
    """
    def decorator(f):
        @wraps(f)
        def decorated_function(*args, **kwargs):
            if config is None:
                return jsonify({"error": "Payment configuration not provided"}), 500
            
            verifier = _get_verifier(config)
            
            # Check for API key bypass
            auth_header = request.headers.get("Authorization")
            if auth_header and auth_header.startswith("Bearer "):
                # API key provided, proceed without payment check
                g.payer = None  # Indicates API key was used
                return f(*args, **kwargs)
            
            # Check for payment signature
            signature = request.headers.get("X-Payment-Signature")
            if not signature:
                response_data = verifier.payment_required_response(
                    amount_sol,
                    request.url
                )
                return jsonify(response_data), 402
            
            # Verify payment (run async verification in sync context)
            payer = _run_async(verifier.verify_payment(signature, amount_sol))
            
            if payer is None:
                response_data = verifier.payment_required_response(amount_sol, request.url)
                response_data["error"] = "Invalid Payment"
                response_data["message"] = "Payment signature is invalid, expired, or already used"
                return jsonify(response_data), 402
            
            # Log successful payment
            verifier.log_payment(request.path, signature, payer, amount_sol)
            
            # Store payer info in Flask's g object
            g.payer = payer
            g.payment_amount = amount_sol
            
            return f(*args, **kwargs)
        
        return decorated_function
    return decorator


def x402_middleware(app: Flask, pricing: Dict[str, float], config: X402Config):
    """
    Add x402 payment middleware to Flask app for route-based pricing.
    
    Args:
        app: Flask application instance
        pricing: Dict mapping route patterns to SOL amounts
        config: X402 configuration
    
    Example:
        pricing = {
            "/api/v1/premium": 0.001,
            "/api/v1/data": 0.0005
        }
        x402_middleware(app, pricing, config)
    """
    verifier = X402Verifier(config)
    
    @app.before_request
    def check_payment():
        # Check if this route requires payment
        path = request.path
        amount_sol = None
        
        # Find matching pricing rule
        for route_pattern, price in pricing.items():
            if path.startswith(route_pattern):
                amount_sol = price
                break
        
        # If no pricing rule matches, proceed normally
        if amount_sol is None:
            return
        
        # Check for API key bypass
        auth_header = request.headers.get("Authorization")
        if auth_header and auth_header.startswith("Bearer "):
            # API key provided, proceed without payment check
            g.payer = None
            return
        
        # Check for payment signature
        signature = request.headers.get("X-Payment-Signature")
        if not signature:
            response_data = verifier.payment_required_response(amount_sol, request.url)
            return jsonify(response_data), 402
        
        # Verify payment
        payer = _run_async(verifier.verify_payment(signature, amount_sol))
        
        if payer is None:
            response_data = verifier.payment_required_response(amount_sol, request.url)
            response_data["error"] = "Invalid Payment"
            response_data["message"] = "Payment signature is invalid, expired, or already used"
            return jsonify(response_data), 402
        
        # Log successful payment
        verifier.log_payment(path, signature, payer, amount_sol)
        
        # Store payer info
        g.payer = payer
        g.payment_amount = amount_sol


def cleanup_signatures(config: X402Config):
    """
    Helper function to clean up expired signatures.
    Call this periodically (e.g., from a background task).
    """
    verifier = _get_verifier(config)
    verifier.cleanup_used_signatures()