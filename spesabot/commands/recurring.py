"""
commands_recurring.py — /addr, /delr, /ricorrenti, /reset
"""

from __future__ import annotations
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from spesabot.db import get_conn
from spesabot.parser import parse_product


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

async def _reply(update: Update, text: str, **kwargs):
    """Reply without quoting the original message."""
    chat_id = update.effective_chat.id
    await update.get_bot().send_message(chat_id=chat_id, text=text, **kwargs)


def _build_category_keyboard() -> tuple[str, InlineKeyboardMarkup | None]:
    """Build the top-level category selection view for /ricorrenti."""
    with get_conn() as conn:
        rows = conn.execute("""
            SELECT c.id, c.name, c.sort_order, COUNT(r.id) AS n
            FROM recurring r
            JOIN categories c ON r.category_id = c.id
            GROUP BY c.id
            ORDER BY c.sort_order
        """).fetchall()

    if not rows:
        return "ℹ️ Nessun prodotto ricorrente.", None

    text = "🔁 *Ricorrenti* — scegli una categoria:"
    keyboard: list[list[InlineKeyboardButton]] = []
    row_buttons: list[InlineKeyboardButton] = []

    for r in rows:
        label = f"{r['name']} ({r['n']})"
        row_buttons.append(
            InlineKeyboardButton(label, callback_data=f"rec:cat:{r['id']}")
        )
        if len(row_buttons) == 2:
            keyboard.append(row_buttons)
            row_buttons = []
    if row_buttons:
        keyboard.append(row_buttons)

    # "Carica tutti" shortcut at the bottom
    keyboard.append([InlineKeyboardButton("⬇️ Carica tutti i ricorrenti", callback_data="rec:all")])

    return text, InlineKeyboardMarkup(keyboard)


def _build_category_items_keyboard(cat_id: int) -> tuple[str, InlineKeyboardMarkup | None]:
    """Build the product list view for a specific category."""
    with get_conn() as conn:
        cat = conn.execute(
            "SELECT name FROM categories WHERE id = ?", (cat_id,)
        ).fetchone()
        rows = conn.execute("""
            SELECT r.id, r.name, s.name AS store_name
            FROM recurring r
            LEFT JOIN stores s ON r.store_id = s.id
            WHERE r.category_id = ?
            ORDER BY r.name
        """, (cat_id,)).fetchall()

    if not cat:
        return "⚠️ Categoria non trovata.", None

    cat_name = cat["name"]
    text = f"🔁 *Ricorrenti — {cat_name}*\n\nTocca ➕ per aggiungere alla lista:"

    keyboard: list[list[InlineKeyboardButton]] = []
    row_buttons: list[InlineKeyboardButton] = []

    for r in rows:
        store_tag = f" [{r['store_name']}]" if r["store_name"] else ""
        label = f"➕ {r['name']}{store_tag}"
        row_buttons.append(
            InlineKeyboardButton(label, callback_data=f"rec:add:{r['id']}")
        )
        if len(row_buttons) == 2:
            keyboard.append(row_buttons)
            row_buttons = []
    if row_buttons:
        keyboard.append(row_buttons)

    keyboard.append([InlineKeyboardButton("← Categorie", callback_data="rec:back")])

    return text, InlineKeyboardMarkup(keyboard)


# ---------------------------------------------------------------------------
# /addr — add to recurring
# ---------------------------------------------------------------------------

