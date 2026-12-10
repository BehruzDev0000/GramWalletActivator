import asyncio
import base64
from dataclasses import dataclass

import httpx
from ton_core import Address, MnemonicType, NetworkGlobalID
from tonutils.clients import ToncenterClient
from tonutils.contracts import WalletV4R2, WalletV5R1, WalletTg

TONCENTER_V2_URL = "https://toncenter.com/api/v2"
NANOTON = 1_000_000_000


@dataclass
class IncomingPayment:
    tx_hash: str
    lt: str
    utime: int
    source: str
    amount_nano: int
    comment: str


def extract_toncenter_comment(in_msg: dict) -> str:
    """Extract a decoded text comment from a Toncenter v2 in_msg object."""
    msg_text = in_msg.get("message")
    if isinstance(msg_text, str) and msg_text:
        return msg_text.strip()

    msg_data = in_msg.get("msg_data") or {}
    if msg_data.get("@type") == "msg.dataText":
        raw_b64 = msg_data.get("text")
        if isinstance(raw_b64, str) and raw_b64:
            try:
                return base64.b64decode(raw_b64).decode("utf-8", errors="ignore").strip()
            except Exception:
                return ""
    return ""


def parse_incoming_payments(
    transactions: list[dict],
    expected_comment: str,
    min_amount_nano: int,
    min_utime: int = 0,
) -> list[IncomingPayment]:
    """Filter Toncenter transactions matching expected comment and minimum value."""
    matches: list[IncomingPayment] = []
    target_comment = expected_comment.strip()

    for tx in transactions:
        in_msg = tx.get("in_msg") or {}
        source = (in_msg.get("source") or "").strip()
        if not source:
            continue

        try:
            value_nano = int(in_msg.get("value", 0))
        except (TypeError, ValueError):
            continue

        if value_nano < min_amount_nano:
            continue

        utime = int(tx.get("utime") or 0)
        if min_utime and utime < min_utime:
            continue

        comment = extract_toncenter_comment(in_msg)
        if comment != target_comment:
            continue

        tx_id = tx.get("transaction_id") or {}
        tx_hash = str(tx_id.get("hash") or "")
        lt = str(tx_id.get("lt") or "")
        if not tx_hash:
            continue

        matches.append(
            IncomingPayment(
                tx_hash=tx_hash,
                lt=lt,
                utime=utime,
                source=source,
                amount_nano=value_nano,
                comment=comment,
            )
        )

    return matches


def to_non_bounceable(address: str) -> str:
    """Convert any TON address string to non-bounceable (UQ...) format."""
    return Address(address).to_str(is_user_friendly=True, is_url_safe=True, is_bounceable=False)


