import html
import os
import re
import struct
from dataclasses import dataclass

from dotenv import load_dotenv
from telethon import TelegramClient, utils
from telethon.extensions import BinaryReader
from telethon.tl import types
from telethon.tl.tlobject import TLObject, TLRequest

load_dotenv()

API_ID = int(os.getenv("API_ID") or "0")
API_HASH = os.getenv("API_HASH", "").strip()
TONCENTER_API_KEY = os.getenv("TONCENTER_API_KEY", "").strip()

VECTOR_CONSTRUCTOR_ID = 0x1CB5C415


@dataclass
class WalletUserAddress(TLObject):
    """TL: walletUserAddress#fe78eecc flags:# user_id:flags.0?long address:string public_key:bytes = WalletUserAddress;"""

    CONSTRUCTOR_ID = 0xFE78EECC
    SUBCLASS_OF_ID = 0x0

    user_id: int | None
    address: str
    public_key: bytes

    def to_dict(self):
        return {
            "_": "WalletUserAddress",
            "user_id": self.user_id,
            "address": self.address,
            "public_key": self.public_key.hex(),
        }

    @classmethod
    def from_reader(cls, reader: BinaryReader) -> "WalletUserAddress":
        flags = reader.read_int()
        user_id = reader.read_long() if (flags & 1) else None
        address = reader.tgread_string()
        public_key = reader.tgread_bytes()
        return cls(user_id=user_id, address=address, public_key=public_key)


@dataclass
class WalletUserAddresses(TLObject):
    """TL: userAddresses#928e7b55 addresses:Vector<WalletUserAddress> users:Vector<User> = wallet.UserAddresses;"""

    CONSTRUCTOR_ID = 0x928E7B55
    SUBCLASS_OF_ID = 0x0

    addresses: list[WalletUserAddress]
    users: list

    def to_dict(self):
        return {
            "_": "wallet.UserAddresses",
            "addresses": [a.to_dict() for a in self.addresses],
            "users": [u.to_dict() if hasattr(u, "to_dict") else u for u in self.users],
        }

    @classmethod
    def from_reader(cls, reader: BinaryReader) -> "WalletUserAddresses":
        vec_id = reader.read_int(signed=False)
        if vec_id != VECTOR_CONSTRUCTOR_ID:
            raise ValueError(f"Expected Vector constructor for addresses, got {hex(vec_id)}")
        addr_count = reader.read_int()
        addresses = []
        for _ in range(addr_count):
            cid = reader.read_int(signed=False)
            if cid != WalletUserAddress.CONSTRUCTOR_ID:
                raise ValueError(f"Unexpected WalletUserAddress constructor {hex(cid)}")
            addresses.append(WalletUserAddress.from_reader(reader))

        vec_id = reader.read_int(signed=False)
        if vec_id != VECTOR_CONSTRUCTOR_ID:
            raise ValueError(f"Expected Vector constructor for users, got {hex(vec_id)}")
        user_count = reader.read_int()
        users = [reader.tgread_object() for _ in range(user_count)]
        return cls(addresses=addresses, users=users)


class GetUserAddressesRequest(TLRequest):
    """TL: wallet.getUserAddresses#5275dfdd flags:# force:flags.0?true id:Vector<InputUser> addresses:Vector<string> = wallet.UserAddresses;"""

    CONSTRUCTOR_ID = 0x5275DFDD
    SUBCLASS_OF_ID = 0x0

    def __init__(self, id: list[TLObject], addresses: list[str] | None = None, force: bool = True):
        self.force = force
        self.id = id
        self.addresses = addresses or []

    def to_dict(self):
        return {
            "_": "GetUserAddressesRequest",
            "force": self.force,
            "id": [u.to_dict() for u in self.id],
            "addresses": self.addresses,
        }

    def _bytes(self) -> bytes:
        flags = 1 if self.force else 0
        return b"".join([
            struct.pack("<II", self.CONSTRUCTOR_ID, flags),
            struct.pack("<Ii", VECTOR_CONSTRUCTOR_ID, len(self.id)),
            b"".join(u._bytes() for u in self.id),
            struct.pack("<Ii", VECTOR_CONSTRUCTOR_ID, len(self.addresses)),
            b"".join(self.serialize_bytes(addr) for addr in self.addresses),
        ])

    @staticmethod
    def read_result(reader: BinaryReader) -> WalletUserAddresses:
        cid = reader.read_int(signed=False)
        if cid != WalletUserAddresses.CONSTRUCTOR_ID:
            raise ValueError(f"Unexpected response constructor for wallet.getUserAddresses: {hex(cid)}")
        return WalletUserAddresses.from_reader(reader)


def parse_target_identifier(raw_arg: str) -> int | str:
    """Parse a @username, username, or numeric Telegram user ID."""
    cleaned = raw_arg.strip()
    if re.fullmatch(r"-?\d+", cleaned):
        return int(cleaned)
    return cleaned


async def resolve_user_entity(client: TelegramClient, target: int | str) -> tuple[object, object]:
    """Resolve a Telegram User entity and InputUser from username or ID."""
    entity = await client.get_entity(target)
    if not isinstance(entity, types.User):
        raise ValueError("Faqat foydalanuvchi (@username yoki user ID) uchun Gram hamyon tekshiriladi.")
    return entity, utils.get_input_user(entity)


async def get_user_gram_addresses(client: TelegramClient, input_user: TLObject) -> list[WalletUserAddress]:
    """Fetch user's Gram wallet addresses via wallet.getUserAddresses#5275dfdd."""
    res = await client(GetUserAddressesRequest(force=False, id=[input_user], addresses=[]))
    if res.addresses:
        return res.addresses
    res = await client(GetUserAddressesRequest(force=True, id=[input_user], addresses=[]))
    return res.addresses


def format_rpc_error_uz(err: Exception) -> str:
    """Format known wallet RPC errors into clear Uzbek HTML messages."""
    err_text = str(err)
    if "WALLET_UNAVAILABLE" in err_text:
        return (
            "Telegram serveri <code>WALLET_UNAVAILABLE</code> qaytardi.\n"
            "Bu ushbu akkaunt/hududda Gram hamyon funksiyasi yoqilmaganini, "
            "foydalanuvchida Gram hamyon ochilmaganini yoki ushbu <code>API_ID</code> "
            "uchun <code>wallet.getUserAddresses</code> cheklanganini bildiradi."
        )
    if "WALLET_BALANCE_EMPTY" in err_text:
        return (
            "Telegram serveri <code>WALLET_BALANCE_EMPTY</code> qaytardi.\n"
            "Hamyon balansi bo'sh (0 GRAM) bo'lgani uchun Telegram ushbu "
            "so'rovga ruxsat bermayapti. Hisobingizda ozroq GRAM balansi "
            "bo'lganda qayta urinib ko'ring."
        )
    return f"Telegram API xatoligi: <code>{html.escape(err_text)}</code>"
