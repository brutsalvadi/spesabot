"""
commands_config.py — Gestione categorie, negozi, keyword e alias
"""

from __future__ import annotations
from telegram import Update
from telegram.ext import ContextTypes
from spesabot.db import get_conn


# ---------------------------------------------------------------------------
# Helper
# ---------------------------------------------------------------------------

async def _reply(update: Update, text: str, **kwargs):
    """Reply without quoting the original message."""
    chat_id = update.effective_chat.id
    await update.get_bot().send_message(chat_id=chat_id, text=text, **kwargs)


# ---------------------------------------------------------------------------
# /setcat — manually assign a category to an item
# ---------------------------------------------------------------------------

async def cmd_setcat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Usage: /setcat <product name> <Category Name>"""
    if not context.args or len(context.args) < 2:
        await _reply(update, "Uso: /setcat nome prodotto NomeCategoria")
        return

    args = [a.lower() for a in context.args]

    with get_conn() as conn:
        categories = conn.execute(
            "SELECT id, name FROM categories ORDER BY LENGTH(name) DESC"
        ).fetchall()

        full = " ".join(args)
        matched_cat = None
        product_name = None

        for cat in categories:
            cat_name_lower = cat["name"].lower()
            if full.endswith(cat_name_lower):
                product_name = full[: -len(cat_name_lower)].strip()
                matched_cat = cat
                break

        if not matched_cat or not product_name:
            cat_names = ", ".join(c["name"] for c in categories)
            await _reply(update, 
                f"⚠️ Categoria non riconosciuta.\nCategorie disponibili: {cat_names}"
            )
            return

        result = conn.execute(
            "UPDATE items SET category_id = ? WHERE name = ?",
            (matched_cat["id"], product_name)
        )

    if result.rowcount > 0:
        await _reply(update, 
            f"✅ '{product_name}' → {matched_cat['name']}"
        )
    else:
        await _reply(update, 
            f"⚠️ Prodotto '{product_name}' non trovato in lista.\n"
            "Ricorda: il nome deve corrispondere esattamente a quello in lista."
        )


# ---------------------------------------------------------------------------
# Categorie
# ---------------------------------------------------------------------------

async def cmd_categorie(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Lista tutte le categorie"""
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT name, sort_order FROM categories ORDER BY sort_order"
        ).fetchall()

    lines = ["📋 *Categorie (in ordine corsie)*\n"]
    for r in rows:
        order = r["sort_order"] if r["sort_order"] != 99 else "—"
        lines.append(f"  {order}. {r['name']}")

    await _reply(update, "\n".join(lines), parse_mode="Markdown")


async def cmd_addcat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Aggiungi una categoria: /addcat NomeCategoria ordine"""
    if not context.args or len(context.args) < 2:
        await _reply(update, "Uso: /addcat NomeCategoria ordine\nEsempio: /addcat Surgelati 9")
        return

    try:
        sort_order = int(context.args[-1])
        name = " ".join(context.args[:-1])
    except ValueError:
        await _reply(update, "⚠️ L'ordine deve essere un numero.\nEsempio: /addcat Surgelati 9")
        return

    with get_conn() as conn:
        try:
            conn.execute(
                "INSERT INTO categories (name, sort_order) VALUES (?, ?)",
                (name, sort_order)
            )
        except Exception as e:
            await _reply(update, f"⚠️ Errore: {e}")
            return

    await _reply(update, f"✅ Categoria '{name}' aggiunta con ordine {sort_order}")


async def cmd_delcat(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Rimuovi una categoria: /delcat NomeCategoria"""
    if not context.args:
        await _reply(update, "Uso: /delcat NomeCategoria")
        return

    name = " ".join(context.args)

    with get_conn() as conn:
        result = conn.execute("DELETE FROM categories WHERE name = ?", (name,))

    if result.rowcount > 0:
        await _reply(update, f"🗑️ Categoria '{name}' rimossa.")
    else:
        await _reply(update, f"⚠️ Categoria '{name}' non trovata.")