async def cmd_addr(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await _reply(update, "Uso: /addr nome prodotto")
        return

    raw = " ".join(context.args)
    item = parse_product(raw)

    with get_conn() as conn:
        existing = conn.execute(
            "SELECT id FROM recurring WHERE name = ?", (item.name,)
        ).fetchone()
        if existing:
            await _reply(update, f"ℹ️ '{item.name}' è già nei ricorrenti.")
            return
        conn.execute(
            "INSERT INTO recurring (name, category_id, store_id) VALUES (?, ?, ?)",
            (item.name, item.category_id, item.store_id)
        )

    await _reply(update, f"🔁 Aggiunto ai ricorrenti: {item.name}")


# ---------------------------------------------------------------------------
# /delr — remove from recurring
# ---------------------------------------------------------------------------

async def cmd_delr(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await _reply(update, "Uso: /delr nome prodotto")
        return

    name = " ".join(context.args).strip().lower()
    with get_conn() as conn:
        result = conn.execute("DELETE FROM recurring WHERE name = ?", (name,))

    if result.rowcount > 0:
        await _reply(update, f"🗑️ Rimosso dai ricorrenti: {name}")
    else:
        await _reply(update, f"⚠️ '{name}' non trovato nei ricorrenti.")


# ---------------------------------------------------------------------------
# /ricorrenti — show category selection
# ---------------------------------------------------------------------------

async def cmd_recurring(update: Update, context: ContextTypes.DEFAULT_TYPE):
    text, markup = _build_category_keyboard()
    await _reply(update, text, parse_mode="Markdown", reply_markup=markup)


# ---------------------------------------------------------------------------
# Callbacks
# ---------------------------------------------------------------------------

async def callback_recurring(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Handle all rec:* callbacks."""
    query = update.callback_query
    await query.answer()

    parts = query.data.split(":")
    action = parts[1]

    if action == "back":
        text, markup = _build_category_keyboard()
        await query.edit_message_text(text, parse_mode="Markdown", reply_markup=markup)

    elif action == "cat":
        cat_id = int(parts[2])
        text, markup = _build_category_items_keyboard(cat_id)
        await query.edit_message_text(text, parse_mode="Markdown", reply_markup=markup)

    elif action == "add":
        recurring_id = int(parts[2])
        user_id = query.from_user.id

        with get_conn() as conn:
            recurring = conn.execute(
                "SELECT name, category_id, store_id FROM recurring WHERE id = ?",
                (recurring_id,)
            ).fetchone()

            if not recurring:
                await query.answer("Prodotto non trovato.", show_alert=True)
                return

            existing = conn.execute(
                "SELECT id FROM items WHERE name = ? AND store_id = ? AND checked = 0",
                (recurring["name"], recurring["store_id"])
            ).fetchone()

            if existing:
                await query.answer(f"'{recurring['name']}' già in lista", show_alert=False)
            else:
                conn.execute(
                    "INSERT INTO items (name, category_id, store_id, added_by) VALUES (?, ?, ?, ?)",
                    (recurring["name"], recurring["category_id"], recurring["store_id"], user_id)
                )
                await query.answer(f"✅ Aggiunto '{recurring['name']}'", show_alert=False)

    elif action == "all":
        user_id = query.from_user.id
        with get_conn() as conn:
            recurrings = conn.execute(
                "SELECT name, category_id, store_id FROM recurring"
            ).fetchall()
            added = []
            for r in recurrings:
                existing = conn.execute(
                    "SELECT id FROM items WHERE name = ? AND store_id = ? AND checked = 0",
                    (r["name"], r["store_id"])
                ).fetchone()
                if not existing:
                    conn.execute(
                        "INSERT INTO items (name, category_id, store_id, added_by) VALUES (?, ?, ?, ?)",
                        (r["name"], r["category_id"], r["store_id"], user_id)
                    )
                    added.append(r["name"])

        if added:
            await query.answer(f"✅ Aggiunti {len(added)} prodotti", show_alert=True)
        else:
            await query.answer("ℹ️ Tutti i ricorrenti già in lista", show_alert=True)

        # Refresh the category view
        text, markup = _build_category_keyboard()
        await query.edit_message_text(text, parse_mode="Markdown", reply_markup=markup)


# ---------------------------------------------------------------------------
# /reset — load all recurring items into current list
# ---------------------------------------------------------------------------

async def cmd_reset(update: Update, context: ContextTypes.DEFAULT_TYPE):
    with get_conn() as conn:
        recurrings = conn.execute(
            "SELECT name, category_id, store_id FROM recurring"
        ).fetchall()

        if not recurrings:
            await _reply(update, "ℹ️ Nessun prodotto ricorrente da caricare.")
            return

        added = []
        skipped = []
        for r in recurrings:
            existing = conn.execute(
                "SELECT id FROM items WHERE name = ? AND store_id = ? AND checked = 0",
                (r["name"], r["store_id"])
            ).fetchone()
            if existing:
                skipped.append(r["name"])
                continue
            conn.execute(
                "INSERT INTO items (name, category_id, store_id) VALUES (?, ?, ?)",
                (r["name"], r["category_id"], r["store_id"])
            )
            added.append(r["name"])

    parts = []
    if added:
        parts.append(f"✅ Aggiunti {len(added)} prodotti dalla lista ricorrenti.")
    if skipped:
        parts.append(f"ℹ️ Già in lista (saltati): {', '.join(skipped)}")

    await _reply(update, "\n".join(parts))
