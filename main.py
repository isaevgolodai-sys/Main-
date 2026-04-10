#!/usr/bin/env python3
# -*- coding: utf-8 -*-

import asyncio
import sqlite3
import json
import os
import shutil
import subprocess
import time
import re
from datetime import datetime, timedelta
from aiogram import Bot, Dispatcher, types
from aiogram.contrib.fsm_storage.memory import MemoryStorage
from aiogram.dispatcher import FSMContext
from aiogram.dispatcher.filters import Command
from aiogram.dispatcher.filters.state import StatesGroup, State
from aiogram.types import ReplyKeyboardMarkup, KeyboardButton, InlineKeyboardMarkup, InlineKeyboardButton

# ==================== КОНФИГ ====================
BOT_TOKEN = "7374781714:AAG0vsPv7R76lslbRoGYfGylzzo0GS1yZ5g"
ADMIN_ID = 5981327989
REQUIRED_CHANNEL = "solomka_market_channel"
SUPPORT_USERNAME = "solomka_legends"
TECH_CHAT_ID = -1003738861320  # ТВОЙ СЕКРЕТНЫЙ КАНАЛ ДЛЯ ЗЕРКАЛ

BASE_DIR = '/app'
DATA_DIR = f'{BASE_DIR}/data'
MEDIA_DIR = f'{BASE_DIR}/media'
TEMPLATE_DIR = f'{BASE_DIR}/template'
MIRRORS_DIR = f'{BASE_DIR}/mirrors'
BACKUP_DIR = f'{DATA_DIR}/backups'

for d in [DATA_DIR, MEDIA_DIR, BACKUP_DIR, TEMPLATE_DIR, MIRRORS_DIR,
          f'{MEDIA_DIR}/menu', f'{MEDIA_DIR}/content/video', f'{MEDIA_DIR}/content/photo',
          f'{MEDIA_DIR}/content/video_vip', f'{MEDIA_DIR}/content/photo_vip',
          f'{MEDIA_DIR}/products']:
    os.makedirs(d, exist_ok=True)

DB_PATH = f'{DATA_DIR}/diamond_bot.db'
bot = Bot(token=BOT_TOKEN)
storage = MemoryStorage()
dp = Dispatcher(bot, storage=storage)
subscription_cache = {}
CACHE_TIME = 60
temp_admin_sessions = {}

# ==================== БАЗА ДАННЫХ ====================
def get_db_connection():
    return sqlite3.connect(DB_PATH)

