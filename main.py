from pathlib import Path
import csv
import tkinter as tk
from tkinter import ttk, messagebox, simpledialog, filedialog
from parking import ParkingSystem
from pricing import calculate_fee

BASE = Path(__file__).resolve().parent
system = ParkingSystem(BASE / "parking.db")


class App:
    def __init__(self, root):
        self.root = root
        self.system = system
        self.admin_logged_in = False
        self.root.title("智慧停車場｜Smart Parking")
        self.root.geometry("980x680")
        self.root.minsize(820, 560)

        self.tabs = ttk.Notebook(root)
        self.tabs.pack(fill="both", expand=True, padx=12, pady=12)

        self.overview = ttk.Frame(self.tabs, padding=12)
        self.entry = ttk.Frame(self.tabs, padding=12)
        self.history = ttk.Frame(self.tabs, padding=12)
        self.revenue = ttk.Frame(self.tabs, padding=12)
        self.admin = ttk.Frame(self.tabs, padding=12)

        for frame, name in [
            (self.overview, "車位總覽"),
            (self.entry, "車輛進出場"),
            (self.history, "停車紀錄"),
            (self.revenue, "營收統計"),
            (self.admin, "管理員"),
        ]:
            self.tabs.add(frame, text=name)

        self.build_overview()
        self.build_entry()
        self.build_history()
        self.build_revenue()
        self.build_admin()
        self.refresh_all()
        self.refresh_admin()
        self.root.protocol("WM_DELETE_WINDOW", self.close)

    def build_overview(self):
        ttk.Label(self.overview, text="智慧停車場｜車位總覽",
                  font=("Arial", 20, "bold")).pack(anchor="w", pady=(0, 12))
        self.spot_box = ttk.Frame(self.overview)
        self.spot_box.pack(fill="both", expand=True)
        ttk.Button(self.overview, text="重新整理",
                   command=self.refresh_all).pack(anchor="e", pady=8)

    def build_entry(self):
        ttk.Label(self.entry, text="車輛進出場",
                  font=("Arial", 20, "bold")).pack(anchor="w", pady=(0, 18))
        form = ttk.Frame(self.entry)
        form.pack(anchor="w", pady=8)
        ttk.Label(form, text="車牌號碼（例：ABC-1234）").grid(
            row=0, column=0, sticky="w", padx=4, pady=6)
        self.plate = tk.StringVar()
        ttk.Entry(form, textvariable=self.plate, width=24).grid(
            row=0, column=1, padx=8)
        ttk.Button(form, text="車輛入場", command=self.enter).grid(
            row=0, column=2, padx=6)
        ttk.Button(form, text="車輛出場／計費", command=self.exit).grid(
            row=0, column=3, padx=6)
        ttk.Label(self.entry, text="系統會自動分配距離入口最近的空車位。").pack(
            anchor="w", pady=16)

    def build_history(self):
        ttk.Label(self.history, text="停車紀錄",
                  font=("Arial", 20, "bold")).pack(anchor="w", pady=(0, 12))
        cols = ("plate", "spot", "entered", "exited", "fee")
        self.hist = ttk.Treeview(self.history, columns=cols, show="headings", height=16)
        for c, title, width in [
            ("plate", "車牌", 120), ("spot", "車位", 75),
            ("entered", "入場時間", 190), ("exited", "離場時間", 190),
            ("fee", "費用 NT$", 90)
        ]:
            self.hist.heading(c, text=title)
            self.hist.column(c, width=width, anchor="center")
        self.hist.pack(fill="both", expand=True)
        ttk.Button(self.history, text="重新整理",
                   command=self.refresh_history).pack(anchor="e", pady=8)

    def build_revenue(self):
        ttk.Label(self.revenue, text="營收統計",
                  font=("Arial", 20, "bold")).pack(anchor="w", pady=(0, 12))
        self.rev_label = ttk.Label(self.revenue, text="", font=("Arial", 15))
        self.rev_label.pack(anchor="w", pady=10)
        ttk.Button(self.revenue, text="更新統計",
                   command=self.refresh_revenue).pack(anchor="w")

    def build_admin(self):
        ttk.Label(self.admin, text="管理員控制台",
                  font=("Arial", 20, "bold")).pack(anchor="w", pady=(0, 12))

        self.admin_status = ttk.Label(self.admin, text="")
        self.admin_status.pack(anchor="w", pady=(0, 10))

        auth = ttk.LabelFrame(self.admin, text="帳號安全", padding=10)
        auth.pack(fill="x", pady=6)
        self.setup_btn = ttk.Button(auth, text="首次設定管理員密碼",
                                    command=self.setup_admin)
        self.setup_btn.grid(row=0, column=0, padx=5, pady=5, sticky="w")
        self.login_btn = ttk.Button(auth, text="管理員登入",
                                    command=self.login_admin)
        self.login_btn.grid(row=0, column=1, padx=5, pady=5, sticky="w")
        self.logout_btn = ttk.Button(auth, text="登出",
                                     command=self.logout_admin)
        self.logout_btn.grid(row=0, column=2, padx=5, pady=5, sticky="w")
        self.change_btn = ttk.Button(auth, text="修改密碼",
                                     command=self.change_password)
        self.change_btn.grid(row=0, column=3, padx=5, pady=5, sticky="w")

        settings = ttk.LabelFrame(self.admin, text="停車收費設定（需管理員登入）", padding=10)
        settings.pack(fill="x", pady=6)
        ttk.Label(settings, text="每小時費用 NT$").grid(row=0, column=0, padx=5, pady=5)
        self.rate_var = tk.StringVar()
        ttk.Entry(settings, textvariable=self.rate_var, width=10).grid(row=0, column=1, padx=5)
        ttk.Label(settings, text="每日最高 NT$").grid(row=0, column=2, padx=5, pady=5)
        self.cap_var = tk.StringVar()
        ttk.Entry(settings, textvariable=self.cap_var, width=10).grid(row=0, column=3, padx=5)
        ttk.Button(settings, text="儲存收費設定",
                   command=self.save_pricing).grid(row=0, column=4, padx=8)

        actions = ttk.LabelFrame(self.admin, text="系統管理（需管理員登入）", padding=10)
        actions.pack(fill="x", pady=6)
        ttk.Button(actions, text="匯出停車紀錄 CSV",
                   command=self.export_csv).grid(row=0, column=0, padx=5, pady=5)
        ttk.Button(actions, text="清除已完成的停車紀錄",
                   command=self.clear_history).grid(row=0, column=1, padx=5, pady=5)

        ttk.Label(self.admin,
                  text="說明：管理員密碼以 PBKDF2-SHA256 雜湊及隨機 salt 保存；不會以明文寫入資料庫。",
                  wraplength=850).pack(anchor="w", pady=10)

    def setup_admin(self):
        if self.system.admin_configured():
            messagebox.showinfo("提示", "管理員密碼已設定，請使用登入功能。")
            return
        password = simpledialog.askstring("首次設定", "請設定管理員密碼（至少 8 個字元）：",
                                          show="*", parent=self.root)
        if password is None:
            return
        confirm = simpledialog.askstring("確認密碼", "請再次輸入管理員密碼：",
                                         show="*", parent=self.root)
        if confirm is None:
            return
        try:
            self.system.set_admin_password(password, confirm)
            messagebox.showinfo("完成", "管理員密碼已設定。請登入以使用管理功能。")
            self.refresh_admin()
        except ValueError as exc:
            messagebox.showerror("設定失敗", str(exc))

    def login_admin(self):
        if not self.system.admin_configured():
            messagebox.showwarning("尚未設定", "請先設定管理員密碼。")
            return
        password = simpledialog.askstring("管理員登入", "請輸入管理員密碼：",
                                          show="*", parent=self.root)
        if password is None:
            return
        if self.system.verify_admin(password):
            self.admin_logged_in = True
            messagebox.showinfo("登入成功", "管理員登入成功。")
            self.refresh_admin()
        else:
            messagebox.showerror("登入失敗", "密碼錯誤，請再試一次。")

    def logout_admin(self):
        self.admin_logged_in = False
        self.refresh_admin()
        messagebox.showinfo("已登出", "管理員已登出。")

    def change_password(self):
        if not self.require_admin():
            return
        old = simpledialog.askstring("修改密碼", "請輸入目前密碼：",
                                     show="*", parent=self.root)
        if old is None:
            return
        if not self.system.verify_admin(old):
            messagebox.showerror("錯誤", "目前密碼不正確。")
            return
        new = simpledialog.askstring("修改密碼", "請輸入新密碼（至少 8 個字元）：",
                                     show="*", parent=self.root)
        if new is None:
            return
        confirm = simpledialog.askstring("確認新密碼", "請再次輸入新密碼：",
                                         show="*", parent=self.root)
        if confirm is None:
            return
        try:
            self.system.set_admin_password(new, confirm)
            messagebox.showinfo("完成", "管理員密碼已更新。")
        except ValueError as exc:
            messagebox.showerror("修改失敗", str(exc))

    def require_admin(self):
        if not self.admin_logged_in:
            messagebox.showwarning("權限不足", "請先登入管理員帳號。")
            return False
        return True

    def save_pricing(self):
        if not self.require_admin():
            return
        try:
            rate = int(self.rate_var.get())
            cap = int(self.cap_var.get())
            self.system.set_pricing(rate, cap)
            messagebox.showinfo("完成", "收費設定已儲存。")
            self.refresh_admin()
        except (ValueError, TypeError) as exc:
            messagebox.showerror("設定錯誤", str(exc))

    def export_csv(self):
        if not self.require_admin():
            return
        path = filedialog.asksaveasfilename(
            parent=self.root, title="匯出停車紀錄",
            defaultextension=".csv", filetypes=[("CSV 檔案", "*.csv")],
            initialfile="parking_history.csv")
        if not path:
            return
        rows = self.system.history_export()
        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.writer(f)
                writer.writerow(["車牌", "車位", "入場時間", "離場時間", "費用 NT$"])
                writer.writerows(rows)
            messagebox.showinfo("匯出完成", f"已匯出 {len(rows)} 筆紀錄。")
        except OSError as exc:
            messagebox.showerror("匯出失敗", str(exc))

    def clear_history(self):
        if not self.require_admin():
            return
        if not messagebox.askyesno("再次確認", "確定清除所有已完成的停車紀錄？\n目前仍在場內的車輛不會被刪除。"):
            return
        password = simpledialog.askstring("安全驗證", "請再次輸入管理員密碼：",
                                          show="*", parent=self.root)
        if password is None:
            return
        if not self.system.verify_admin(password):
            messagebox.showerror("驗證失敗", "管理員密碼錯誤，未清除任何資料。")
            return
        count = self.system.clear_completed_history()
        self.refresh_all()
        messagebox.showinfo("完成", f"已清除 {count} 筆已完成紀錄。")

    def refresh_admin(self):
        configured = self.system.admin_configured()
        status = "已登入" if self.admin_logged_in else "尚未登入"
        self.admin_status.config(text=f"管理員狀態：{status}｜密碼狀態：{'已設定' if configured else '尚未設定'}")
        self.setup_btn.config(state=("disabled" if configured else "normal"))
        self.login_btn.config(state=("disabled" if self.admin_logged_in else "normal"))
        self.logout_btn.config(state=("normal" if self.admin_logged_in else "disabled"))
        self.change_btn.config(state=("normal" if self.admin_logged_in else "disabled"))
        rate, cap = self.system.get_pricing()
        self.rate_var.set(str(rate))
        self.cap_var.set(str(cap))

    def enter(self):
        raw = self.plate.get()
        try:
            spot = self.system.enter(raw)
            messagebox.showinfo("入場成功", f"車輛 {raw.strip().upper()} 已分配至 {spot} 號車位。")
            self.plate.set("")
            self.refresh_all()
        except ValueError as exc:
            messagebox.showerror("無法入場", str(exc))

    def exit(self):
        raw = self.plate.get()
        try:
            quote = self.system.quote_exit(raw)
            ok = messagebox.askyesno(
                "確認離場",
                f"車牌：{raw.strip().upper()}\n停車時間：約 {quote['hours']} 小時\n"
                f"應付金額：NT${quote['fee']}\n\n確認完成離場？")
            if ok:
                # Recalculate at commit time so a stale quote cannot undercharge.
                final_quote = self.system.quote_exit(raw)
                self.system.complete_exit(raw, final_quote["fee"])
                messagebox.showinfo("完成", f"已完成離場，收費 NT${final_quote['fee']}。")
                self.plate.set("")
                self.refresh_all()
        except ValueError as exc:
            messagebox.showerror("無法離場", str(exc))

    def refresh_all(self):
        for widget in self.spot_box.winfo_children():
            widget.destroy()
        occupied = self.system.occupied()
        for i in range(1, 11):
            code = f"{i:03d}"
            plate = occupied.get(code)
            card = ttk.LabelFrame(self.spot_box, text=f"車位 {code}", padding=12)
            card.grid(row=(i - 1) // 5, column=(i - 1) % 5,
                      sticky="nsew", padx=6, pady=6)
            ttk.Label(card, text=("使用中：" + plate) if plate else "空位",
                      foreground=("#b22222" if plate else "#16803c")).pack()
        for col in range(5):
            self.spot_box.columnconfigure(col, weight=1)
        for row in range(2):
            self.spot_box.rowconfigure(row, weight=1)
        self.refresh_history()
        self.refresh_revenue()

    def refresh_history(self):
        for item in self.hist.get_children():
            self.hist.delete(item)
        for row in self.system.history():
            self.hist.insert("", "end", values=row)

    def refresh_revenue(self):
        self.rev_label.config(
            text=f"今日營收：NT${self.system.today_revenue()}\n目前停車中：{len(self.system.occupied())} 輛")

    def close(self):
        self.system.close()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    App(root)
    root.mainloop()
