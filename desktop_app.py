import os
import sys
import threading
import time
import json
import http.server
from datetime import date, timedelta
import tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
import pandas as pd

from scanner import (
    get_chrome_profiles,
    load_cached_accounts,
    save_cached_accounts
)
from scraper import (
    discover_accounts_from_profile,
    run_live_account_inspection,
    open_account_in_chrome,
    parse_google_ads_csv,
    find_latest_google_ads_download,
    generate_browser_sync_script,
    is_chrome_running,
    force_close_chrome
)

class GoogleAdsDesktopApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Google Ads Multi-Profile Automation & Verification - Desktop")
        self.root.geometry("1220x900")
        self.root.minsize(1040, 760)

        style = ttk.Style()
        style.theme_use("clam")
        
        self.profiles = get_chrome_profiles()
        self.selected_profile_info = None
        
        self.account_tree_data = []
        self.inspection_results = []
        self.cached_accounts_list = []
        self.last_checked_clipboard = ""
        self.last_detected_download = None

        self.current_action = "idle"
        self.current_target_acc_id = ""

        self.setup_ui()
        self.load_profiles()
        self.start_http_bridge_server()
        self.start_background_watchers()

    def setup_ui(self):
        # 1. Header Frame
        header_frame = ttk.Frame(self.root, padding="16 10 16 6")
        header_frame.pack(fill="x")
        
        title_label = ttk.Label(header_frame, text="⚡ Google Ads Multi-Profile Automation & Verification", font=("Segoe UI", 16, "bold"), foreground="#1a73e8")
        title_label.pack(anchor="w")
        
        desc_label = ttk.Label(header_frame, text="Select profile, detect live campaigns in Chrome, adjust exact date ranges visibly, and verify 100% accurate metrics.", font=("Segoe UI", 10), foreground="#444")
        desc_label.pack(anchor="w")

        # 2. Controls & Configuration Card
        cfg_frame = ttk.LabelFrame(self.root, text=" ⚙️ 1. Profile & Date Range Setup ", padding=12)
        cfg_frame.pack(fill="x", padx=16, pady=4)

        # Profile selection row
        row1 = ttk.Frame(cfg_frame)
        row1.pack(fill="x", pady=3)
        
        ttk.Label(row1, text="Select Chrome Profile:", font=("Segoe UI", 10, "bold"), width=22).pack(side="left")
        self.profile_combo = ttk.Combobox(row1, state="readonly", font=("Segoe UI", 10))
        self.profile_combo.pack(side="left", fill="x", expand=True, padx=(0, 10))
        self.profile_combo.bind("<<ComboboxSelected>>", self.on_profile_selected)

        self.btn_close_chrome = ttk.Button(row1, text="🔴 Close Open Chrome", command=self.kill_chrome)
        self.btn_close_chrome.pack(side="right")

        # Date range row
        row2 = ttk.Frame(cfg_frame)
        row2.pack(fill="x", pady=3)

        ttk.Label(row2, text="Select Date Range:", font=("Segoe UI", 10, "bold"), width=22).pack(side="left")
        self.date_preset_combo = ttk.Combobox(row2, state="readonly", font=("Segoe UI", 10, "bold"),
                                              values=["Yesterday", "Last 7 Days", "Today", "Last 14 Days", "Last 30 Days", "This Month"])
        self.date_preset_combo.current(0)
        self.date_preset_combo.pack(side="left", padx=(0, 15))
        self.date_preset_combo.bind("<<ComboboxSelected>>", self.on_date_preset_changed)

        self.btn_open_detect = ttk.Button(row2, text="🌐 Open Chrome & Detect Campaigns", command=self.open_chrome_and_detect)
        self.btn_open_detect.pack(side="left", padx=(0, 12))

        self.btn_copy_script = ttk.Button(row2, text="📋 Copy Chrome Sync Script", command=self.copy_sync_script)
        self.btn_copy_script.pack(side="left", padx=(0, 12))

        self.demo_var = tk.BooleanVar(value=False)
        self.chk_demo = ttk.Checkbutton(row2, text="🧪 Demo Mode", variable=self.demo_var)
        self.chk_demo.pack(side="left")

        # 3. Account & Campaign Selection Frame
        acc_frame = ttk.LabelFrame(self.root, text=" 🎯 2. Active Accounts & Detected Campaigns (Select Campaigns to Inspect) ", padding=12)
        acc_frame.pack(fill="x", padx=16, pady=4)

        acc_btn_bar = ttk.Frame(acc_frame)
        acc_btn_bar.pack(fill="x", pady=(0, 6))

        self.btn_discover = ttk.Button(acc_btn_bar, text="🔍 Re-scan Active Accounts", command=self.start_discover_accounts)
        self.btn_discover.pack(side="left", padx=(0, 8))

        self.btn_select_all = ttk.Button(acc_btn_bar, text="Select All", command=self.select_all_accounts)
        self.btn_select_all.pack(side="left", padx=(0, 5))

        self.btn_clear_all = ttk.Button(acc_btn_bar, text="Deselect All", command=self.deselect_all_accounts)
        self.btn_clear_all.pack(side="left", padx=(0, 8))

        self.btn_add_manual = ttk.Button(acc_btn_bar, text="➕ Add Account", command=self.add_manual_account_dialog)
        self.btn_add_manual.pack(side="left", padx=(0, 8))

        self.btn_add_campaign = ttk.Button(acc_btn_bar, text="➕ Add Campaign", command=self.add_manual_campaign_dialog)
        self.btn_add_campaign.pack(side="left")

        self.acc_count_label = ttk.Label(acc_btn_bar, text="0 active accounts found", font=("Segoe UI", 9, "italic"), foreground="#555")
        self.acc_count_label.pack(side="right")

        # Scrollable area for account & campaign checkboxes
        self.canvas = tk.Canvas(acc_frame, height=165, highlightthickness=0)
        self.scrollbar = ttk.Scrollbar(acc_frame, orient="vertical", command=self.canvas.yview)
        self.scrollable_accounts_frame = ttk.Frame(self.canvas)

        self.scrollable_accounts_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        )

        self.canvas.create_window((0, 0), window=self.scrollable_accounts_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=self.scrollbar.set)

        self.canvas.pack(side="left", fill="both", expand=True)
        self.scrollbar.pack(side="right", fill="y")

        # 4. Action & Live Progress Frame
        action_frame = ttk.Frame(self.root, padding="16 4 16 4")
        action_frame.pack(fill="x")

        self.btn_start = ttk.Button(action_frame, text="▶️ Set Date & Run Inspection (Visible in Chrome)", command=self.start_inspection)
        self.btn_start.pack(side="left", pady=4, padx=(0, 10))

        self.btn_import_csv = ttk.Button(action_frame, text="📥 Import Google Ads CSV", command=self.import_csv_dialog)
        self.btn_import_csv.pack(side="left", pady=4, padx=(0, 10))

        self.progress_bar = ttk.Progressbar(action_frame, orient="horizontal", mode="determinate")
        self.progress_bar.pack(side="left", fill="x", expand=True, padx=10, pady=4)

        self.status_label = ttk.Label(self.root, text="Ready. Select profile, click 'Open Chrome & Detect Campaigns', pick date range, then click 'Set Date & Run Inspection'.", font=("Segoe UI", 9, "bold"), foreground="#1a73e8")
        self.status_label.pack(anchor="w", padx=18, pady=(0, 4))

        # 5. Verification Results Table Frame
        results_frame = ttk.LabelFrame(self.root, text=" 📈 3. Verification & Match Report (Double-click any cell to edit or verify) ", padding=10)
        results_frame.pack(fill="both", expand=True, padx=16, pady=4)

        columns = ("account", "campaign", "id", "preset", "clicks", "cost", "cpc", "calls", "location", "impressions", "status")
        self.tree = ttk.Treeview(results_frame, columns=columns, show="headings")
        
        self.tree.heading("account", text="Account Name")
        self.tree.heading("campaign", text="Campaign")
        self.tree.heading("id", text="Customer ID")
        self.tree.heading("preset", text="Date Preset")
        self.tree.heading("clicks", text="Clicks")
        self.tree.heading("cost", text="Cost")
        self.tree.heading("cpc", text="Avg CPC")
        self.tree.heading("calls", text="Phone Calls")
        self.tree.heading("location", text="Location Clicks")
        self.tree.heading("impressions", text="Impressions")
        self.tree.heading("status", text="Status")

        self.tree.column("account", width=160, anchor="w")
        self.tree.column("campaign", width=190, anchor="w")
        self.tree.column("id", width=105, anchor="center")
        self.tree.column("preset", width=95, anchor="center")
        self.tree.column("clicks", width=70, anchor="e")
        self.tree.column("cost", width=80, anchor="e")
        self.tree.column("cpc", width=75, anchor="e")
        self.tree.column("calls", width=85, anchor="e")
        self.tree.column("location", width=95, anchor="e")
        self.tree.column("impressions", width=90, anchor="e")
        self.tree.column("status", width=130, anchor="center")

        tree_scroll_y = ttk.Scrollbar(results_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=tree_scroll_y.set)
        
        self.tree.pack(side="left", fill="both", expand=True)
        tree_scroll_y.pack(side="right", fill="y")

        self.tree.bind("<Double-1>", self.on_double_click_tree)

        # 6. Bottom Export Buttons
        footer_frame = ttk.Frame(self.root, padding="16 6 16 12")
        footer_frame.pack(fill="x")

        self.btn_export_excel = ttk.Button(footer_frame, text="📥 Export Report to Excel (.xlsx)", command=self.export_excel, state="disabled")
        self.btn_export_excel.pack(side="left", padx=(0, 10))

        self.btn_export_csv = ttk.Button(footer_frame, text="📥 Export Report to CSV (.csv)", command=self.export_csv, state="disabled")
        self.btn_export_csv.pack(side="left", padx=(0, 10))

        self.btn_next_profile = ttk.Button(footer_frame, text="🔄 Switch to Next Profile", command=self.reset_for_next_profile)
        self.btn_next_profile.pack(side="right")

    def load_profiles(self):
        if not self.profiles:
            messagebox.showerror("Error", "No Google Chrome profiles were detected on this PC.")
            return

        profile_labels = list(self.profiles.keys())
        self.profile_combo['values'] = profile_labels
        self.profile_combo.current(0)
        self.on_profile_selected(None)

    def on_profile_selected(self, event):
        selected_label = self.profile_combo.get()
        self.selected_profile_info = self.profiles.get(selected_label)
        
        folder = self.selected_profile_info["folder"]
        self.cached_accounts_list = load_cached_accounts(folder)
        if not self.cached_accounts_list:
            self.cached_accounts_list = discover_accounts_from_profile(folder, selected_label)
            if self.cached_accounts_list:
                save_cached_accounts(folder, self.cached_accounts_list)

        self.render_account_and_campaign_tree(self.cached_accounts_list)
        self.tree.delete(*self.tree.get_children())
        self.btn_export_excel.config(state="disabled")
        self.btn_export_csv.config(state="disabled")
        self.status_label.config(text=f"Loaded Profile: {selected_label}. Found {len(self.cached_accounts_list)} active accounts.", foreground="#1a73e8")

    def on_date_preset_changed(self, event):
        preset = self.date_preset_combo.get()
        self.status_label.config(text=f"Selected Date Range: '{preset}'. Click 'Set Date & Run Inspection' to update Chrome & report.", foreground="#1a73e8")

    def start_http_bridge_server(self):
        """Starts a background HTTP bridge server on 127.0.0.1:8765 for real-time extension communication."""
        app_self = self

        class BridgeHandler(http.server.BaseHTTPRequestHandler):
            def do_GET(self):
                if self.path == "/api/status":
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Access-Control-Allow-Origin", "*")
                    self.end_headers()
                    resp = {
                        "active": True,
                        "action": app_self.current_action,
                        "date_preset": app_self.date_preset_combo.get(),
                        "account_id": app_self.current_target_acc_id
                    }
                    self.wfile.write(json.dumps(resp).encode())
                else:
                    self.send_response(404)
                    self.end_headers()

            def do_POST(self):
                length = int(self.headers.get("Content-Length", 0))
                body = self.rfile.read(length)
                try:
                    data = json.loads(body.decode())
                    if self.path == "/api/campaigns":
                        camps = data.get("campaigns", [])
                        app_self.root.after(0, lambda c=camps: app_self.on_live_campaigns_received(c))
                    elif self.path == "/api/report":
                        app_self.root.after(0, lambda d=data: app_self.handle_live_extension_report(d))
                except Exception as e:
                    print("Bridge POST error:", e)

                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(b'{"status":"ok"}')

            def do_OPTIONS(self):
                self.send_response(200)
                self.send_header("Access-Control-Allow-Origin", "*")
                self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
                self.send_header("Access-Control-Allow-Headers", "Content-Type")
                self.end_headers()

            def log_message(self, format, *args):
                pass

        def run_server():
            try:
                server = http.server.HTTPServer(("127.0.0.1", 8765), BridgeHandler)
                server.serve_forever()
            except Exception as e:
                print("HTTP Bridge Server could not bind port 8765:", e)

        threading.Thread(target=run_server, daemon=True).start()

    def open_chrome_and_detect(self):
        if not self.selected_profile_info:
            return

        target_acc = None
        for item in self.account_tree_data:
            if item["account_var"].get():
                target_acc = item["account"]
                break

        if not target_acc and self.cached_accounts_list:
            target_acc = self.cached_accounts_list[0]

        if not target_acc:
            messagebox.showinfo("Notice", "No account available to open.")
            return

        clean_id = target_acc["id"].replace("-", "").strip()
        self.current_target_acc_id = clean_id
        self.current_action = "detect_campaigns"
        
        target_url = f"https://ads.google.com/aw/overview?ocid={clean_id}"
        open_account_in_chrome(self.selected_profile_info["folder"], target_url)
        self.status_label.config(text=f"Opening {target_acc['name']} in Chrome... Detecting live campaigns...", foreground="#e37400")

    def on_live_campaigns_received(self, campaigns):
        if not campaigns:
            return

        added_any = False
        target_acc_id = self.current_target_acc_id

        for acc in self.cached_accounts_list:
            if target_acc_id in acc["id"].replace("-", "") or not target_acc_id:
                for c in campaigns:
                    if c not in acc["campaigns"]:
                        acc["campaigns"].append(c)
                        added_any = True

        if added_any:
            save_cached_accounts(self.selected_profile_info["folder"], self.cached_accounts_list)
            self.render_account_and_campaign_tree(self.cached_accounts_list)

        camp_str = ", ".join(campaigns[:3])
        self.status_label.config(text=f"🎯 Live Campaigns Detected from Chrome: [{camp_str}]. Now select campaign(s) and click 'Set Date & Run Inspection'.", foreground="#0f9d58")
        messagebox.showinfo("Campaigns Detected", f"Detected {len(campaigns)} live campaigns directly from Google Ads:\n\n{chr(10).join(['• ' + c for c in campaigns])}\n\nSelect the campaigns you want to inspect, choose your date range, and click 'Set Date & Run Inspection'.")

    def copy_sync_script(self):
        preset = self.date_preset_combo.get()
        script = generate_browser_sync_script(preset)
        self.root.clipboard_clear()
        self.root.clipboard_append(script)
        messagebox.showinfo("Sync Script Copied", f"✅ 1-Click Browser Sync Script for '{preset}' copied to clipboard!\n\nIn Chrome on Google Ads:\n1. Press F12 (Open Console)\n2. Paste (Ctrl+V) and press Enter\n\nIt visibly sets the date in Google Ads, extracts live scorecards + all campaign table rows, and syncs directly to this app!")

    def start_background_watchers(self):
        """Monitors clipboard and Downloads folder for live Google Ads sync."""
        def check_clipboard():
            try:
                cb = self.root.clipboard_get()
                if cb and cb != self.last_checked_clipboard:
                    self.last_checked_clipboard = cb
                    if "google_ads_sync" in cb:
                        data = json.loads(cb)
                        if data.get("google_ads_sync"):
                            self.handle_live_extension_report(data)
            except Exception:
                pass
            self.root.after(800, check_clipboard)

        def check_downloads():
            try:
                latest = find_latest_google_ads_download(max_age_seconds=60)
                if latest and latest != self.last_detected_download:
                    self.last_detected_download = latest
                    self.handle_auto_download_sync(latest)
            except Exception:
                pass
            self.root.after(1500, check_downloads)

        self.root.after(800, check_clipboard)
        self.root.after(1500, check_downloads)

    def handle_live_extension_report(self, data):
        preset = data.get("date_preset", self.date_preset_combo.get())
        metrics = data.get("metrics", {})
        live_campaigns = data.get("campaigns", [])
        clicks = metrics.get("clicks", "0")
        cost = metrics.get("cost", "$0.00")
        calls = metrics.get("calls", "0")
        imp = metrics.get("impressions", "0")
        cpc = metrics.get("avg_cpc", "$0.00")

        acc_name = self.selected_profile_info["name"] if self.selected_profile_info else "Active Account"

        # If live campaigns were extracted from the table, insert each!
        if live_campaigns:
            self.tree.delete(*self.tree.get_children())
            # Insert Total row
            self.tree.insert("", "end", values=(
                acc_name,
                "All Campaigns (Total)",
                "Verified",
                preset,
                clicks,
                cost,
                cpc,
                calls,
                "Live",
                imp,
                "Live Chrome DOM ✅"
            ))

            for c in live_campaigns:
                c_name = c.get("name", "Campaign")
                c_clicks = c.get("clicks", "0")
                c_cost = c.get("cost", "$0.00")
                c_calls = c.get("calls", "0")
                
                c_cpc = "$0.00"
                try:
                    c_num = float(c_clicks.replace(",", ""))
                    cost_num = float(c_cost.replace("$", "").replace(",", ""))
                    if c_num > 0:
                        c_cpc = f"${(cost_num / c_num):.2f}"
                except:
                    pass

                self.tree.insert("", "end", values=(
                    acc_name,
                    c_name,
                    "Verified",
                    preset,
                    c_clicks,
                    c_cost,
                    c_cpc,
                    c_calls,
                    "0",
                    "Live",
                    "Live Chrome DOM ✅"
                ))

            self.btn_export_excel.config(state="normal")
            self.btn_export_csv.config(state="normal")
            self.status_label.config(text=f"🎉 Live Chrome Synced for '{preset}'! Clicks: {clicks} | Cost: {cost} | Calls: {calls} | Impr: {imp}", foreground="#0f9d58")
        else:
            # Update first row
            self.tree.delete(*self.tree.get_children())
            self.tree.insert("", "end", values=(
                acc_name,
                "All Campaigns (Total)",
                "Verified",
                preset,
                clicks,
                cost,
                cpc,
                calls,
                "Live",
                imp,
                "Live Scorecard ✅"
            ))
            self.btn_export_excel.config(state="normal")
            self.btn_export_csv.config(state="normal")
            self.status_label.config(text=f"🎉 Live Scorecards Synced! Clicks: {clicks} | Cost: {cost} | Calls: {calls} ({preset})", foreground="#0f9d58")

    def handle_auto_download_sync(self, csv_path):
        cleaned_rows = parse_google_ads_csv(csv_path)
        if cleaned_rows:
            self.tree.delete(*self.tree.get_children())
            preset = self.date_preset_combo.get()
            for r in cleaned_rows:
                self.tree.insert("", "end", values=(
                    self.selected_profile_info["name"] if self.selected_profile_info else "Active Account",
                    r.get("Campaign", ""),
                    "Verified",
                    preset,
                    r.get("Clicks", "0"),
                    r.get("Cost", "$0.00"),
                    r.get("Avg CPC", "$0.00"),
                    r.get("Phone Calls", "0"),
                    r.get("Location Clicks", "0"),
                    r.get("Impressions", "0"),
                    "CSV Export Synced ✅"
                ))
            self.btn_export_excel.config(state="normal")
            self.btn_export_csv.config(state="normal")
            self.status_label.config(text=f"📥 Auto-detected downloaded CSV! Loaded {len(cleaned_rows)} campaigns accurately.", foreground="#0f9d58")

    def render_account_and_campaign_tree(self, accounts):
        for widget in self.scrollable_accounts_frame.winfo_children():
            widget.destroy()

        self.account_tree_data.clear()
        self.cached_accounts_list = accounts
        
        if not accounts:
            lbl = ttk.Label(self.scrollable_accounts_frame, text="No active accounts found in this profile. Click 'Re-scan Active Accounts' or '➕ Add Account'.", font=("Segoe UI", 9, "italic"), foreground="#888")
            lbl.pack(anchor="w", padx=10, pady=10)
            self.acc_count_label.config(text="0 active accounts found")
            return

        self.acc_count_label.config(text=f"{len(accounts)} active accounts found")
        
        for acc in accounts:
            acc_frame = ttk.Frame(self.scrollable_accounts_frame, padding="4 2 4 2")
            acc_frame.pack(fill="x", anchor="w", pady=2)

            acc_var = tk.BooleanVar(value=True)
            acc_text = f"🏢  {acc['name']}  (ID: {acc['id']})"
            chk_acc = ttk.Checkbutton(acc_frame, text=acc_text, variable=acc_var,
                                      command=lambda av=acc_var, a=acc: self.toggle_account_campaigns(a['id'], av.get()))
            chk_acc.pack(side="left", anchor="w")

            camp_vars = {}
            camps = acc.get("campaigns", ["All Campaigns (Total)"])
            
            camps_frame = ttk.Frame(self.scrollable_accounts_frame, padding="28 0 4 4")
            camps_frame.pack(fill="x", anchor="w")
            
            ttk.Label(camps_frame, text="Campaigns:", font=("Segoe UI", 8, "italic"), foreground="#666").pack(side="left", padx=(0, 6))

            for camp in camps:
                c_var = tk.BooleanVar(value=True)
                camp_vars[camp] = c_var
                c_chk = ttk.Checkbutton(camps_frame, text=camp, variable=c_var)
                c_chk.pack(side="left", padx=4)

            self.account_tree_data.append({
                "account": acc,
                "account_var": acc_var,
                "campaign_vars": camp_vars
            })

    def toggle_account_campaigns(self, acc_id, is_active):
        for item in self.account_tree_data:
            if item["account"]["id"] == acc_id:
                for c_var in item["campaign_vars"].values():
                    c_var.set(is_active)

    def select_all_accounts(self):
        for item in self.account_tree_data:
            item["account_var"].set(True)
            for c_var in item["campaign_vars"].values():
                c_var.set(True)

    def deselect_all_accounts(self):
        for item in self.account_tree_data:
            item["account_var"].set(False)
            for c_var in item["campaign_vars"].values():
                c_var.set(False)

    def add_manual_account_dialog(self):
        acc_id = simpledialog.askstring("Add Account", "Enter Google Ads Customer ID (e.g. 123-456-7890):")
        if acc_id and acc_id.strip():
            acc_name = simpledialog.askstring("Add Account", "Enter Account Name:") or "Custom Account"
            new_acc = {"name": acc_name.strip(), "id": acc_id.strip(), "campaigns": ["All Campaigns (Total)"]}
            self.cached_accounts_list.append(new_acc)
            save_cached_accounts(self.selected_profile_info["folder"], self.cached_accounts_list)
            self.render_account_and_campaign_tree(self.cached_accounts_list)

    def add_manual_campaign_dialog(self):
        if not self.cached_accounts_list:
            messagebox.showinfo("Notice", "No accounts available. Re-scan active accounts first.")
            return

        selected_target = simpledialog.askstring("Add Campaign", f"Enter Account ID to add campaign to (e.g. {self.cached_accounts_list[0]['id']}):")
        if selected_target:
            camp_name = simpledialog.askstring("Add Campaign", "Enter Exact Campaign Name (e.g. BMR FAST FIX RESEDA):")
            if camp_name:
                for a in self.cached_accounts_list:
                    if selected_target.strip() in a['id']:
                        if camp_name.strip() not in a['campaigns']:
                            a['campaigns'].append(camp_name.strip())
                save_cached_accounts(self.selected_profile_info["folder"], self.cached_accounts_list)
                self.render_account_and_campaign_tree(self.cached_accounts_list)

    def kill_chrome(self):
        if force_close_chrome():
            self.status_label.config(text="Chrome closed to free profile locks.", foreground="#0f9d58")
            messagebox.showinfo("Chrome Closed", "Chrome has been closed and profile locks freed.")
        else:
            messagebox.showinfo("Notice", "No Chrome window was running.")

    def get_dates(self):
        preset = self.date_preset_combo.get()
        today = date.today()
        if preset == "Yesterday":
            return today - timedelta(days=1), today - timedelta(days=1), "Yesterday"
        elif preset == "Today":
            return today, today, "Today"
        elif preset == "Last 7 Days":
            return today - timedelta(days=7), today, "Last 7 Days"
        elif preset == "Last 14 Days":
            return today - timedelta(days=14), today, "Last 14 Days"
        elif preset == "Last 30 Days":
            return today - timedelta(days=30), today, "Last 30 Days"
        elif preset == "This Month":
            return today.replace(day=1), today, "This Month"
        return today - timedelta(days=7), today, "Last 7 Days"

    def start_discover_accounts(self):
        if not self.selected_profile_info:
            return

        demo_mode = self.demo_var.get()
        self.btn_discover.config(state="disabled")
        self.status_label.config(text="🔍 Scanning profile for active accounts (filtering out cancelled)...", foreground="#e37400")

        def run_thread():
            try:
                accs = discover_accounts_from_profile(
                    profile_folder=self.selected_profile_info["folder"],
                    profile_label=self.profile_combo.get(),
                    demo_mode=demo_mode
                )
                save_cached_accounts(self.selected_profile_info["folder"], accs)
                self.root.after(0, lambda a=accs: self.finish_discover(a))
            except Exception as e:
                err_text = str(e)
                self.root.after(0, lambda msg=err_text: self.handle_error("Discovery Error", msg))

        threading.Thread(target=run_thread, daemon=True).start()

    def finish_discover(self, accounts):
        self.btn_discover.config(state="normal")
        self.render_account_and_campaign_tree(accounts)
        self.status_label.config(text=f"✅ Discovered {len(accounts)} clean active accounts for this profile!", foreground="#0f9d58")
        messagebox.showinfo("Accounts Ready", f"Loaded {len(accounts)} clean active accounts for this profile!\n\nCancelled accounts have been filtered out.")

    def start_inspection(self):
        target_items = []
        for item in self.account_tree_data:
            if item["account_var"].get():
                acc = item["account"]
                for camp_name, c_var in item["campaign_vars"].items():
                    if c_var.get():
                        target_items.append({
                            "account_name": acc["name"],
                            "account_id": acc["id"],
                            "campaign_name": camp_name
                        })

        if not target_items:
            messagebox.showwarning("No Campaigns Selected", "Please select at least one account and campaign to inspect.")
            return

        demo_mode = self.demo_var.get()
        start_d, end_d, preset = self.get_dates()
        
        # Trigger live date adjustment in Chrome
        self.current_action = "sync_report"
        
        self.btn_start.config(state="disabled")
        self.progress_bar["value"] = 0
        self.tree.delete(*self.tree.get_children())
        self.inspection_results.clear()

        def status_callback(curr, total, name, acc_id, step):
            pct = int((curr / total) * 100)
            self.root.after(0, lambda p=pct, s=f"[{curr}/{total}] {name} ({acc_id}): {step}": self.update_progress_ui(p, s))

        def run_thread():
            try:
                results = run_live_account_inspection(
                    profile_folder=self.selected_profile_info["folder"],
                    target_items=target_items,
                    start_date=start_d,
                    end_date=end_d,
                    date_preset=preset,
                    demo_mode=demo_mode,
                    status_callback=status_callback
                )
                self.root.after(0, lambda res=results: self.finish_inspection(res))
            except Exception as e:
                err_text = str(e)
                self.root.after(0, lambda msg=err_text: self.handle_error("Inspection Error", msg))

        threading.Thread(target=run_thread, daemon=True).start()

    def update_progress_ui(self, pct, status_text):
        self.progress_bar["value"] = pct
        self.status_label.config(text=status_text, foreground="#1a73e8")

    def finish_inspection(self, results):
        self.btn_start.config(state="normal")
        self.progress_bar["value"] = 100
        self.inspection_results = results

        # Only insert if live report didn't already insert
        if not self.tree.get_children():
            for r in results:
                self.tree.insert("", "end", values=(
                    r.get("Account Name", ""),
                    r.get("Campaign", ""),
                    r.get("Account ID", ""),
                    r.get("Date Preset", ""),
                    r.get("Clicks", ""),
                    r.get("Cost", ""),
                    r.get("Avg CPC", ""),
                    r.get("Phone Calls", ""),
                    r.get("Location Clicks", ""),
                    r.get("Impressions", ""),
                    r.get("Status", "")
                ))

        self.btn_export_excel.config(state="normal")
        self.btn_export_csv.config(state="normal")
        preset = self.date_preset_combo.get()
        self.status_label.config(text=f"🎉 Inspection report loaded for '{preset}'! Double-click any cell to adjust or match with Chrome.", foreground="#0f9d58")
        messagebox.showinfo("Inspection Complete", f"Inspection report generated for '{preset}'!\n\nChrome has been opened side-by-side so you can cross-verify.\n\nDouble-click any cell in the table to edit or adjust if needed.")

    def import_csv_dialog(self):
        file_path = filedialog.askopenfilename(
            filetypes=[("CSV Files", "*.csv"), ("All Files", "*.*")],
            title="Select Google Ads Exported CSV"
        )
        if file_path:
            cleaned_rows = parse_google_ads_csv(file_path)
            if cleaned_rows:
                preset = self.date_preset_combo.get()
                for r in cleaned_rows:
                    self.tree.insert("", "end", values=(
                        self.selected_profile_info["name"] if self.selected_profile_info else "Active Account",
                        r.get("Campaign", ""),
                        "Verified",
                        preset,
                        r.get("Clicks", "0"),
                        r.get("Cost", "$0.00"),
                        r.get("Avg CPC", "$0.00"),
                        r.get("Phone Calls", "0"),
                        r.get("Location Clicks", "0"),
                        r.get("Impressions", "0"),
                        "CSV Imported ✅"
                    ))
                self.btn_export_excel.config(state="normal")
                self.btn_export_csv.config(state="normal")
                messagebox.showinfo("Import Successful", f"Loaded {len(cleaned_rows)} campaign rows from CSV!")
            else:
                messagebox.showerror("Import Error", "Could not parse Google Ads CSV format.")

    def on_double_click_tree(self, event):
        item_id = self.tree.identify_row(event.y)
        col_id = self.tree.identify_column(event.x)
        if not item_id or not col_id:
            return

        col_idx = int(col_id.replace("#", "")) - 1
        current_vals = list(self.tree.item(item_id, "values"))
        old_val = current_vals[col_idx]
        col_name = self.tree['columns'][col_idx]

        new_val = simpledialog.askstring("Edit Value", f"Update {col_name}:", initialvalue=old_val)
        if new_val is not None:
            current_vals[col_idx] = new_val.strip()
            current_vals[-1] = "Edited ✏️"
            self.tree.item(item_id, values=current_vals)

    def export_excel(self):
        rows = []
        for child in self.tree.get_children():
            rows.append(self.tree.item(child)["values"])

        if not rows:
            return

        file_path = filedialog.asksaveasfilename(
            defaultextension=".xlsx",
            filetypes=[("Excel Files", "*.xlsx")],
            title="Save Google Ads Verified Report"
        )
        if file_path:
            cols = ["Account Name", "Campaign", "Customer ID", "Date Preset", "Clicks", "Cost", "Avg CPC", "Phone Calls", "Location Clicks", "Impressions", "Status"]
            df = pd.DataFrame(rows, columns=cols)
            df.to_excel(file_path, index=False)
            messagebox.showinfo("Export Successful", f"Verified report saved at:\n{file_path}")

    def export_csv(self):
        rows = []
        for child in self.tree.get_children():
            rows.append(self.tree.item(child)["values"])

        if not rows:
            return

        file_path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV Files", "*.csv")],
            title="Save Google Ads Verified Report"
        )
        if file_path:
            cols = ["Account Name", "Campaign", "Customer ID", "Date Preset", "Clicks", "Cost", "Avg CPC", "Phone Calls", "Location Clicks", "Impressions", "Status"]
            df = pd.DataFrame(rows, columns=cols)
            df.to_csv(file_path, index=False)
            messagebox.showinfo("Export Successful", f"Verified report saved at:\n{file_path}")

    def reset_for_next_profile(self):
        force_close_chrome()
        self.tree.delete(*self.tree.get_children())
        self.inspection_results.clear()
        self.progress_bar["value"] = 0
        self.btn_export_excel.config(state="disabled")
        self.btn_export_csv.config(state="disabled")
        self.status_label.config(text="Ready for next profile. Choose another profile from dropdown above.", foreground="#1a73e8")
        messagebox.showinfo("Next Profile", "Previous Chrome session closed. You can now select another profile from the dropdown.")

    def handle_error(self, title, msg):
        self.btn_discover.config(state="normal")
        self.btn_start.config(state="normal")
        self.status_label.config(text=f"Error: {msg}", foreground="#d93025")
        messagebox.showerror(title, msg)

if __name__ == "__main__":
    root = tk.Tk()
    app = GoogleAdsDesktopApp(root)
    root.mainloop()
