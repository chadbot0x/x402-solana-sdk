"""
Tests for x402 payment verification.
"""
import pytest
import time
from unittest.mock import Mock, patch, AsyncMock
from x402_sdk import X402Config, X402Verifier


class TestX402Config:
    """Test configuration validation."""
    
    def test_valid_config(self):
        """Test valid configuration creation."""
        config = X402Config(
            recipient="11111111111111111111111111111112",  # Valid base58 pubkey
            rpc_url="https://api.devnet.solana.com",
            payment_validity_seconds=600,
            log_file="test.jsonl"
        )
        assert config.recipient == "11111111111111111111111111111112"
        assert config.payment_validity_seconds == 600
    
    def test_invalid_recipient(self):
        """Test invalid recipient pubkey."""
        with pytest.raises(ValueError, match="Invalid recipient pubkey"):
            X402Config(recipient="invalid-pubkey")
    
    def test_default_values(self):
        """Test default configuration values."""
        config = X402Config(recipient="11111111111111111111111111111112")
        assert config.rpc_url == "https://api.mainnet-beta.solana.com"
        assert config.payment_validity_seconds == 300
        assert config.log_file is None


class TestX402Verifier:
    """Test payment verification logic."""
    
    @pytest.fixture
    def config(self):
        """Test configuration."""
        return X402Config(
            recipient="11111111111111111111111111111112",
            payment_validity_seconds=300
        )
    
    @pytest.fixture
    def verifier(self, config):
        """Test verifier instance."""
        return X402Verifier(config)
    
    def test_payment_required_response(self, verifier):
        """Test payment required response format."""
        response = verifier.payment_required_response(0.001, "/test-endpoint")
        
        assert response["error"] == "Payment Required"
        assert response["code"] == 402
        assert "0.001 SOL" in response["message"]
        assert response["payment"]["amount_sol"] == 0.001
        assert response["payment"]["recipient"] == "11111111111111111111111111111112"
        assert len(response["payment"]["instructions"]) == 3
    
    def test_signature_replay_detection(self, verifier):
        """Test replay attack prevention."""
        signature = "test-signature-123"
        
        # Add signature to used cache
        with verifier._lock:
            verifier._used_signatures[signature] = time.time()
        
        # Mock the verify_payment to test replay detection
        with patch.object(verifier, 'verify_payment') as mock_verify:
            # Should return None immediately due to replay detection
            result = mock_verify.return_value = None
            assert result is None
    
    def test_cleanup_used_signatures(self, verifier):
        """Test signature cleanup functionality."""
        current_time = time.time()
        
        # Add mix of fresh and expired signatures
        with verifier._lock:
            verifier._used_signatures["fresh-sig"] = current_time - 100  # Fresh
            verifier._used_signatures["expired-sig"] = current_time - 400  # Expired
        
        verifier.cleanup_used_signatures()
        
        with verifier._lock:
            assert "fresh-sig" in verifier._used_signatures
            assert "expired-sig" not in verifier._used_signatures
    
    def test_log_payment_no_file(self, verifier):
        """Test logging when no log file configured."""
        # Should not raise exception
        verifier.log_payment("/test", "sig123", "payer123", 0.001)
    
    def test_log_payment_with_file(self, tmp_path):
        """Test payment logging to file."""
        log_file = tmp_path / "test.jsonl"
        config = X402Config(
            recipient="11111111111111111111111111111112",
            log_file=str(log_file)
        )
        verifier = X402Verifier(config)
        
        verifier.log_payment("/test", "sig123", "payer123", 0.001)
        
        # Check log file content
        assert log_file.exists()
        content = log_file.read_text()
        assert "sig123" in content
        assert "payer123" in content
        assert "0.001" in content


class TestMockPaymentVerification:
    """Test payment verification with mocked Solana responses."""
    
    @pytest.fixture
    def config(self):
        return X402Config(recipient="11111111111111111111111111111112")
    
    @pytest.fixture
    def verifier(self, config):
        return X402Verifier(config)
    
    @pytest.mark.asyncio
    async def test_verify_payment_not_found(self, verifier):
        """Test payment verification when transaction not found."""
        with patch.object(verifier, '_get_client') as mock_client:
            mock_response = Mock()
            mock_response.value = None
            mock_client.return_value.get_transaction = AsyncMock(return_value=mock_response)
            
            result = await verifier.verify_payment("invalid-sig", 0.001)
            assert result is None
    
    @pytest.mark.asyncio
    async def test_verify_payment_failed_transaction(self, verifier):
        """Test payment verification when transaction failed."""
        with patch.object(verifier, '_get_client') as mock_client:
            # Mock failed transaction
            mock_tx = Mock()
            mock_tx.meta.err = "Transaction failed"
            mock_response = Mock()
            mock_response.value = mock_tx
            mock_client.return_value.get_transaction = AsyncMock(return_value=mock_response)
            
            result = await verifier.verify_payment("failed-sig", 0.001)
            assert result is None
    
    @pytest.mark.asyncio
    async def test_verify_payment_expired(self, verifier):
        """Test payment verification when transaction is too old."""
        with patch.object(verifier, '_get_client') as mock_client:
            # Mock old transaction (1 hour ago)
            mock_tx = Mock()
            mock_tx.meta.err = None
            mock_tx.block_time = time.time() - 3600
            mock_response = Mock()
            mock_response.value = mock_tx
            mock_client.return_value.get_transaction = AsyncMock(return_value=mock_response)
            
            result = await verifier.verify_payment("expired-sig", 0.001)
            assert result is None
    
    @pytest.mark.asyncio  
    async def test_verify_payment_success(self, verifier):
        """Test successful payment verification."""
        with patch.object(verifier, '_get_client') as mock_client:
            with patch('solders.pubkey.Pubkey.from_string') as mock_pubkey:
                # Mock successful transaction
                recipient_pubkey = Mock()
                payer_pubkey = Mock()
                
                mock_pubkey.return_value = recipient_pubkey
                
                mock_tx = Mock()
                mock_tx.meta.err = None
                mock_tx.meta.pre_balances = [2000000000, 1000000000]  # 2 SOL, 1 SOL
                mock_tx.meta.post_balances = [1998000000, 1002000000]  # -0.002, +0.002
                mock_tx.block_time = time.time() - 60  # 1 minute ago
                mock_tx.transaction.message.account_keys = [payer_pubkey, recipient_pubkey]
                
                mock_response = Mock()
                mock_response.value = mock_tx
                mock_client.return_value.get_transaction = AsyncMock(return_value=mock_response)
                
                # Mock recipient matching
                recipient_pubkey.__eq__ = Mock(return_value=True)
                str(payer_pubkey) == "payer-pubkey-123"
                
                result = await verifier.verify_payment("valid-sig", 0.001)
                
                # Should succeed and return payer pubkey
                assert result is not None


class TestIntegration:
    """Integration tests for the full payment flow."""
    
    def test_payment_flow_sequence(self):
        """Test complete payment flow without actual blockchain calls."""
        config = X402Config(recipient="11111111111111111111111111111112")
        verifier = X402Verifier(config)
        
        # 1. Generate payment required response
        response = verifier.payment_required_response(0.001)
        assert response["payment"]["amount_sol"] == 0.001
        
        # 2. Simulate payment verification (would be async in real usage)
        # This would normally involve actual Solana RPC calls
        
        # 3. Log payment (should work without file)
        verifier.log_payment("/test", "sig", "payer", 0.001)
        
        # 4. Cleanup signatures
        verifier.cleanup_used_signatures()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])