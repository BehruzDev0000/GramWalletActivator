import asyncio
import html
import os
import secrets
from urllib.parse import quote

import httpx
from dotenv import load_dotenv
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, LabeledPrice, Update
from telegram.constants import ParseMode
from telegram.error import NetworkError, TimedOut
from telegram.ext import (
    Application,
    CallbackQueryHandler,
    CommandHandler,
    ContextTypes,
    MessageHandler,
    PreCheckoutQueryHandler,
    filters,
)
from telegram.request import HTTPXRequest
from telethon import TelegramClient
from telethon.errors import RPCError

from gram_lookup import (
    API_HASH,
    API_ID,
    TONCENTER_API_KEY,
    get_user_gram_addresses,
    parse_target_identifier,
    resolve_user_entity,
)
from locales import LANG_LABELS, SUPPORTED_LANGS, t
from storage import ActivationOrder, OrderStore
from wallet_service import NANOTON, TonWalletService, parse_incoming_payments, to_non_bounceable

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
WALLET_MNEMONIC = os.getenv("WALLET_MNEMONIC", "").strip()
WALLET_VERSION = os.getenv("WALLET_VERSION", "auto").strip()
PAYMENT_AMOUNT_TON = float(os.getenv("PAYMENT_AMOUNT_TON", "0.1"))
PAYMENT_STARS = int(os.getenv("PAYMENT_STARS", "15"))
ACTIVATION_AMOUNT_TON = float(os.getenv("ACTIVATION_AMOUNT_TON", "0.01"))
PAYOUT_COMMENT = os.getenv("PAYOUT_COMMENT", "").strip()
POLL_INTERVAL_SECONDS = int(os.getenv("POLL_INTERVAL_SECONDS", "10"))
ADMIN_CHAT_ID = os.getenv("ADMIN_CHAT_ID", "").strip()
SESSION_NAME = os.getenv("TELETHON_SESSION", "gram_userbot")


def format_localized_error(lang: str, err: Exception) -> str:
    """Format RPC and lookup errors into the user's chosen language."""
    err_text = str(err)
    if "WALLET_UNAVAILABLE" in err_text:
        return t(lang, "err_wallet_unavailable")
    if "WALLET_BALANCE_EMPTY" in err_text:
        return t(lang, "err_wallet_balance_empty")
    return html.escape(err_text)