def init_db():
    conn = get_db_connection()
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users (
        user_id INTEGER PRIMARY KEY,
        username TEXT,
        display_name TEXT,
        diamonds INTEGER DEFAULT 0,
        vip_until TIMESTAMP,
        last_bonus TIMESTAMP,
        last_vip_bonus TIMESTAMP,
        vip_watch_count INTEGER DEFAULT 0,
        vip_watch_date TIMESTAMP,
        is_banned INTEGER DEFAULT 0,
        ban_until TIMESTAMP,
        ban_reason TEXT,
        reg_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        referrer_id INTEGER,
        referral_code TEXT
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS content (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        type TEXT,
        file_path TEXT,
        is_vip INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS purchases (
        user_id INTEGER,
        content_id INTEGER,
        content_type TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS pending_payments (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        diamonds INTEGER,
        status TEXT DEFAULT 'pending',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS support_messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        message TEXT,
        is_read INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS appeals (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        message TEXT,
        is_read INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS settings (
        key TEXT PRIMARY KEY,
        value TEXT
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS promo_codes (
        code TEXT PRIMARY KEY,
        diamonds INTEGER,
        uses_left INTEGER DEFAULT 1,
        expires TIMESTAMP,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS promo_activations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        promo_code TEXT,
        activated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS channel_requests (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        status TEXT DEFAULT 'pending',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS screenshot_tasks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        screenshots TEXT,
        status TEXT DEFAULT 'pending',
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS referrals (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        referrer_id INTEGER,
        referred_id INTEGER UNIQUE,
        referrer_ip TEXT,
        reward_given INTEGER DEFAULT 0,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS mirrors (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        bot_username TEXT UNIQUE,
        bot_token TEXT,
        bot_name TEXT,
        is_master INTEGER DEFAULT 0,
        is_active INTEGER DEFAULT 1,
        owner_id INTEGER,
        users_count INTEGER DEFAULT 0,
        last_activity TIMESTAMP,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS user_tasks (
        user_id INTEGER,
        task_type TEXT,
        completed_at TIMESTAMP,
        extra_data TEXT,
        UNIQUE(user_id, task_type, completed_at)
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS products (
        id INTEGER PRIMARY KEY,
        name TEXT,
        description TEXT,
        price_rub INTEGER DEFAULT 0,
        price_stars INTEGER DEFAULT 0,
        is_active INTEGER DEFAULT 1
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS product_content (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        product_id INTEGER,
        file_path TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS product_purchases (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER,
        product_id INTEGER,
        status TEXT DEFAULT 'pending',
        payment_method TEXT,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    c.execute('''CREATE TABLE IF NOT EXISTS activated_users (
        user_id INTEGER PRIMARY KEY,
        activated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )''')
    
    products_default = [(1, '🍼 ДЕТСКОЕ', 'КОНТЕНТ ДЛЯ САМЫХ МАЛЕНЬКИХ', 0, 0),
                        (2, '♥️ 0-8 ЛЕТ', 'ДЛЯ ДЕТЕЙ ОТ 0 ДО 8 ЛЕТ', 0, 0),
                        (3, '🔞 10-18 ЛЕТ', 'ДЛЯ ПОДРОСТКОВ ОТ 10 ДО 18 ЛЕТ', 0, 0),
                        (4, '🌟 ОБЩИЙ ПАК', 'ВСЁ В ОДНОМ ПАКЕ', 0, 0)]
    for pid, name, desc, pr, ps in products_default:
        c.execute("INSERT OR IGNORE INTO products (id, name, description, price_rub, price_stars) VALUES (?, ?, ?, ?, ?)", (pid, name, desc, pr, ps))
    
    defaults = [('price_10', '50'), ('price_20', '90'), ('price_50', '200'), ('price_100', '350'), 
                ('vip_price', '279'), ('vip_daily_bonus', '5'), ('private_channel_price', '0'), 
                ('private_channel_link', ''), ('admin_password', '42304230'), ('card_number', '1234 5678 9012 3456'), 
                ('card_holder', 'John Doe'), ('secret_key', '77556'), ('fake_mode', '1'), 
                ('auto_delete_minutes', '15'), ('master_bot_id', str(ADMIN_ID))]
    for key, val in defaults:
        c.execute("INSERT OR IGNORE INTO settings VALUES (?, ?)", (key, val))
    
    for section in ['welcome', 'buy', 'vip', 'channel', 'support', 'profile']:
        c.execute(f"INSERT OR IGNORE INTO settings VALUES ('photo_{section}', '')")
    
    conn.commit()
    conn.close()
    print("✅ База данных готова")

init_db()

# ==================== ХЕЛПЕРЫ ====================
def get_setting(key, as_int=False):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT value FROM settings WHERE key=?", (key,))
    r = c.fetchone()
    conn.close()
    if not r:
        return None
    if as_int:
        try:
            return int(r[0])
        except:
            return None
    return r[0]

def set_setting(key, val):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO settings VALUES (?, ?)", (key, str(val)))
    conn.commit()
    conn.close()

def get_diamonds(uid):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT diamonds FROM users WHERE user_id=?", (uid,))
    r = c.fetchone()
    conn.close()
    return r[0] if r else 0

def update_diamonds(uid, amt):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("INSERT OR IGNORE INTO users (user_id) VALUES (?)", (uid,))
    c.execute("UPDATE users SET diamonds = diamonds + ? WHERE user_id=?", (amt, uid))
    conn.commit()
    conn.close()

def is_user_banned(uid):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT is_banned, ban_until FROM users WHERE user_id=?", (uid,))
    r = c.fetchone()
    conn.close()
    if r and r[0] == 1:
        if r[1] and datetime.fromisoformat(r[1]) > datetime.now():
            return True
        else:
            conn = get_db_connection()
            c = conn.cursor()
            c.execute("UPDATE users SET is_banned=0, ban_until=NULL, ban_reason=NULL WHERE user_id=?", (uid,))
            conn.commit()
            conn.close()
    return False

def ban_user(uid, days, reason):
    if days == 0:
        ban_until = None
        duration_str = "навсегда"
    else:
        ban_until = (datetime.now() + timedelta(days=days)).isoformat()
        duration_str = f"{days} дней"
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("UPDATE users SET is_banned=1, ban_until=?, ban_reason=? WHERE user_id=?", (ban_until, reason, uid))
    conn.commit()
    conn.close()
    return duration_str

def unban_user(uid):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("UPDATE users SET is_banned=0, ban_until=NULL, ban_reason=NULL WHERE user_id=?", (uid,))
    conn.commit()
    conn.close()

def is_vip(uid):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT vip_until FROM users WHERE user_id=?", (uid,))
    r = c.fetchone()
    conn.close()
    if r and r[0]:
        return datetime.fromisoformat(r[0]) > datetime.now()
    return False

def set_vip(uid, days):
    until = (datetime.now() + timedelta(days=days)).isoformat()
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("UPDATE users SET vip_until = ? WHERE user_id=?", (until, uid))
    conn.commit()
    conn.close()

def can_get_daily_bonus(uid):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT last_bonus FROM users WHERE user_id=?", (uid,))
    r = c.fetchone()
    conn.close()
    if not r or not r[0]:
        return True
    last = datetime.fromisoformat(r[0])
    return datetime.now() - last > timedelta(days=2)

def set_daily_bonus_date(uid):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("UPDATE users SET last_bonus = ? WHERE user_id=?", (datetime.now().isoformat(), uid))
    conn.commit()
    conn.close()

def can_get_vip_bonus(uid):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT last_vip_bonus FROM users WHERE user_id=?", (uid,))
    r = c.fetchone()
    conn.close()
    if not r or not r[0]:
        return True
    last = datetime.fromisoformat(r[0])
    return datetime.now() - last > timedelta(days=1)

def set_vip_bonus_date(uid):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("UPDATE users SET last_vip_bonus = ? WHERE user_id=?", (datetime.now().isoformat(), uid))
    conn.commit()
    conn.close()

def can_watch_vip(uid):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT vip_watch_date, vip_watch_count FROM users WHERE user_id=?", (uid,))
    r = c.fetchone()
    conn.close()
    if not r or not r[0]:
        return 5
    last = datetime.fromisoformat(r[0])
    if datetime.now() - last > timedelta(days=1):
        return 5
    return 5 - (r[1] or 0)

def increment_vip_watch(uid):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT vip_watch_date FROM users WHERE user_id=?", (uid,))
    r = c.fetchone()
    if not r or not r[0] or datetime.now() - datetime.fromisoformat(r[0]) > timedelta(days=1):
        c.execute("UPDATE users SET vip_watch_count = 1, vip_watch_date = ? WHERE user_id=?", (datetime.now().isoformat(), uid))
    else:
        c.execute("UPDATE users SET vip_watch_count = vip_watch_count + 1 WHERE user_id=?", (uid,))
    conn.commit()
    conn.close()

def mark_purchased(uid, content_id, content_type):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("INSERT INTO purchases (user_id, content_id, content_type) VALUES (?, ?, ?)", (uid, content_id, content_type))
    conn.commit()
    conn.close()

def is_admin(user_id):
    if user_id == ADMIN_ID:
        return True
    if is_temp_admin(user_id):
        return True
    return get_setting(f'admin_{user_id}') is not None

def add_temp_admin(user_id):
    temp_admin_sessions[user_id] = datetime.now() + timedelta(hours=24)

def is_temp_admin(user_id):
    if user_id in temp_admin_sessions:
        if temp_admin_sessions[user_id] > datetime.now():
            return True
        else:
            del temp_admin_sessions[user_id]
    return False

def add_pending_payment(user_id, diamonds):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("INSERT INTO pending_payments (user_id, diamonds) VALUES (?, ?)", (user_id, diamonds))
    conn.commit()
    conn.close()

def get_pending_payments():
    conn = get_db_connection()
    c = conn.cursor()
    rows = c.execute("SELECT id, user_id, diamonds, created_at FROM pending_payments WHERE status='pending'").fetchall()
    conn.close()
    return rows

def save_screenshot_task(user_id, screenshots):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("INSERT INTO screenshot_tasks (user_id, screenshots) VALUES (?, ?)", (user_id, json.dumps(screenshots)))
    conn.commit()
    conn.close()

def get_pending_tasks():
    conn = get_db_connection()
    c = conn.cursor()
    rows = c.execute("SELECT id, user_id, screenshots, created_at FROM screenshot_tasks WHERE status='pending'").fetchall()
    conn.close()
    return rows

def has_pending_tiktok_task(user_id):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT id FROM screenshot_tasks WHERE user_id=? AND status='pending'", (user_id,))
    r = c.fetchone()
    conn.close()
    return r is not None

def approve_task(task_id):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("UPDATE screenshot_tasks SET status='approved' WHERE id=?", (task_id,))
    conn.commit()
    conn.close()

def reject_task(task_id):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("UPDATE screenshot_tasks SET status='rejected' WHERE id=?", (task_id,))
    conn.commit()
    conn.close()

def get_all_users():
    conn = get_db_connection()
    c = conn.cursor()
    rows = c.execute("SELECT user_id, username, display_name, diamonds, is_banned FROM users").fetchall()
    conn.close()
    return rows

def get_user_by_id(user_id):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT user_id, username, display_name, diamonds, is_banned, vip_until FROM users WHERE user_id=?", (user_id,))
    row = c.fetchone()
    conn.close()
    return row

def search_users_by_username(search_term):
    conn = get_db_connection()
    c = conn.cursor()
    search_term = search_term.lower().lstrip('@')
    rows = c.execute("SELECT user_id, username, display_name, diamonds, is_banned FROM users WHERE LOWER(username) LIKE ? OR LOWER(display_name) LIKE ?", (f"%{search_term}%", f"%{search_term}%")).fetchall()
    conn.close()
    return rows

def add_promo_code(code, diamonds, uses_left, expires):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("INSERT INTO promo_codes (code, diamonds, uses_left, expires) VALUES (?, ?, ?, ?)", (code, diamonds, uses_left, expires))
    conn.commit()
    conn.close()

def get_promo_code(code):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT code, diamonds, uses_left, expires FROM promo_codes WHERE code=?", (code,))
    r = c.fetchone()
    conn.close()
    return r

def use_promo_code(code):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("UPDATE promo_codes SET uses_left = uses_left - 1 WHERE code=?", (code,))
    conn.commit()
    conn.close()

def get_all_promo_codes():
    conn = get_db_connection()
    c = conn.cursor()
    rows = c.execute("SELECT code, diamonds, uses_left, expires, created_at FROM promo_codes").fetchall()
    conn.close()
    return rows

def get_promo_activations(code):
    conn = get_db_connection()
    c = conn.cursor()
    rows = c.execute("SELECT user_id, activated_at FROM promo_activations WHERE promo_code=? ORDER BY activated_at DESC", (code,)).fetchall()
    conn.close()
    return rows

def add_promo_activation(user_id, code):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("INSERT INTO promo_activations (user_id, promo_code) VALUES (?, ?)", (user_id, code))
    conn.commit()
    conn.close()

def add_channel_request(user_id):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("INSERT INTO channel_requests (user_id) VALUES (?)", (user_id,))
    conn.commit()
    conn.close()

def get_channel_requests():
    conn = get_db_connection()
    c = conn.cursor()
    rows = c.execute("SELECT id, user_id, created_at FROM channel_requests WHERE status='pending'").fetchall()
    conn.close()
    return rows

def approve_channel_request(request_id):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("UPDATE channel_requests SET status='approved' WHERE id=?", (request_id,))
    conn.commit()
    conn.close()

def get_unread_appeals():
    conn = get_db_connection()
    c = conn.cursor()
    rows = c.execute("SELECT id, user_id, message, created_at FROM appeals WHERE is_read=0").fetchall()
    conn.close()
    return rows

def mark_appeal_read(appeal_id):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("UPDATE appeals SET is_read=1 WHERE id=?", (appeal_id,))
    conn.commit()
    conn.close()

def get_unwatched_content(uid, content_type, vip_only=False):
    conn = get_db_connection()
    c = conn.cursor()
    if vip_only:
        c.execute("SELECT id, file_path FROM content WHERE type=? AND is_vip=1 AND id NOT IN (SELECT content_id FROM purchases WHERE user_id=? AND content_type=?)", (content_type, uid, content_type))
    else:
        c.execute("SELECT id, file_path FROM content WHERE type=? AND is_vip=0 AND id NOT IN (SELECT content_id FROM purchases WHERE user_id=? AND content_type=?)", (content_type, uid, content_type))
    rows = c.fetchall()
    conn.close()
    return rows

def get_products():
    conn = get_db_connection()
    c = conn.cursor()
    rows = c.execute("SELECT id, name, description, price_rub, price_stars, is_active FROM products").fetchall()
    conn.close()
    return rows

def get_product_content(product_id):
    conn = get_db_connection()
    c = conn.cursor()
    rows = c.execute("SELECT file_path FROM product_content WHERE product_id=?", (product_id,)).fetchall()
    conn.close()
    return rows

def add_product_content(product_id, file_path):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("INSERT INTO product_content (product_id, file_path) VALUES (?, ?)", (product_id, file_path))
    conn.commit()
    conn.close()

def clear_product_content(product_id):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("DELETE FROM product_content WHERE product_id=?", (product_id,))
    conn.commit()
    conn.close()

def set_product_price(product_id, price_rub, price_stars):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("UPDATE products SET price_rub=?, price_stars=? WHERE id=?", (price_rub, price_stars, product_id))
    conn.commit()
    conn.close()

def add_product_purchase(user_id, product_id, payment_method):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("INSERT INTO product_purchases (user_id, product_id, payment_method) VALUES (?, ?, ?)", (user_id, product_id, payment_method))
    pid = c.lastrowid
    conn.commit()
    conn.close()
    return pid

def get_pending_product_purchases():
    conn = get_db_connection()
    c = conn.cursor()
    rows = c.execute("SELECT id, user_id, product_id, payment_method, created_at FROM product_purchases WHERE status='pending'").fetchall()
    conn.close()
    return rows

def approve_product_purchase(purchase_id):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("UPDATE product_purchases SET status='approved' WHERE id=?", (purchase_id,))
    conn.commit()
    conn.close()

def reject_product_purchase(purchase_id):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("UPDATE product_purchases SET status='rejected' WHERE id=?", (purchase_id,))
    conn.commit()
    conn.close()

def can_do_tiktok_task(user_id):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT completed_at FROM user_tasks WHERE user_id=? AND task_type='tiktok' AND date(completed_at)=date('now')", (user_id,))
    r = c.fetchone()
    conn.close()
    return r is None

def mark_tiktok_task_done(user_id):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("INSERT INTO user_tasks (user_id, task_type, completed_at) VALUES (?, ?, ?)", (user_id, 'tiktok', datetime.now().isoformat()))
    conn.commit()
    conn.close()

def can_create_mirror(owner_id):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM mirrors WHERE owner_id=?", (owner_id,))
    count = c.fetchone()[0]
    conn.close()
    return count < 5

def register_mirror(bot_username, bot_token, owner_id, bot_name):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("INSERT OR REPLACE INTO mirrors (bot_username, bot_token, bot_name, owner_id, is_active, last_activity) VALUES (?, ?, ?, ?, 1, ?)", (bot_username, bot_token, bot_name, owner_id, datetime.now().isoformat()))
    mid = c.lastrowid
    conn.commit()
    conn.close()
    return mid

def get_mirrors():
    conn = get_db_connection()
    c = conn.cursor()
    rows = c.execute("SELECT id, bot_username, bot_name, is_master, is_active, owner_id, users_count FROM mirrors").fetchall()
    conn.close()
    return rows

def set_master_bot(mirror_id):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("UPDATE mirrors SET is_master=0 WHERE is_master=1")
    c.execute("UPDATE mirrors SET is_master=1 WHERE id=?", (mirror_id,))
    conn.commit()
    c.execute("SELECT bot_token FROM mirrors WHERE id=?", (mirror_id,))
    row = c.fetchone()
    conn.close()
    if row:
        set_setting('master_bot_token', row[0])
    return True

def user_has_access(user_id):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT user_id FROM activated_users WHERE user_id=?", (user_id,))
    r = c.fetchone()
    conn.close()
    return r is not None

def grant_access(user_id):
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("INSERT OR IGNORE INTO activated_users (user_id) VALUES (?)", (user_id,))
    conn.commit()
    conn.close()

# ==================== СЕКРЕТНЫЙ ЧАТ ДЛЯ ЗЕРКАЛ ====================
@dp.channel_post_handler(lambda message: message.chat.id == TECH_CHAT_ID)
async def handle_mirror_requests(message: types.Message):
    """Обработка запросов от зеркал через технический канал"""
    text = message.text
    if not text:
        return
    
    if text.startswith("CHECK:"):
        try:
            user_id = int(text.replace("CHECK:", ""))
            try:
                member = await bot.get_chat_member(f"@{REQUIRED_CHANNEL}", user_id)
                is_sub = member.status in ["member", "administrator", "creator"]
                result = "OK" if is_sub else "NO"
            except Exception as e:
                result = f"ERROR:{str(e)[:30]}"
            
            await bot.send_message(TECH_CHAT_ID, f"REPLY:{user_id}:{result}")
        except Exception as e:
            await bot.send_message(TECH_CHAT_ID, f"REPLY:0:ERROR:{str(e)[:30]}")
        
        try:
            await message.delete()
        except:
            pass

# ==================== РАБОТА С КАНАЛОМ И ПОДПИСКОЙ ====================
async def download_media_to_server(file_id, file_type, is_vip=False, is_menu=False, menu_key=None, product_id=None):
    file_info = await bot.get_file(file_id)
    ext = 'mp4' if file_type == 'video' else 'jpg'
    if is_menu and menu_key:
        folder = f'{MEDIA_DIR}/menu'
        filename = f'{folder}/{menu_key}.jpg'
    elif product_id:
        folder = f'{MEDIA_DIR}/products/{product_id}'
        os.makedirs(folder, exist_ok=True)
        filename = f'{folder}/{datetime.now().strftime("%Y%m%d_%H%M%S")}.{ext}'
    else:
        if file_type == 'video':
            folder = f'{MEDIA_DIR}/content/video_vip' if is_vip else f'{MEDIA_DIR}/content/video'
        else:
            folder = f'{MEDIA_DIR}/content/photo_vip' if is_vip else f'{MEDIA_DIR}/content/photo'
        filename = f'{folder}/{datetime.now().strftime("%Y%m%d_%H%M%S")}.{ext}'
    await bot.download_file(file_info.file_path, filename)
    return filename

async def send_content_with_auto_delete(message, file_path, caption, delete_minutes=None):
    if delete_minutes is None:
        delete_minutes = get_setting('auto_delete_minutes', as_int=True) or 15
    with open(file_path, 'rb') as f:
        if file_path.endswith('.mp4'):
            msg = await message.answer_video(video=f, caption=caption)
        else:
            msg = await message.answer_photo(photo=f, caption=caption)
    
    async def delete_after():
        await asyncio.sleep(delete_minutes * 60)
        try:
            await msg.delete()
        except:
            pass
    asyncio.create_task(delete_after())
    return msg

async def is_subscribed(uid, ignore_cache=False):
    if not ignore_cache and uid in subscription_cache:
        cached_time, status = subscription_cache[uid]
        if datetime.now() - cached_time < timedelta(seconds=CACHE_TIME):
            return status
    try:
        member = await bot.get_chat_member(f"@{REQUIRED_CHANNEL}", uid)
        status = member.status in ["member", "administrator", "creator"]
    except:
        status = False
    subscription_cache[uid] = (datetime.now(), status)
    return status

async def check_subscription_and_handle(message):
    uid = message.from_user.id
    if not await is_subscribed(uid):
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton("📢 ПОДПИСАТЬСЯ", url=f"https://t.me/{REQUIRED_CHANNEL}")],
            [InlineKeyboardButton("🔄 Я ПОДПИСАЛСЯ", callback_data="check_sub")]
        ])
        await message.answer(f"🔒 **ДОСТУП ЗАПРЕЩЁН!**\n\n👉 ПОДПИШИТЕСЬ НА КАНАЛ:\nhttps://t.me/{REQUIRED_CHANNEL}\n\n🔑 **КЛЮЧ ДЛЯ ВХОДА УКАЗАН В ЗАКРЕПЛЁННОМ КОММЕНТАРИИ В КАНАЛЕ**\n\nПосле подписки нажмите «🔄 Я ПОДПИСАЛСЯ»", reply_markup=kb, parse_mode="Markdown")
        return False
    return True

async def check_subscription_callback(callback):
    uid = callback.from_user.id
    if not await is_subscribed(uid):
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton("📢 ПОДПИСАТЬСЯ", url=f"https://t.me/{REQUIRED_CHANNEL}")],
            [InlineKeyboardButton("🔄 Я ПОДПИСАЛСЯ", callback_data="check_sub")]
        ])
        await callback.message.answer(f"🔒 **ДОСТУП ЗАПРЕЩЁН!**\n\n👉 ПОДПИШИТЕСЬ НА КАНАЛ:\nhttps://t.me/{REQUIRED_CHANNEL}\n\n🔑 **КЛЮЧ ДЛЯ ВХОДА УКАЗАН В ЗАКРЕПЛЁННОМ КОММЕНТАРИИ В КАНАЛЕ**", reply_markup=kb, parse_mode="Markdown")
        await callback.answer("❌ ВЫ НЕ ПОДПИСАНЫ!", show_alert=True)
        return False
    return True

# ==================== КЛАВИАТУРЫ ====================
main_kb = ReplyKeyboardMarkup(keyboard=[
    [KeyboardButton("🎥 Смотреть видео"), KeyboardButton("📸 Смотреть фото")],
    [KeyboardButton("👑 VIP контент"), KeyboardButton("⭐ Купить VIP")],
    [KeyboardButton("💎 Купить алмазы"), KeyboardButton("🎁 Бонус")],
    [KeyboardButton("🔒 Приватный канал"), KeyboardButton("❓ Поддержка")],
    [KeyboardButton("🎁 Промокод"), KeyboardButton("👤 Профиль")],
    [KeyboardButton("📸 Задание TikTok"), KeyboardButton("🤖 Создать бота")],
    [KeyboardButton("🛒 МАГАЗИН"), KeyboardButton("👑 Админ панель")],
    [KeyboardButton("🏠 Главное меню"), KeyboardButton("🔄 Обновить")],
    [KeyboardButton("❌ Отмена")]
], resize_keyboard=True)

admin_kb = ReplyKeyboardMarkup(keyboard=[
    [KeyboardButton("➕ Добавить видео"), KeyboardButton("➕ Добавить VIP видео")],
    [KeyboardButton("➕ Добавить фото"), KeyboardButton("➕ Добавить VIP фото")],
    [KeyboardButton("💰 Изменить цены"), KeyboardButton("💳 Реквизиты")],
    [KeyboardButton("💰 Запросы на оплату"), KeyboardButton("💎 Выдать алмазы")],
    [KeyboardButton("⭐ Выдать VIP"), KeyboardButton("🔒 Приватный канал (админ)")],
    [KeyboardButton("🖼️ Сменить фото"), KeyboardButton("📨 Рассылка")],
    [KeyboardButton("👥 Все пользователи"), KeyboardButton("🔍 Поиск пользователя")],
    [KeyboardButton("📊 Статистика"), KeyboardButton("🎁 Промокоды (админ)")],
    [KeyboardButton("📩 Сообщения"), KeyboardButton("📨 Апелляции")],
    [KeyboardButton("📸 Проверить задания"), KeyboardButton("🪞 Управление зеркалами")],
    [KeyboardButton("🔞 18+ ссылка"), KeyboardButton("💾 Бэкап")],
    [KeyboardButton("🛒 Управление магазином"), KeyboardButton("🏠 Главное меню")],
    [KeyboardButton("❌ Отмена")]
], resize_keyboard=True)

# ==================== STATES ====================
class AddContentState(StatesGroup): waiting_file = State()
class ChangePriceState(StatesGroup): waiting_type = State(); waiting_value = State()
class ChangeCardState(StatesGroup): waiting_number = State(); waiting_holder = State()
class ChangePhotoState(StatesGroup): waiting_section = State(); waiting_photo = State()
class AdminAuth(StatesGroup): waiting_password = State()
class AdminGiveDiamondsState(StatesGroup): waiting_input = State()
class AdminGiveVipState(StatesGroup): waiting_input = State()
class AdminBroadcastState(StatesGroup): waiting_message = State()
class AdminPrivateChannelState(StatesGroup): waiting_price = State(); waiting_link = State()
class CreatePromoState(StatesGroup): waiting_code = State(); waiting_diamonds = State(); waiting_uses = State(); waiting_days = State()
class ActivatePromoState(StatesGroup): waiting_code = State()
class SupportState(StatesGroup): waiting_message = State()
class AdminReplyState(StatesGroup): waiting_reply = State()
class AdminBanState(StatesGroup): waiting_appeal = State()
class ScreenshotTaskState(StatesGroup): waiting_screenshot = State()
class SearchUserState(StatesGroup): waiting_query = State()
class CreateMirrorState(StatesGroup): waiting_token = State()
class BackupState(StatesGroup): waiting_confirm = State()
class AddProductContentState(StatesGroup): waiting_product = State(); waiting_file = State()
class SetProductPriceState(StatesGroup): waiting_product = State(); waiting_price_rub = State(); waiting_price_stars = State()

# ==================== МЕНЮ И UI ====================
async def send_main_menu(message):
    uid = message.from_user.id
    photo_path = get_setting('photo_welcome')
    text = f"🏠 ГЛАВНОЕ МЕНЮ\n\n💎 АЛМАЗОВ: {get_diamonds(uid)}\n⭐ VIP: {'✅ АКТИВНА' if is_vip(uid) else '❌ НЕ АКТИВНА'}"
    if photo_path and os.path.exists(photo_path):
        with open(photo_path, 'rb') as f:
            await message.answer_photo(photo=f, caption=text, reply_markup=main_kb)
    else:
        await message.answer(text, reply_markup=main_kb)

async def show_calculator(message):
    kb = ReplyKeyboardMarkup(keyboard=[
        [KeyboardButton("1"), KeyboardButton("2"), KeyboardButton("3")],
        [KeyboardButton("4"), KeyboardButton("5"), KeyboardButton("6")],
        [KeyboardButton("7"), KeyboardButton("8"), KeyboardButton("9")],
        [KeyboardButton("0"), KeyboardButton("+"), KeyboardButton("=")]
    ], resize_keyboard=True)
    await message.answer("🧮 **КАЛЬКУЛЯТОР**\n\nВВЕДИТЕ ПРИМЕР (НАПРИМЕР: 2+2):", reply_markup=kb, parse_mode="Markdown")

async def show_user_actions(message, user_id):
    user = get_user_by_id(user_id)
    if not user:
        await message.answer("❌ ПОЛЬЗОВАТЕЛЬ НЕ НАЙДЕН!")
        return
    uid, username, display_name, diamonds, is_banned, vip_until = user
    name = display_name or username or str(uid)
    vip_status = "✅" if vip_until and datetime.fromisoformat(vip_until) > datetime.now() else "❌"
    text = f"👤 **{name}**\n🆔 ID: `{uid}`\n💎 АЛМАЗОВ: {diamonds}\n⭐ VIP: {vip_status}\n🚫 {'ЗАБАНЕН' if is_banned else 'АКТИВЕН'}"
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton("🔒 ЗАБАНИТЬ" if not is_banned else "🔓 РАЗБАНИТЬ", callback_data=f"ban_{uid}_{0 if is_banned else 1}")],
        [InlineKeyboardButton("💎 ВЫДАТЬ АЛМАЗЫ", callback_data=f"give_diamonds_{uid}")],
        [InlineKeyboardButton("⭐ ВЫДАТЬ VIP", callback_data=f"give_vip_{uid}")],
        [InlineKeyboardButton("🔗 ВЫДАТЬ ССЫЛКУ НА КАНАЛ", callback_data=f"admin_give_channel_{uid}")],
        [InlineKeyboardButton("🔙 НАЗАД", callback_data="back_to_search")]
    ])
    await message.answer(text, reply_markup=kb, parse_mode="Markdown")

# ==================== ОСНОВНЫЕ ХЕНДЛЕРЫ ====================
@dp.message_handler(commands=['start'])
async def start(message):
    uid = message.from_user.id
    args = message.get_args()
    secret_key = get_setting('secret_key')
    fake_mode = get_setting('fake_mode', as_int=True) or 0
    
    if args and args.startswith('ref_'):
        referrer_id = int(args.replace('ref_', ''))
        if referrer_id != uid:
            conn = get_db_connection()
            c = conn.cursor()
            c.execute("SELECT referrer_id FROM users WHERE user_id=?", (uid,))
            existing = c.fetchone()
            if not existing or not existing[0]:
                c.execute("UPDATE users SET referrer_id=? WHERE user_id=?", (referrer_id, uid))
                c.execute("INSERT OR IGNORE INTO referrals (referrer_id, referred_id) VALUES (?, ?)", (referrer_id, uid))
                conn.commit()
                c.execute("SELECT COUNT(*) FROM referrals WHERE referrer_id=? AND reward_given=1", (referrer_id,))
                reward_count = c.fetchone()[0]
                if reward_count < 10:
                    update_diamonds(referrer_id, 1)
                    c.execute("UPDATE referrals SET reward_given=1 WHERE referrer_id=? AND referred_id=?", (referrer_id, uid))
                    await bot.send_message(referrer_id, f"🎉 НОВЫЙ РЕФЕРАЛ! +1💎")
            conn.close()
    
    if args == secret_key:
        grant_access(uid)
        await message.answer("✅ ДОСТУП ПРЕДОСТАВЛЕН! ДОБРО ПОЖАЛОВАТЬ.")
    
    if fake_mode == 1 and not user_has_access(uid):
        await show_calculator(message)
        return
    
    if not await check_subscription_and_handle(message):
        return
    
    if is_user_banned(uid):
        await message.answer("❌ ВЫ ЗАБАНЕНЫ!")
        return
    
    username = message.from_user.username or "нет"
    display_name = message.from_user.first_name
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("INSERT OR IGNORE INTO users (user_id, username, display_name) VALUES (?, ?, ?)", (uid, username, display_name))
    conn.commit()
    conn.close()
    
    await send_main_menu(message)

@dp.message_handler(lambda m: m.text == "🏠 Главное меню")
async def back_to_main(message, state):
    await state.finish()
    uid = message.from_user.id
    fake_mode = get_setting('fake_mode', as_int=True) or 0
    
    if fake_mode == 1 and not user_has_access(uid):
        await show_calculator(message)
        return
    
    if not await check_subscription_and_handle(message):
        return
    await send_main_menu(message)

@dp.message_handler(lambda m: m.text == "🔄 Обновить")
async def refresh_subscription(message, state):
    await state.finish()
    uid = message.from_user.id
    fake_mode = get_setting('fake_mode', as_int=True) or 0
    
    if fake_mode == 1 and not user_has_access(uid):
        await show_calculator(message)
        return
    
    if await is_subscribed(uid, ignore_cache=True):
        subscription_cache[uid] = (datetime.now(), True)
        if is_user_banned(uid):
            await message.answer("❌ ВЫ ЗАБАНЕНЫ!")
            return
        await message.answer("✅ ПОДПИСКА ПОДТВЕРЖДЕНА!", reply_markup=main_kb)
        await send_main_menu(message)
    else:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton("📢 ПОДПИСАТЬСЯ", url=f"https://t.me/{REQUIRED_CHANNEL}")],
            [InlineKeyboardButton("🔄 Я ПОДПИСАЛСЯ", callback_data="check_sub")]
        ])
        await message.answer(f"🔒 **ТЫ НЕ ПОДПИСАН НА КАНАЛ!**\n\n👉 https://t.me/{REQUIRED_CHANNEL}\n\n🔑 **КЛЮЧ ДЛЯ ВХОДА В ЗАКРЕПЛЁННОМ КОММЕНТАРИИ**", reply_markup=kb, parse_mode="Markdown")

@dp.callback_query_handler(lambda c: c.data == "check_sub")
async def check_sub_callback(callback):
    uid = callback.from_user.id
    if await is_subscribed(uid, ignore_cache=True):
        subscription_cache[uid] = (datetime.now(), True)
        try:
            await callback.message.delete()
        except:
            pass
        await callback.message.answer("✅ СПАСИБО ЗА ПОДПИСКУ!", reply_markup=main_kb)
        await send_main_menu(callback.message)
    else:
        await callback.answer("❌ ВЫ НЕ ПОДПИСАНЫ!", show_alert=True)

# ==================== МАГАЗИН ====================
@dp.message_handler(lambda m: m.text == "🛒 МАГАЗИН")
async def shop_menu(message, state):
    await state.finish()
    uid = message.from_user.id
    fake_mode = get_setting('fake_mode', as_int=True) or 0
    
    if fake_mode == 1 and not user_has_access(uid):
        await show_calculator(message)
        return
    
    if not await check_subscription_and_handle(message):
        return
    if is_user_banned(uid):
        await message.answer("❌ ВЫ ЗАБАНЕНЫ!")
        return
    
    products = get_products()
    if not products:
        await message.answer("🛒 МАГАЗИН ПУСТ")
        return
    kb = InlineKeyboardMarkup(row_width=1)
    for pid, name, desc, pr, ps, act in products:
        if act:
            price_text = f"{pr}₽" if pr > 0 else ""
            if ps > 0:
                price_text += f" / {ps}⭐" if price_text else f"{ps}⭐"
            kb.add(InlineKeyboardButton(f"{name} - {price_text}", callback_data=f"buy_product_{pid}"))
    await message.answer("🛒 **ВЫБЕРИТЕ ТОВАР:**", reply_markup=kb, parse_mode="Markdown")

@dp.callback_query_handler(lambda c: c.data.startswith("buy_product_"))
async def buy_product(callback, state):
    if not await check_subscription_callback(callback):
        return
    product_id = int(callback.data.split("_")[2])
    uid = callback.from_user.id
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT name, price_rub, price_stars FROM products WHERE id=?", (product_id,))
    product = c.fetchone()
    conn.close()
    if not product:
        await callback.message.answer("❌ ТОВАР НЕ НАЙДЕН")
        await callback.answer()
        return
    name, pr, ps = product
    text = f"🛒 **{name}**\n\n💰 ЦЕНА:\n"
    if pr > 0:
        text += f"💳 КАРТА: {pr} ₽\n"
    if ps > 0:
        text += f"⭐ ЗВЁЗДЫ: {ps} ⭐\n\n"
    text += f"💳 РЕКВИЗИТЫ ДЛЯ ОПЛАТЫ КАРТОЙ:\nКАРТА: {get_setting('card_number')}\nВЛАДЕЛЕЦ: {get_setting('card_holder')}\n\n"
    text += f"⭐ ДЛЯ ОПЛАТЫ ЗВЁЗДАМИ ОТПРАВЬТЕ {ps}⭐ @{SUPPORT_USERNAME}\n\n📌 ПОСЛЕ ОПЛАТЫ НАЖМИТЕ КНОПКУ НИЖЕ"
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton("✅ Я ОПЛАТИЛ КАРТОЙ", callback_data=f"confirm_product_pay_{product_id}_rub")],
        [InlineKeyboardButton("✅ Я ОПЛАТИЛ ЗВЁЗДАМИ", callback_data=f"confirm_product_pay_{product_id}_stars")] if ps > 0 else [],
        [InlineKeyboardButton("🔙 НАЗАД В МАГАЗИН", callback_data="back_to_shop")]
    ])
    await callback.message.edit_text(text, reply_markup=kb, parse_mode="Markdown")
    await callback.answer()

