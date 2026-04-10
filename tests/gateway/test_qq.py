import json
import pytest
import os
from unittest.mock import MagicMock, AsyncMock, patch
from gateway.platforms.qq import QQAdapter
from gateway.config import PlatformConfig, Platform
from gateway.platforms.base import MessageType

@pytest.fixture
def qq_config():
    return PlatformConfig(
        enabled=True,
        extra={
            "websocket_url": "ws://localhost:3001",
            "access_token": "test-token"
        }
    )

@pytest.mark.asyncio
async def test_qq_adapter_init(qq_config):
    adapter = QQAdapter(qq_config)
    assert adapter.name == "QQ"
    assert adapter._ws_url == "ws://localhost:3001"
    assert adapter._access_token == "test-token"

@pytest.mark.asyncio
async def test_qq_on_message_private():
    adapter = QQAdapter(PlatformConfig(extra={"dm_policy": "open"}))
    adapter.handle_message = AsyncMock()
    
    payload = {
        "post_type": "message",
        "message_id": "123",
        "user_id": "456",
        "message_type": "private",
        "message": [{"type": "text", "data": {"text": "hello"}}]
    }
    
    await adapter._on_message(payload)
    
    adapter.handle_message.assert_called_once()
    event = adapter.handle_message.call_args[0][0]
    assert event.text == "hello"
    assert event.source.chat_id == "456"
    assert event.source.chat_type == "dm"
    assert event.message_id == "123"

@pytest.mark.asyncio
async def test_qq_on_message_group():
    adapter = QQAdapter(PlatformConfig(extra={"group_policy": "open"}))
    adapter.handle_message = AsyncMock()
    
    payload = {
        "post_type": "message",
        "message_id": "789",
        "user_id": "111",
        "group_id": "222",
        "message_type": "group",
        "message": [
            {"type": "text", "data": {"text": "check "}},
            {"type": "at", "data": {"qq": "123"}},
            {"type": "face", "data": {"id": "1"}}
        ]
    }
    
    await adapter._on_message(payload)
    
    adapter.handle_message.assert_called_once()
    event = adapter.handle_message.call_args[0][0]
    assert event.text == "check @123[Face]"
    assert event.source.chat_id == "222"
    assert event.source.chat_type == "group"

@pytest.mark.asyncio
async def test_qq_send_with_media():
    adapter = QQAdapter(PlatformConfig())
    adapter._mark_connected()
    adapter._call_api = AsyncMock(return_value={"status": "ok", "data": {"message_id": "999"}})
    
    with patch("os.path.exists", return_value=True):
        result = await adapter.send("123", "here is an image", media_files=[("/tmp/test.png", False)])
    
    assert result.success is True
    params = adapter._call_api.call_args[0][1]
    msg = params["message"]
    assert any(m["type"] == "text" and m["data"]["text"] == "here is an image" for m in msg)
    assert any(m["type"] == "image" and m["data"]["file"].startswith("file://") for m in msg)

@pytest.mark.asyncio
async def test_qq_reply_parsing():
    adapter = QQAdapter(PlatformConfig(extra={"dm_policy": "open"}))
    adapter.handle_message = AsyncMock()
    
    payload = {
        "post_type": "message",
        "message_id": "msg_456",
        "user_id": "user_1",
        "message_type": "private",
        "message": [
            {"type": "reply", "data": {"id": "orig_123"}},
            {"type": "text", "data": {"text": "ack"}}
        ]
    }
    
    await adapter._on_message(payload)
    
    adapter.handle_message.assert_called_once()
    event = adapter.handle_message.call_args[0][0]
    assert event.reply_to_message_id == "orig_123"
    assert event.text == "ack"
