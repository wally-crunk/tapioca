import asyncio

import pytest

from tapioca.api_verification import verify_with_retry


@pytest.mark.asyncio
async def test_verify_with_retry_eventual_success():
    attempts = {"n": 0}

    async def flaky(*args, timeout=10):
        attempts["n"] += 1
        if attempts["n"] < 3:
            # First two attempts timeout
            raise asyncio.TimeoutError()
        # Third attempt succeeds, return a normal tuple
        return ("ServiceX", True, None)

    result = await verify_with_retry(flaky, "ServiceX")
    assert result == ("ServiceX", True, None)
    assert attempts["n"] == 3


@pytest.mark.asyncio
async def test_verify_with_retry_unexpected_exception():
    async def boom(*args, timeout=10):
        raise ValueError("bad")

    service, ok, details = await verify_with_retry(boom, "Svc")
    assert service == "Svc"
    assert ok is False
    assert "Unexpected error: ValueError" in details