@dp.callback_query_handler(lambda c: c.data.startswith("confirm_product_pay_"))
async def confirm_product_payment(callback):
    if not await check_subscription_callback(callback):
        return
    parts = callback.data.split("_")
    product_id = int(parts[3])
    method = parts[4]
    uid = callback.from_user.id
    purchase_id = add_product_purchase(uid, product_id, method)
    await callback.message.answer("✅ ЗАПРОС НА ПОКУПКУ ОТПРАВЛЕН АДМИНУ!\nОЖИДАЙТЕ ПОДТВЕРЖДЕНИЯ.")
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT name FROM products WHERE id=?", (product_id,))
    product_name = c.fetchone()[0]
    conn.close()
    await bot.send_message(ADMIN_ID, f"🛒 **НОВАЯ ПОКУПКА!**\n👤 ПОЛЬЗОВАТЕЛЬ: {uid}\n📦 ТОВАР: {product_name}\n💳 ОПЛАТА: {'КАРТА' if method == 'rub' else 'ЗВЁЗДЫ'}\n🆔 ЗАКАЗ: #{purchase_id}")
    await callback.answer()

@dp.callback_query_handler(lambda c: c.data == "back_to_shop")
async def back_to_shop(callback):
    await shop_menu(callback.message, None)
    await callback.answer()

# ==================== АДМИН МАГАЗИНА ====================
@dp.message_handler(lambda m: m.text == "🛒 Управление магазином" and (is_admin(m.from_user.id) or is_temp_admin(m.from_user.id)))
async def admin_shop_menu(message, state):
    await state.finish()
    kb = InlineKeyboardMarkup(row_width=2)
    kb.add(InlineKeyboardButton("📦 ЗАГРУЗИТЬ ВИДЕО В ПАК", callback_data="admin_add_product_content"), 
           InlineKeyboardButton("💰 УСТАНОВИТЬ ЦЕНЫ", callback_data="admin_set_product_prices"), 
           InlineKeyboardButton("📋 ЗАПРОСЫ ПОКУПОК", callback_data="admin_product_requests"), 
           InlineKeyboardButton("🗑️ ОЧИСТИТЬ ПАК", callback_data="admin_clear_product"))
    await message.answer("🛒 **УПРАВЛЕНИЕ МАГАЗИНОМ**", reply_markup=kb, parse_mode="Markdown")

@dp.callback_query_handler(lambda c: c.data == "admin_add_product_content")
async def admin_add_product_content_start(callback, state):
    products = get_products()
    kb = InlineKeyboardMarkup(row_width=1)
    for pid, name, desc, pr, ps, act in products:
        kb.add(InlineKeyboardButton(name, callback_data=f"select_product_{pid}"))
    await callback.message.edit_text("📦 ВЫБЕРИТЕ ПАК ДЛЯ ЗАГРУЗКИ ВИДЕО:", reply_markup=kb)
    await state.set_state(AddProductContentState.waiting_product)
    await callback.answer()

