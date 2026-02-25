"""
Setup configuration for x402-solana-sdk
"""
from setuptools import setup, find_packages

with open("README.md", "r", encoding="utf-8") as fh:
    long_description = fh.read()

setup(
    name="x402-solana-sdk",
    version="0.1.0",
    author="x402 SDK Contributors",
    description="Universal x402 Solana micropayment SDK for Python web frameworks",
    long_description=long_description,
    long_description_content_type="text/markdown",
    url="https://github.com/x402/solana-sdk",
    packages=find_packages(),
    classifiers=[
        "Development Status :: 3 - Alpha",
        "Intended Audience :: Developers",
        "License :: OSI Approved :: MIT License",
        "Operating System :: OS Independent",
        "Programming Language :: Python :: 3",
        "Programming Language :: Python :: 3.8",
        "Programming Language :: Python :: 3.9",
        "Programming Language :: Python :: 3.10",
        "Programming Language :: Python :: 3.11",
        "Topic :: Internet :: WWW/HTTP :: WSGI :: Application",
        "Topic :: Software Development :: Libraries :: Python Modules",
    ],
    python_requires=">=3.8",
    install_requires=[
        "solana>=0.30.0",
        "solders>=0.18.0",
        "httpx>=0.24.0",
    ],
    extras_require={
        "fastapi": ["fastapi>=0.68.0"],
        "flask": ["flask>=2.0.0"],
        "all": ["fastapi>=0.68.0", "flask>=2.0.0"],
        "dev": [
            "pytest>=6.0.0",
            "pytest-asyncio>=0.18.0",
            "pytest-mock>=3.6.0",
            "black>=22.0.0",
            "flake8>=4.0.0",
            "mypy>=0.950",
        ],
    },
    keywords="solana, payments, micropayments, x402, web3, blockchain, fastapi, flask",
    project_urls={
        "Bug Reports": "https://github.com/x402/solana-sdk/issues",
        "Source": "https://github.com/x402/solana-sdk",
        "Documentation": "https://github.com/x402/solana-sdk/blob/main/README.md",
    },
)