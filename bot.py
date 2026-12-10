import html

import httpx
from telethon import TelegramClient, events, utils
from telethon.errors import RPCError

from gram_lookup import (
    API_HASH,
    API_ID,
    TONCENTER_API_KEY,
    VECTOR_CONSTRUCTOR_ID,
    GetUserAddressesRequest,
    WalletUserAddress,
    WalletUserAddresses,
    format_rpc_error_uz,
    get_user_gram_addresses,
    parse_target_identifier,
    resolve_user_entity,
)

__all__ = [
    "VECTOR_CONSTRUCTOR_ID",
    "GetUserAddressesRequest",
    "WalletUserAddress",
    "WalletUserAddresses",
    "parse_target_identifier",
    "resolve_target_user",
    "get_user_gram_addresses",
    "format_saved_message",
]


async def resolve_target_user(client: TelegramClient, target: int | str | None, event) -> tuple[object, object]:
    """Resolve entity and InputUser from explicit target, reply, or private chat."""
    if target is None:
        if event.is_reply:
            reply_msg = await event.get_reply_message()
            target = reply_msg.sender_id
        elif event.is_private:
            target = event.chat_id
        else:
            raise ValueError("Foydalanuvchi ko'rsatilmadi. Misol: `.gram @username` yoki `.gram 123456789`")

    return await resolve_user_entity(client, target)


async def fetch_toncenter_address_info(address: str) -> dict | None:
    """Optionally fetch balance and contract state from Toncenter v2."""
    if not TONCENTER_API_KEY:
        return None
    try:
        async with httpx.AsyncClient(timeout=10.0) as http:
            resp = await http.get(
                "https://toncenter.com/api/v2/getAddressInformation",
                headers={"X-API-Key": TONCENTER_API_KEY},
                params={"address": address},
            )
            data = resp.json()
            if data.get("ok"):
                return data.get("result")
    except Exception:
        return None
    return None


def format_saved_message(entity, addresses: list[WalletUserAddress], info_map: dict[str, dict | None]) -> str:
    """Format the wallet lookup result for Saved Messages (HTML)."""
    full_name = html.escape(utils.get_display_name(entity) or "Noma'lum")
    username = getattr(entity, "username", None)
    user_id = getattr(entity, "id", "Noma'lum")

    user_line = f"Foydalanuvchi: {full_name}"
    if username:
        user_line += f" (@{html.escape(username)})"

    lines = [
        "<b>Gram Hamyon Ma'lumoti</b>",
        user_line,
        f"ID: <code>{html.escape(str(user_id))}</code>",
        "",
    ]

    for idx, item in enumerate(addresses, start=1):
        prefix = f"{idx}. " if len(addresses) > 1 else ""
        lines.append(f"{prefix}Manzil: <code>{html.escape(item.address)}</code>")
        if item.public_key:
            lines.append(f"Public key: <code>{item.public_key.hex()}</code>")
        info = info_map.get(item.address)
        if info:
            balance_nano = int(info.get("balance", 0))
            balance_gram = balance_nano / 1e9
            state = html.escape(str(info.get("state", "unknown")))
            lines.append(f"Balans: <code>{balance_gram:.4f}</code> | Holat: <code>{state}</code>")

    return "\n".join(lines)


def register_handlers(client: TelegramClient) -> None:
    """Register the .gram Saved Messages lookup command on a Telethon client."""

    @client.on(events.NewMessage(outgoing=True, pattern=r"^\.gram(?:\s+(.+))?$"))
    async def handle_gram_lookup(event):
        raw_arg = event.pattern_match.group(1)
        target = parse_target_identifier(raw_arg) if raw_arg else None

        await event.edit("Gram hamyon manzili qidirilmoqda...")
        try:
            entity, input_user = await resolve_target_user(client, target, event)
            addresses = await get_user_gram_addresses(client, input_user)

            if not addresses:
                await event.edit("Ushbu foydalanuvchining Gram hamyon manzili topilmadi.")
                return

            info_map = {}
            for item in addresses:
                info_map[item.address] = await fetch_toncenter_address_info(item.address)

            saved_text = format_saved_message(entity, addresses, info_map)
            me = await client.get_me()

            if event.chat_id == me.id:
                await event.edit(saved_text, parse_mode="html")
            else:
                await client.send_message("me", saved_text, parse_mode="html")
                await event.edit("✅ Gram hamyon manzili Saved Messages ga yuborildi.")
        except RPCError as e:
            await event.edit(format_rpc_error_uz(e), parse_mode="html")
        except Exception as e:
            await event.edit(f"Xatolik: <code>{html.escape(str(e))}</code>", parse_mode="html")


def main() -> None:
    if not API_ID or not API_HASH:
        raise RuntimeError(".env faylda API_ID va API_HASH ko'rsatilmagan.")
    client = TelegramClient("gram_userbot", API_ID, API_HASH)
    register_handlers(client)
    client.start()
    print("Gram wallet lookup userbot ishga tushdi...")
    client.run_until_disconnected()


if __name__ == "__main__":
    main()