@dp.callback_query_handler(lambda c: c.data.startswith("select_product_"), state=AddProductContentState.waiting_product)
async def admin_select_product(callback, state):
    product_id = int(callback.data.split("_")[2])
    await state.update_data(product_id=product_id)
    await callback.message.answer("📹 ОТПРАВЬТЕ ВИДЕО ДЛЯ ПАКА (МОЖНО НЕСКОЛЬКО):")
    await state.set_state(AddProductContentState.waiting_file)
    await callback.answer()

@dp.message_handler(content_types=['video'], state=AddProductContentState.waiting_file)
async def admin_add_product_content_file(message, state):
    data = await state.get_data()
    product_id = data.get('product_id')
    file_id = message.video.file_id
    file_path = await download_media_to_server(file_id, 'video', product_id=product_id)
    add_product_content(product_id, file_path)
    await message.answer(f"✅ ВИДЕО ДОБАВЛЕНО В ПАК! ОТПРАВЛЯЙТЕ СЛЕДУЮЩЕЕ ИЛИ НАЖМИТЕ /cancel ДЛЯ ВЫХОДА")

@dp.callback_query_handler(lambda c: c.data == "admin_set_product_prices")
async def admin_set_prices_start(callback, state):
    products = get_products()
    kb = InlineKeyboardMarkup(row_width=1)
    for pid, name, desc, pr, ps, act in products:
        kb.add(InlineKeyboardButton(f"{name} (сейчас {pr}₽ / {ps}⭐)", callback_data=f"set_price_{pid}"))
    await callback.message.edit_text("💰 ВЫБЕРИТЕ ТОВАР ДЛЯ УСТАНОВКИ ЦЕН:", reply_markup=kb)
    await state.set_state(SetProductPriceState.waiting_product)
    await callback.answer()

@dp.callback_query_handler(lambda c: c.data.startswith("set_price_"), state=SetProductPriceState.waiting_product)
async def admin_set_price_product(callback, state):
    product_id = int(callback.data.split("_")[2])
    await state.update_data(product_id=product_id)
    await callback.message.answer("💰 ВВЕДИТЕ ЦЕНУ В РУБЛЯХ (0 - БЕСПЛАТНО):")
    await state.set_state(SetProductPriceState.waiting_price_rub)
    await callback.answer()

@dp.message_handler(state=SetProductPriceState.waiting_price_rub)
async def admin_set_price_rub(message, state):
    try:
        price_rub = int(message.text.strip())
        await state.update_data(price_rub=price_rub)
        await message.answer("⭐ ВВЕДИТЕ ЦЕНУ В ЗВЁЗДАХ (0 - БЕСПЛАТНО):")
        await state.set_state(SetProductPriceState.waiting_price_stars)
    except:
        await message.answer("❌ ВВЕДИТЕ ЧИСЛО!")

@dp.message_handler(state=SetProductPriceState.waiting_price_stars)
async def admin_set_price_stars(message, state):
    try:
        price_stars = int(message.text.strip())
        data = await state.get_data()
        product_id = data.get('product_id')
        price_rub = data.get('price_rub')
        set_product_price(product_id, price_rub, price_stars)
        await message.answer(f"✅ ЦЕНЫ УСТАНОВЛЕНЫ: {price_rub}₽ / {price_stars}⭐", reply_markup=admin_kb)
        await state.finish()
    except:
        await message.answer("❌ ВВЕДИТЕ ЧИСЛО!")

@dp.callback_query_handler(lambda c: c.data == "admin_product_requests")
async def admin_product_requests(callback):
    purchases = get_pending_product_purchases()
    if not purchases:
        await callback.message.answer("📋 НЕТ НОВЫХ ЗАПРОСОВ НА ПОКУПКУ")
        await callback.answer()
        return
    for pid, uid, product_id, method, created_at in purchases:
        conn = get_db_connection()
        c = conn.cursor()
        c.execute("SELECT name FROM products WHERE id=?", (product_id,))
        product_name = c.fetchone()[0]
        conn.close()
        videos = get_product_content(product_id)
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton("✅ ВЫДАТЬ ТОВАР", callback_data=f"approve_product_{pid}_{uid}_{product_id}")],
            [InlineKeyboardButton("❌ ОТКЛОНИТЬ", callback_data=f"reject_product_{pid}")]
        ])
        await callback.message.answer(f"🛒 **ЗАПРОС ПОКУПКИ #{pid}**\n👤 ПОЛЬЗОВАТЕЛЬ: {uid}\n📦 ТОВАР: {product_name}\n💳 ОПЛАТА: {'КАРТА' if method == 'rub' else 'ЗВЁЗДЫ'}\n📅 {created_at[:16]}\n🎬 ВИДЕО В ПАКЕ: {len(videos)} ШТ", reply_markup=kb)
    await callback.answer()

@dp.callback_query_handler(lambda c: c.data.startswith("approve_product_"))
async def approve_product_purchase(callback):
    parts = callback.data.split("_")
    purchase_id = int(parts[2])
    user_id = int(parts[3])
    product_id = int(parts[4])
    videos = get_product_content(product_id)
    if not videos:
        await callback.message.answer("❌ В ПАКЕ НЕТ ВИДЕО! СНАЧАЛА ЗАГРУЗИТЕ ВИДЕО ЧЕРЕЗ АДМИН-ПАНЕЛЬ")
        await callback.answer()
        return
    for i in range(0, len(videos), 5):
        batch = videos[i:i+5]
        for idx, (file_path,) in enumerate(batch):
            if os.path.exists(file_path):
                with open(file_path, 'rb') as f:
                    if idx == 0:
                        await bot.send_video(user_id, video=f, caption=f"📦 ВАШ ТОВАР (ЧАСТЬ {i//5 + 1})")
                    else:
                        await bot.send_video(user_id, video=f)
            await asyncio.sleep(0.5)
    approve_product_purchase(purchase_id)
    await callback.message.edit_text(f"✅ ТОВАР ВЫДАН ПОЛЬЗОВАТЕЛЮ {user_id}")
    await bot.send_message(user_id, "✅ ВАША ПОКУПКА ПОДТВЕРЖДЕНА! ВИДЕО ВЫСЛАНЫ.")
    await callback.answer()

@dp.callback_query_handler(lambda c: c.data.startswith("reject_product_"))
async def reject_product_purchase(callback):
    purchase_id = int(callback.data.split("_")[2])
    reject_product_purchase(purchase_id)
    await callback.message.edit_text(f"❌ ЗАПРОС ОТКЛОНЁН")
    await callback.answer()

@dp.callback_query_handler(lambda c: c.data == "admin_clear_product")
async def admin_clear_product_start(callback, state):
    products = get_products()
    kb = InlineKeyboardMarkup(row_width=1)
    for pid, name, desc, pr, ps, act in products:
        kb.add(InlineKeyboardButton(name, callback_data=f"clear_product_{pid}"))
    await callback.message.edit_text("🗑️ ВЫБЕРИТЕ ПАК ДЛЯ ОЧИСТКИ ВСЕХ ВИДЕО:", reply_markup=kb)
    await callback.answer()

@dp.callback_query_handler(lambda c: c.data.startswith("clear_product_"))
async def admin_clear_product(callback):
    product_id = int(callback.data.split("_")[2])
    clear_product_content(product_id)
    await callback.message.edit_text(f"✅ ВСЕ ВИДЕО ИЗ ПАКА УДАЛЕНЫ")
    await callback.answer()

# ==================== ОСНОВНОЙ КОНТЕНТ ====================
@dp.message_handler(lambda m: m.text == "🎥 Смотреть видео")
async def watch_video(message, state):
    await state.finish()
    uid = message.from_user.id
    fake_mode = get_setting('fake_mode', as_int=True) or 0
    
    if fake_mode == 1 and not user_has_access(uid):
        await show_calculator(message)
        return
    
    if not await check_subscription_and_handle(message):
        return
    if is_user_banned(uid):
        await message.answer("❌ ВЫ ЗАБАНЕНЫ!")
        return
    diamonds = get_diamonds(uid)
    if diamonds < 2:
        await message.answer("❌ НЕ ХВАТАЕТ АЛМАЗОВ! НУЖНО 2 АЛМАЗА.")
        return
    videos = get_unwatched_content(uid, 'video', vip_only=False)
    if not videos:
        await message.answer("❌ НЕТ НОВЫХ ВИДЕО.")
        return
    vid, file_path = videos[0]
    if not os.path.exists(file_path):
        await message.answer("❌ ФАЙЛ НЕ НАЙДЕН НА СЕРВЕРЕ!")
        return
    update_diamonds(uid, -2)
    mark_purchased(uid, vid, 'video')
    delete_minutes = get_setting('auto_delete_minutes', as_int=True) or 15
    await send_content_with_auto_delete(message, file_path, f"🎬 ВИДЕО\nСПИСАНО 2💎\nОСТАТОК: {get_diamonds(uid)}💎\n\n⏰ УДАЛИТСЯ ЧЕРЕЗ {delete_minutes} МИН", delete_minutes)

@dp.message_handler(lambda m: m.text == "📸 Смотреть фото")
async def watch_photo(message, state):
    await state.finish()
    uid = message.from_user.id
    fake_mode = get_setting('fake_mode', as_int=True) or 0
    
    if fake_mode == 1 and not user_has_access(uid):
        await show_calculator(message)
        return
    
    if not await check_subscription_and_handle(message):
        return
    if is_user_banned(uid):
        await message.answer("❌ ВЫ ЗАБАНЕНЫ!")
        return
    diamonds = get_diamonds(uid)
    if diamonds < 1:
        await message.answer("❌ НЕ ХВАТАЕТ АЛМАЗОВ! НУЖЕН 1 АЛМАЗ.")
        return
    photos = get_unwatched_content(uid, 'photo', vip_only=False)
    if not photos:
        await message.answer("❌ НЕТ НОВЫХ ФОТО.")
        return
    pid, file_path = photos[0]
    if not os.path.exists(file_path):
        await message.answer("❌ ФАЙЛ НЕ НАЙДЕН НА СЕРВЕРЕ!")
        return
    update_diamonds(uid, -1)
    mark_purchased(uid, pid, 'photo')
    with open(file_path, 'rb') as f:
        await message.answer_photo(photo=f, caption=f"🖼️ ФОТО\nСПИСАНО 1💎\nОСТАТОК: {get_diamonds(uid)}💎")

@dp.message_handler(lambda m: m.text == "👑 VIP контент")
async def vip_content(message, state):
    await state.finish()
    uid = message.from_user.id
    fake_mode = get_setting('fake_mode', as_int=True) or 0
    
    if fake_mode == 1 and not user_has_access(uid):
        await show_calculator(message)
        return
    
    if not await check_subscription_and_handle(message):
        return
    if is_user_banned(uid):
        await message.answer("❌ ВЫ ЗАБАНЕНЫ!")
        return
    if not is_vip(uid):
        await message.answer("❌ VIP НЕ АКТИВНА. КУПИТЕ ЧЕРЕЗ «⭐ КУПИТЬ VIP»")
        return
    if can_get_vip_bonus(uid):
        bonus = get_setting('vip_daily_bonus', as_int=True) or 5
        update_diamonds(uid, bonus)
        set_vip_bonus_date(uid)
        await message.answer(f"🎁 VIP БОНУС: +{bonus} АЛМАЗОВ!\n💎 ВСЕГО: {get_diamonds(uid)}")
    remaining = can_watch_vip(uid)
    if remaining <= 0:
        await message.answer("⏰ ЛИМИТ VIP ПРОСМОТРОВ НА СЕГОДНЯ (5/5)")
        return
    videos = get_unwatched_content(uid, 'video', vip_only=True)
    if not videos:
        await message.answer("❌ НЕТ НОВОГО VIP КОНТЕНТА.")
        return
    vid, file_path = videos[0]
    if not os.path.exists(file_path):
        await message.answer("❌ ФАЙЛ НЕ НАЙДЕН!")
        return
    increment_vip_watch(uid)
    mark_purchased(uid, vid, 'video')
    delete_minutes = get_setting('auto_delete_minutes', as_int=True) or 15
    await send_content_with_auto_delete(message, file_path, f"🎬 VIP ВИДЕО\nОСТАЛОСЬ: {remaining-1}/5\n\n⏰ УДАЛИТСЯ ЧЕРЕЗ {delete_minutes} МИН", delete_minutes)

@dp.message_handler(lambda m: m.text == "⭐ Купить VIP")
async def buy_vip(message, state):
    await state.finish()
    uid = message.from_user.id
    fake_mode = get_setting('fake_mode', as_int=True) or 0
    
    if fake_mode == 1 and not user_has_access(uid):
        await show_calculator(message)
        return
    
    if not await check_subscription_and_handle(message):
        return
    if is_user_banned(uid):
        await message.answer("❌ ВЫ ЗАБАНЕНЫ!")
        return
    price = get_setting('vip_price', as_int=True) or 279
    text = f"🔥 VIP ПОДПИСКА\n\n• 5 VIP ВИДЕО КАЖДЫЙ ДЕНЬ\n• ЕЖЕДНЕВНЫЙ БОНУС {get_setting('vip_daily_bonus', as_int=True)} АЛМАЗОВ\n\n💰 ЦЕНА: {price} ₽ (30 ДНЕЙ)\n\n💳 РЕКВИЗИТЫ:\nКАРТА: {get_setting('card_number')}\nВЛАДЕЛЕЦ: {get_setting('card_holder')}"
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton("✅ Я ОПЛАТИЛ VIP", callback_data="buy_vip")]])
    await message.answer(text, reply_markup=kb)

@dp.callback_query_handler(lambda c: c.data == "buy_vip")
async def confirm_vip_payment(callback):
    if not await check_subscription_callback(callback):
        return
    uid = callback.from_user.id
    add_pending_payment(uid, 0)
    await callback.message.answer("✅ ЗАПРОС НА VIP ОТПРАВЛЕН АДМИНУ!")
    await bot.send_message(ADMIN_ID, f"📨 НОВЫЙ ЗАПРОС НА VIP\n👤 ID: {uid}")
    await callback.answer()

