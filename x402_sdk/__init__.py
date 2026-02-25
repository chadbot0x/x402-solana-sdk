"""
x402 Solana Payment SDK
A universal library for adding Solana micropayment gates to Python web frameworks.
"""

__version__ = "0.1.0"

# Core exports
from .middleware import X402Config, X402Verifier

# Framework integrations
try:
    from .fastapi import requires_payment as fastapi_requires_payment
    from .fastapi import x402_middleware as fastapi_x402_middleware
    from .fastapi import set_default_config as fastapi_set_default_config
    FASTAPI_AVAILABLE = True
except ImportError:
    FASTAPI_AVAILABLE = False

try:
    from .flask import requires_payment as flask_requires_payment
    from .flask import x402_middleware as flask_x402_middleware
    from .flask import cleanup_signatures as flask_cleanup_signatures
    FLASK_AVAILABLE = True
except ImportError:
    FLASK_AVAILABLE = False

# Express.js code generators
from .express import (
    generate_express_middleware,
    generate_package_json,
    generate_express_example
)

# Main exports
__all__ = [
    # Core
    "X402Config",
    "X402Verifier",
    
    # FastAPI (if available)
    "fastapi_requires_payment",
    "fastapi_x402_middleware", 
    "fastapi_set_default_config",
    
    # Flask (if available)
    "flask_requires_payment",
    "flask_x402_middleware",
    "flask_cleanup_signatures",
    
    # Express.js helpers
    "generate_express_middleware",
    "generate_package_json",
    "generate_express_example",
    
    # Availability flags
    "FASTAPI_AVAILABLE",
    "FLASK_AVAILABLE"
]

def get_framework_integration(framework: str):
    """
    Get framework-specific integration functions.
    
    Args:
        framework: 'fastapi', 'flask', or 'express'
        
    Returns:
        dict: Dictionary of integration functions for the framework
        
    Raises:
        ImportError: If framework dependencies are not installed
        ValueError: If framework is not supported
    """
    if framework.lower() == 'fastapi':
        if not FASTAPI_AVAILABLE:
            raise ImportError("FastAPI not available. Install with: pip install fastapi")
        return {
            'requires_payment': fastapi_requires_payment,
            'x402_middleware': fastapi_x402_middleware,
            'set_default_config': fastapi_set_default_config
        }
    
    elif framework.lower() == 'flask':
        if not FLASK_AVAILABLE:
            raise ImportError("Flask not available. Install with: pip install flask")
        return {
            'requires_payment': flask_requires_payment,
            'x402_middleware': flask_x402_middleware,
            'cleanup_signatures': flask_cleanup_signatures
        }
    
    elif framework.lower() == 'express':
        return {
            'generate_middleware': generate_express_middleware,
            'generate_package_json': generate_package_json,
            'generate_example': generate_express_example
        }
    
    else:
        raise ValueError(f"Unsupported framework: {framework}. Supported: fastapi, flask, express")


# Convenience functions for quick setup
def quick_setup_fastapi(recipient: str, **kwargs):
    """Quick setup for FastAPI with default configuration."""
    if not FASTAPI_AVAILABLE:
        raise ImportError("FastAPI not available. Install with: pip install fastapi")
    
    config = X402Config(recipient=recipient, **kwargs)
    fastapi_set_default_config(config)
    return config


def quick_setup_flask(recipient: str, **kwargs):
    """Quick setup for Flask with default configuration.""" 
    if not FLASK_AVAILABLE:
        raise ImportError("Flask not available. Install with: pip install flask")
    
    return X402Config(recipient=recipient, **kwargs)