# ---------------------------------------------------------------------------
# Keywords
# ---------------------------------------------------------------------------

async def cmd_addkey(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Aggiungi keyword: /addkey keyword NomeCategoria"""
    if not context.args or len(context.args) < 2:
        await _reply(update, "Uso: /addkey keyword NomeCategoria")
        return

    args = [a.lower() for a in context.args]

    with get_conn() as conn:
        categories = conn.execute(
            "SELECT id, name FROM categories ORDER BY LENGTH(name) DESC"
        ).fetchall()

        full = " ".join(args)
        matched_cat = None
        keyword = None

        for cat in categories:
            cat_name_lower = cat["name"].lower()
            if full.endswith(cat_name_lower):
                keyword = full[: -len(cat_name_lower)].strip()
                matched_cat = cat
                break

        if not matched_cat or not keyword:
            cat_names = ", ".join(c["name"] for c in categories)
            await _reply(update, 
                f"⚠️ Categoria non riconosciuta.\nCategorie disponibili: {cat_names}"
            )
            return

        try:
            conn.execute(
                "INSERT INTO cat_keywords (category_id, keyword) VALUES (?, ?)",
                (matched_cat["id"], keyword)
            )
        except Exception:
            await _reply(update, f"ℹ️ La keyword '{keyword}' esiste già.")
            return

    await _reply(update, f"✅ Keyword '{keyword}' → {matched_cat['name']}")


async def cmd_delkey(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Rimuovi keyword: /delkey keyword"""
    if not context.args:
        await _reply(update, "Uso: /delkey keyword")
        return

    keyword = " ".join(context.args).strip().lower()
    
    with get_conn() as conn:
        result = conn.execute("DELETE FROM cat_keywords WHERE keyword = ?", (keyword,))

    if result.rowcount > 0:
        await _reply(update, f"🗑️ Keyword '{keyword}' rimossa.")
    else:
        await _reply(update, f"⚠️ Keyword '{keyword}' non trovata.")


# ---------------------------------------------------------------------------
# Negozi
# ---------------------------------------------------------------------------

async def cmd_negozi(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Lista tutti i negozi con i loro alias"""
    with get_conn() as conn:
        stores = conn.execute(
            "SELECT id, name, sort_order FROM stores ORDER BY sort_order"
        ).fetchall()
        
        lines = ["🏪 *Negozi configurati*\n"]
        for store in stores:
            aliases = conn.execute(
                "SELECT alias FROM store_aliases WHERE store_id = ? ORDER BY alias",
                (store["id"],)
            ).fetchall()
            
            alias_list = ", ".join(f"`{a['alias']}`" for a in aliases)
            lines.append(f"*{store['name']}*")
            if alias_list:
                lines.append(f"  Alias: {alias_list}")
            lines.append("")

    await _reply(update, "\n".join(lines).strip(), parse_mode="Markdown")


async def cmd_addnegozio(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Aggiungi un negozio: /addnegozio NomeNegozio ordine"""
    if not context.args or len(context.args) < 2:
        await _reply(update, "Uso: /addnegozio NomeNegozio ordine\nEsempio: /addnegozio Lidl 6")
        return

    try:
        sort_order = int(context.args[-1])
        name = " ".join(context.args[:-1])
    except ValueError:
        await _reply(update, "⚠️ L'ordine deve essere un numero.\nEsempio: /addnegozio Lidl 6")
        return

    with get_conn() as conn:
        try:
            conn.execute(
                "INSERT INTO stores (name, sort_order) VALUES (?, ?)",
                (name, sort_order)
            )
        except Exception as e:
            await _reply(update, f"⚠️ Errore: {e}")
            return

    await _reply(update, f"✅ Negozio '{name}' aggiunto con ordine {sort_order}")


async def cmd_delnegozio(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Rimuovi un negozio: /delnegozio NomeNegozio"""
    if not context.args:
        await _reply(update, "Uso: /delnegozio NomeNegozio")
        return

    name = " ".join(context.args)

    with get_conn() as conn:
        result = conn.execute("DELETE FROM stores WHERE name = ?", (name,))

    if result.rowcount > 0:
        await _reply(update, f"🗑️ Negozio '{name}' rimosso.")
    else:
        await _reply(update, f"⚠️ Negozio '{name}' non trovato.")


# ---------------------------------------------------------------------------
# Alias negozi
# ---------------------------------------------------------------------------

async def cmd_addalias(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Aggiungi alias: /addalias alias "Nome Negozio" """
    if not context.args or len(context.args) < 2:
        await _reply(update, 'Uso: /addalias alias "Nome Negozio"')
        return

    args = [a.lower() for a in context.args]

    with get_conn() as conn:
        stores = conn.execute(
            "SELECT id, name FROM stores ORDER BY LENGTH(name) DESC"
        ).fetchall()

        full = " ".join(args)
        matched_store = None
        alias = None

        for store in stores:
            store_name_lower = store["name"].lower()
            if full.endswith(store_name_lower):
                alias = full[: -len(store_name_lower)].strip()
                matched_store = store
                break

        if not matched_store or not alias:
            store_names = ", ".join(s["name"] for s in stores)
            await _reply(update, 
                f"⚠️ Negozio non riconosciuto.\nNegozi disponibili: {store_names}"
            )
            return

        try:
            conn.execute(
                "INSERT INTO store_aliases (store_id, alias) VALUES (?, ?)",
                (matched_store["id"], alias)
            )
        except Exception:
            await _reply(update, f"ℹ️ L'alias '{alias}' esiste già.")
            return

    await _reply(update, f"✅ Alias '{alias}' → {matched_store['name']}")


async def cmd_delalias(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Rimuovi alias: /delalias alias"""
    if not context.args:
        await _reply(update, "Uso: /delalias alias")
        return

    alias = " ".join(context.args).strip().lower()
    
    with get_conn() as conn:
        result = conn.execute("DELETE FROM store_aliases WHERE alias = ?", (alias,))

    if result.rowcount > 0:
        await _reply(update, f"🗑️ Alias '{alias}' rimosso.")
    else:
        await _reply(update, f"⚠️ Alias '{alias}' non trovato.")


# ---------------------------------------------------------------------------
# /istruzioni — Quick start guide
# ---------------------------------------------------------------------------

async def cmd_istruzioni(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Guida rapida per iniziare"""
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
    await _reply(update, guide_text, parse_mode="Markdown")


# ---------------------------------------------------------------------------
# /aiuto — Help command
# ---------------------------------------------------------------------------

async def cmd_aiuto(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Mostra tutti i comandi disponibili"""
    help_text = """
🛒 *SpesaBot — Comandi disponibili*

*Lista*
/add pane, latte — aggiungi prodotti
/del pane — rimuovi prodotto
/lista — mostra lista (solo testo)
/lista nasia — filtra per negozio

*Spesa (al supermercato)*
/spesa — modalità interattiva con □️
/spesa nasia — solo negozio specifico
/fatto — rimuovi spuntati
/clear — svuota lista

*Ricorrenti*
/addr pane — aggiungi a ricorrenti
/delr pane — rimuovi da ricorrenti
/ricorrenti — mostra con bottoni ➕
/carica — carica tutti in lista

*Categorie*
/categorie — mostra categorie
/addcat Nome ordine — aggiungi categoria
/delcat Nome — rimuovi categoria

_Keywords = parole che il bot riconosce_
_Es: "latte" → Latticini automaticamente_
/addkey parola Categoria — insegna parola
/delkey parola — dimentica parola
/setcat pane Panetteria — forza categoria

*Negozi*
/negozi — mostra negozi
/addnegozio Nome ordine — aggiungi negozio
/delnegozio Nome — rimuovi negozio
/addalias alias Negozio — aggiungi alias
/delalias alias — rimuovi alias

/aiuto — mostra questo messaggio
"""
    await _reply(update, help_text, parse_mode="Markdown")