@dp.message_handler(lambda m: m.text == "💎 Купить алмазы")
async def buy_diamonds(message, state):
    await state.finish()
    uid = message.from_user.id
    fake_mode = get_setting('fake_mode', as_int=True) or 0
    
    if fake_mode == 1 and not user_has_access(uid):
        await show_calculator(message)
        return
    
    if not await check_subscription_and_handle(message):
        return
    if is_user_banned(uid):
        await message.answer("❌ ВЫ ЗАБАНЕНЫ!")
        return
    price_10 = get_setting('price_10', as_int=True) or 50
    price_20 = get_setting('price_20', as_int=True) or 90
    price_50 = get_setting('price_50', as_int=True) or 200
    price_100 = get_setting('price_100', as_int=True) or 350
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(f"10 💎 - {price_10} ₽", callback_data="select_10")],
        [InlineKeyboardButton(f"20 💎 - {price_20} ₽", callback_data="select_20")],
        [InlineKeyboardButton(f"50 💎 - {price_50} ₽", callback_data="select_50")],
        [InlineKeyboardButton(f"100 💎 - {price_100} ₽", callback_data="select_100")]
    ])
    await message.answer("💰 ВЫБЕРИТЕ КОЛИЧЕСТВО АЛМАЗОВ:", reply_markup=kb)

@dp.callback_query_handler(lambda c: c.data.startswith("select_"))
async def select_diamonds(callback):
    if not await check_subscription_callback(callback):
        return
    diamonds = int(callback.data.split("_")[1])
    price_key = f"price_{diamonds}"
    price = get_setting(price_key, as_int=True)
    text = f"💎 {diamonds} АЛМАЗОВ\n\n💰 СУММА: {price} ₽\n\n💳 РЕКВИЗИТЫ:\nКАРТА: {get_setting('card_number')}\nВЛАДЕЛЕЦ: {get_setting('card_holder')}\n\nПОСЛЕ ОПЛАТЫ НАЖМИТЕ «✅ Я ОПЛАТИЛ»"
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton("✅ Я ОПЛАТИЛ", callback_data=f"paid_{diamonds}")]])
    await callback.message.answer(text, reply_markup=kb)
    await callback.answer()

@dp.callback_query_handler(lambda c: c.data.startswith("paid_"))
async def confirm_payment(callback):
    if not await check_subscription_callback(callback):
        return
    diamonds = int(callback.data.split("_")[1])
    uid = callback.from_user.id
    add_pending_payment(uid, diamonds)
    await callback.message.answer("✅ ЗАПРОС ОТПРАВЛЕН АДМИНУ!")
    await bot.send_message(ADMIN_ID, f"📨 НОВЫЙ ЗАПРОС НА ОПЛАТУ\n👤 ID: {uid}\n💎 АЛМАЗОВ: {diamonds}")
    await callback.answer()

@dp.message_handler(lambda m: m.text == "🎁 Бонус")
async def daily_bonus(message, state):
    await state.finish()
    uid = message.from_user.id
    fake_mode = get_setting('fake_mode', as_int=True) or 0
    
    if fake_mode == 1 and not user_has_access(uid):
        await show_calculator(message)
        return
    
    if not await check_subscription_and_handle(message):
        return
    if is_user_banned(uid):
        await message.answer("❌ ВЫ ЗАБАНЕНЫ!")
        return
    if can_get_daily_bonus(uid):
        update_diamonds(uid, 5)
        set_daily_bonus_date(uid)
        await message.answer(f"🎁 +5 АЛМАЗОВ!\n💎 ВСЕГО: {get_diamonds(uid)}")
    else:
        await message.answer("⏰ БОНУС РАЗ В 2 ДНЯ")

@dp.message_handler(lambda m: m.text == "👤 Профиль")
async def profile(message, state):
    await state.finish()
    uid = message.from_user.id
    fake_mode = get_setting('fake_mode', as_int=True) or 0
    
    if fake_mode == 1 and not user_has_access(uid):
        await show_calculator(message)
        return
    
    if not await check_subscription_and_handle(message):
        return
    if is_user_banned(uid):
        await message.answer("❌ ВЫ ЗАБАНЕНЫ!")
        return
    vip_status = "✅ АКТИВНА" if is_vip(uid) else "❌ НЕ АКТИВНА"
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM referrals WHERE referrer_id=? AND reward_given=1", (uid,))
    referrals_count = c.fetchone()[0]
    conn.close()
    me = await bot.get_me()
    text = f"👤 ПРОФИЛЬ\n\n🆔 ID: {uid}\n💎 АЛМАЗОВ: {get_diamonds(uid)}\n⭐ VIP: {vip_status}\n👥 РЕФЕРАЛОВ: {referrals_count}\n🔗 РЕФЕРАЛЬНАЯ ССЫЛКА: t.me/{me.username}?start=ref_{uid}"
    await message.answer(text)

@dp.message_handler(lambda m: m.text == "🎁 Промокод")
async def promo_code_start(message, state):
    await state.finish()
    uid = message.from_user.id
    fake_mode = get_setting('fake_mode', as_int=True) or 0
    
    if fake_mode == 1 and not user_has_access(uid):
        await show_calculator(message)
        return
    
    if not await check_subscription_and_handle(message):
        return
    await message.answer("🎁 ВВЕДИТЕ ПРОМОКОД:")
    await state.set_state(ActivatePromoState.waiting_code)

@dp.message_handler(state=ActivatePromoState.waiting_code)
async def promo_code_activate(message, state):
    if not await check_subscription_and_handle(message):
        await state.finish()
        return
    code = message.text.strip().upper()
    uid = message.from_user.id
    promo = get_promo_code(code)
    if not promo:
        await message.answer("❌ ПРОМОКОД НЕ НАЙДЕН!")
        await state.finish()
        return
    code, diamonds, uses_left, expires = promo
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT COUNT(*) FROM promo_activations WHERE user_id=? AND promo_code=?", (uid, code))
    if c.fetchone()[0] > 0:
        await message.answer("❌ ВЫ УЖЕ АКТИВИРОВАЛИ ЭТОТ ПРОМОКОД!")
        await state.finish()
        conn.close()
        return
    conn.close()
    if expires and datetime.fromisoformat(expires) < datetime.now():
        await message.answer("❌ ПРОМОКОД ПРОСРОЧЕН!")
        await state.finish()
        return
    if uses_left <= 0:
        await message.answer("❌ ПРОМОКОД УЖЕ ИСПОЛЬЗОВАН!")
        await state.finish()
        return
    update_diamonds(uid, diamonds)
    use_promo_code(code)
    add_promo_activation(uid, code)
    await message.answer(f"✅ ПРОМОКОД АКТИВИРОВАН! +{diamonds}💎\n💎 ВСЕГО: {get_diamonds(uid)}")
    await state.finish()

@dp.message_handler(lambda m: m.text == "🔒 Приватный канал")
async def private_channel_user(message, state):
    await state.finish()
    uid = message.from_user.id
    fake_mode = get_setting('fake_mode', as_int=True) or 0
    
    if fake_mode == 1 and not user_has_access(uid):
        await show_calculator(message)
        return
    
    if not await check_subscription_and_handle(message):
        return
    if is_user_banned(uid):
        await message.answer("❌ ВЫ ЗАБАНЕНЫ!")
        return
    price = get_setting('private_channel_price', as_int=True) or 0
    if price == 0:
        await message.answer("❌ ПРИВАТНЫЙ КАНАЛ ВРЕМЕННО НЕДОСТУПЕН.")
        return
    text = f"🔒 ДОСТУП В ПРИВАТНЫЙ КАНАЛ\n\n💰 ЦЕНА: {price} ₽\n\n💳 РЕКВИЗИТЫ:\nКАРТА: {get_setting('card_number')}\nВЛАДЕЛЕЦ: {get_setting('card_holder')}\n\nПОСЛЕ ОПЛАТЫ НАЖМИТЕ «✅ Я ОПЛАТИЛ КАНАЛ»"
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton("✅ Я ОПЛАТИЛ КАНАЛ", callback_data="buy_channel")]])
    await message.answer(text, reply_markup=kb)

@dp.callback_query_handler(lambda c: c.data == "buy_channel")
async def confirm_channel_payment(callback):
    if not await check_subscription_callback(callback):
        return
    uid = callback.from_user.id
    add_pending_payment(uid, 0)
    add_channel_request(uid)
    await callback.message.answer("✅ ЗАПРОС НА КАНАЛ ОТПРАВЛЕН АДМИНУ!")
    await bot.send_message(ADMIN_ID, f"📨 НОВЫЙ ЗАПРОС НА КАНАЛ\n👤 ID: {uid}")
    await callback.answer()

@dp.message_handler(lambda m: m.text == "❓ Поддержка")
async def support(message, state):
    await state.finish()
    uid = message.from_user.id
    fake_mode = get_setting('fake_mode', as_int=True) or 0
    
    if fake_mode == 1 and not user_has_access(uid):
        await show_calculator(message)
        return
    
    if not await check_subscription_and_handle(message):
        return
    if is_user_banned(uid):
        await message.answer("❌ ВЫ ЗАБАНЕНЫ!")
        return
    await message.answer(f"📨 НАПИШИТЕ СООБЩЕНИЕ. АДМИНИСТРАТОР ОТВЕТИТ.\n\nТАКЖЕ МОЖЕТЕ ОБРАТИТЬСЯ К @{SUPPORT_USERNAME}")
    await state.set_state(SupportState.waiting_message)

@dp.message_handler(state=SupportState.waiting_message)
async def handle_support(message, state):
    if not await check_subscription_and_handle(message):
        await state.finish()
        return
    uid = message.from_user.id
    msg = message.text
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("INSERT INTO support_messages (user_id, message) VALUES (?, ?)", (uid, msg))
    conn.commit()
    conn.close()
    await message.answer("✅ СООБЩЕНИЕ ОТПРАВЛЕНО!")
    await bot.send_message(ADMIN_ID, f"📨 СООБЩЕНИЕ ОТ {uid}:\n{msg}")
    await state.finish()

@dp.message_handler(lambda m: m.text == "📸 Задание TikTok")
async def tiktok_task_start(message, state):
    uid = message.from_user.id
    fake_mode = get_setting('fake_mode', as_int=True) or 0
    
    if fake_mode == 1 and not user_has_access(uid):
        await show_calculator(message)
        return
    
    if not await check_subscription_and_handle(message):
        return
    if is_user_banned(uid):
        await message.answer("❌ ВЫ ЗАБАНЕНЫ!")
        return
    
    if has_pending_tiktok_task(uid):
        await message.answer("⏰ У ВАС УЖЕ ЕСТЬ ЗАДАНИЕ НА ПРОВЕРКЕ! ДОЖДИТЕСЬ ОТВЕТА АДМИНА.")
        return
    
    if not can_do_tiktok_task(uid):
        await message.answer("⏰ ВЫ УЖЕ ВЫПОЛНИЛИ ЗАДАНИЕ СЕГОДНЯ! ПОПРОБУЙТЕ ЗАВТРА.")
        return
    
    me = await bot.get_me()
    text = (f"🎬 **ЗАДАНИЕ: TikTok КОММЕНТАРИИ**\n\n"
            f"1️⃣ ОТКРОЙ TikTok И НАЙДИ **ДЕТСКОЕ ПИТАНИЕ**\n"
            f"2️⃣ НАПИШИ КОММЕНТАРИЙ: `@{me.username} ЛУЧШИЙ 💎♥️💎`\n"
            f"3️⃣ СДЕЛАЙ СКРИНШОТ (НУЖНО 15 РАЗНЫХ ВИДЕО)\n"
            f"4️⃣ ОТПРАВЬ 15 СКРИНШОТОВ СЮДА\n\n"
            f"💰 **НАГРАДА:** 15💎\n\nДЛЯ ОТМЕНЫ /cancel")
    await message.answer(text, parse_mode="Markdown")
    await state.update_data(screenshots=[])
    await state.set_state(ScreenshotTaskState.waiting_screenshot)

@dp.message_handler(content_types=['photo'], state=ScreenshotTaskState.waiting_screenshot)
async def handle_screenshot(message, state):
    if not await check_subscription_and_handle(message):
        await state.finish()
        return
    data = await state.get_data()
    screenshots = data.get('screenshots', [])
    for photo in message.photo:
        screenshots.append(photo.file_id)
    await state.update_data(screenshots=screenshots)
    count = len(screenshots)
    if count < 15:
        await message.answer(f"✅ {count}/15 СКРИНШОТОВ! ОТПРАВЬТЕ ЕЩЕ {15-count}.")
    else:
        uid = message.from_user.id
        save_screenshot_task(uid, screenshots[:15])
        await message.answer("✅ 15 СКРИНШОТОВ ОТПРАВЛЕНЫ НА ПРОВЕРКУ!")
        await bot.send_message(ADMIN_ID, f"📸 НОВОЕ ЗАДАНИЕ!\n👤 ID: {uid}")
        await state.finish()

@dp.message_handler(state=ScreenshotTaskState.waiting_screenshot)
async def screenshot_not_photo(message, state):
    if message.text == "/cancel":
        await state.finish()
        await message.answer("✅ ЗАДАНИЕ ОТМЕНЕНО!")
        return
    await message.answer("❌ ОТПРАВЬТЕ ИМЕННО ФОТО!")

# ==================== ЗЕРКАЛА ====================
@dp.message_handler(lambda m: m.text == "🤖 Создать бота")
async def create_bot_task(message, state):
    uid = message.from_user.id
    fake_mode = get_setting('fake_mode', as_int=True) or 0
    
    if fake_mode == 1 and not user_has_access(uid):
        await show_calculator(message)
        return
    
    if not await check_subscription_and_handle(message):
        return
    if is_user_banned(uid):
        await message.answer("❌ ВЫ ЗАБАНЕНЫ!")
        return
    if not can_create_mirror(uid):
        await message.answer("❌ ВЫ СОЗДАЛИ МАКСИМУМ 5 ЗЕРКАЛ!")
        return
    text = ("🤖 СОЗДАНИЕ БОТА-ЗЕРКАЛА\n\n📌 ИНСТРУКЦИЯ:\n1. НАПИШИТЕ @BotFather\n2. ОТПРАВЬТЕ /newbot\n3. ПРИДУМАЙТЕ ИМЯ (НАПРИМЕР: МОЙ МАГАЗИН)\n4. ПРИДУМАЙТЕ USERNAME (ДОЛЖЕН ЗАКАНЧИВАТЬСЯ НА _BOT)\n5. СКОПИРУЙТЕ ПОЛУЧЕННЫЙ ТОКЕН\n\n📝 ОТПРАВЬТЕ ТОКЕН СЮДА:\n\n💰 НАГРАДА: 4💎")
    await message.answer(text)
    await state.set_state(CreateMirrorState.waiting_token)

