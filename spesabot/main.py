"""
main.py — SpesaBot entry point
"""

import logging
import os
from dotenv import load_dotenv
from telegram import Update, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import (
    ApplicationBuilder,
    CommandHandler,
    CallbackQueryHandler,
    ContextTypes,
    filters,
)

from spesabot.db import init_db
from spesabot.commands.core import (
    cmd_add, cmd_del, cmd_lista, cmd_spesa, cmd_fatto, cmd_clear,
    callback_toggle, callback_clear,
)
from spesabot.commands.recurring import (
    cmd_addr, cmd_delr, cmd_recurring, cmd_reset,
    callback_recurring,
)
from spesabot.commands.config import (
    cmd_setcat, cmd_categorie, cmd_addcat, cmd_delcat,
    cmd_addkey, cmd_delkey,
    cmd_negozi, cmd_addnegozio, cmd_delnegozio,
    cmd_addalias, cmd_delalias,
    cmd_aiuto, cmd_istruzioni,
)

load_dotenv()
logging.basicConfig(
    format="%(asctime)s %(levelname)s %(name)s — %(message)s",
    level=logging.INFO,
)

# Whitelist of allowed user IDs
ALLOWED_USERS = {52243708, 75707261}


async def check_whitelist(update: Update, context: ContextTypes.DEFAULT_TYPE) -> bool:
    """Check if user is allowed to use the bot."""
    user_id = update.effective_user.id
    if user_id not in ALLOWED_USERS:
        logging.warning(f"Unauthorized access attempt by user {user_id}")
        return False
    return True

# Keyboard with main commands (chat privata only)
MAIN_KEYBOARD = ReplyKeyboardMarkup(
    [
        [KeyboardButton("/spesa"), KeyboardButton("/ricorrenti"), KeyboardButton("/fatto")],
    ],
    resize_keyboard=True,
)


async def set_keyboard(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Set the keyboard for private chats."""
    guide_text = """
🛒 *SpesaBot - Guida Rapida*

*Durante la settimana*
/add latte, pane, pomodori — aggiungi alla lista
/lista — vedi tutta la lista

*Al supermercato*
/spesa — lista interattiva con spunte
/spesa consum — solo prodotti di un negozio
Tocca i prodotti per spuntarli ✅
/fatto — cancella tutto quello spuntato

*Ricorrenti (cose che compriamo sempre)*
/addr latte — aggiungi ai ricorrenti
/ricorrenti — vedi ricorrenti e aggiungi con ➕
/carica — carica tutti i ricorrenti

*Altro*
/del latte — rimuovi un prodotto
/aiuto — lista completa comandi

_Il bot riconosce automaticamente i negozi e le categorie!_
_Esempio: "pane ca la nasia" lo mette in Ca La Nasia_
"""
    await update.message.reply_text(
        guide_text,
        parse_mode="Markdown",
        reply_markup=MAIN_KEYBOARD
    )


def main():
    init_db()

    token = os.environ["TELEGRAM_BOT_TOKEN"]
    app = ApplicationBuilder().token(token).build()
    
    # Whitelist filter - only allow commands from authorized users
    whitelist_filter = filters.User(user_id=list(ALLOWED_USERS))
    
    # Start command to set keyboard (private chat only)
    app.add_handler(CommandHandler("start", set_keyboard, filters=whitelist_filter))

    # Core
    app.add_handler(CommandHandler("add",   cmd_add,   filters=whitelist_filter))
    app.add_handler(CommandHandler("del",   cmd_del,   filters=whitelist_filter))
    app.add_handler(CommandHandler("lista", cmd_lista, filters=whitelist_filter))
    app.add_handler(CommandHandler("spesa", cmd_spesa, filters=whitelist_filter))
    app.add_handler(CommandHandler("fatto", cmd_fatto, filters=whitelist_filter))
    app.add_handler(CommandHandler("clear", cmd_clear, filters=whitelist_filter))

    # Ricorrenti
    app.add_handler(CommandHandler("addr",         cmd_addr,      filters=whitelist_filter))
    app.add_handler(CommandHandler("delr",         cmd_delr,      filters=whitelist_filter))
    app.add_handler(CommandHandler("ricorrenti",   cmd_recurring, filters=whitelist_filter))
    app.add_handler(CommandHandler("carica",       cmd_reset,     filters=whitelist_filter))
    app.add_handler(CommandHandler("caricaricor",  cmd_reset,     filters=whitelist_filter))

    # Config - Categorie
    app.add_handler(CommandHandler("categorie", cmd_categorie, filters=whitelist_filter))
    app.add_handler(CommandHandler("addcat",    cmd_addcat,    filters=whitelist_filter))
    app.add_handler(CommandHandler("delcat",    cmd_delcat,    filters=whitelist_filter))
    app.add_handler(CommandHandler("setcat",    cmd_setcat,    filters=whitelist_filter))
    app.add_handler(CommandHandler("addkey",    cmd_addkey,    filters=whitelist_filter))
    app.add_handler(CommandHandler("delkey",    cmd_delkey,    filters=whitelist_filter))

    # Config - Negozi
    app.add_handler(CommandHandler("negozi",      cmd_negozi,      filters=whitelist_filter))
    app.add_handler(CommandHandler("addnegozio",  cmd_addnegozio,  filters=whitelist_filter))
    app.add_handler(CommandHandler("delnegozio",  cmd_delnegozio,  filters=whitelist_filter))
    app.add_handler(CommandHandler("addalias",    cmd_addalias,    filters=whitelist_filter))
    app.add_handler(CommandHandler("delalias",    cmd_delalias,    filters=whitelist_filter))

    # Help
    app.add_handler(CommandHandler("aiuto",      cmd_aiuto,      filters=whitelist_filter))
    app.add_handler(CommandHandler("help",       cmd_aiuto,      filters=whitelist_filter))
    app.add_handler(CommandHandler("istruzioni", cmd_istruzioni, filters=whitelist_filter))

    # Callbacks - with whitelist check
    async def protected_toggle(update: Update, context: ContextTypes.DEFAULT_TYPE):
        if update.effective_user.id not in ALLOWED_USERS:
            await update.callback_query.answer("⛔ Non autorizzato", show_alert=True)
            return
        await callback_toggle(update, context)
    
    async def protected_clear(update: Update, context: ContextTypes.DEFAULT_TYPE):
        if update.effective_user.id not in ALLOWED_USERS:
            await update.callback_query.answer("⛔ Non autorizzato", show_alert=True)
            return
        await callback_clear(update, context)
    
    async def protected_recurring(update: Update, context: ContextTypes.DEFAULT_TYPE):
        if update.effective_user.id not in ALLOWED_USERS:
            await update.callback_query.answer("⛔ Non autorizzato", show_alert=True)
            return
        await callback_recurring(update, context)

    app.add_handler(CallbackQueryHandler(protected_toggle,   pattern=r"^toggle:"))
    app.add_handler(CallbackQueryHandler(protected_clear,    pattern=r"^clear:"))
    app.add_handler(CallbackQueryHandler(protected_recurring, pattern=r"^rec:"))

    logging.info("SpesaBot avviato.")
    app.run_polling()


if __name__ == "__main__":
    main()
