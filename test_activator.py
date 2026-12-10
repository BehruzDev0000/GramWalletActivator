import base64
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from ton_core import mnemonic_new

from activator_bot import ActivatorCoordinator, build_invoice_message, handle_pre_checkout
from locales import t
from storage import OrderStore
from wallet_service import (
    NANOTON,
    TonWalletService,
    extract_toncenter_comment,
    parse_incoming_payments,
    to_non_bounceable,
)


def test_to_non_bounceable_converts_eq_to_uq():
    # Bounceable EQ address -> UQ non-bounceable for same account
    eq_addr = "EQB0XGQnDrpV1trhYNPqSrLod1WFKkx1KXkxicIgBNdgxqc5"
    uq_addr = to_non_bounceable(eq_addr)
    assert uq_addr == "UQB0XGQnDrpV1trhYNPqSrLod1WFKkx1KXkxicIgBNdgxvr8"


def test_extract_toncenter_comment_plain_and_base64():
    assert extract_toncenter_comment({"message": "  act_123  "}) == "act_123"
    b64 = base64.b64encode(b"act_456").decode("ascii")
    assert extract_toncenter_comment({"msg_data": {"@type": "msg.dataText", "text": b64}}) == "act_456"
    assert extract_toncenter_comment({}) == ""


def test_parse_incoming_payments_filters_properly():
    txs = [
        # Valid 0.1 TON payment
        {
            "utime": 1000,
            "transaction_id": {"hash": "tx_ok", "lt": "1"},
            "in_msg": {"source": "UQSender", "value": str(int(0.1 * NANOTON)), "message": "act_99"},
        },
        # Underpaid
        {
            "utime": 1001,
            "transaction_id": {"hash": "tx_low", "lt": "2"},
            "in_msg": {"source": "UQSender", "value": str(int(0.05 * NANOTON)), "message": "act_99"},
        },
        # External msg (no source)
        {
            "utime": 1002,
            "transaction_id": {"hash": "tx_ext", "lt": "3"},
            "in_msg": {"source": "", "value": str(int(0.2 * NANOTON)), "message": "act_99"},
        },
        # Wrong comment
        {
            "utime": 1003,
            "transaction_id": {"hash": "tx_other", "lt": "4"},
            "in_msg": {"source": "UQSender", "value": str(int(0.2 * NANOTON)), "message": "act_other"},
        },
    ]

    matches = parse_incoming_payments(txs, expected_comment="act_99", min_amount_nano=int(0.1 * NANOTON), min_utime=900)
    assert len(matches) == 1
    assert matches[0].tx_hash == "tx_ok"
    assert matches[0].amount_nano == 100_000_000


def test_order_store_atomic_claim_and_replay_protection(tmp_path):
    store = OrderStore(tmp_path / "orders.db")
    try:
        o1 = store.create_order(111, "@user1", "act_1", 0.1, 0.01, "UQB0XGQnDrpV1trhYNPqSrLod1WFKkx1KXkxicIgBNdgxvr8")
        o2 = store.create_order(222, "@user2", "act_2", 0.1, 0.01, "UQB0XGQnDrpV1trhYNPqSrLod1WFKkx1KXkxicIgBNdgxvr8")

        assert store.claim_order_for_payout(o1.id, "hash_abc") is True
        # Double-claim same order fails
        assert store.claim_order_for_payout(o1.id, "hash_def") is False
        # Reusing same payment_tx_hash on another order fails
        assert store.claim_order_for_payout(o2.id, "hash_abc") is False
        assert store.is_tx_used("hash_abc") is True

        store.mark_sent(o1.id, "UQB0XGQnDrpV1trhYNPqSrLod1WFKkx1KXkxicIgBNdgxvr8", "out_hash_1")
        updated = store.get_order(o1.id)
        assert updated.status == "sent"
        assert updated.payout_tx_hash == "out_hash_1"
    finally:
        store.close()