class ActivatorCoordinator:
    """Coordinates Bot UI, Telethon Gram lookup, Toncenter/Stars payments, and TON payouts."""

    def __init__(
        self,
        store: OrderStore,
        wallet_service: TonWalletService,
        userbot: TelegramClient,
        bot_app: Application,
    ) -> None:
        self.store = store
        self.wallet_service = wallet_service
        self.userbot = userbot
        self.bot_app = bot_app
        self._lookup_lock = asyncio.Lock()

    async def lookup_gram_address(self, target_identifier: str, lang: str = "en") -> str:
        """Resolve user's non-bounceable Gram WalletTg address via Telethon userbot."""
        parsed = parse_target_identifier(target_identifier)
        async with self._lookup_lock:
            try:
                _, input_user = await resolve_user_entity(self.userbot, parsed)
            except ValueError:
                raise ValueError(t(lang, "err_user_only"))
            addresses = await get_user_gram_addresses(self.userbot, input_user)

        if not addresses:
            raise ValueError(t(lang, "err_address_not_found"))
        return to_non_bounceable(addresses[0].address)

    async def create_order_for_target(
        self,
        requester_tg_id: int,
        target_identifier: str,
        payment_method: str = "ton",
        dest_address: str | None = None,
        lang: str | None = None,
    ) -> ActivationOrder:
        """Create a pending TON or Stars payment order after verifying Gram address."""
        user_lang = lang or self.store.get_user_lang(requester_tg_id)
        resolved_dest = dest_address or await self.lookup_gram_address(target_identifier, lang=user_lang)
        prefix = "stars" if payment_method == "stars" else "act"
        memo = f"{prefix}_{requester_tg_id}_{secrets.token_hex(3)}"
        return self.store.create_order(
            requester_tg_id=requester_tg_id,
            target_identifier=target_identifier,
            memo=memo,
            expected_ton=PAYMENT_AMOUNT_TON if payment_method == "ton" else 0.0,
            expected_stars=PAYMENT_STARS if payment_method == "stars" else 0,
            payout_ton=ACTIVATION_AMOUNT_TON,
            dest_gram_address=resolved_dest,
            payment_method=payment_method,
        )

    async def check_and_process_pending(
        self,
        only_order_id: int | None = None,
        lang: str = "en",
    ) -> tuple[bool, str]:
        """Check Toncenter transactions and process any paid pending TON orders."""
        pending = self.store.list_pending_orders(payment_method="ton")
        if only_order_id is not None:
            pending = [o for o in pending if o.id == only_order_id]

        if not pending:
            return False, t(lang, "no_pending_order")

        txs = await self.wallet_service.get_transactions(limit=40)
        processed_any = False

        for order in pending:
            min_nano = int(round(order.expected_ton * NANOTON))
            matches = parse_incoming_payments(
                txs,
                expected_comment=order.memo,
                min_amount_nano=min_nano,
                min_utime=order.created_at - 120,
            )
            valid_match = next((m for m in matches if not self.store.is_tx_used(m.tx_hash)), None)
            if not valid_match:
                continue

            if not self.store.claim_order_for_payout(order.id, valid_match.tx_hash):
                continue

            processed_any = True
            await self.execute_payout(order)

        return processed_any, (
            t(lang, "payment_confirmed") if processed_any else t(lang, "payment_pending")
        )

    async def process_stars_payment(self, order_id: int, charge_id: str) -> bool:
        """Claim and execute payout for a paid Telegram Stars invoice."""
        order = self.store.get_order(order_id)
        if not order or order.payment_method != "stars":
            return False

        payment_ref = f"stars:{charge_id}"
        if not self.store.claim_order_for_payout(order.id, payment_ref):
            return False

        await self.execute_payout(order)
        return True

    async def _send_bot_msg(self, chat_id: int, text: str, **kwargs) -> bool:
        """Send a Telegram bot message with retries for transient httpx ReadError/NetworkError."""
        for attempt in range(3):
            try:
                await self.bot_app.bot.send_message(
                    chat_id=chat_id,
                    text=text,
                    parse_mode=ParseMode.HTML,
                    **kwargs,
                )
                return True
            except (NetworkError, TimedOut, httpx.TransportError):
                if attempt < 2:
                    await asyncio.sleep(1.5 * (attempt + 1))
        return False

    async def execute_payout(self, order: ActivationOrder) -> None:
        lang = self.store.get_user_lang(order.requester_tg_id)
        try:
            if order.payment_method == "stars":
                received_text = t(
                    lang,
                    "payment_received_stars",
                    stars_amount=order.expected_stars,
                    payout_amount=order.payout_ton,
                    target=html.escape(order.target_identifier),
                )
            else:
                received_text = t(
                    lang,
                    "payment_received_ton",
                    amount=order.expected_ton,
                    payout_amount=order.payout_ton,
                    target=html.escape(order.target_identifier),
                )

            await self._send_bot_msg(order.requester_tg_id, received_text)

            dest_addr = order.dest_gram_address or await self.lookup_gram_address(
                order.target_identifier, lang=lang
            )
            payout_hash = await self.wallet_service.send_ton(
                dest_address=dest_addr,
                amount_ton=order.payout_ton,
                comment=PAYOUT_COMMENT,
            )
            self.store.mark_sent(order.id, dest_addr, payout_hash)

            success_msg = t(
                lang,
                "activation_success",
                target=html.escape(order.target_identifier),
                payout_amount=order.payout_ton,
            )
            await self._send_bot_msg(
                order.requester_tg_id,
                success_msg,
                disable_web_page_preview=True,
            )
            await self._notify_admin(
                f"✅ Buyurtma #{order.id} bajarildi\n"
                f"Target: {html.escape(order.target_identifier)}"
            )
        except Exception as e:
            self.store.mark_failed(order.id, str(e))
            await self._send_bot_msg(
                order.requester_tg_id,
                t(lang, "activation_failed", order_id=order.id, error=html.escape(str(e))),
            )
            await self._notify_admin(
                f"❌ Buyurtma #{order.id} xatolik\n"
                f"Target: {html.escape(order.target_identifier)}\n"
                f"Sabab: <code>{html.escape(str(e))}</code>"
            )

    async def _notify_admin(self, text: str) -> None:
        if ADMIN_CHAT_ID:
            if await self._send_bot_msg(int(ADMIN_CHAT_ID), text):
                return
        try:
            await self.userbot.send_message("me", text, parse_mode="html")
        except Exception:
            pass