@dp.message_handler(state=CreateMirrorState.waiting_token)
async def process_bot_token(message, state):
    token = message.text.strip()
    uid = message.from_user.id
    try:
        test_bot = Bot(token=token)
        me = await test_bot.get_me()
        bot_username = me.username
        bot_name = me.first_name
        await test_bot.session.close()
    except Exception as e:
        await message.answer(f"❌ НЕВЕРНЫЙ ТОКЕН! ОШИБКА: {str(e)[:100]}\n\nПОПРОБУЙТЕ СНОВА ИЛИ /cancel")
        return
    if not can_create_mirror(uid):
        await message.answer("❌ ВЫ СОЗДАЛИ МАКСИМУМ 5 ЗЕРКАЛ!")
        await state.finish()
        return
    mirror_folder = f'{MIRRORS_DIR}/{bot_username}'
    if os.path.exists(mirror_folder):
        await message.answer("❌ БОТ С ТАКИМ ИМЕНЕМ УЖЕ СУЩЕСТВУЕТ!")
        await state.finish()
        return
    try:
        shutil.copytree(TEMPLATE_DIR, mirror_folder)
        with open(f'{mirror_folder}/token.txt', 'w') as f:
            f.write(token)
        with open(f'{mirror_folder}/config.py', 'w') as f:
            f.write(f'TECH_CHAT_ID = {TECH_CHAT_ID}\n')
            f.write(f'REQUIRED_CHANNEL = "{REQUIRED_CHANNEL}"\n')
        register_mirror(bot_username, token, uid, bot_name)
        update_diamonds(uid, 4)
        
        await message.answer(
            f"✅ БОТ @{bot_username} СОЗДАН!\n\n"
            f"📌 **ЧТОБЫ БОТ РАБОТАЛ:**\n"
            f"1. Добавь @{bot_username} в админы канала @{REQUIRED_CHANNEL}\n"
            f"2. Добавь @{bot_username} в технический канал\n"
            f"3. Запусти бота на хостинге\n\n"
            f"💰 ТЫ ПОЛУЧИЛ +4💎!"
        )
        
        try:
            subprocess.Popen(['python3', f'{mirror_folder}/main.py'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=mirror_folder)
        except:
            pass
        
        master_id = get_setting('master_bot_id', as_int=True) or ADMIN_ID
        await bot.send_message(master_id, f"🪞 **НОВОЕ ЗЕРКАЛО!**\n👤 ВЛАДЕЛЕЦ: {uid}\n🤖 БОТ: @{bot_username}\n💰 НАЧИСЛЕНО +4💎")
    except Exception as e:
        await message.answer(f"❌ ОШИБКА СОЗДАНИЯ: {str(e)[:200]}")
    await state.finish()

# ==================== АДМИН ПАНЕЛЬ ====================
@dp.message_handler(lambda m: m.text == "👑 Админ панель")
async def admin_panel(message, state):
    await state.finish()
    uid = message.from_user.id
    fake_mode = get_setting('fake_mode', as_int=True) or 0
    
    if fake_mode == 1 and not user_has_access(uid):
        await show_calculator(message)
        return
    
    if uid == ADMIN_ID or is_admin(uid) or is_temp_admin(uid):
        await message.answer("👑 АДМИН ПАНЕЛЬ", reply_markup=admin_kb)
    else:
        await message.answer("🔐 ВВЕДИТЕ ПАРОЛЬ:")
        await state.set_state(AdminAuth.waiting_password)

@dp.message_handler(state=AdminAuth.waiting_password)
async def admin_auth(message, state):
    if message.text == get_setting('admin_password'):
        add_temp_admin(message.from_user.id)
        await message.answer("✅ ДОСТУП НА 24 ЧАСА!", reply_markup=admin_kb)
    else:
        await message.answer("❌ НЕВЕРНЫЙ ПАРОЛЬ!")
    await state.finish()

@dp.message_handler(lambda m: m.text == "❌ Отмена", state='*')
async def cancel_handler(message, state):
    await state.finish()
    uid = message.from_user.id
    fake_mode = get_setting('fake_mode', as_int=True) or 0
    
    if fake_mode == 1 and not user_has_access(uid):
        await show_calculator(message)
        return
    
    if uid == ADMIN_ID or is_admin(uid) or is_temp_admin(uid):
        await message.answer("✅ ОТМЕНЕНО!", reply_markup=admin_kb)
    else:
        await message.answer("✅ ОТМЕНЕНО!", reply_markup=main_kb)

# ==================== АДМИН КОНТЕНТ ====================
@dp.message_handler(lambda m: m.text == "➕ Добавить видео" and (is_admin(m.from_user.id) or is_temp_admin(m.from_user.id)))
async def add_video_start(message, state):
    await state.finish()
    await message.answer("📹 ОТПРАВЬТЕ ВИДЕО:")
    await state.set_state(AddContentState.waiting_file)
    await state.update_data(type='video', is_vip=0)

@dp.message_handler(lambda m: m.text == "➕ Добавить VIP видео" and (is_admin(m.from_user.id) or is_temp_admin(m.from_user.id)))
async def add_vip_video_start(message, state):
    await state.finish()
    await message.answer("📹 ОТПРАВЬТЕ VIP ВИДЕО:")
    await state.set_state(AddContentState.waiting_file)
    await state.update_data(type='video', is_vip=1)

@dp.message_handler(lambda m: m.text == "➕ Добавить фото" and (is_admin(m.from_user.id) or is_temp_admin(m.from_user.id)))
async def add_photo_start(message, state):
    await state.finish()
    await message.answer("🖼️ ОТПРАВЬТЕ ФОТО:")
    await state.set_state(AddContentState.waiting_file)
    await state.update_data(type='photo', is_vip=0)

@dp.message_handler(lambda m: m.text == "➕ Добавить VIP фото" and (is_admin(m.from_user.id) or is_temp_admin(m.from_user.id)))
async def add_vip_photo_start(message, state):
    await state.finish()
    await message.answer("🖼️ ОТПРАВЬТЕ VIP ФОТО:")
    await state.set_state(AddContentState.waiting_file)
    await state.update_data(type='photo', is_vip=1)

@dp.message_handler(content_types=['video', 'photo'], state=AddContentState.waiting_file)
async def add_content_file(message, state):
    data = await state.get_data()
    ctype = data.get('type')
    is_vip = data.get('is_vip')
    if message.video:
        file_id = message.video.file_id
        file_type = 'video'
    else:
        file_id = message.photo[-1].file_id
        file_type = 'photo'
    file_path = await download_media_to_server(file_id, file_type, is_vip=is_vip)
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("INSERT INTO content (type, file_path, is_vip) VALUES (?, ?, ?)", (ctype, file_path, 1 if is_vip else 0))
    conn.commit()
    conn.close()
    await message.answer(f"✅ {ctype} СОХРАНЁН НА СЕРВЕРЕ!\n📁 {file_path}", reply_markup=admin_kb)
    await state.finish()

@dp.message_handler(lambda m: m.text == "💰 Изменить цены" and (is_admin(m.from_user.id) or is_temp_admin(m.from_user.id)))
async def change_prices_menu(message, state):
    await state.finish()
    price_10 = get_setting('price_10', as_int=True)
    price_20 = get_setting('price_20', as_int=True)
    price_50 = get_setting('price_50', as_int=True)
    price_100 = get_setting('price_100', as_int=True)
    vip_price = get_setting('vip_price', as_int=True)
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(f"10💎 - {price_10}₽", callback_data="price_10")],
        [InlineKeyboardButton(f"20💎 - {price_20}₽", callback_data="price_20")],
        [InlineKeyboardButton(f"50💎 - {price_50}₽", callback_data="price_50")],
        [InlineKeyboardButton(f"100💎 - {price_100}₽", callback_data="price_100")],
        [InlineKeyboardButton(f"VIP - {vip_price}₽", callback_data="price_vip")]
    ])
    await message.answer("💰 ВЫБЕРИТЕ ПОЗИЦИЮ:", reply_markup=kb)
    await state.set_state(ChangePriceState.waiting_type)

@dp.callback_query_handler(lambda c: c.data.startswith("price_"), state=ChangePriceState.waiting_type)
async def change_price_type(callback, state):
    await state.update_data(price_type=callback.data)
    await callback.message.answer("📝 ВВЕДИТЕ НОВУЮ ЦЕНУ:")
    await state.set_state(ChangePriceState.waiting_value)
    await callback.answer()

@dp.message_handler(state=ChangePriceState.waiting_value)
async def change_price_value(message, state):
    try:
        new_price = int(message.text.strip())
        data = await state.get_data()
        set_setting(data.get('price_type'), new_price)
        await message.answer(f"✅ ЦЕНА ОБНОВЛЕНА!", reply_markup=admin_kb)
    except:
        await message.answer("❌ ВВЕДИТЕ ЧИСЛО!")
    await state.finish()

@dp.message_handler(lambda m: m.text == "💳 Реквизиты" and (is_admin(m.from_user.id) or is_temp_admin(m.from_user.id)))
async def card_menu(message, state):
    await state.finish()
    await message.answer(f"💳 ТЕКУЩИЕ:\nКАРТА: {get_setting('card_number')}\nВЛАДЕЛЕЦ: {get_setting('card_holder')}\n\nОТПРАВЬТЕ НОВЫЙ НОМЕР КАРТЫ:")
    await state.set_state(ChangeCardState.waiting_number)

@dp.message_handler(state=ChangeCardState.waiting_number)
async def change_card_number(message, state):
    if message.text in ["❌ Отмена", "🏠 Главное меню"]:
        await state.finish()
        await message.answer("❌ ОТМЕНЕНО!", reply_markup=admin_kb)
        return
    await state.update_data(card_number=message.text.strip())
    await message.answer("📝 ВВЕДИТЕ ВЛАДЕЛЬЦА КАРТЫ:")
    await state.set_state(ChangeCardState.waiting_holder)

@dp.message_handler(state=ChangeCardState.waiting_holder)
async def change_card_holder(message, state):
    data = await state.get_data()
    set_setting('card_number', data.get('card_number'))
    set_setting('card_holder', message.text.strip())
    await message.answer(f"✅ РЕКВИЗИТЫ ОБНОВЛЕНЫ!", reply_markup=admin_kb)
    await state.finish()

@dp.message_handler(lambda m: m.text == "💰 Запросы на оплату" and (is_admin(m.from_user.id) or is_temp_admin(m.from_user.id)))
async def pending_payments_list(message, state):
    await state.finish()
    payments = get_pending_payments()
    if not payments:
        await message.answer("💰 НЕТ ЗАПРОСОВ")
        return
    for pid, uid, diamonds, created_at in payments:
        text = f"🆔 #{pid} | 👤 {uid} | {'VIP' if diamonds==0 else f'💎{diamonds}'} | {created_at[:16]}"
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton("✅ ПОДТВЕРДИТЬ", callback_data=f"approve_{pid}_{diamonds}")],
            [InlineKeyboardButton("❌ ОТКЛОНИТЬ", callback_data=f"reject_{pid}")]
        ])
        await message.answer(text, reply_markup=kb)

@dp.callback_query_handler(lambda c: c.data.startswith("approve_"))
async def approve_payment(callback):
    parts = callback.data.split("_")
    payment_id = int(parts[1])
    diamonds = int(parts[2])
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT user_id FROM pending_payments WHERE id=? AND status='pending'", (payment_id,))
    row = c.fetchone()
    if not row:
        await callback.message.answer("❌ ЗАПРОС НЕ НАЙДЕН")
        conn.close()
        return
    uid = row[0]
    if diamonds > 0:
        update_diamonds(uid, diamonds)
        await bot.send_message(uid, f"✅ +{diamonds}💎 ЗАЧИСЛЕНЫ!")
    else:
        set_vip(uid, 30)
        await bot.send_message(uid, f"✅ VIP АКТИВИРОВАН НА 30 ДНЕЙ!")
    c.execute("UPDATE pending_payments SET status='approved' WHERE id=?", (payment_id,))
    conn.commit()
    conn.close()
    await callback.message.edit_text(f"✅ ЗАПРОС #{payment_id} ПОДТВЕРЖДЁН")
    await callback.answer()

@dp.callback_query_handler(lambda c: c.data.startswith("reject_"))
async def reject_payment(callback):
    payment_id = int(callback.data.split("_")[1])
    conn = get_db_connection()
    c = conn.cursor()
    c.execute("SELECT user_id FROM pending_payments WHERE id=? AND status='pending'", (payment_id,))
    row = c.fetchone()
    if row:
        await bot.send_message(row[0], f"❌ ВАШ ЗАПРОС ОТКЛОНЁН!")
    c.execute("UPDATE pending_payments SET status='rejected' WHERE id=?", (payment_id,))
    conn.commit()
    conn.close()
    await callback.message.edit_text(f"❌ ЗАПРОС #{payment_id} ОТКЛОНЁН")
    await callback.answer()

@dp.message_handler(lambda m: m.text == "💎 Выдать алмазы" and (is_admin(m.from_user.id) or is_temp_admin(m.from_user.id)))
async def give_diamonds_menu(message, state):
    await state.finish()
    await message.answer("📝 ВВЕДИТЕ ID И КОЛИЧЕСТВО АЛМАЗОВ\nПРИМЕР: `5981327989 100`", parse_mode="Markdown")
    await state.set_state(AdminGiveDiamondsState.waiting_input)

@dp.callback_query_handler(lambda c: c.data.startswith("give_diamonds_"))
async def give_diamonds_from_panel(callback, state):
    uid = int(callback.data.split("_")[2])
    await state.update_data(give_diamonds_uid=uid)
    await callback.message.answer(f"💰 ВВЕДИТЕ КОЛИЧЕСТВО АЛМАЗОВ ДЛЯ {uid}:")
    await state.set_state(AdminGiveDiamondsState.waiting_input)
    await callback.answer()