@pytest.mark.asyncio
async def test_wallet_service_auto_selects_active_version(monkeypatch):
    words = " ".join(mnemonic_new(24))
    svc = TonWalletService(mnemonic=words, toncenter_api_key="test_key", wallet_version="auto")
    v4_addr = svc._build_wallet("v4r2").address.to_str(is_bounceable=False)

    async def fake_info(addr: str):
        if addr == v4_addr:
            return {"state": "active", "balance": "500000000"}
        return {"state": "uninitialized", "balance": "0"}

    monkeypatch.setattr(svc, "_fetch_addr_info", fake_info)
    await svc.start()
    try:
        assert svc.selected_version == "v4r2"
        assert svc.deposit_address == v4_addr
    finally:
        await svc.close()


@pytest.mark.asyncio
async def test_wallet_service_12_word_bip39_auto_selects_tg(monkeypatch):
    bip39_12 = "abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon abandon about"
    svc = TonWalletService(mnemonic=bip39_12, toncenter_api_key="test_key", wallet_version="auto")
    tg_addr = svc._build_wallet("tg").address.to_str(is_bounceable=False)

    async def fake_info(addr: str):
        if addr == tg_addr:
            return {"state": "active", "balance": "250000000"}
        return {"state": "uninitialized", "balance": "0"}

    monkeypatch.setattr(svc, "_fetch_addr_info", fake_info)
    await svc.start()
    try:
        assert svc.selected_version == "tg"
        assert svc.deposit_address == tg_addr
    finally:
        await svc.close()


@pytest.mark.asyncio
async def test_wallet_service_12_word_ton_skips_tg_cleanly(monkeypatch):
    ton_12 = " ".join(mnemonic_new(12))
    svc = TonWalletService(mnemonic=ton_12, toncenter_api_key="test_key", wallet_version="auto")
    v5_addr = svc._build_wallet("v5r1").address.to_str(is_bounceable=False)

    async def fake_info(addr: str):
        return {"state": "uninitialized", "balance": "0"}

    monkeypatch.setattr(svc, "_fetch_addr_info", fake_info)
    await svc.start()
    try:
        assert svc.selected_version == "v5r1"
        assert svc.deposit_address == v5_addr
    finally:
        await svc.close()


@pytest.mark.asyncio
async def test_coordinator_end_to_end_payment_and_payout(tmp_path, monkeypatch):
    monkeypatch.setattr("activator_bot.ADMIN_CHAT_ID", "")
    store = OrderStore(tmp_path / "orders.db")
    try:
        target_addr = "UQB0XGQnDrpV1trhYNPqSrLod1WFKkx1KXkxicIgBNdgxvr8"
        fake_wallet = SimpleNamespace(
            deposit_address="UQDepositWalletAddress1234567890",
            get_transactions=AsyncMock(),
            send_ton=AsyncMock(return_value="payout_msg_hash_777"),
        )
        fake_bot = SimpleNamespace(send_message=AsyncMock())
        fake_bot_app = SimpleNamespace(bot=fake_bot)
        fake_userbot = SimpleNamespace(send_message=AsyncMock())

        coord = ActivatorCoordinator(store, fake_wallet, fake_userbot, fake_bot_app)
        coord.lookup_gram_address = AsyncMock(return_value=target_addr)

        order = await coord.create_order_for_target(8979944727, "@fbipolicerman")
        invoice_text, keyboard = build_invoice_message(order, fake_wallet.deposit_address)
        assert order.memo in invoice_text
        assert target_addr not in invoice_text
        assert keyboard.inline_keyboard[0][0].url.startswith("ton://transfer/")

        fake_wallet.get_transactions.return_value = [
            {
                "utime": order.created_at + 5,
                "transaction_id": {"hash": "incoming_tx_999", "lt": "42"},
                "in_msg": {
                    "source": "UQPayer",
                    "value": str(int(0.1 * NANOTON)),
                    "message": order.memo,
                },
            }
        ]

        processed, _ = await coord.check_and_process_pending()
        assert processed is True

        fake_wallet.send_ton.assert_awaited_once()
        call_kwargs = fake_wallet.send_ton.call_args.kwargs
        assert call_kwargs["dest_address"] == target_addr
        assert call_kwargs["amount_ton"] == 0.01

        saved = store.get_order(order.id)
        assert saved.status == "sent"
        assert saved.payout_tx_hash == "payout_msg_hash_777"
        assert fake_bot.send_message.await_count == 2
        final_msg = fake_bot.send_message.call_args_list[1].kwargs["text"]
        assert target_addr not in final_msg
        assert "0.01 TON" in final_msg
    finally:
        store.close()


