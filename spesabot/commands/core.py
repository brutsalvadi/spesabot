"""
commands_core.py — /add, /del, /lista, /spesa, /fatto, /clear
"""

from __future__ import annotations
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import ContextTypes
from spesabot.db import get_conn
from spesabot.parser import parse_products


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

async def _reply(update: Update, text: str, **kwargs):
    """Reply without quoting the original message."""
    from telegram.ext import ContextTypes
    # Use bot.send_message to avoid any reply behavior
    chat_id = update.effective_chat.id
    await update.get_bot().send_message(chat_id=chat_id, text=text, **kwargs)

def _resolve_store_filter(alias: str | None) -> int | None:
    """Given a store alias string, return the store_id or None if not found."""
    if not alias:
        return None
    alias = alias.strip().lower()
    with get_conn() as conn:
        row = conn.execute(
            "SELECT store_id FROM store_aliases WHERE alias = ?", (alias,)
        ).fetchone()
    return row["store_id"] if row else None


def _build_list_text_only(store_id: int | None = None) -> str:
    """Returns text-only view of the shopping list (no buttons)."""
    with get_conn() as conn:
        query = """
            SELECT i.name, i.checked,
                   s.name AS store_name, s.sort_order AS store_order,
                   c.name AS cat_name, c.sort_order AS cat_order
            FROM items i
            LEFT JOIN stores s ON i.store_id = s.id
            LEFT JOIN categories c ON i.category_id = c.id
            {}
            ORDER BY s.sort_order, c.sort_order, i.name
        """.format("WHERE i.store_id = ?" if store_id else "")

        params = (store_id,) if store_id else ()
        rows = conn.execute(query, params).fetchall()

    if not rows:
        return "🛒 La lista è vuota!"

    # Group: store → category → [items]
    from collections import defaultdict
    grouped: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    store_order: dict[str, int] = {}
    cat_order: dict[str, dict[str, int]] = defaultdict(dict)

    for r in rows:
        sname = r["store_name"] or "?"
        cname = r["cat_name"] or "Altro"
        grouped[sname][cname].append(r)
        store_order[sname] = r["store_order"] or 99
        cat_order[sname][cname] = r["cat_order"] or 99

    # Build text
    lines = ["🛒 *Lista della spesa*\n"]

    for sname in sorted(grouped, key=lambda s: store_order[s]):
        lines.append(f"🏪 *{sname}*")
        for cname in sorted(grouped[sname], key=lambda c: cat_order[sname][c]):
            lines.append(f"  _{cname}_")
            for item in grouped[sname][cname]:
                checked = "✅" if item["checked"] else "•"
                lines.append(f"    {checked} {item['name']}")
        lines.append("")

    return "\n".join(lines).strip()


def _build_spesa_with_buttons(store_id: int | None = None):
    """Returns (text, InlineKeyboardMarkup) for interactive shopping mode."""
    with get_conn() as conn:
        query = """
            SELECT i.id, i.name, i.checked,
                   s.name AS store_name, s.sort_order AS store_order,
                   c.name AS cat_name, c.sort_order AS cat_order
            FROM items i
            LEFT JOIN stores s ON i.store_id = s.id
            LEFT JOIN categories c ON i.category_id = c.id
            {}
            ORDER BY s.sort_order, c.sort_order, i.name
        """.format("WHERE i.store_id = ?" if store_id else "")

        params = (store_id,) if store_id else ()
        rows = conn.execute(query, params).fetchall()

    if not rows:
        return "🛒 Nessun prodotto da comprare!", None

    # Group: store → category → [items]
    from collections import defaultdict
    grouped: dict[str, dict[str, list]] = defaultdict(lambda: defaultdict(list))
    store_order: dict[str, int] = {}
    cat_order: dict[str, dict[str, int]] = defaultdict(dict)

    for r in rows:
        sname = r["store_name"] or "?"
        cname = r["cat_name"] or "Altro"
        grouped[sname][cname].append(r)
        store_order[sname] = r["store_order"] or 99
        cat_order[sname][cname] = r["cat_order"] or 99

    # Build text and keyboard
    lines = ["🛒 *Spesa*\n"]
    keyboard: list[list[InlineKeyboardButton]] = []

    for sname in sorted(grouped, key=lambda s: store_order[s]):
        lines.append(f"🏪 *{sname}*")
        for cname in sorted(grouped[sname], key=lambda c: cat_order[sname][c]):
            lines.append(f"  _{cname}_")
            row_buttons: list[InlineKeyboardButton] = []
            for item in grouped[sname][cname]:
                checked = bool(item["checked"])
                label = f"✅ {item['name']}" if checked else f"◻️ {item['name']}"
                row_buttons.append(
                    InlineKeyboardButton(
                        label,
                        callback_data=f"toggle:{item['id']}"
                    )
                )
                # Max 3 buttons per row for readability
                if len(row_buttons) == 3:
                    keyboard.append(row_buttons)
                    row_buttons = []
            if row_buttons:
                keyboard.append(row_buttons)
        lines.append("")

    text = "\n".join(lines).strip()
    markup = InlineKeyboardMarkup(keyboard) if keyboard else None
    return text, markup


# ---------------------------------------------------------------------------
# /add
# ---------------------------------------------------------------------------

