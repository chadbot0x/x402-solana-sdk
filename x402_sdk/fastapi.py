"""
FastAPI integration for x402 Solana payments.
Provides decorators and middleware for payment verification.
"""
import asyncio
from functools import wraps
from typing import Callable, Dict, Optional, Annotated
from fastapi import Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse
from .middleware import X402Config, X402Verifier


# Global verifiers cache to avoid recreating instances
_verifiers: Dict[str, X402Verifier] = {}
_default_config: Optional[X402Config] = None


def set_default_config(config: X402Config):
    """Set the default x402 configuration for the application."""
    global _default_config
    _default_config = config


def _get_verifier(config: Optional[X402Config] = None) -> X402Verifier:
    """Get or create a verifier instance."""
    if config is None:
        config = _default_config
    
    if config is None:
        raise ValueError("No x402 config provided. Use set_default_config() or pass config parameter.")
    
    # Use recipient as cache key
    cache_key = config.recipient
    
    if cache_key not in _verifiers:
        _verifiers[cache_key] = X402Verifier(config)
    
    return _verifiers[cache_key]


async def _check_payment(
    request: Request,
    amount_sol: float,
    config: Optional[X402Config] = None
) -> Optional[str]:
    """
    Internal payment checking dependency.
    Returns payer pubkey if payment valid, raises HTTPException if not.
    """
    verifier = _get_verifier(config)
    
    # Check for API key bypass first
    auth_header = request.headers.get("authorization")
    if auth_header and auth_header.startswith("Bearer "):
        # If API key is provided, bypass payment (implement key validation as needed)
        return None  # Indicates API key was used
    
    # Check for payment signature
    signature = request.headers.get("x-payment-signature")
    if not signature:
        response_data = verifier.payment_required_response(
            amount_sol, 
            str(request.url)
        )
        raise HTTPException(status_code=402, detail=response_data)
    
    # Verify the payment
    payer = await verifier.verify_payment(signature, amount_sol)
    if payer is None:
        response_data = verifier.payment_required_response(
            amount_sol,
            str(request.url)
        )
        response_data["error"] = "Invalid Payment"
        response_data["message"] = "Payment signature is invalid, expired, or already used"
        raise HTTPException(status_code=402, detail=response_data)
    
    # Log successful payment
    verifier.log_payment(str(request.url.path), signature, payer, amount_sol)
    
    return payer


def requires_payment(amount_sol: float, config: Optional[X402Config] = None):
    """
    Dependency factory for requiring payment on FastAPI endpoints.
    
    Usage:
        @app.get("/premium-data")
        async def get_data(
            payer: str = Depends(requires_payment(0.001))
        ):
            return {"data": "premium content"}
    
    This approach avoids the Pydantic validation-before-decorator bug by using
    FastAPI's dependency injection system properly.
    """
    async def payment_dependency(request: Request) -> Optional[str]:
        return await _check_payment(request, amount_sol, config)
    
    return payment_dependency


def x402_middleware(app, pricing: Dict[str, float], config: X402Config):
    """
    Add x402 payment middleware to FastAPI app for route-based pricing.
    
    Args:
        app: FastAPI application instance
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
    
    @app.middleware("http")
    async def payment_middleware(request: Request, call_next):
        # Check if this route requires payment
        path = request.url.path
        amount_sol = None
        
        # Find matching pricing rule
        for route_pattern, price in pricing.items():
            if path.startswith(route_pattern):
                amount_sol = price
                break
        
        # If no pricing rule matches, proceed normally
        if amount_sol is None:
            return await call_next(request)
        
        # Check for API key bypass
        auth_header = request.headers.get("authorization")
        if auth_header and auth_header.startswith("Bearer "):
            # API key provided, proceed without payment check
            return await call_next(request)
        
        # Check for payment signature
        signature = request.headers.get("x-payment-signature")
        if not signature:
            response_data = verifier.payment_required_response(amount_sol, str(request.url))
            return JSONResponse(status_code=402, content=response_data)
        
        # Verify payment
        payer = await verifier.verify_payment(signature, amount_sol)
        if payer is None:
            response_data = verifier.payment_required_response(amount_sol, str(request.url))
            response_data["error"] = "Invalid Payment"
            response_data["message"] = "Payment signature is invalid, expired, or already used"
            return JSONResponse(status_code=402, content=response_data)
        
        # Log successful payment
        verifier.log_payment(path, signature, payer, amount_sol)
        
        # Add payer info to request state
        request.state.payer = payer
        request.state.payment_amount = amount_sol
        
        return await call_next(request)