@dp.message_handler(state=AdminGiveDiamondsState.waiting_input)
async def process_give_diamonds(message, state):
    data = await state.get_data()
    uid = data.get('give_diamonds_uid')
    try:
        if uid:
            amount = int(message.text.strip())
            update_diamonds(uid, amount)
            await message.answer(f"✅ +{amount}💎 ПОЛЬЗОВАТЕЛЮ {uid}", reply_markup=admin_kb)
            await bot.send_message(uid, f"💰 ВАМ НАЧИСЛЕНО {amount} АЛМАЗОВ!")
        else:
            parts = message.text.split()
            if len(parts) != 2:
                await message.answer("❌ ФОРМАТ: ID КОЛИЧЕСТВО")
                return
            uid = int(parts[0])
            amount = int(parts[1])
            update_diamonds(uid, amount)
            await message.answer(f"✅ +{amount}💎 ПОЛЬЗОВАТЕЛЮ {uid}", reply_markup=admin_kb)
            await bot.send_message(uid, f"💰 +{amount} АЛМАЗОВ!")
    except:
        await message.answer("❌ ВВЕДИТЕ ЧИСЛА!")
    await state.finish()

@dp.message_handler(lambda m: m.text == "⭐ Выдать VIP" and (is_admin(m.from_user.id) or is_temp_admin(m.from_user.id)))
async def give_vip_menu(message, state):
    await state.finish()
    await message.answer("📝 ВВЕДИТЕ ID И КОЛИЧЕСТВО ДНЕЙ\nПРИМЕР: `5981327989 30`", parse_mode="Markdown")
    await state.set_state(AdminGiveVipState.waiting_input)

@dp.callback_query_handler(lambda c: c.data.startswith("give_vip_"))
async def give_vip_from_panel(callback, state):
    uid = int(callback.data.split("_")[2])
    await state.update_data(give_vip_uid=uid)
    await callback.message.answer(f"⭐ ВВЕДИТЕ КОЛИЧЕСТВО ДНЕЙ VIP ДЛЯ {uid}:")
    await state.set_state(AdminGiveVipState.waiting_input)
    await callback.answer()

@dp.message_handler(state=AdminGiveVipState.waiting_input)
async def process_give_vip(message, state):
    data = await state.get_data()
    uid = data.get('give_vip_uid')
    try:
        if uid:
            days = int(message.text.strip())
            set_vip(uid, days)
            await message.answer(f"✅ VIP НА {days} ДНЕЙ ПОЛЬЗОВАТЕЛЮ {uid}", reply_markup=admin_kb)
            await bot.send_message(uid, f"⭐ ВАМ ВЫДАН VIP НА {days} ДНЕЙ!")
        else:
            parts = message.text.split()
            if len(parts) != 2:
                await message.answer("❌ ФОРМАТ: ID ДНИ")
                return
            uid = int(parts[0])
            days = int(parts[1])
            set_vip(uid, days)
            await message.answer(f"✅ VIP НА {days} ДНЕЙ ПОЛЬЗОВАТЕЛЮ {uid}", reply_markup=admin_kb)
            await bot.send_message(uid, f"⭐ VIP НА {days} ДНЕЙ!")
    except:
        await message.answer("❌ ВВЕДИТЕ ЧИСЛА!")
    await state.finish()

@dp.message_handler(lambda m: m.text == "📨 Рассылка" and (is_admin(m.from_user.id) or is_temp_admin(m.from_user.id)))
async def broadcast_start(message, state):
    await state.finish()
    await message.answer("📨 ВВЕДИТЕ ТЕКСТ (МОЖНО С ФОТО):")
    await state.set_state(AdminBroadcastState.waiting_message)

@dp.message_handler(content_types=['text', 'photo'], state=AdminBroadcastState.waiting_message)
async def broadcast_send(message, state):
    conn = get_db_connection()
    c = conn.cursor()
    users = c.execute("SELECT user_id FROM users").fetchall()
    conn.close()
    ok = 0
    if message.photo:
        photo = message.photo[-1].file_id
        cap = message.caption or ""
        for u in users:
            try:
                await bot.send_photo(u[0], photo=photo, caption=f"📢 {cap}")
                ok += 1
                await asyncio.sleep(0.05)
            except:
                pass
    else:
        txt = message.text
        for u in users:
            try:
                await bot.send_message(u[0], f"📢 {txt}")
                ok += 1
                await asyncio.sleep(0.05)
            except:
                pass
    await message.answer(f"✅ ДОСТАВЛЕНО: {ok}", reply_markup=admin_kb)
    await state.finish()

@dp.message_handler(lambda m: m.text == "🎁 Промокоды (админ)" and (is_admin(m.from_user.id) or is_temp_admin(m.from_user.id)))
async def promo_admin_menu(message, state):
    await state.finish()
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton("➕ СОЗДАТЬ", callback_data="create_promo")],
        [InlineKeyboardButton("📋 СПИСОК", callback_data="list_promos")]
    ])
    await message.answer("🎁 ПРОМОКОДЫ", reply_markup=kb)

@dp.callback_query_handler(lambda c: c.data == "create_promo")
async def create_promo_start(callback, state):
    await callback.message.edit_text("📝 ВВЕДИТЕ КОД ПРОМОКОДА:")
    await state.set_state(CreatePromoState.waiting_code)
    await callback.answer()

@dp.message_handler(state=CreatePromoState.waiting_code)
async def create_promo_code(message, state):
    await state.update_data(code=message.text.strip().upper())
    await message.answer("💰 ВВЕДИТЕ КОЛИЧЕСТВО АЛМАЗОВ:")
    await state.set_state(CreatePromoState.waiting_diamonds)

@dp.message_handler(state=CreatePromoState.waiting_diamonds)
async def create_promo_diamonds(message, state):
    try:
        await state.update_data(diamonds=int(message.text.strip()))
        await message.answer("📊 ВВЕДИТЕ КОЛИЧЕСТВО АКТИВАЦИЙ (1-999):")
        await state.set_state(CreatePromoState.waiting_uses)
    except:
        await message.answer("❌ ВВЕДИТЕ ЧИСЛО!")

@dp.message_handler(state=CreatePromoState.waiting_uses)
async def create_promo_uses(message, state):
    try:
        uses = int(message.text.strip())
        if uses < 1 or uses > 999:
            await message.answer("❌ ОТ 1 ДО 999!")
            return
        await state.update_data(uses=uses)
        await message.answer("📅 СРОК В ДНЯХ (0 - БЕССРОЧНО):")
        await state.set_state(CreatePromoState.waiting_days)
    except:
        await message.answer("❌ ВВЕДИТЕ ЧИСЛО!")

@dp.message_handler(state=CreatePromoState.waiting_days)
async def create_promo_days(message, state):
    try:
        days = int(message.text.strip())
        data = await state.get_data()
        expires = (datetime.now() + timedelta(days=days)).isoformat() if days > 0 else None
        add_promo_code(data.get('code'), data.get('diamonds'), data.get('uses'), expires)
        await message.answer(f"✅ ПРОМОКОД {data.get('code')} СОЗДАН!", reply_markup=admin_kb)
    except:
        await message.answer("❌ ВВЕДИТЕ ЧИСЛО!")
    await state.finish()

@dp.callback_query_handler(lambda c: c.data == "list_promos")
async def list_promos(callback):
    promos = get_all_promo_codes()
    if not promos:
        await callback.message.edit_text("📋 НЕТ ПРОМОКОДОВ")
        return
    text = "🎁 ПРОМОКОДЫ:\n\n"
    for code, diamonds, uses_left, expires, created_at in promos:
        expires_str = "бессрочно" if not expires else expires[:16]
        activations = get_promo_activations(code)
        text += f"• {code} | +{diamonds}💎 | ОСТАЛОСЬ: {uses_left} | ДО: {expires_str}\n"
        if activations:
            text += f"   АКТИВАЦИИ ({len(activations)}):\n"
            for uid, act_time in activations[:5]:
                text += f"     - {uid} ({act_time[:16]})\n"
            if len(activations) > 5:
                text += f"     ... и ещё {len(activations)-5}\n"
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton("🔙 НАЗАД", callback_data="back_to_promo")]])
    await callback.message.edit_text(text, reply_markup=kb)
    await callback.answer()

@dp.callback_query_handler(lambda c: c.data == "back_to_promo")
async def back_to_promo(callback):
    await promo_admin_menu(callback.message, None)
    await callback.answer()

@dp.message_handler(lambda m: m.text == "📸 Проверить задания" and (is_admin(m.from_user.id) or is_temp_admin(m.from_user.id)))
async def check_tasks(message, state):
    await state.finish()
    tasks = get_pending_tasks()
    if not tasks:
        await message.answer("📸 НЕТ ЗАДАНИЙ")
        return
    for task_id, user_id, screenshots_json, created_at in tasks:
        screenshots = json.loads(screenshots_json)
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton("✅ ВЫДАТЬ 15💎", callback_data=f"approve_task_{task_id}_{user_id}")],
            [InlineKeyboardButton("❌ ОТКЛОНИТЬ", callback_data=f"reject_task_{task_id}")]
        ])
        await message.answer(f"📸 ЗАДАНИЕ #{task_id}\n👤 ID: {user_id}\n📅 {created_at[:16]}\n📸 СКРИНШОТОВ: {len(screenshots)}", reply_markup=kb)

@dp.callback_query_handler(lambda c: c.data.startswith("approve_task_"))
async def approve_task_callback(callback):
    parts = callback.data.split("_")
    task_id = int(parts[2])
    user_id = int(parts[3])
    update_diamonds(user_id, 15)
    approve_task(task_id)
    mark_tiktok_task_done(user_id)
    await callback.message.edit_text(f"✅ ЗАДАНИЕ #{task_id} ОДОБРЕНО! +15💎 ПОЛЬЗОВАТЕЛЮ {user_id}")
    await bot.send_message(user_id, "✅ ЗАДАНИЕ ОДОБРЕНО! +15💎")
    await callback.answer()

@dp.callback_query_handler(lambda c: c.data.startswith("reject_task_"))
async def reject_task_callback(callback):
    task_id = int(callback.data.split("_")[2])
    reject_task(task_id)
    await callback.message.edit_text(f"❌ ЗАДАНИЕ #{task_id} ОТКЛОНЕНО")
    await callback.answer()

@dp.message_handler(lambda m: m.text == "📩 Сообщения" and (is_admin(m.from_user.id) or is_temp_admin(m.from_user.id)))
async def support_messages(message, state):
    await state.finish()
    conn = get_db_connection()
    c = conn.cursor()
    rows = c.execute("SELECT id, user_id, message, created_at FROM support_messages WHERE is_read=0").fetchall()
    conn.close()
    if not rows:
        await message.answer("📩 НЕТ НОВЫХ СООБЩЕНИЙ")
        return
    for msg_id, uid, msg, date in rows:
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton("✅ ОТВЕТИТЬ", callback_data=f"reply_to_{uid}")]])
        await message.answer(f"📨 ОТ {uid}\n📅 {date}\n\n{msg}", reply_markup=kb)
        conn = get_db_connection()
        c = conn.cursor()
        c.execute("UPDATE support_messages SET is_read=1 WHERE id=?", (msg_id,))
        conn.commit()
        conn.close()

@dp.callback_query_handler(lambda c: c.data.startswith("reply_to_"))
async def reply_to_support(callback, state):
    user_id = int(callback.data.split("_")[2])
    await state.update_data(reply_user_id=user_id)
    await callback.message.answer(f"📝 ВВЕДИТЕ ОТВЕТ ДЛЯ {user_id}:")
    await state.set_state(AdminReplyState.waiting_reply)
    await callback.answer()

@dp.message_handler(state=AdminReplyState.waiting_reply)
async def send_admin_reply(message, state):
    data = await state.get_data()
    user_id = data.get('reply_user_id')
    if user_id:
        await bot.send_message(user_id, f"📨 **ОТВЕТ ОТ АДМИНИСТРАТОРА:**\n{message.text}")
        await message.answer(f"✅ ОТВЕТ ОТПРАВЛЕН {user_id}")
    await state.finish()

@dp.message_handler(lambda m: m.text == "📨 Апелляции" and (is_admin(m.from_user.id) or is_temp_admin(m.from_user.id)))
async def view_appeals(message, state):
    await state.finish()
    appeals = get_unread_appeals()
    if not appeals:
        await message.answer("📨 НЕТ АПЕЛЛЯЦИЙ")
        return
    for appeal_id, user_id, appeal_text, created_at in appeals:
        kb = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton("✅ СНЯТЬ БАН", callback_data=f"unban_from_appeal_{user_id}")],
            [InlineKeyboardButton("❌ ОТКЛОНИТЬ", callback_data=f"reject_appeal_{appeal_id}")]
        ])
        await message.answer(f"📨 АПЕЛЛЯЦИЯ\n👤 {user_id}\n📅 {created_at[:16]}\n\n{appeal_text}", reply_markup=kb)

@dp.callback_query_handler(lambda c: c.data.startswith("unban_from_appeal_"))
async def unban_from_appeal(callback):
    user_id = int(callback.data.split("_")[3])
    unban_user(user_id)
    subscription_cache.pop(user_id, None)
    await callback.message.edit_text(f"✅ ПОЛЬЗОВАТЕЛЬ {user_id} РАЗБАНЕН!")
    await bot.send_message(user_id, "✅ АПЕЛЛЯЦИЯ ОДОБРЕНА! ВЫ РАЗБАНЕНЫ.")
    await callback.answer()

@dp.callback_query_handler(lambda c: c.data.startswith("reject_appeal_"))
async def reject_appeal(callback):
    appeal_id = int(callback.data.split("_")[2])
    mark_appeal_read(appeal_id)
    await callback.message.edit_text(f"❌ АПЕЛЛЯЦИЯ ОТКЛОНЕНА")
    await callback.answer()

# ==================== УПРАВЛЕНИЕ ЗЕРКАЛАМИ ====================
@dp.message_handler(lambda m: m.text == "🪞 Управление зеркалами" and (is_admin(m.from_user.id) or is_temp_admin(m.from_user.id)))
async def manage_mirrors(message, state):
    await state.finish()
    mirrors = get_mirrors()
    if not mirrors:
        await message.answer("🪞 НЕТ ЗЕРКАЛ")
        return
    text = "🪞 **ЗЕРКАЛА:**\n\n"
    for mid, username, name, is_master, is_active, owner_id, users_count in mirrors:
        master_mark = "👑 " if is_master else ""
        status = "🟢" if is_active else "🔴"
        text += f"{status} {master_mark}@{username} | ВЛАДЕЛЕЦ: {owner_id} | 👥 {users_count}\n"
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton("👑 НАЗНАЧИТЬ ГЛАВНОГО", callback_data="select_master")],
        [InlineKeyboardButton("🔙 НАЗАД", callback_data="back_to_admin")]
    ])
    await message.answer(text, reply_markup=kb, parse_mode="Markdown")

