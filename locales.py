SUPPORTED_LANGS = ("en", "ru", "uz")
DEFAULT_LANG = "en"

LANG_LABELS = {
    "en": "🇬🇧 English",
    "ru": "🇷🇺 Русский",
    "uz": "🇺🇿 O'zbekcha",
}

TRANSLATIONS: dict[str, dict[str, str]] = {
    "en": {
        "welcome": (
            "👋 <b>Gram (Money) Wallet Activator Bot</b>\n\n"
            "1️⃣ Pay <b>{ton_amount:g} TON</b> or <b>{stars_amount} ⭐ Stars</b>.\n"
            "2️⃣ Our system detects your Telegram Gram (Money) wallet automatically.\n"
            "3️⃣ We send <b>{payout_amount:g} TON</b> to activate it and notify you here.\n\n"
            "Choose an option below:"
        ),
        "btn_activate_self": "🚀 Activate my account",
        "btn_activate_other": "👤 Activate another @username",
        "btn_my_orders": "📊 My orders",
        "btn_language": "🌐 Language: EN",
        "choose_lang": "🌐 Choose your preferred language:",
        "lang_updated": "✅ Language set to <b>English</b>.",
        "ask_username_no_handle": (
            "You don't have a Telegram <code>@username</code> set.\n"
            "Please send the <code>@username</code> of the account you want to activate:"
        ),
        "ask_username": "Send the target user's <code>@username</code> (for example: <code>@durov</code>):",
        "checking_address": "🔍 Checking Gram wallet availability...",
        "choose_payment_method": (
            "💳 <b>Choose payment method</b>\n\n"
            "🎯 Target account: <code>{target}</code>\n"
            "Select how you want to pay:"
        ),
        "btn_pay_ton": "💎 Pay {ton_amount:g} TON",
        "btn_pay_stars": "⭐ Pay {stars_amount} Stars",
        "btn_back_menu": "⬅️ Back to menu",
        "invoice_ton": (
            "🧾 <b>Order #{order_id}</b>\n\n"
            "🎯 Target account: <code>{target}</code>\n\n"
            "💳 <b>Payment details:</b>\n"
            "• Address: <code>{deposit_addr}</code>\n"
            "• Amount: <code>{ton_amount:g}</code> TON\n"
            "• Comment / Memo: <code>{memo}</code>\n\n"
            "⚠️ <b>Important:</b> Always include the comment (<code>{memo}</code>)! "
            "Once confirmed, <b>{payout_amount:g} TON</b> will be sent automatically."
        ),
        "btn_tonkeeper": "💎 Pay via Tonkeeper",
        "btn_check_payment": "🔄 Check payment",
        "stars_title": "Gram Wallet Activation",
        "stars_desc": "Activate Telegram Money (Gram) wallet for {target}",
        "stars_price_label": "Activation ({stars_amount} Stars)",
        "stars_invoice_hint": "⭐ Complete the <b>{stars_amount} Stars</b> invoice above for <code>{target}</code>.",
        "no_orders": "You have no orders yet.",
        "orders_header": "📊 <b>Your recent orders:</b>\n",
        "order_line": "• <b>#{order_id}</b> | <code>{target}</code> | {method} | Status: <code>{status}</code>",
        "order_not_found": "Order not found.",
        "payment_pending": "⏳ Payment not detected yet. Checking again shortly.",
        "no_pending_order": "No pending order found.",
        "payment_confirmed": "Payment confirmed and activation completed.",
        "payment_received_ton": (
            "✅ <b>{amount:g} TON</b> payment received!\n"
            "Sending <b>{payout_amount:g} TON</b> for <code>{target}</code>..."
        ),
        "payment_received_stars": (
            "✅ <b>{stars_amount} ⭐ Stars</b> payment received!\n"
            "Sending <b>{payout_amount:g} TON</b> for <code>{target}</code>..."
        ),
        "activation_success": (
            "🎉 <b>Gram wallet activation sent!</b>\n\n"
            "👤 Account: <code>{target}</code>\n"
            "💸 Sent: <b>{payout_amount:g} TON</b>\n\n"
            "📱 <i>Fully close and reopen Telegram to see the <b>Money</b> section "
            "(it may take 15–30 seconds).</i>"
        ),
        "activation_failed": "❌ Failed to process Order #{order_id}:\n<code>{error}</code>",
        "order_create_failed": "❌ Could not create order:\n<code>{error}</code>",
        "session_expired": "Session state expired. Please tap /start and try again.",
        "precheckout_invalid": "Order is no longer valid or already processed.",
        "err_wallet_unavailable": (
            "Telegram server returned <code>WALLET_UNAVAILABLE</code>.\n"
            "Gram wallet lookup is currently unavailable for this account or target."
        ),
        "err_wallet_balance_empty": (
            "Telegram server returned <code>WALLET_BALANCE_EMPTY</code>.\n"
            "The lookup account needs a non-zero GRAM balance to query new addresses."
        ),
        "err_user_only": "Only Telegram user accounts (@username or user ID) can be activated.",
        "err_address_not_found": "Could not find a Gram wallet address for this user.",
    },
    "ru": {
        "welcome": (
            "👋 <b>Бот активации Gram (Money) кошелька</b>\n\n"
            "1️⃣ Оплатите <b>{ton_amount:g} TON</b> или <b>{stars_amount} ⭐ Stars</b>.\n"
            "2️⃣ Система автоматически определит ваш Gram (Money) кошелёк в Telegram.\n"
            "3️⃣ Мы отправим <b>{payout_amount:g} TON</b> для активации и уведомим вас здесь.\n\n"
            "Выберите нужный пункт:"
        ),
        "btn_activate_self": "🚀 Активировать мой аккаунт",
        "btn_activate_other": "👤 Другой @username",
        "btn_my_orders": "📊 Мои заказы",
        "btn_language": "🌐 Язык: RU",
        "choose_lang": "🌐 Выберите язык интерфейса:",
        "lang_updated": "✅ Язык изменён на <b>Русский</b>.",
        "ask_username_no_handle": (
            "У вас не установлен <code>@username</code> в Telegram.\n"
            "Отправьте <code>@username</code> аккаунта, который нужно активировать:"
        ),
        "ask_username": "Отправьте <code>@username</code> пользователя (например: <code>@durov</code>):",
        "checking_address": "🔍 Проверка доступности Gram кошелька...",
        "choose_payment_method": (
            "💳 <b>Выберите способ оплаты</b>\n\n"
            "🎯 Аккаунт: <code>{target}</code>\n"
            "Выберите удобный вариант оплаты:"
        ),
        "btn_pay_ton": "💎 Оплатить {ton_amount:g} TON",
        "btn_pay_stars": "⭐ Оплатить {stars_amount} Stars",
        "btn_back_menu": "⬅️ В меню",
        "invoice_ton": (
            "🧾 <b>Заказ #{order_id}</b>\n\n"
            "🎯 Аккаунт: <code>{target}</code>\n\n"
            "💳 <b>Реквизиты оплаты:</b>\n"
            "• Адрес: <code>{deposit_addr}</code>\n"
            "• Сумма: <code>{ton_amount:g}</code> TON\n"
            "• Комментарий (Memo): <code>{memo}</code>\n\n"
            "⚠️ <b>Важно:</b> Обязательно укажите комментарий (<code>{memo}</code>)! "
            "После подтверждения автоматически отправим <b>{payout_amount:g} TON</b>."
        ),
        "btn_tonkeeper": "💎 Оплатить через Tonkeeper",
        "btn_check_payment": "🔄 Проверить оплату",
        "stars_title": "Активация Gram кошелька",
        "stars_desc": "Активация Telegram Money (Gram) кошелька для {target}",
        "stars_price_label": "Активация ({stars_amount} Stars)",
        "stars_invoice_hint": "⭐ Оплатите счёт на <b>{stars_amount} Stars</b> выше для <code>{target}</code>.",
        "no_orders": "У вас пока нет заказов.",
        "orders_header": "📊 <b>Ваши последние заказы:</b>\n",
        "order_line": "• <b>#{order_id}</b> | <code>{target}</code> | {method} | Статус: <code>{status}</code>",
        "order_not_found": "Заказ не найден.",
        "payment_pending": "⏳ Оплата пока не найдена. Повторим проверку чуть позже.",
        "no_pending_order": "Ожидающий заказ не найден.",
        "payment_confirmed": "Оплата подтверждена и активация выполнена.",
        "payment_received_ton": (
            "✅ Платёж <b>{amount:g} TON</b> получен!\n"
            "Отправляем <b>{payout_amount:g} TON</b> для <code>{target}</code>..."
        ),
        "payment_received_stars": (
            "✅ Платёж <b>{stars_amount} ⭐ Stars</b> получен!\n"
            "Отправляем <b>{payout_amount:g} TON</b> для <code>{target}</code>..."
        ),
        "activation_success": (
            "🎉 <b>Активация Gram кошелька отправлена!</b>\n\n"
            "👤 Аккаунт: <code>{target}</code>\n"
            "💸 Отправлено: <b>{payout_amount:g} TON</b>\n\n"
            "📱 <i>Полностью закройте и снова откройте Telegram, чтобы появился раздел <b>Money</b> "
            "(может занять 15–30 секунд).</i>"
        ),
        "activation_failed": "❌ Ошибка при выполнении заказа #{order_id}:\n<code>{error}</code>",
        "order_create_failed": "❌ Не удалось создать заказ:\n<code>{error}</code>",
        "session_expired": "Сессия устарела. Нажмите /start и попробуйте снова.",
        "precheckout_invalid": "Заказ больше не актуален или уже обработан.",
        "err_wallet_unavailable": (
            "Сервер Telegram вернул <code>WALLET_UNAVAILABLE</code>.\n"
            "Проверка Gram кошелька сейчас недоступна для этого аккаунта."
        ),
        "err_wallet_balance_empty": (
            "Сервер Telegram вернул <code>WALLET_BALANCE_EMPTY</code>.\n"
            "На балансе аккаунта-поисковика должно быть немного GRAM."
        ),
        "err_user_only": "Активация возможна только для личных аккаунтов (@username или user ID).",
        "err_address_not_found": "Не удалось найти адрес Gram кошелька для этого пользователя.",
    },
    "uz": {
        "welcome": (
            "👋 <b>Gram (Money) Hamyon Faollashtiruvchi Bot</b>\n\n"
            "1️⃣ <b>{ton_amount:g} TON</b> yoki <b>{stars_amount} ⭐ Stars</b> to'lov qilasiz.\n"
            "2️⃣ Userbot Telegram'dan Gram (Money) hamyoningizni avtomatik aniqlaydi.\n"
            "3️⃣ Hamyoningizga <b>{payout_amount:g} TON</b> yuboriladi va shu botdan xabar keladi.\n\n"
            "Quyidan kerakli bo'limni tanlang:"
        ),
        "btn_activate_self": "🚀 O'z hisobimni faollashtirish",
        "btn_activate_other": "👤 Boshqa @username uchun",
        "btn_my_orders": "📊 Buyurtmalarim",
        "btn_language": "🌐 Til: UZ",
        "choose_lang": "🌐 Bot tilini tanlang:",
        "lang_updated": "✅ Til <b>O'zbekcha</b> ga o'zgartirildi.",
        "ask_username_no_handle": (
            "Sizda Telegram <code>@username</code> o'rnatilmagan.\n"
            "Iltimos, faollashtirmoqchi bo'lgan hisobning <code>@username</code> ini yuboring:"
        ),
        "ask_username": "Faollashtirmoqchi bo'lgan foydalanuvchining <code>@username</code> ini yuboring (masalan: <code>@durov</code>):",
        "checking_address": "🔍 Gram hamyon tekshirilmoqda...",
        "choose_payment_method": (
            "💳 <b>To'lov usulini tanlang</b>\n\n"
            "🎯 Faollashtiriladigan hisob: <code>{target}</code>\n"
            "Qaysi usulda to'lov qilasiz?"
        ),
        "btn_pay_ton": "💎 {ton_amount:g} TON bilan to'lash",
        "btn_pay_stars": "⭐ {stars_amount} Stars bilan to'lash",
        "btn_back_menu": "⬅️ Bosh menyu",
        "invoice_ton": (
            "🧾 <b>Buyurtma #{order_id}</b>\n\n"
            "🎯 Faollashtiriladigan hisob: <code>{target}</code>\n\n"
            "💳 <b>To'lov ma'lumotlari:</b>\n"
            "• Manzil: <code>{deposit_addr}</code>\n"
            "• Summa: <code>{ton_amount:g}</code> TON\n"
            "• Izoh (Comment/Memo): <code>{memo}</code>\n\n"
            "⚠️ <b>Muhim:</b> To'lov vaqtida izoh (<code>{memo}</code>) ni albatta kiriting! "
            "To'lov tasdiqlangach avtomatik <b>{payout_amount:g} TON</b> yuboriladi."
        ),
        "btn_tonkeeper": "💎 Tonkeeper orqali to'lash",
        "btn_check_payment": "🔄 To'lovni tekshirish",
        "stars_title": "Gram hamyonni faollashtirish",
        "stars_desc": "{target} uchun Telegram Money (Gram) hamyonini faollashtirish",
        "stars_price_label": "Faollashtirish ({stars_amount} Stars)",
        "stars_invoice_hint": "⭐ Yuqoridagi <b>{stars_amount} Stars</b> hisob-fakturasini <code>{target}</code> uchun to'lang.",
        "no_orders": "Sizda hali buyurtmalar yo'q.",
        "orders_header": "📊 <b>Oxirgi buyurtmalaringiz:</b>\n",
        "order_line": "• <b>#{order_id}</b> | <code>{target}</code> | {method} | Holat: <code>{status}</code>",
        "order_not_found": "Buyurtma topilmadi.",
        "payment_pending": "⏳ Hali to'lov ko'rinmadi. Birozdan so'ng yana tekshiriladi.",
        "no_pending_order": "Kutilayotgan buyurtma topilmadi.",
        "payment_confirmed": "To'lov tasdiqlandi va aktivatsiya bajarildi.",
        "payment_received_ton": (
            "✅ <b>{amount:g} TON</b> to'lov qabul qilindi!\n"
            "<code>{target}</code> uchun <b>{payout_amount:g} TON</b> yuborilmoqda..."
        ),
        "payment_received_stars": (
            "✅ <b>{stars_amount} ⭐ Stars</b> to'lov qabul qilindi!\n"
            "<code>{target}</code> uchun <b>{payout_amount:g} TON</b> yuborilmoqda..."
        ),
        "activation_success": (
            "🎉 <b>Gram hamyon faollashtirish yuborildi!</b>\n\n"
            "👤 Akkaunt: <code>{target}</code>\n"
            "💸 Yuborildi: <b>{payout_amount:g} TON</b>\n\n"
            "📱 <i>Telegram ilovasini to'liq yopib qayta ochsangiz, "
            "<b>Money</b> bo'limi faollashadi (15–30 soniya kutishingiz mumkin).</i>"
        ),
        "activation_failed": "❌ Buyurtma #{order_id} ni bajarishda xatolik yuz berdi:\n<code>{error}</code>",
        "order_create_failed": "❌ Buyurtma yaratib bo'lmadi:\n<code>{error}</code>",
        "session_expired": "Jarayon muddati tugadi. /start bosib qayta urining.",
        "precheckout_invalid": "Buyurtma eskirgan yoki allaqachon bajarilgan.",
        "err_wallet_unavailable": (
            "Telegram serveri <code>WALLET_UNAVAILABLE</code> qaytardi.\n"
            "Bu ushbu akkaunt/hududda Gram hamyon funksiyasi yoqilmaganini bildiradi."
        ),
        "err_wallet_balance_empty": (
            "Telegram serveri <code>WALLET_BALANCE_EMPTY</code> qaytardi.\n"
            "Qidiruvchi hamyon balansida ozroq GRAM bo'lishi kerak."
        ),
        "err_user_only": "Faqat foydalanuvchi (@username yoki user ID) uchun Gram hamyon faollashtiriladi.",
        "err_address_not_found": "Ushbu foydalanuvchining Gram hamyon manzili topilmadi.",
    },
}


def normalize_lang(lang: str | None) -> str:
    if lang in SUPPORTED_LANGS:
        return lang
    return DEFAULT_LANG


def t(lang: str | None, key: str, **kwargs) -> str:
    code = normalize_lang(lang)
    template = TRANSLATIONS[code].get(key) or TRANSLATIONS[DEFAULT_LANG][key]
    return template.format(**kwargs) if kwargs else template
