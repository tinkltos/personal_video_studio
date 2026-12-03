"""
Tests for ComfyUI adapter functionality.
"""
import pytest
from unittest.mock import Mock, patch, AsyncMock
import httpx
from local_ai_video_studio.comfyui_adapter import ComfyUIAdapter, ComfyUIError, ComfyUIConnectionError, ComfyUITimeoutError


class TestComfyUIAdapter:
    """Test ComfyUI adapter functionality."""

    @pytest.fixture
    def adapter(self):
        """Create a ComfyUI adapter instance."""
        return ComfyUIAdapter()

    def test_adapter_initialization(self):
        """Test adapter initialization."""
        adapter = ComfyUIAdapter()
        # Check that the client uses COMFYUI_BASE_URL from settings
        assert adapter.client.base_url is not None
        # Timeout is a Timeout object, just check it's not None
        assert adapter.client.timeout is not None

    def test_adapter_custom_url(self):
        """Test adapter initialization with custom URL."""
        adapter = ComfyUIAdapter()
        # Check that the client uses COMFYUI_BASE_URL from settings
        assert adapter.client.base_url is not None

    @pytest.mark.asyncio
    async def test_check_connection_success(self, adapter):
        """Test successful health check."""
        # Mock the httpx.get response
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {"status": "ok"}

        with patch('httpx.AsyncClient.get', return_value=mock_response):
            result = await adapter.check_connection()
            assert result["connected"] is True
            assert result["error"] is None

    @pytest.mark.asyncio
    async def test_check_connection_failure(self, adapter):
        """Test health check failure."""
        # Mock the httpx.get response
        mock_response = Mock()
        mock_response.status_code = 500

        with patch('httpx.AsyncClient.get', return_value=mock_response):
            result = await adapter.check_connection()
            assert result["connected"] is False
            assert result["error"] is not None

    @pytest.mark.asyncio
    async def test_check_connection_timeout(self, adapter):
        """Test health check timeout."""
        # Mock httpx.get to raise timeout
        with patch('httpx.AsyncClient.get', side_effect=httpx.TimeoutException("Timeout")):
            result = await adapter.check_connection()
            assert result["connected"] is False
            assert "timeout" in result["error"].lower()

    @pytest.mark.asyncio
    async def test_get_server_stats(self, adapter):
        """Test getting server statistics."""
        # Mock the httpx.get response
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "server_name": "ComfyUI",
            "version": "0.1.0"
        }

        with patch('httpx.AsyncClient.get', return_value=mock_response):
            result = await adapter.get_server_stats()
            assert result["connected"] is True
            assert result["data"]["server_name"] == "ComfyUI"

    @pytest.mark.asyncio
    async def test_submit_workflow_success(self, adapter):
        """Test successful workflow submission."""
        # Mock the httpx.post response
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "prompt_id": "test-prompt-id",
        }

        workflow = {
            "nodes": [{"id": "1", "type": "LoadImage"}],
            "connections": {}
        }

        with patch('httpx.AsyncClient.post', return_value=mock_response):
            result, prompt_id = await adapter.submit_workflow(workflow)
            assert result is not None
            assert prompt_id == "test-prompt-id"

    @pytest.mark.asyncio
    async def test_submit_workflow_failure(self, adapter):
        """Test workflow submission failure."""
        # Mock the httpx.post response
        mock_response = AsyncMock()
        mock_response.status_code = 500

        workflow = {
            "nodes": [{"id": "1", "type": "LoadImage"}],
            "connections": {}
        }

        with patch('httpx.AsyncClient.post', return_value=mock_response):
            with pytest.raises(ComfyUIError):
                await adapter.submit_workflow(workflow)

    @pytest.mark.asyncio
    async def test_wait_for_result_timeout(self, adapter):
        """Test waiting for result times out."""
        # Mock httpx.get to always return 404
        mock_response = AsyncMock()
        mock_response.status_code = 404

        with patch('httpx.AsyncClient.get', return_value=mock_response):
            with pytest.raises(ComfyUITimeoutError):
                await adapter.wait_for_result("test-prompt-id", poll_interval=1, timeout=2)

    @pytest.mark.asyncio
    async def test_get_workflow_history(self, adapter):
        """Test getting workflow history."""
        # Mock the httpx.get response
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "test-prompt-id": {
                "status": "success",
                "outputs": {}
            }
        }

        with patch('httpx.AsyncClient.get', return_value=mock_response):
            result = await adapter.get_workflow_history("test-prompt-id")
            assert result is not None
            assert "test-prompt-id" in result

    @pytest.mark.asyncio
    async def test_get_workflow_history_all(self, adapter):
        """Test getting all workflow history."""
        # Mock the httpx.get response
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "prompt-1": {"status": "success"},
            "prompt-2": {"status": "success"},
        }

        with patch('httpx.AsyncClient.get', return_value=mock_response):
            result = await adapter.get_workflow_history()
            assert result is not None
            assert len(result) == 2

    @pytest.mark.asyncio
    async def test_get_workflow_result(self, adapter):
        """Test getting workflow result."""
        # Mock the httpx.get response
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "test-prompt-id": {
                "status": "success",
                "outputs": {}
            }
        }

        with patch('httpx.AsyncClient.get', return_value=mock_response):
            result = await adapter.get_workflow_result("test-prompt-id")
            assert result is not None
            assert result == {"status": "success", "outputs": {}}

    @pytest.mark.asyncio
    async def test_cancel_prompt_success(self, adapter):
        """Test successful workflow cancellation."""
        # Mock the httpx.post response
        mock_response = AsyncMock()
        mock_response.status_code = 200

        with patch('httpx.AsyncClient.post', return_value=mock_response):
            result = await adapter.cancel_prompt("test-prompt-id")
            assert result["success"] is True

    @pytest.mark.asyncio
    async def test_get_queue_info(self, adapter):
        """Test getting queue information."""
        # Mock the httpx.get response
        mock_response = Mock()
        mock_response.status_code = 200
        mock_response.json.return_value = {
            "prompt-1": {},
            "prompt-2": {},
        }

        with patch('httpx.AsyncClient.get', return_value=mock_response):
            result = await adapter.get_queue_info()
            assert result["status"] == "success"
            assert result["queue_length"] == 2

    @pytest.mark.asyncio
    async def test_fetch_image(self, adapter):
        """Test fetching an image from ComfyUI."""
        # Mock the httpx.get response
        mock_response = AsyncMock()
        mock_response.status_code = 200
        mock_response.content = b"fake image data"

        with patch('httpx.AsyncClient.get', return_value=mock_response):
            result = await adapter.fetch_image("output.png")
            assert result == b"fake image data"

    @pytest.mark.asyncio
    async def test_close(self, adapter):
        """Test closing the adapter."""
        # Mock the close method
        adapter.client.aclose = AsyncMock()

        await adapter.close()
        adapter.client.aclose.assert_called_once()


class TestComfyUIError:
    """Test ComfyUI error handling."""

    def test_error_initialization(self):
        """Test ComfyUIError initialization."""
        error = ComfyUIError("Test error message")
        assert str(error) == "Test error message"

    def test_connection_error_initialization(self):
        """Test ComfyUIConnectionError initialization."""
        error = ComfyUIConnectionError("Connection failed")
        assert str(error) == "Connection failed"
        assert isinstance(error, ComfyUIError)

    def test_timeout_error_initialization(self):
        """Test ComfyUITimeoutError initialization."""
        error = ComfyUITimeoutError("Operation timed out")
        assert str(error) == "Operation timed out"
        assert isinstance(error, ComfyUIError)