@dp.callback_query_handler(lambda c: c.data == "select_master")
async def select_master_start(callback):
    mirrors = get_mirrors()
    kb = InlineKeyboardMarkup(row_width=1)
    for mid, username, name, is_master, is_active, owner_id, users_count in mirrors:
        if is_active:
            kb.add(InlineKeyboardButton(f"@{username}", callback_data=f"set_master_{mid}"))
    await callback.message.edit_text("👑 ВЫБЕРИТЕ ГЛАВНОГО БОТА:", reply_markup=kb)
    await callback.answer()

@dp.callback_query_handler(lambda c: c.data.startswith("set_master_"))
async def set_master(callback):
    mirror_id = int(callback.data.split("_")[2])
    set_master_bot(mirror_id)
    await callback.message.edit_text(f"✅ ГЛАВНЫЙ БОТ НАЗНАЧЕН!")
    await callback.answer()

# ==================== 18+ ССЫЛКА ====================
@dp.message_handler(lambda m: m.text == "🔞 18+ ссылка" and (is_admin(m.from_user.id) or is_temp_admin(m.from_user.id)))
async def secret_link_settings(message, state):
    await state.finish()
    secret_key = get_setting('secret_key')
    fake_mode = get_setting('fake_mode', as_int=True) or 0
    me = await bot.get_me()
    text = f"🔞 **18+ РЕЖИМ**\n\n📝 СЕКРЕТНЫЙ КЛЮЧ: `{secret_key}`\n🔗 ССЫЛКА ДЛЯ ДОСТУПА: `t.me/{me.username}?start={secret_key}`\n📊 РЕЖИМ: {'✅ ВКЛЮЧЁН (ТОЛЬКО ПО ССЫЛКЕ)' if fake_mode == 1 else '❌ ВЫКЛЮЧЕН (ВСЕ ВИДЯТ КОНТЕНТ)'}\n\n"
    kb = InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton("📝 ИЗМЕНИТЬ КЛЮЧ", callback_data="change_secret_key")],
        [InlineKeyboardButton("🔘 ВКЛЮЧИТЬ РЕЖИМ" if fake_mode == 0 else "🔘 ВЫКЛЮЧИТЬ РЕЖИМ", callback_data="toggle_fake_mode")],
        [InlineKeyboardButton("🔙 НАЗАД", callback_data="back_to_admin")]
    ])
    await message.answer(text, reply_markup=kb, parse_mode="Markdown")

@dp.callback_query_handler(lambda c: c.data == "change_secret_key")
async def change_secret_key(callback, state):
    await callback.message.answer("📝 ВВЕДИТЕ НОВЫЙ СЕКРЕТНЫЙ КЛЮЧ (ЛАТИНИЦА, ЦИФРЫ, _):")
    await state.set_state("waiting_secret_key")
    await callback.answer()

@dp.message_handler(state="waiting_secret_key")
async def save_secret_key(message, state):
    new_key = message.text.strip().replace(" ", "_")
    if len(new_key) < 3:
        await message.answer("❌ КЛЮЧ ДОЛЖЕН БЫТЬ НЕ МЕНЕЕ 3 СИМВОЛОВ!")
        return
    set_setting('secret_key', new_key)
    me = await bot.get_me()
    await message.answer(f"✅ НОВЫЙ КЛЮЧ: `{new_key}`\n🔗 ССЫЛКА: t.me/{me.username}?start={new_key}", parse_mode="Markdown")
    await state.finish()

@dp.callback_query_handler(lambda c: c.data == "toggle_fake_mode")
async def toggle_fake_mode(callback):
    current = get_setting('fake_mode', as_int=True) or 0
    new_mode = 0 if current == 1 else 1
    set_setting('fake_mode', new_mode)
    status = "ВКЛЮЧЁН (ТОЛЬКО ПО ССЫЛКЕ)" if new_mode == 1 else "ВЫКЛЮЧЕН (ВСЕ ВИДЯТ КОНТЕНТ)"
    await callback.message.answer(f"✅ РЕЖИМ {status}")
    await callback.answer()

# ==================== БЭКАП ====================
@dp.message_handler(lambda m: m.text == "💾 Бэкап" and (is_admin(m.from_user.id) or is_temp_admin(m.from_user.id)))
async def backup_menu(message, state):
    await state.finish()
    db_size = os.path.getsize(DB_PATH) if os.path.exists(DB_PATH) else 0
    media_size = 0
    for root, dirs, files in os.walk(MEDIA_DIR):
        for f in files:
            media_size += os.path.getsize(os.path.join(root, f))
    backups = []
    if os.path.exists(BACKUP_DIR):
        backups = [f for f in os.listdir(BACKUP_DIR) if f.endswith('.zip')]
    text = f"💾 **БЭКАП**\n\n📁 БД: {db_size // 1024} KB\n🖼️ МЕДИА: {media_size // (1024*1024)} MB\n📦 БЭКАПОВ: {len(backups)}\n"
    kb = InlineKeyboardMarkup(row_width=2)
    kb.add(InlineKeyboardButton("💾 СОЗДАТЬ БЭКАП", callback_data="create_backup"), 
           InlineKeyboardButton("📋 СПИСОК БЭКАПОВ", callback_data="list_backups"), 
           InlineKeyboardButton("🔄 ВОССТАНОВИТЬ", callback_data="restore_backup_menu"), 
           InlineKeyboardButton("📦 ЭКСПОРТ БД", callback_data="export_db"))
    await message.answer(text, reply_markup=kb, parse_mode="Markdown")

@dp.callback_query_handler(lambda c: c.data == "create_backup")
async def create_backup(callback):
    await callback.message.answer("⏳ СОЗДАНИЕ БЭКАПА...")
    backup_name = f"backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
    backup_path = f"{BACKUP_DIR}/{backup_name}"
    import zipfile
    with zipfile.ZipFile(backup_path, 'w') as zipf:
        zipf.write(DB_PATH, 'diamond_bot.db')
        for root, dirs, files in os.walk(MEDIA_DIR):
            for file in files:
                file_path = os.path.join(root, file)
                arcname = os.path.relpath(file_path, BASE_DIR)
                zipf.write(file_path, arcname)
    size = os.path.getsize(backup_path) // (1024*1024)
    await callback.message.answer(f"✅ БЭКАП СОЗДАН!\n📦 {backup_name}\n💾 {size} MB")
    with open(backup_path, 'rb') as f:
        await callback.message.answer_document(document=f, caption=f"📦 {backup_name}")
    await callback.answer()

@dp.callback_query_handler(lambda c: c.data == "list_backups")
async def list_backups(callback):
    if not os.path.exists(BACKUP_DIR):
        await callback.message.answer("📂 НЕТ БЭКАПОВ")
        return
    backups = sorted([f for f in os.listdir(BACKUP_DIR) if f.endswith('.zip')], reverse=True)
    if not backups:
        await callback.message.answer("📂 НЕТ БЭКАПОВ")
        return
    text = "📦 **СПИСОК БЭКАПОВ:**\n\n"
    kb = InlineKeyboardMarkup(row_width=1)
    for b in backups[:10]:
        size = os.path.getsize(f"{BACKUP_DIR}/{b}") // (1024*1024)
        text += f"• {b} ({size} MB)\n"
        kb.add(InlineKeyboardButton(f"📥 {b}", callback_data=f"download_backup_{b}"))
    await callback.message.edit_text(text, reply_markup=kb, parse_mode="Markdown")
    await callback.answer()

@dp.callback_query_handler(lambda c: c.data.startswith("download_backup_"))
async def download_backup(callback):
    backup_name = callback.data.replace("download_backup_", "")
    backup_path = f"{BACKUP_DIR}/{backup_name}"
    if os.path.exists(backup_path):
        with open(backup_path, 'rb') as f:
            await callback.message.answer_document(document=f, caption=f"📦 {backup_name}")
    else:
        await callback.message.answer("❌ ФАЙЛ НЕ НАЙДЕН!")
    await callback.answer()

@dp.callback_query_handler(lambda c: c.data == "restore_backup_menu")
async def restore_backup_menu(callback):
    if not os.path.exists(BACKUP_DIR):
        await callback.message.answer("📂 НЕТ БЭКАПОВ ДЛЯ ВОССТАНОВЛЕНИЯ")
        return
    backups = sorted([f for f in os.listdir(BACKUP_DIR) if f.endswith('.zip')], reverse=True)
    if not backups:
        await callback.message.answer("📂 НЕТ БЭКАПОВ")
        return
    kb = InlineKeyboardMarkup(row_width=1)
    for b in backups[:10]:
        kb.add(InlineKeyboardButton(f"🔄 {b}", callback_data=f"restore_backup_{b}"))
    kb.add(InlineKeyboardButton("🔙 НАЗАД", callback_data="backup_back"))
    await callback.message.edit_text("⚠️ **ВНИМАНИЕ!**\nВОССТАНОВЛЕНИЕ ЗАМЕНИТ ТЕКУЩУЮ БД И МЕДИА.\nВЫБЕРИТЕ БЭКАП:", reply_markup=kb, parse_mode="Markdown")
    await callback.answer()

@dp.callback_query_handler(lambda c: c.data.startswith("restore_backup_"))
async def restore_backup(callback):
    backup_name = callback.data.replace("restore_backup_", "")
    backup_path = f"{BACKUP_DIR}/{backup_name}"
    if not os.path.exists(backup_path):
        await callback.message.answer("❌ БЭКАП НЕ НАЙДЕН!")
        return
    await callback.message.answer("⏳ ВОССТАНОВЛЕНИЕ... БОТ ПЕРЕЗАПУСТИТСЯ.")
    import zipfile
    with zipfile.ZipFile(backup_path, 'r') as zipf:
        zipf.extractall(BASE_DIR)
    await callback.message.answer("✅ БЭКАП ВОССТАНОВЛЕН! ПЕРЕЗАПУСТИТЕ БОТА ВРУЧНУЮ.")
    await callback.answer()

@dp.callback_query_handler(lambda c: c.data == "export_db")
async def export_db(callback):
    if os.path.exists(DB_PATH):
        with open(DB_PATH, 'rb') as f:
            await callback.message.answer_document(document=f, caption="📁 diamond_bot.db")
    else:
        await callback.message.answer("❌ БД НЕ НАЙДЕНА!")
    await callback.answer()

@dp.callback_query_handler(lambda c: c.data == "backup_back")
async def backup_back(callback):
    await backup_menu(callback.message, None)
    await callback.answer()

@dp.callback_query_handler(lambda c: c.data == "back_to_admin")
async def back_to_admin(callback):
    await callback.message.answer("👑 АДМИН ПАНЕЛЬ", reply_markup=admin_kb)
    await callback.answer()

# ==================== СТАТИСТИКА ====================
@dp.message_handler(lambda m: m.text == "📊 Статистика" and (is_admin(m.from_user.id) or is_temp_admin(m.from_user.id)))
async def stats(message, state):
    await state.finish()
    conn = get_db_connection()
    c = conn.cursor()
    users_total = c.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    users_banned = c.execute("SELECT COUNT(*) FROM users WHERE is_banned=1").fetchone()[0]
    users_access = c.execute("SELECT COUNT(*) FROM activated_users").fetchone()[0]
    videos = c.execute("SELECT COUNT(*) FROM content WHERE type='video' AND is_vip=0").fetchone()[0]
    videos_vip = c.execute("SELECT COUNT(*) FROM content WHERE type='video' AND is_vip=1").fetchone()[0]
    photos = c.execute("SELECT COUNT(*) FROM content WHERE type='photo' AND is_vip=0").fetchone()[0]
    photos_vip = c.execute("SELECT COUNT(*) FROM content WHERE type='photo' AND is_vip=1").fetchone()[0]
    products = c.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    product_videos = c.execute("SELECT COUNT(*) FROM product_content").fetchone()[0]
    promos = c.execute("SELECT COUNT(*) FROM promo_codes").fetchone()[0]
    promo_activations = c.execute("SELECT COUNT(*) FROM promo_activations").fetchone()[0]
    mirrors = c.execute("SELECT COUNT(*) FROM mirrors WHERE is_active=1").fetchone()[0]
    pending_payments = c.execute("SELECT COUNT(*) FROM pending_payments WHERE status='pending'").fetchone()[0]
    pending_tasks = c.execute("SELECT COUNT(*) FROM screenshot_tasks WHERE status='pending'").fetchone()[0]
    referrals = c.execute("SELECT COUNT(*) FROM referrals WHERE reward_given=1").fetchone()[0]
    conn.close()
    text = (f"📊 **СТАТИСТИКА**\n\n"
            f"👥 ПОЛЬЗОВАТЕЛИ:\n"
            f"   • ВСЕГО: {users_total}\n"
            f"   • ЗАБАНЕНЫ: {users_banned}\n"
            f"   • АКТИВИРОВАНЫ (18+): {users_access}\n"
            f"   • РЕФЕРАЛОВ: {referrals}\n\n"
            f"🎬 КОНТЕНТ:\n"
            f"   • ВИДЕО: {videos}\n"
            f"   • VIP ВИДЕО: {videos_vip}\n"
            f"   • ФОТО: {photos}\n"
            f"   • VIP ФОТО: {photos_vip}\n\n"
            f"🛒 МАГАЗИН:\n"
            f"   • ТОВАРОВ: {products}\n"
            f"   • ВИДЕО В ТОВАРАХ: {product_videos}\n\n"
            f"🎁 ПРОМОКОДЫ:\n"
            f"   • СОЗДАНО: {promos}\n"
            f"   • АКТИВАЦИЙ: {promo_activations}\n\n"
            f"🪞 ЗЕРКАЛА: {mirrors}\n"
            f"💰 ЗАПРОСОВ НА ОПЛАТУ: {pending_payments}\n"
            f"📸 ЗАДАНИЙ НА ПРОВЕРКЕ: {pending_tasks}")
    await message.answer(text, parse_mode="Markdown")

# ==================== ЗАПУСК ====================
async def main():
    print("🚀 БОТ ЗАПУЩЕН!")
    print(f"👑 ГЛАВНЫЙ АДМИН: {ADMIN_ID}")
    print(f"📢 КАНАЛ: @{REQUIRED_CHANNEL}")
    print(f"📁 БД: {DB_PATH}")
    print(f"💬 ТЕХНИЧЕСКИЙ ЧАТ: {TECH_CHAT_ID}")
    await dp.start_polling()

if __name__ == "__main__":
    asyncio.run(main())