@pytest.mark.asyncio
async def test_stars_payment_flow_and_clean_admin_log(tmp_path, monkeypatch):
    monkeypatch.setattr("activator_bot.ADMIN_CHAT_ID", "999999")
    store = OrderStore(tmp_path / "orders.db")
    try:
        assert store.get_user_lang(555) == "en"
        store.set_user_lang(555, "uz")
        assert store.get_user_lang(555) == "uz"

        target_addr = "UQB0XGQnDrpV1trhYNPqSrLod1WFKkx1KXkxicIgBNdgxvr8"
        fake_wallet = SimpleNamespace(
            deposit_address="UQDepositWalletAddress1234567890",
            get_transactions=AsyncMock(),
            send_ton=AsyncMock(return_value="payout_msg_hash_stars"),
        )
        fake_bot = SimpleNamespace(send_message=AsyncMock())
        fake_bot_app = SimpleNamespace(bot=fake_bot)
        fake_userbot = SimpleNamespace(send_message=AsyncMock())

        coord = ActivatorCoordinator(store, fake_wallet, fake_userbot, fake_bot_app)
        coord.lookup_gram_address = AsyncMock(return_value=target_addr)

        order = await coord.create_order_for_target(
            555, "@dev_behruz", payment_method="stars", dest_address=target_addr
        )
        assert order.payment_method == "stars"
        assert order.expected_stars == 15

        pre_query = SimpleNamespace(
            from_user=SimpleNamespace(id=555),
            invoice_payload=f"stars:{order.id}",
            currency="XTR",
            total_amount=15,
            answer=AsyncMock(),
        )
        fake_update = SimpleNamespace(pre_checkout_query=pre_query)
        fake_context = SimpleNamespace(bot_data={"coordinator": coord})
        await handle_pre_checkout(fake_update, fake_context)
        pre_query.answer.assert_awaited_once_with(ok=True)

        ok = await coord.process_stars_payment(order.id, "tg_charge_abc123")
        assert ok is True
        # Duplicate Stars charge_id cannot trigger another payout
        assert await coord.process_stars_payment(order.id, "tg_charge_abc123") is False

        saved = store.get_order(order.id)
        assert saved.status == "sent"
        assert saved.payment_tx_hash == "stars:tg_charge_abc123"

        # Verify admin log omits Dest, Kirish tx, and Chiqish msg hash
        admin_call = fake_bot.send_message.call_args_list[-1].kwargs
        assert admin_call["chat_id"] == 999999
        admin_text = admin_call["text"]
        assert f"Buyurtma #{order.id} bajarildi" in admin_text
        assert "@dev_behruz" in admin_text
        assert "Dest:" not in admin_text
        assert "Kirish tx:" not in admin_text
        assert "Chiqish msg hash:" not in admin_text
        assert target_addr not in admin_text
    finally:
        store.close()


def test_locales_default_english_and_all_langs():
    assert "Choose an option" in t(None, "welcome", ton_amount=0.1, stars_amount=15, payout_amount=0.01)
    assert "Выберите нужный пункт" in t("ru", "welcome", ton_amount=0.1, stars_amount=15, payout_amount=0.01)
    assert "Quyidan kerakli bo'limni tanlang" in t("uz", "welcome", ton_amount=0.1, stars_amount=15, payout_amount=0.01)
