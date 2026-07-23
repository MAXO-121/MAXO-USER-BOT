import json
import base64
import datetime
import requests
from telegram import (
    Update,
    ReplyKeyboardMarkup,
    InlineKeyboardMarkup,
    InlineKeyboardButton,
)
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    MessageHandler,
    CallbackQueryHandler,
    ContextTypes,
    ConversationHandler,
    filters,
)

# ============ تنظیمات (اینجا رو پر کن) ============
BOT_TOKEN = "8624848662:AAH2ORMJUkNud4EKU89NyXGzJZhnSIm9lIk"
GITHUB_TOKEN = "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"
GITHUB_USERNAME = "MAXO-121"
GITHUB_REPO = "User-data"
JSON_FILE_PATH = "user.json"          # مسیر فایل داخل ریپو
GITHUB_BRANCH = "main"

ALLOWED_USER_IDS = [7195511082]  # <-- آیدی عددی تلگرام خودتو اینجا بذار
# ===================================================

GITHUB_API_URL = f"https://api.github.com/repos/{GITHUB_USERNAME}/{GITHUB_REPO}/contents/{JSON_FILE_PATH}"

DEVICE_ID, KEY, EXPIRY, OFFLINE = range(4)
DELETE_KEY = 10
EDIT_ASK_KEY, EDIT_NEW_KEY, EDIT_NEW_EXPIRY = 20, 21, 22

BTN_ADD = "➕ Add User"
BTN_DELETE = "🗑 Delete User"
BTN_EDIT = "✏️ Edit User"
BTN_LIST = "📋 List Active Users"

MAIN_MENU = ReplyKeyboardMarkup(
    [[BTN_ADD, BTN_DELETE], [BTN_EDIT, BTN_LIST]],
    resize_keyboard=True,
)


def is_allowed(user_id):
    return user_id in ALLOWED_USER_IDS


def get_file():
    headers = {"Authorization": f"token {GITHUB_TOKEN}"}
    resp = requests.get(GITHUB_API_URL, headers=headers, params={"ref": GITHUB_BRANCH})
    resp.raise_for_status()
    data = resp.json()
    content = base64.b64decode(data["content"]).decode("utf-8")
    return json.loads(content), data["sha"]


def update_file(new_data, sha, commit_message):
    headers = {"Authorization": f"token {GITHUB_TOKEN}"}
    new_content = json.dumps(new_data, indent=4, ensure_ascii=False)
    encoded_content = base64.b64encode(new_content.encode("utf-8")).decode("utf-8")

    payload = {
        "message": commit_message,
        "content": encoded_content,
        "sha": sha,
        "branch": GITHUB_BRANCH,
    }
    resp = requests.put(GITHUB_API_URL, headers=headers, json=payload)
    resp.raise_for_status()
    return resp.json()


def is_active(user):
    try:
        expiry = datetime.datetime.strptime(user["expirydate"], "%d-%m-%Y")
        return expiry >= datetime.datetime.now()
    except Exception:
        return False


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update.effective_user.id):
        await update.message.reply_text("شما اجازه استفاده از این ربات رو ندارید.")
        return
    await update.message.reply_text(
        "به ربات مدیریت لایسنس خوش اومدی. یکی از گزینه‌ها رو انتخاب کن:",
        reply_markup=MAIN_MENU,
    )


async def adduser_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update.effective_user.id):
        await update.message.reply_text("شما اجازه استفاده از این ربات رو ندارید.")
        return ConversationHandler.END
    await update.message.reply_text("آیدی دستگاه (device_id) کاربر رو بفرست:")
    return DEVICE_ID


