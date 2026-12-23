import hashlib
import hmac
import os
import re
import sqlite3
from datetime import datetime
from pricing import calculate_fee


class ParkingSystem:
    def __init__(self, path):
        self.db = sqlite3.connect(path)
        self.db.execute("PRAGMA foreign_keys = ON")
        self.db.execute("""
            CREATE TABLE IF NOT EXISTS sessions(
                id INTEGER PRIMARY KEY,
                plate TEXT NOT NULL,
                spot TEXT NOT NULL,
                entered TEXT NOT NULL,
                exited TEXT,
                fee INTEGER NOT NULL DEFAULT 0
            )
        """)
        self.db.execute("""
            CREATE TABLE IF NOT EXISTS settings(
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            )
        """)
        self._set_default("hourly_rate", "50")
        self._set_default("daily_cap", "300")
        self.db.commit()

    def _set_default(self, key, value):
        self.db.execute("INSERT OR IGNORE INTO settings(key,value) VALUES(?,?)", (key, value))

    def _setting(self, key, default):
        row = self.db.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
        return row[0] if row else default

    @staticmethod
    def _plate(raw):
        plate = re.sub(r"[^A-Za-z0-9]", "", raw or "").upper()
        if not re.fullmatch(r"[A-Z]{3}[0-9]{4}", plate):
            raise ValueError("車牌格式錯誤，請輸入 ABC-1234 格式。")
        return plate[:3] + "-" + plate[3:]

    def occupied(self):
        rows = self.db.execute(
            "SELECT spot,plate FROM sessions WHERE exited IS NULL").fetchall()
        return dict(rows)

    def enter(self, raw):
        plate = self._plate(raw)
        if self.db.execute(
            "SELECT 1 FROM sessions WHERE plate=? AND exited IS NULL", (plate,)
        ).fetchone():
            raise ValueError("此車輛已在場內。")
        used = set(self.occupied())
        spot = next((f"{i:03d}" for i in range(1, 11) if f"{i:03d}" not in used), None)
        if not spot:
            raise ValueError("目前沒有空車位。")
        now = datetime.now().astimezone().isoformat(timespec="seconds")
        try:
            self.db.execute("BEGIN IMMEDIATE")
            # Recheck after acquiring the write lock.
            used = {r[0] for r in self.db.execute(
                "SELECT spot FROM sessions WHERE exited IS NULL").fetchall()}
            spot = next((f"{i:03d}" for i in range(1, 11) if f"{i:03d}" not in used), None)
            if not spot:
                raise ValueError("目前沒有空車位。")
            if self.db.execute(
                "SELECT 1 FROM sessions WHERE plate=? AND exited IS NULL", (plate,)
            ).fetchone():
                raise ValueError("此車輛已在場內。")
            self.db.execute(
                "INSERT INTO sessions(plate,spot,entered) VALUES(?,?,?)",
                (plate, spot, now))
            self.db.commit()
            return spot
        except Exception:
            self.db.rollback()
            raise

    def get_pricing(self):
        return (int(self._setting("hourly_rate", "50")),
                int(self._setting("daily_cap", "300")))

    def set_pricing(self, hourly_rate, daily_cap):
        if not isinstance(hourly_rate, int) or not isinstance(daily_cap, int):
            raise ValueError("收費設定必須是整數。")
        if not 1 <= hourly_rate <= 10000:
            raise ValueError("每小時費用必須介於 NT$1 至 NT$10,000。")
        if not hourly_rate <= daily_cap <= 1000000:
            raise ValueError("每日上限必須大於或等於每小時費用，且不可超過 NT$1,000,000。")
        self.db.execute(
            "INSERT INTO settings(key,value) VALUES('hourly_rate',?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (str(hourly_rate),))
        self.db.execute(
            "INSERT INTO settings(key,value) VALUES('daily_cap',?) "
            "ON CONFLICT(key) DO UPDATE SET value=excluded.value", (str(daily_cap),))
        self.db.commit()

    def quote_exit(self, raw):
        plate = self._plate(raw)
        row = self.db.execute(
            "SELECT entered FROM sessions WHERE plate=? AND exited IS NULL", (plate,)
        ).fetchone()
        if not row:
            raise ValueError("找不到此車輛的入場紀錄。")
        rate, cap = self.get_pricing()
        fee, hours = calculate_fee(datetime.fromisoformat(row[0]),
                                   datetime.now().astimezone(), rate, cap)
        return {"fee": fee, "hours": hours}

    def complete_exit(self, raw, fee):
        plate = self._plate(raw)
        now = datetime.now().astimezone().isoformat(timespec="seconds")
        try:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute(
                "SELECT entered FROM sessions WHERE plate=? AND exited IS NULL", (plate,)
            ).fetchone()
            if not row:
                raise ValueError("找不到尚未離場的車輛。")
            rate, cap = self.get_pricing()
            actual_fee, _ = calculate_fee(datetime.fromisoformat(row[0]),
                                          datetime.now().astimezone(), rate, cap)
            if int(fee) != actual_fee:
                raise ValueError("費用已更新，請重新計算後再確認。")
            self.db.execute(
                "UPDATE sessions SET exited=?,fee=? WHERE plate=? AND exited IS NULL",
                (now, actual_fee, plate))
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

    def history(self):
        return self.db.execute("""
            SELECT plate,spot,entered,COALESCE(exited,'停車中'),fee
            FROM sessions ORDER BY id DESC LIMIT 200
        """).fetchall()

    def history_export(self):
        return self.db.execute("""
            SELECT plate,spot,entered,COALESCE(exited,'停車中'),fee
            FROM sessions ORDER BY id DESC
        """).fetchall()

    def today_revenue(self):
        day = datetime.now().astimezone().date().isoformat()
        return self.db.execute(
            "SELECT COALESCE(SUM(fee),0) FROM sessions WHERE exited LIKE ?",
            (day + "%",)).fetchone()[0]

    def admin_configured(self):
        return self.db.execute(
            "SELECT 1 FROM settings WHERE key='admin_hash'").fetchone() is not None

    @staticmethod
    def _hash_password(password, salt):
        return hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"),
                                   salt, 310000)

    def set_admin_password(self, password, confirmation):
        if not isinstance(password, str) or len(password) < 8:
            raise ValueError("管理員密碼至少需要 8 個字元。")
        if password != confirmation:
            raise ValueError("兩次輸入的密碼不一致。")
        salt = os.urandom(16)
        digest = self._hash_password(password, salt).hex()
        values = {"admin_salt": salt.hex(), "admin_hash": digest}
        try:
            self.db.execute("BEGIN IMMEDIATE")
            for key, value in values.items():
                self.db.execute(
                    "INSERT INTO settings(key,value) VALUES(?,?) "
                    "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    (key, value))
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

    def verify_admin(self, password):
        salt_hex = self._setting("admin_salt", "")
        digest = self._setting("admin_hash", "")
        if not salt_hex or not digest:
            return False
        try:
            expected = bytes.fromhex(digest)
            actual = self._hash_password(password or "", bytes.fromhex(salt_hex))
            return hmac.compare_digest(actual, expected)
        except (ValueError, TypeError):
            return False

    def clear_completed_history(self):
        cur = self.db.execute("DELETE FROM sessions WHERE exited IS NOT NULL")
        self.db.commit()
        return cur.rowcount

    def close(self):
        self.db.close()
