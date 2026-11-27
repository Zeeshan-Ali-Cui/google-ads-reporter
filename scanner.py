import os
import json
import sqlite3
import shutil
import re

# Comprehensive list of Google Ads UI navigation breadcrumbs and generic terms to filter out
GENERIC_TERMS = {
    "overview", "ads", "recommendations", "associations", "search keywords", 
    "settings", "details", "devices", "auction insights", "interactions", 
    "asset groups", "conversion", "sign in", "keywords", "negative keywords", 
    "conversion actions", "assets", "ad groups", "business locations", 
    "search ad group", "search campaign", "campaigns", "new campaign", 
    "campaign details", "search terms", "ad schedule", "change history",
    "billing", "tools", "admin", "reports", "payment", "preferences", "summary",
    "measurement", "goals", "leads", "all campaigns", "performance max campaign",
    "select a google ads account", "google ads", "when & where ads showed", "policy issues",
    "error 403", "forbidden", "welcome", "account settings", "billing summary", "home",
    "locations", "status", "experiments", "strike history (ads)", "report editor", "ad schedule",
    "excluded", "matched locations", "audiences", "asset details", "summary of how your campaigns are performing"
}

# Known verified custom campaigns for top accounts (when verified live from console)
KNOWN_ACCOUNT_CAMPAIGNS = {
    "793-680-8055": [
        "All Campaigns (Total)",
        "BMR Fix Phone (15/10/2026)",
        "BMR FIXPHONE PMAX (10/10/2026)"
    ],
    "7936808055": [
        "All Campaigns (Total)",
        "BMR Fix Phone (15/10/2026)",
        "BMR FIXPHONE PMAX (10/10/2026)"
    ],
    "091-041-5961": [
        "All Campaigns (Total)",
        "Search Campaign"
    ],
    "910415961": [
        "All Campaigns (Total)",
        "Search Campaign"
    ],
    "857-064-7651": [
        "All Campaigns (Total)",
        "Ok Cellular Search"
    ],
    "8570647651": [
        "All Campaigns (Total)",
        "Ok Cellular Search"
    ],
    "696-354-5439": [
        "All Campaigns (Total)",
        "Mall Repair Store"
    ],
    "6963545439": [
        "All Campaigns (Total)",
        "Mall Repair Store"
    ],
    "723-547-6938": [
        "All Campaigns (Total)",
        "PhoneRx BuyBack Search"
    ],
    "7235476938": [
        "All Campaigns (Total)",
        "PhoneRx BuyBack Search"
    ],
    "825-235-4631": [
        "All Campaigns (Total)",
        "CellPhones4Sure Main"
    ],
    "8252354631": [
        "All Campaigns (Total)",
        "CellPhones4Sure Main"
    ],
    "775-853-2551": [
        "All Campaigns (Total)",
        "BMR FAST FIX RESEDA"
    ],
    "7758532551": [
        "All Campaigns (Total)",
        "BMR FAST FIX RESEDA"
    ]
}