def build_invoice_message(
    order: ActivationOrder,
    deposit_addr: str,
    lang: str = "en",
) -> tuple[str, InlineKeyboardMarkup]:
    """Build localized TON payment instructions and inline buttons."""
    amount_nano = int(round(order.expected_ton * NANOTON))
    tonkeeper_url = f"ton://transfer/{deposit_addr}?amount={amount_nano}&text={quote(order.memo)}"

    text = t(
        lang,
        "invoice_ton",
        order_id=order.id,
        target=html.escape(order.target_identifier),
        deposit_addr=html.escape(deposit_addr),
        ton_amount=order.expected_ton,
        memo=html.escape(order.memo),
        payout_amount=order.payout_ton,
    )
    keyboard = InlineKeyboardMarkup(
        [
            [InlineKeyboardButton(t(lang, "btn_tonkeeper"), url=tonkeeper_url)],
            [InlineKeyboardButton(t(lang, "btn_check_payment"), callback_data=f"check:{order.id}")],
        ]
    )
    return text, keyboard


def main_menu_keyboard(lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [InlineKeyboardButton(t(lang, "btn_activate_self"), callback_data="activate_self")],
            [InlineKeyboardButton(t(lang, "btn_activate_other"), callback_data="activate_other")],
            [
                InlineKeyboardButton(t(lang, "btn_my_orders"), callback_data="my_orders"),
                InlineKeyboardButton(t(lang, "btn_language"), callback_data="lang_menu"),
            ],
        ]
    )


def payment_method_keyboard(lang: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [
            [
                InlineKeyboardButton(
                    t(lang, "btn_pay_ton", ton_amount=PAYMENT_AMOUNT_TON),
                    callback_data="pay_method:ton",
                )
            ],
            [
                InlineKeyboardButton(
                    t(lang, "btn_pay_stars", stars_amount=PAYMENT_STARS),
                    callback_data="pay_method:stars",
                )
            ],
            [InlineKeyboardButton(t(lang, "btn_back_menu"), callback_data="menu_home")],
        ]
    )


def language_keyboard() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(
        [[InlineKeyboardButton(LANG_LABELS[code], callback_data=f"set_lang:{code}") for code in SUPPORTED_LANGS]]
    )


def _welcome_text(lang: str) -> str:
    return t(
        lang,
        "welcome",
        ton_amount=PAYMENT_AMOUNT_TON,
        stars_amount=PAYMENT_STARS,
        payout_amount=ACTIVATION_AMOUNT_TON,
    )


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_user or not update.message:
        return
    context.user_data.pop("awaiting_username", None)
    context.user_data.pop("pending_target", None)
    context.user_data.pop("pending_dest_addr", None)

    coord: ActivatorCoordinator = context.bot_data["coordinator"]
    lang = coord.store.get_user_lang(update.effective_user.id)
    await update.message.reply_text(
        _welcome_text(lang),
        parse_mode=ParseMode.HTML,
        reply_markup=main_menu_keyboard(lang),
    )


