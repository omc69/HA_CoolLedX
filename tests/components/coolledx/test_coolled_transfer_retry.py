"""Resending of unanswered CoolLED transfer packets."""

import pytest
from blesession import NotificationTimeout, WriteTimeout

from custom_components.coolledx.drivers.coolled.writer import CoolledClient


def _client(replies):
    """A client whose _write plays back `replies` (exceptions are raised)."""
    client = CoolledClient.__new__(CoolledClient)
    sent = []

    async def fake_write(frame, wait_response=False):
        sent.append(frame)
        reply = replies.pop(0)
        if isinstance(reply, BaseException):
            raise reply
        return reply

    client._write = fake_write
    return client, sent


async def test_unanswered_packet_is_resent():
    client, sent = _client([NotificationTimeout(5, step="response"), [0x00]])
    await client._send_chunked_transfer([b"a"])
    assert sent == [b"a", b"a"]


async def test_gives_up_after_max_retries():
    client, sent = _client([NotificationTimeout(5, step="response")] * 3)
    with pytest.raises(NotificationTimeout):
        await client._send_chunked_transfer([b"a"])
    assert len(sent) == 3


async def test_write_timeout_is_not_retried():
    client, sent = _client([WriteTimeout(5, step="write")])
    with pytest.raises(WriteTimeout):
        await client._send_chunked_transfer([b"a", b"b"])
    assert sent == [b"a"]


async def test_following_packets_continue_after_a_resend():
    client, sent = _client(
        [[0x00], NotificationTimeout(5, step="response"), [0x00], [0x00]]
    )
    await client._send_chunked_transfer([b"a", b"b", b"c"])
    assert sent == [b"a", b"b", b"b", b"c"]