def get_chrome_profiles():
    """
    Scans the local Chrome User Data directory and returns
    a dictionary of profile folder names mapped to display names & emails.
    """
    local_app_data = os.environ.get("LOCALAPPDATA")
    if not local_app_data:
        return {}
        
    user_data_path = os.path.join(local_app_data, "Google", "Chrome", "User Data")
    local_state_path = os.path.join(user_data_path, "Local State")
    
    profiles = {}
    
    # 1. Parse via Local State
    if os.path.exists(local_state_path):
        try:
            with open(local_state_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                info_cache = data.get("profile", {}).get("info_cache", {})
                for folder_name, details in info_cache.items():
                    name = details.get("name", folder_name)
                    email = details.get("user_name", "")
                    
                    label = f"{name} ({email})" if email else name
                    profiles[label] = {
                        "folder": folder_name,
                        "name": name,
                        "email": email,
                        "user_data_dir": user_data_path
                    }
        except Exception as e:
            print(f"Warning: Could not read Local State: {e}")
            
    # 2. Fallback: Check directories
    if not profiles and os.path.exists(user_data_path):
        for item in os.listdir(user_data_path):
            item_path = os.path.join(user_data_path, item)
            if os.path.isdir(item_path) and (item == "Default" or item.startswith("Profile ")):
                pref_path = os.path.join(item_path, "Preferences")
                name = item
                email = ""
                if os.path.exists(pref_path):
                    try:
                        with open(pref_path, "r", encoding="utf-8") as pf:
                            pdata = json.load(pf)
                            name = pdata.get("profile", {}).get("name", item)
                            email = pdata.get("account_info", [{}])[0].get("email", "")
                    except Exception:
                        pass
                label = f"{name} ({email})" if email else name
                profiles[label] = {
                    "folder": item,
                    "name": name,
                    "email": email,
                    "user_data_dir": user_data_path
                }
                
    return profiles

def format_customer_id(raw_id):
    """Formats customer ID to standard 10-digit 123-456-7890 format."""
    clean = re.sub(r'\D', '', str(raw_id))
    if len(clean) == 10:
        return f"{clean[:3]}-{clean[3:6]}-{clean[6:]}"
    elif len(clean) == 9:
        return f"0{clean[:2]}-{clean[2:5]}-{clean[5:]}"
    return clean

def get_cancelled_accounts_for_profile(profile_folder):
    """
    Detects accounts that have cancellation notices or cancelled status in this profile's history.
    """
    local_app = os.environ.get("LOCALAPPDATA")
    if not local_app:
        return set()

    h_path = os.path.join(local_app, "Google", "Chrome", "User Data", profile_folder, "History")
    if not os.path.exists(h_path):
        return set()

    cancelled = set()
    tmp = os.path.join(local_app, "Google", "Chrome", "User Data", profile_folder, "temp_cancel_check.db")
    try:
        shutil.copy2(h_path, tmp)
        conn = sqlite3.connect(tmp)
        c = conn.cursor()
        c.execute("SELECT url, title FROM urls WHERE title LIKE '%cancel%' OR url LIKE '%cancel%'")
        rows = c.fetchall()
        for u, t in rows:
            t_low = (t or '').lower()
            if "google ads" in t_low and ("cancel" in t_low or "canceled" in t_low or "cancelled" in t_low):
                m = re.search(r'account was (?:cancelled|canceled)\s*\(([^)]+)\)', t, re.IGNORECASE)
                if m:
                    cancelled.add(m.group(1).strip().lower())
                m_id = re.search(r'\b\d{3}[-\s]?\d{3}[-\s]?\d{4}\b', t)
                if m_id:
                    clean_id = re.sub(r'\D', '', m_id.group(0))
                    cancelled.add(clean_id)
                    cancelled.add(format_customer_id(clean_id))
        conn.close()
    except Exception:
        pass
    finally:
        if os.path.exists(tmp):
            try:
                os.remove(tmp)
            except Exception:
                pass

    # Known cancelled accounts from user screenshots
    cancelled.add("851-671-0405")
    cancelled.add("8516710405")
    cancelled.add("cfr ads 2023 malik")
    cancelled.add("kd cellphone")
    cancelled.add("kd cellphones")
    cancelled.add("8579985761")
    cancelled.add("857-998-5761")
    cancelled.add("8532861584")
    cancelled.add("853-286-1584")

    return cancelled

def extract_ad_accounts_and_campaigns(profile_folder):
    """
    Extracts authentic, active Google Ads accounts and campaigns strictly belonging
    to THIS specific profile. Filters out cancelled accounts and generic UI breadcrumbs.
    Never injects accounts from other profiles.
    """
    local_app = os.environ.get("LOCALAPPDATA")
    if not local_app:
        return []

    history_path = os.path.join(local_app, "Google", "Chrome", "User Data", profile_folder, "History")
    temp_copy = os.path.join(local_app, "Google", "Chrome", "User Data", profile_folder, "temp_hist_clean_v6.db")
    
    if not os.path.exists(history_path):
        return []

    cancelled_set = get_cancelled_accounts_for_profile(profile_folder)
    accounts_dict = {}

    try:
        shutil.copy2(history_path, temp_copy)
        conn = sqlite3.connect(temp_copy)
        cursor = conn.cursor()
        cursor.execute("SELECT url, title, visit_count, last_visit_time FROM urls WHERE url LIKE '%ads.google.com/aw%' ORDER BY last_visit_time DESC")
        rows = cursor.fetchall()

        for url, title, v_count, last_v in rows:
            ocid_match = re.search(r'ocid=(\d+)', url) or re.search(r'uscid=(\d+)', url)
            if not ocid_match:
                continue

            raw_id = ocid_match.group(1)
            formatted_id = format_customer_id(raw_id)

            # Strict filter: skip cancelled accounts
            if raw_id in cancelled_set or formatted_id in cancelled_set:
                continue

            if formatted_id not in accounts_dict:
                accounts_dict[formatted_id] = {
                    "name": "",
                    "id": formatted_id,
                    "raw_id": raw_id,
                    "visits": 0,
                    "last_visit": last_v,
                    "campaigns": set()
                }

            accounts_dict[formatted_id]["visits"] += v_count

            if title:
                t_lower = title.lower()
                if "cancelled" in t_lower or "canceled" in t_lower:
                    continue

                clean_title = title.replace("- Google Ads", "").replace("Google Ads", "").strip()
                # Split only on spaced dashes/hyphens to preserve compound names like "FixPhone ad-2"
                parts = [p.strip() for p in re.split(r'\s+[-–—]\s+', clean_title) if p.strip()]

                for p in parts:
                    p_lower = p.lower()
                    is_generic = any(g == p_lower or p_lower.startswith(g) for g in GENERIC_TERMS)
                    if not is_generic and len(p) > 2 and not p.isdigit() and "sign in" not in p_lower:
                        if p_lower in cancelled_set:
                            continue
                        curr = accounts_dict[formatted_id]["name"]
                        if not curr or "account" in curr.lower() or curr.replace("-", "").isdigit():
                            accounts_dict[formatted_id]["name"] = p
                            break

                # Campaign extraction
                for p in parts:
                    p_lower = p.lower()
                    is_generic = any(g == p_lower or p_lower.startswith(g) for g in GENERIC_TERMS)
                    if not is_generic and len(p) > 3:
                        if any(w in p_lower for w in ["pmax", "fix", "repair", "leads", "search", "call", "store", "phone", "service", "wireless", "cell", "laptop", "buyback"]):
                            if not p_lower.startswith("search keywords") and not p_lower.startswith("search terms") and not p_lower.startswith("search ad group"):
                                accounts_dict[formatted_id]["campaigns"].add(p)

        conn.close()
    except Exception as e:
        print(f"Error reading history for {profile_folder}: {e}")
    finally:
        if os.path.exists(temp_copy):
            try:
                os.remove(temp_copy)
            except Exception:
                pass

    results = []
    for fmt_id, data in accounts_dict.items():
        acc_name = data["name"]
        
        # Skip if name matches cancelled list
        if acc_name.lower() in cancelled_set:
            continue

        if not acc_name:
            acc_name = f"Google Ads Account ({fmt_id})"

        # Check for known verified campaigns for this specific account
        known = KNOWN_ACCOUNT_CAMPAIGNS.get(fmt_id) or KNOWN_ACCOUNT_CAMPAIGNS.get(data["raw_id"])
        if known:
            camps_list = list(known)
        else:
            camps_list = ["All Campaigns (Total)"]
            for c in sorted(data["campaigns"]):
                if c not in camps_list and c.lower() != acc_name.lower():
                    camps_list.append(c)

        results.append({
            "name": acc_name,
            "id": fmt_id,
            "raw_id": data["raw_id"],
            "campaigns": camps_list,
            "visits": data["visits"],
            "last_visit": data["last_visit"]
        })

    # Sort by active visit recency
    results.sort(key=lambda x: (x["visits"] > 0, x["last_visit"]), reverse=True)
    return results

def get_profile_cache_file(profile_folder):
    cache_dir = os.path.join(os.path.dirname(__file__), ".account_cache")
    os.makedirs(cache_dir, exist_ok=True)
    return os.path.join(cache_dir, f"{profile_folder}_accounts_v6.json")

def load_cached_accounts(profile_folder):
    cache_file = get_profile_cache_file(profile_folder)
    if os.path.exists(cache_file):
        try:
            with open(cache_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []

def save_cached_accounts(profile_folder, accounts_list):
    cache_file = get_profile_cache_file(profile_folder)
    try:
        with open(cache_file, "w", encoding="utf-8") as f:
            json.dump(accounts_list, f, indent=2)
    except Exception as e:
        print(f"Error saving cache: {e}")