async def cmd_add(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await _reply(update, "Uso: /add prodotto, altro prodotto")
        return

    raw = " ".join(context.args)
    items = parse_products(raw)
    user_id = update.effective_user.id

    added = []
    with get_conn() as conn:
        for item in items:
            # Avoid exact duplicates (same name + store, not checked)
            existing = conn.execute(
                "SELECT id FROM items WHERE name = ? AND store_id = ? AND checked = 0",
                (item.name, item.store_id)
            ).fetchone()
            if existing:
                continue
            conn.execute(
                "INSERT INTO items (name, category_id, store_id, added_by) VALUES (?, ?, ?, ?)",
                (item.name, item.category_id, item.store_id, user_id)
            )
            added.append(item.name)

    if added:
        await _reply(update, f"✅ Aggiunto: {', '.join(added)}")
    else:
        await _reply(update, "ℹ️ Prodotti già in lista.")


# ---------------------------------------------------------------------------
# /del
# ---------------------------------------------------------------------------

async def cmd_del(update: Update, context: ContextTypes.DEFAULT_TYPE):
    if not context.args:
        await _reply(update, "Uso: /del nome prodotto")
        return

    name = " ".join(context.args).strip().lower()
    with get_conn() as conn:
        result = conn.execute(
            "DELETE FROM items WHERE name = ?", (name,)
        )
    if result.rowcount > 0:
        await _reply(update, f"🗑️ Rimosso: {name}")
    else:
        await _reply(update, f"⚠️ '{name}' non trovato in lista.")


# ---------------------------------------------------------------------------
# /lista — text-only view
# ---------------------------------------------------------------------------

async def cmd_lista(update: Update, context: ContextTypes.DEFAULT_TYPE):
    store_alias = " ".join(context.args).strip().lower() if context.args else None
    store_id = _resolve_store_filter(store_alias) if store_alias else None

    if store_alias and store_id is None:
        await _reply(update, f"⚠️ Negozio '{store_alias}' non riconosciuto.")
        return

    text = _build_list_text_only(store_id)
    await _reply(update, text, parse_mode="Markdown")


# ---------------------------------------------------------------------------
# /spesa — interactive mode with buttons
# ---------------------------------------------------------------------------

async def cmd_spesa(update: Update, context: ContextTypes.DEFAULT_TYPE):
    store_alias = " ".join(context.args).strip().lower() if context.args else None
    store_id = _resolve_store_filter(store_alias) if store_alias else None

    if store_alias and store_id is None:
        await _reply(update, f"⚠️ Negozio '{store_alias}' non riconosciuto.")
        return

    text, markup = _build_spesa_with_buttons(store_id)
    await _reply(update, text, parse_mode="Markdown", reply_markup=markup)


# ---------------------------------------------------------------------------
# Callback: toggle item checked
# ---------------------------------------------------------------------------

async def callback_toggle(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    item_id = int(query.data.split(":")[1])
    user_id = query.from_user.id

    with get_conn() as conn:
        row = conn.execute(
            "SELECT checked, name, category_id, store_id FROM items WHERE id = ?",
            (item_id,)
        ).fetchone()
        if not row:
            await query.answer("Prodotto non trovato.")
            return

        new_checked = 0 if row["checked"] else 1
        conn.execute("UPDATE items SET checked = ? WHERE id = ?", (new_checked, item_id))

        # Log to history when checking (not when unchecking)
        if new_checked:
            conn.execute(
                "INSERT INTO purchase_history (name, category_id, store_id, bought_by) VALUES (?, ?, ?, ?)",
                (row["name"], row["category_id"], row["store_id"], user_id)
            )

    # Rebuild the spesa view
    text, markup = _build_spesa_with_buttons()
    try:
        await query.edit_message_text(text, parse_mode="Markdown", reply_markup=markup)
    except Exception:
        pass  # Message unchanged


# ---------------------------------------------------------------------------
# /fatto — remove checked items
# ---------------------------------------------------------------------------

async def cmd_fatto(update: Update, context: ContextTypes.DEFAULT_TYPE):
    with get_conn() as conn:
        result = conn.execute("DELETE FROM items WHERE checked = 1")
    count = result.rowcount
    if count:
        await _reply(update, f"✅ Rimossi {count} prodotti acquistati.")
    else:
        await _reply(update, "ℹ️ Nessun prodotto spuntato da rimuovere.")


# ---------------------------------------------------------------------------
# /clear — empty the whole list (with confirmation)
# ---------------------------------------------------------------------------

async def cmd_clear(update: Update, context: ContextTypes.DEFAULT_TYPE):
    keyboard = InlineKeyboardMarkup([
        [
            InlineKeyboardButton("✅ Sì, svuota", callback_data="clear:confirm"),
            InlineKeyboardButton("❌ Annulla",    callback_data="clear:cancel"),
        ]
    ])
    await _reply(update, "⚠️ Sei sicuro di voler svuotare tutta la lista?", reply_markup=keyboard)


async def callback_clear(update: Update, context: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()

    action = query.data.split(":")[1]
    if action == "confirm":
        with get_conn() as conn:
            conn.execute("DELETE FROM items")
        await query.edit_message_text("🗑️ Lista svuotata.")
    else:
        await query.edit_message_text("Operazione annullata.")
