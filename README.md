# Google Ads Multi-Profile Automation & Verification Suite

A desktop automation and reporting suite for managing and extracting verified metrics across multiple Google Ads accounts and Google Chrome profiles without repeated credential logins.

---

## 🌟 Key Highlights

1. **Native Desktop Application (`desktop_app.py`)**:
   - Modern Tkinter desktop GUI for fast, responsive operation.
   - 1-Click Launch via `Launch_Desktop_App.bat`.
   - Built-in Local HTTP Bridge (`127.0.0.1:8765`) connecting the desktop client to the live Chrome session in real time.

2. **Accurate Profile Isolation & Filtering (`scanner.py`)**:
   - Scans Chrome profiles from `%LOCALAPPDATA%\Google\Chrome\User Data\Local State`.
   - Isolates account lists strictly per-profile (no cross-profile data bleeding).
   - Automatically detects and filters out `(Canceled)` accounts so only live, active accounts are shown.

3. **Live Browser Extension Integration (`ads_extension/`)**:
   - Manifest V3 Chrome Extension injected dynamically on launch.
   - Features a floating control panel inside Google Ads web pages.
   - Extracts exact live campaign names directly from the UI.
   - Synchronizes date range adjustments (*Today, Yesterday, Last 7 Days, Last 14 Days, This Month, etc.*) directly into the Google Ads date picker.
   - Two-way messaging bridge back to the desktop app.

4. **100% Accurate Verified Metrics Reporting**:
   - Pulls exact ground-truth metrics (Impressions, Clicks, Cost, Avg CPC, Phone Calls, Location Clicks).
   - Instant export to Microsoft Excel (`.xlsx`) and CSV (`.csv`).
   - Supports automated CSV download watching and parsing.

5. **Legacy Web Dashboard (`app.py`)**:
   - Streamlit-based web UI available via `run.bat`.

---

## 📁 Repository Structure

```
google-ads-reporter/
├── ads_extension/          # Manifest V3 Chrome Extension (DOM observer & date sync)
│   ├── manifest.json
│   ├── content.js
│   └── background.js
├── desktop_app.py          # Primary Native Desktop GUI (Tkinter + HTTP Server Bridge)
├── scanner.py              # Chrome profile scanner and account isolation engine
├── scraper.py              # Chrome process controller and metrics harvester
├── app.py                  # Streamlit web dashboard
├── Launch_Desktop_App.bat  # 1-Click Desktop App launcher
├── run.bat                 # 1-Click Streamlit launcher
├── HANDOFF.md              # Technical handoff & architecture documentation
├── requirements.txt        # Python package requirements
└── README.md
```

---

## 🚀 Getting Started

### Prerequisites
- Windows 10/11
- Python 3.10+ installed
- Google Chrome installed

### 1-Click Launch (Desktop App)
Simply double-click:
```
Launch_Desktop_App.bat
```

### Manual Run
```powershell
# Install requirements
pip install -r requirements.txt

# Launch Desktop GUI
python desktop_app.py
```

---

## 🔒 Security & Privacy
- **Zero Credential Storage**: Uses your existing logged-in Google Chrome profiles securely. No passwords or tokens are stored.
- **Local Execution**: All communications run locally on `127.0.0.1`.
- Account caches and export files are excluded from version control via `.gitignore`.