async def cmd_lang(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.effective_user or not update.message:
        return
    coord: ActivatorCoordinator = context.bot_data["coordinator"]
    lang = coord.store.get_user_lang(update.effective_user.id)
    await update.message.reply_text(
        t(lang, "choose_lang"),
        parse_mode=ParseMode.HTML,
        reply_markup=language_keyboard(),
    )


async def handle_callback(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.callback_query
    if not query or not update.effective_user:
        return
    await query.answer()

    coord: ActivatorCoordinator = context.bot_data["coordinator"]
    user = update.effective_user
    lang = coord.store.get_user_lang(user.id)
    data = query.data or ""

    if data == "menu_home":
        context.user_data.pop("awaiting_username", None)
        context.user_data.pop("pending_target", None)
        context.user_data.pop("pending_dest_addr", None)
        await query.message.reply_text(
            _welcome_text(lang),
            parse_mode=ParseMode.HTML,
            reply_markup=main_menu_keyboard(lang),
        )
        return

    if data == "lang_menu":
        await query.message.reply_text(
            t(lang, "choose_lang"),
            parse_mode=ParseMode.HTML,
            reply_markup=language_keyboard(),
        )
        return

    if data.startswith("set_lang:"):
        new_lang = coord.store.set_user_lang(user.id, data.split(":", 1)[1])
        await query.message.reply_text(t(new_lang, "lang_updated"), parse_mode=ParseMode.HTML)
        await query.message.reply_text(
            _welcome_text(new_lang),
            parse_mode=ParseMode.HTML,
            reply_markup=main_menu_keyboard(new_lang),
        )
        return

    if data == "activate_self":
        if not user.username:
            context.user_data["awaiting_username"] = True
            await query.message.reply_text(
                t(lang, "ask_username_no_handle"),
                parse_mode=ParseMode.HTML,
            )
            return

        await _prepare_target_payment_choice(query.message, context, coord, lang, f"@{user.username}")
        return

    if data == "activate_other":
        context.user_data["awaiting_username"] = True
        await query.message.reply_text(t(lang, "ask_username"), parse_mode=ParseMode.HTML)
        return

    if data.startswith("pay_method:"):
        method = data.split(":", 1)[1]
        target = context.user_data.get("pending_target")
        dest_addr = context.user_data.get("pending_dest_addr")
        if not target or not dest_addr:
            await query.message.reply_text(t(lang, "session_expired"), parse_mode=ParseMode.HTML)
            return

        context.user_data.pop("pending_target", None)
        context.user_data.pop("pending_dest_addr", None)

        try:
            order = await coord.create_order_for_target(
                requester_tg_id=user.id,
                target_identifier=target,
                payment_method=method,
                dest_address=dest_addr,
                lang=lang,
            )
        except Exception as e:
            await query.message.reply_text(
                t(lang, "order_create_failed", error=format_localized_error(lang, e)),
                parse_mode=ParseMode.HTML,
            )
            return

        if method == "stars":
            await context.bot.send_invoice(
                chat_id=user.id,
                title=t(lang, "stars_title"),
                description=t(lang, "stars_desc", target=target),
                payload=f"stars:{order.id}",
                provider_token="",
                currency="XTR",
                prices=[
                    LabeledPrice(
                        label=t(lang, "stars_price_label", stars_amount=PAYMENT_STARS),
                        amount=PAYMENT_STARS,
                    )
                ],
            )
            await query.message.reply_text(
                t(lang, "stars_invoice_hint", stars_amount=PAYMENT_STARS, target=html.escape(target)),
                parse_mode=ParseMode.HTML,
            )
        else:
            text, keyboard = build_invoice_message(order, coord.wallet_service.deposit_address, lang)
            await query.message.reply_text(text, parse_mode=ParseMode.HTML, reply_markup=keyboard)
        return

    if data == "my_orders":
        orders = coord.store.list_user_orders(user.id, limit=5)
        if not orders:
            await query.message.reply_text(t(lang, "no_orders"))
            return
        lines = [t(lang, "orders_header")]
        for o in orders:
            method_label = f"{o.expected_stars}⭐" if o.payment_method == "stars" else f"{o.expected_ton:g} TON"
            lines.append(
                t(
                    lang,
                    "order_line",
                    order_id=o.id,
                    target=html.escape(o.target_identifier),
                    method=method_label,
                    status=o.status,
                )
            )
        await query.message.reply_text("\n".join(lines), parse_mode=ParseMode.HTML)
        return

    if data.startswith("check:"):
        order_id = int(data.split(":", 1)[1])
        order = coord.store.get_order(order_id)
        if not order or order.requester_tg_id != user.id:
            await query.message.reply_text(t(lang, "order_not_found"))
            return
        ok, msg = await coord.check_and_process_pending(only_order_id=order_id, lang=lang)
        if not ok:
            await query.message.reply_text(msg)


async def handle_text_username(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.effective_user:
        return
    if not context.user_data.get("awaiting_username"):
        return

    raw = (update.message.text or "").strip()
    if not raw:
        return
    context.user_data.pop("awaiting_username", None)
    target = raw if raw.startswith("@") or raw.lstrip("-").isdigit() else f"@{raw}"
    coord: ActivatorCoordinator = context.bot_data["coordinator"]
    lang = coord.store.get_user_lang(update.effective_user.id)
    await _prepare_target_payment_choice(update.message, context, coord, lang, target)


async def _prepare_target_payment_choice(
    message,
    context: ContextTypes.DEFAULT_TYPE,
    coord: ActivatorCoordinator,
    lang: str,
    target: str,
) -> None:
    status_msg = await message.reply_text(t(lang, "checking_address"))
    try:
        dest_addr = await coord.lookup_gram_address(target, lang=lang)
        context.user_data["pending_target"] = target
        context.user_data["pending_dest_addr"] = dest_addr
        await status_msg.edit_text(
            t(lang, "choose_payment_method", target=html.escape(target)),
            parse_mode=ParseMode.HTML,
            reply_markup=payment_method_keyboard(lang),
        )
    except RPCError as e:
        await status_msg.edit_text(format_localized_error(lang, e), parse_mode=ParseMode.HTML)
    except Exception as e:
        await status_msg.edit_text(
            t(lang, "order_create_failed", error=format_localized_error(lang, e)),
            parse_mode=ParseMode.HTML,
        )


async def handle_pre_checkout(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    query = update.pre_checkout_query
    if not query:
        return

    coord: ActivatorCoordinator = context.bot_data["coordinator"]
    lang = coord.store.get_user_lang(query.from_user.id)
    payload = query.invoice_payload or ""

    if not payload.startswith("stars:"):
        await query.answer(ok=False, error_message=t(lang, "precheckout_invalid"))
        return

    try:
        order_id = int(payload.split(":", 1)[1])
    except ValueError:
        await query.answer(ok=False, error_message=t(lang, "precheckout_invalid"))
        return

    order = coord.store.get_order(order_id)
    valid = (
        order is not None
        and order.status == "pending"
        and order.payment_method == "stars"
        and query.currency == "XTR"
        and query.total_amount == order.expected_stars
    )
    if not valid:
        await query.answer(ok=False, error_message=t(lang, "precheckout_invalid"))
        return

    await query.answer(ok=True)


async def handle_successful_payment(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if not update.message or not update.message.successful_payment:
        return

    sp = update.message.successful_payment
    payload = sp.invoice_payload or ""
    if not payload.startswith("stars:"):
        return

    try:
        order_id = int(payload.split(":", 1)[1])
    except ValueError:
        return

    coord: ActivatorCoordinator = context.bot_data["coordinator"]
    await coord.process_stars_payment(order_id, sp.telegram_payment_charge_id)


async def polling_loop(coord: ActivatorCoordinator, stop_event: asyncio.Event) -> None:
    """Continuously poll Toncenter for incoming TON payments until stop_event is set."""
    while not stop_event.is_set():
        try:
            await coord.check_and_process_pending()
        except Exception as e:
            print(f"[Poller xatosi] {e}")
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=POLL_INTERVAL_SECONDS)
        except asyncio.TimeoutError:
            pass


async def run_all() -> None:
    if not BOT_TOKEN:
        raise RuntimeError(".env faylda BOT_TOKEN ko'rsatilmagan.")
    if not API_ID or not API_HASH:
        raise RuntimeError(".env faylda API_ID va API_HASH ko'rsatilmagan.")
    if not WALLET_MNEMONIC:
        raise RuntimeError(".env faylda WALLET_MNEMONIC (12 yoki 24 talik seed phrase) ko'rsatilmagan.")

    store = OrderStore("orders.db")
    wallet_service = TonWalletService(
        mnemonic=WALLET_MNEMONIC,
        toncenter_api_key=TONCENTER_API_KEY,
        wallet_version=WALLET_VERSION,
    )
    await wallet_service.start()
    bal = await wallet_service.get_balance_ton()
    print(
        f"TON hamyon tayyor ({wallet_service.selected_version}): "
        f"{wallet_service.deposit_address} | Balans: {bal:.4f} TON"
    )

    userbot = TelegramClient(SESSION_NAME, API_ID, API_HASH)
    await userbot.start()
    me = await userbot.get_me()
    print(f"Userbot ulandi: @{me.username or me.id}")

    no_keepalive = httpx.Limits(max_keepalive_connections=0)
    bot_request = HTTPXRequest(
        connection_pool_size=16,
        read_timeout=30.0,
        write_timeout=30.0,
        connect_timeout=20.0,
        pool_timeout=20.0,
        httpx_kwargs={"limits": no_keepalive},
    )
    updates_request = HTTPXRequest(
        connection_pool_size=4,
        read_timeout=35.0,
        write_timeout=30.0,
        connect_timeout=20.0,
        pool_timeout=20.0,
        httpx_kwargs={"limits": no_keepalive},
    )
    bot_app = (
        Application.builder()
        .token(BOT_TOKEN)
        .request(bot_request)
        .get_updates_request(updates_request)
        .build()
    )
    coordinator = ActivatorCoordinator(store, wallet_service, userbot, bot_app)
    bot_app.bot_data["coordinator"] = coordinator

    bot_app.add_handler(CommandHandler("start", cmd_start))
    bot_app.add_handler(CommandHandler("lang", cmd_lang))
    bot_app.add_handler(CallbackQueryHandler(handle_callback))
    bot_app.add_handler(PreCheckoutQueryHandler(handle_pre_checkout))
    bot_app.add_handler(MessageHandler(filters.SUCCESSFUL_PAYMENT, handle_successful_payment))
    bot_app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_text_username))

    def _polling_error_callback(err) -> None:
        print(f"[Telegram polling ogohlantirish] {type(err).__name__}: {err}")

    stop_event = asyncio.Event()
    await bot_app.initialize()
    await bot_app.start()
    await bot_app.updater.start_polling(
        drop_pending_updates=True,
        timeout=20,
        error_callback=_polling_error_callback,
    )

    poller_task = asyncio.create_task(polling_loop(coordinator, stop_event))
    print("Gram Activator Bot ishga tushdi! To'xtatish uchun Ctrl+C bosing.")

    try:
        await userbot.run_until_disconnected()
    finally:
        stop_event.set()
        poller_task.cancel()
        for step in (
            bot_app.updater.stop,
            bot_app.stop,
            bot_app.shutdown,
            wallet_service.close,
            userbot.disconnect,
        ):
            try:
                await step()
            except Exception:
                pass
        store.close()


if __name__ == "__main__":
    try:
        asyncio.run(run_all())
    except KeyboardInterrupt:
        print("To'xtatildi.")