async def get_device_id(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["device_id"] = update.message.text.strip()
    await update.message.reply_text("حالا کلید (پسورد) رو بفرست:")
    return KEY


async def get_key(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["key"] = update.message.text.strip()
    await update.message.reply_text("تاریخ انقضا رو بفرست (فرمت: DD-MM-YYYY) مثلاً 31-12-2025:")
    return EXPIRY


async def get_expiry(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["expirydate"] = update.message.text.strip()
    await update.message.reply_text("آفلاین مجاز باشه؟ (بنویس: بله یا خیر)")
    return OFFLINE


async def get_offline(update: Update, context: ContextTypes.DEFAULT_TYPE):
    answer = update.message.text.strip().lower()
    allow_offline = answer in ["بله", "yes", "true", "y"]

    new_user = {
        "device_id": context.user_data["device_id"],
        "key": context.user_data["key"],
        "expirydate": context.user_data["expirydate"],
        "Allowoffline": allow_offline,
    }

    try:
        users, sha = get_file()
        users.append(new_user)
        update_file(users, sha, f"Add user {new_user['device_id']}")
        await update.message.reply_text(
            f"✅ یوزر با موفقیت اضافه شد:\n\n"
            f"device_id: {new_user['device_id']}\n"
            f"key: {new_user['key']}\n"
            f"expirydate: {new_user['expirydate']}\n"
            f"Allowoffline: {allow_offline}",
            reply_markup=MAIN_MENU,
        )
    except Exception as e:
        await update.message.reply_text(f"خطا در ارتباط با گیت‌هاب: {e}", reply_markup=MAIN_MENU)

    return ConversationHandler.END


async def delete_start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update.effective_user.id):
        await update.message.reply_text("شما اجازه استفاده از این ربات رو ندارید.")
        return ConversationHandler.END
    await update.message.reply_text("کلید (key) کاربری که می‌خوای حذف کنی رو بفرست:")
    return DELETE_KEY


async def delete_apply(update: Update, context: ContextTypes.DEFAULT_TYPE):
    key_to_delete = update.message.text.strip()
    try:
        users, sha = get_file()
        new_users = [u for u in users if u["key"] != key_to_delete]

        if len(new_users) == len(users):
            await update.message.reply_text("این کلید پیدا نشد.", reply_markup=MAIN_MENU)
            return ConversationHandler.END

        update_file(new_users, sha, f"Delete user with key {key_to_delete}")
        await update.message.reply_text(f"✅ یوزر با کلید {key_to_delete} حذف شد.", reply_markup=MAIN_MENU)
    except Exception as e:
        await update.message.reply_text(f"خطا: {e}", reply_markup=MAIN_MENU)

    return ConversationHandler.END


async def delete_callback(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if not is_allowed(query.from_user.id):
        return

    key_to_delete = query.data.split(":", 1)[1]
    try:
        users, sha = get_file()
        new_users = [u for u in users if u["key"] != key_to_delete]

        if len(new_users) == len(users):
            await query.edit_message_text(text=(query.message.text or "") + "\n\n❌ پیدا نشد (شاید قبلاً حذف شده).")
            return

        update_file(new_users, sha, f"Delete user with key {key_to_delete}")
        await query.edit_message_text(text=(query.message.text or "") + "\n\n✅ حذف شد.")
    except Exception as e:
        await query.edit_message_text(text=(query.message.text or "") + f"\n\nخطا: {e}")


async def edit_start_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update.effective_user.id):
        await update.message.reply_text("شما اجازه استفاده از این ربات رو ندارید.")
        return ConversationHandler.END
    await update.message.reply_text("کلید (key) کاربری که می‌خوای ویرایش کنی رو بفرست:")
    return EDIT_ASK_KEY


async def edit_ask_key(update: Update, context: ContextTypes.DEFAULT_TYPE):
    key_to_edit = update.message.text.strip()
    context.user_data["edit_target_key"] = key_to_edit
    await update.message.reply_text(
        "کلید (پسورد) جدید رو بفرست.\nاگه نمی‌خوای عوضش کنی، بنویس: -"
    )
    return EDIT_NEW_KEY


async def edit_start_from_button(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    if not is_allowed(query.from_user.id):
        return ConversationHandler.END

    key_to_edit = query.data.split(":", 1)[1]
    context.user_data["edit_target_key"] = key_to_edit
    await query.message.reply_text(
        f"در حال ویرایش کاربر با کلید: {key_to_edit}\n\n"
        "کلید (پسورد) جدید رو بفرست.\nاگه نمی‌خوای عوضش کنی، بنویس: -"
    )
    return EDIT_NEW_KEY


async def edit_new_key(update: Update, context: ContextTypes.DEFAULT_TYPE):
    context.user_data["edit_new_key"] = update.message.text.strip()
    await update.message.reply_text(
        "تاریخ انقضای جدید رو بفرست (فرمت DD-MM-YYYY).\n"
        "اگه نمی‌خوای عوضش کنی، بنویس: -"
    )
    return EDIT_NEW_EXPIRY


async def edit_new_expiry(update: Update, context: ContextTypes.DEFAULT_TYPE):
    new_expiry_input = update.message.text.strip()
    target_key = context.user_data.get("edit_target_key")
    new_key_input = context.user_data.get("edit_new_key")

    try:
        users, sha = get_file()
        found = False
        for u in users:
            if u["key"] == target_key:
                found = True
                if new_key_input and new_key_input != "-":
                    u["key"] = new_key_input
                if new_expiry_input and new_expiry_input != "-":
                    datetime.datetime.strptime(new_expiry_input, "%d-%m-%Y")
                    u["expirydate"] = new_expiry_input
                break

        if not found:
            await update.message.reply_text("این کلید پیدا نشد.", reply_markup=MAIN_MENU)
            return ConversationHandler.END

        update_file(users, sha, f"Edit user with key {target_key}")
        await update.message.reply_text("✅ ویرایش با موفقیت انجام شد.", reply_markup=MAIN_MENU)
    except ValueError:
        await update.message.reply_text(
            "فرمت تاریخ اشتباه بود، ویرایش لغو شد. دوباره تلاش کن.",
            reply_markup=MAIN_MENU,
        )
    except Exception as e:
        await update.message.reply_text(f"خطا: {e}", reply_markup=MAIN_MENU)

    return ConversationHandler.END


async def list_active_users(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not is_allowed(update.effective_user.id):
        await update.message.reply_text("شما اجازه استفاده از این ربات رو ندارید.")
        return
    try:
        users, _ = get_file()
        active_users = [u for u in users if is_active(u)]

        if not active_users:
            await update.message.reply_text("هیچ یوزر فعالی وجود نداره.", reply_markup=MAIN_MENU)
            return

        await update.message.reply_text(f"تعداد یوزرهای فعال: {len(active_users)}")

        for u in active_users:
            text = (
                f"device_id: {u['device_id']}\n"
                f"key: {u['key']}\n"
                f"expirydate: {u['expirydate']}\n"
                f"Allowoffline: {u['Allowoffline']}"
            )
            keyboard = InlineKeyboardMarkup([
                [
                    InlineKeyboardButton("🗑 حذف", callback_data=f"delete:{u['key']}"),
                    InlineKeyboardButton("✏️ ویرایش", callback_data=f"edit:{u['key']}"),
                ]
            ])
            await update.message.reply_text(text, reply_markup=keyboard)

    except Exception as e:
        await update.message.reply_text(f"خطا: {e}", reply_markup=MAIN_MENU)


async def cancel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("عملیات لغو شد.", reply_markup=MAIN_MENU)
    return ConversationHandler.END


def main():
    app = ApplicationBuilder().token(BOT_TOKEN).build()

    add_conv = ConversationHandler(
        entry_points=[
            CommandHandler("adduser", adduser_start),
            MessageHandler(filters.Regex(f"^{BTN_ADD}$"), adduser_start),
        ],
        states={
            DEVICE_ID: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_device_id)],
            KEY: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_key)],
            EXPIRY: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_expiry)],
            OFFLINE: [MessageHandler(filters.TEXT & ~filters.COMMAND, get_offline)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    delete_conv = ConversationHandler(
        entry_points=[
            MessageHandler(filters.Regex(f"^{BTN_DELETE}$"), delete_start),
        ],
        states={
            DELETE_KEY: [MessageHandler(filters.TEXT & ~filters.COMMAND, delete_apply)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    edit_conv = ConversationHandler(
        entry_points=[
            MessageHandler(filters.Regex(f"^{BTN_EDIT}$"), edit_start_text),
            CallbackQueryHandler(edit_start_from_button, pattern=r"^edit:"),
        ],
        states={
            EDIT_ASK_KEY: [MessageHandler(filters.TEXT & ~filters.COMMAND, edit_ask_key)],
            EDIT_NEW_KEY: [MessageHandler(filters.TEXT & ~filters.COMMAND, edit_new_key)],
            EDIT_NEW_EXPIRY: [MessageHandler(filters.TEXT & ~filters.COMMAND, edit_new_expiry)],
        },
        fallbacks=[CommandHandler("cancel", cancel)],
    )

    app.add_handler(CommandHandler("start", start))
    app.add_handler(add_conv)
    app.add_handler(delete_conv)
    app.add_handler(edit_conv)
    app.add_handler(MessageHandler(filters.Regex(f"^{BTN_LIST}$"), list_active_users))
    app.add_handler(CommandHandler("listusers", list_active_users))
    app.add_handler(CommandHandler("deleteuser", delete_start))
    app.add_handler(CallbackQueryHandler(delete_callback, pattern=r"^delete:"))

    print("Bot is running...")
    app.run_polling()


if __name__ == "__main__":
    main()
    