class TonWalletService:
    """Manages 24-word seed phrase wallet, Toncenter payment verification, and payouts."""

    def __init__(
        self,
        mnemonic: str,
        toncenter_api_key: str,
        wallet_version: str = "auto",
    ) -> None:
        words = [w.strip() for w in mnemonic.split() if w.strip()]
        if len(words) not in (12, 24):
            raise ValueError("WALLET_MNEMONIC 12 yoki 24 ta so'zdan iborat bo'lishi kerak.")

        self.words = words
        self.toncenter_api_key = toncenter_api_key
        self.wallet_version = wallet_version.lower().strip()
        self.client = ToncenterClient(
            NetworkGlobalID.MAINNET,
            api_key=toncenter_api_key or None,
        )
        self.wallet = None
        self.selected_version = ""

    async def start(self) -> None:
        """Connect Toncenter client and resolve active wallet version from mnemonic."""
        await self.client.connect()
        self.wallet, self.selected_version = await self._select_wallet()

    async def close(self) -> None:
        await self.client.close()

    def _build_wallet(self, version: str):
        if version == "v4r2":
            w, _, _, _ = WalletV4R2.from_mnemonic(self.client, self.words)
            return w
        if version == "v5r1":
            w, _, _, _ = WalletV5R1.from_mnemonic(self.client, self.words)
            return w
        if version == "tg":
            w, _, _, _ = WalletTg.from_mnemonic(
                self.client,
                self.words,
                mnemonic_type=MnemonicType.MULTICHAIN,
            )
            return w
        raise ValueError(f"Noto'g'ri WALLET_VERSION: {version}. (auto, v4r2, v5r1, tg)")

    async def _toncenter_get(self, path: str, params: dict, timeout: float = 12.0) -> dict:
        headers = {"X-API-Key": self.toncenter_api_key} if self.toncenter_api_key else {}
        last_err: Exception | None = None
        for attempt in range(3):
            try:
                async with httpx.AsyncClient(
                    timeout=timeout,
                    limits=httpx.Limits(max_keepalive_connections=0),
                ) as http:
                    resp = await http.get(f"{TONCENTER_V2_URL}/{path}", headers=headers, params=params)
                    return resp.json()
            except httpx.TransportError as e:
                last_err = e
                if attempt < 2:
                    await asyncio.sleep(1.0 * (attempt + 1))
        raise RuntimeError(f"Toncenter tarmoq xatoligi ({path}): {last_err}")

    async def _fetch_addr_info(self, address: str) -> dict:
        try:
            data = await self._toncenter_get("getAddressInformation", {"address": address}, timeout=10.0)
            if data.get("ok"):
                return data.get("result") or {}
        except Exception:
            return {}
        return {}

    async def _select_wallet(self):
        if self.wallet_version != "auto":
            return self._build_wallet(self.wallet_version), self.wallet_version

        candidates = []
        for ver in ("v5r1", "v4r2", "tg"):
            try:
                w = self._build_wallet(ver)
            except ValueError:
                continue
            addr = w.address.to_str(is_bounceable=False)
            info = await self._fetch_addr_info(addr)
            bal = int(info.get("balance", 0) or 0)
            active = info.get("state") == "active"
            candidates.append((active, bal, ver, w))

        if not candidates:
            raise ValueError("Seed phrase birorta qo'llab-quvvatlanadigan hamyon versiyasiga mos kelmadi.")

        # Prefer active wallet with highest balance; default to first valid candidate (v5r1)
        candidates.sort(key=lambda item: (item[0], item[1]), reverse=True)
        _, _, best_ver, best_wallet = candidates[0]
        return best_wallet, best_ver

    @property
    def deposit_address(self) -> str:
        if self.wallet is None:
            raise RuntimeError("Wallet hali ishga tushirilmagan.")
        return self.wallet.address.to_str(is_user_friendly=True, is_url_safe=True, is_bounceable=False)

    async def get_balance_ton(self) -> float:
        info = await self._fetch_addr_info(self.deposit_address)
        return int(info.get("balance", 0) or 0) / NANOTON

    async def get_transactions(self, limit: int = 30) -> list[dict]:
        data = await self._toncenter_get(
            "getTransactions",
            {"address": self.deposit_address, "limit": limit},
            timeout=12.0,
        )
        if not data.get("ok"):
            raise RuntimeError(f"Toncenter getTransactions xatosi: {data.get('error')}")
        return data.get("result") or []

    async def find_payment(
        self,
        expected_comment: str,
        min_amount_ton: float,
        min_utime: int = 0,
    ) -> list[IncomingPayment]:
        txs = await self.get_transactions(limit=40)
        min_nano = int(round(min_amount_ton * NANOTON))
        return parse_incoming_payments(
            txs,
            expected_comment=expected_comment,
            min_amount_nano=min_nano,
            min_utime=min_utime,
        )

    async def send_ton(
        self,
        dest_address: str,
        amount_ton: float,
        comment: str = "",
    ) -> str:
        """Send TON to an (often uninitialized) destination address with bounce=False."""
        if self.wallet is None:
            raise RuntimeError("Wallet hali ishga tushirilmagan.")

        amount_nano = int(round(amount_ton * NANOTON))
        info = await self._fetch_addr_info(self.deposit_address)
        balance_nano = int(info.get("balance", 0) or 0)
        if balance_nano < amount_nano + int(0.005 * NANOTON):
            raise RuntimeError(
                f"Xizmat hamyonida balans yetarli emas ({balance_nano / NANOTON:.4f} TON)."
            )

        safe_dest = to_non_bounceable(dest_address)
        ext_msg = await self.wallet.transfer(
            destination=safe_dest,
            amount=amount_nano,
            body=comment or None,
            bounce=False,
        )
        return ext_msg.normalized_hash
