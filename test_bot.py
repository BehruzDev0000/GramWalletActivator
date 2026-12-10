import struct
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from telethon.extensions import BinaryReader
from telethon.tl import types
from telethon.tl.tlobject import TLObject

from bot import (
    VECTOR_CONSTRUCTOR_ID,
    GetUserAddressesRequest,
    WalletUserAddress,
    WalletUserAddresses,
    format_saved_message,
    parse_target_identifier,
    resolve_target_user,
)


def test_parse_target_identifier():
    assert parse_target_identifier("@durov") == "@durov"
    assert parse_target_identifier("  durov ") == "durov"
    assert parse_target_identifier("123456789") == 123456789
    assert parse_target_identifier(" 999 ") == 999


def test_get_user_addresses_request_serialization():
    user = types.InputUser(user_id=42, access_hash=123456)
    req = GetUserAddressesRequest(force=True, id=[user], addresses=["EQTest"])
    raw = bytes(req)

    reader = BinaryReader(raw)
    assert reader.read_int(signed=False) == 0x5275DFDD
    assert reader.read_int() == 1  # force flag
    assert reader.read_int(signed=False) == VECTOR_CONSTRUCTOR_ID
    assert reader.read_int() == 1
    parsed_user = reader.tgread_object()
    assert isinstance(parsed_user, types.InputUser)
    assert parsed_user.user_id == 42
    assert parsed_user.access_hash == 123456
    assert reader.read_int(signed=False) == VECTOR_CONSTRUCTOR_ID
    assert reader.read_int() == 1
    assert reader.tgread_string() == "EQTest"
    assert reader.read() == b""


def test_get_user_addresses_read_result():
    user_obj = types.UserEmpty(id=42)
    addr_payload = b"".join([
        struct.pack("<IIq", WalletUserAddress.CONSTRUCTOR_ID, 1, 42),
        TLObject.serialize_bytes("EQAbc123"),
        TLObject.serialize_bytes(b"\xaa\xbb\xcc\xdd"),
    ])
    full_payload = b"".join([
        struct.pack("<I", WalletUserAddresses.CONSTRUCTOR_ID),
        struct.pack("<Ii", VECTOR_CONSTRUCTOR_ID, 1),
        addr_payload,
        struct.pack("<Ii", VECTOR_CONSTRUCTOR_ID, 1),
        bytes(user_obj),
    ])

    result = GetUserAddressesRequest.read_result(BinaryReader(full_payload))
    assert isinstance(result, WalletUserAddresses)
    assert len(result.addresses) == 1
    assert result.addresses[0].user_id == 42
    assert result.addresses[0].address == "EQAbc123"
    assert result.addresses[0].public_key == b"\xaa\xbb\xcc\xdd"
    assert len(result.users) == 1
    assert result.users[0].id == 42


def test_format_saved_message_escapes_html_and_shows_balance():
    entity = types.User(id=101, first_name="Ali <Test>", username="ali_dev", access_hash=555)
    addr = WalletUserAddress(user_id=101, address="UQTestAddr", public_key=b"\x01\x02")
    info_map = {"UQTestAddr": {"balance": "2500000000", "state": "active"}}

    text = format_saved_message(entity, [addr], info_map)
    assert "Ali &lt;Test&gt; (@ali_dev)" in text
    assert "<code>UQTestAddr</code>" in text
    assert "<code>0102</code>" in text
    assert "<code>2.5000</code>" in text
    assert "<code>active</code>" in text


@pytest.mark.asyncio
async def test_resolve_target_user_rejects_channel():
    fake_client = SimpleNamespace(
        get_entity=AsyncMock(return_value=types.Channel(id=1, title="Test", photo=types.ChatPhotoEmpty(), date=0))
    )
    fake_event = SimpleNamespace(is_reply=False, is_private=True, chat_id=1)

    with pytest.raises(ValueError, match="Faqat foydalanuvchi"):
        await resolve_target_user(fake_client, "@test_chan", fake_event)
