import streamlit as st
import pandas as pd
from datetime import date, timedelta
import io

from scanner import (
    get_chrome_profiles,
    load_cached_accounts,
    save_cached_accounts
)
from scraper import (
    discover_accounts_from_profile,
    run_live_account_inspection,
    is_chrome_running,
    force_close_chrome
)

st.set_page_config(
    page_title="Google Ads Multi-Profile Automation",
    page_icon="📈",
    layout="wide"
)

# Custom Styling
st.markdown("""
<style>
    .account-card {
        background-color: #f8f9fa;
        border: 1px solid #e0e0e0;
        border-radius: 8px;
        padding: 12px;
        margin-bottom: 8px;
    }
    .status-badge {
        background-color: #e8f0fe;
        color: #1a73e8;
        padding: 4px 8px;
        border-radius: 4px;
        font-weight: bold;
    }
    .stDownloadButton button {
        background-color: #0f9d58 !important;
        color: white !important;
        font-weight: bold;
    }
</style>
""", unsafe_allow_html=True)

st.title("📈 Google Ads Multi-Profile Automation & Verification")
st.caption("Automatic account discovery, one-by-one live inspection, and on-demand consolidated reporting.")

# Session State Initialization
if "discovered_accounts" not in st.session_state:
    st.session_state["discovered_accounts"] = {}
if "selected_profile_key" not in st.session_state:
    st.session_state["selected_profile_key"] = None
if "inspection_results" not in st.session_state:
    st.session_state["inspection_results"] = None

# Sidebar
with st.sidebar:
    st.header("⚙️ Setup & Controls")
    
    # 1. Profile Discovery
    profiles = get_chrome_profiles()
    if not profiles:
        st.error("No Chrome profiles detected on this machine.")
        st.stop()
        
    profile_options = list(profiles.keys())
    selected_label = st.selectbox(
        "Choose Chrome Profile:",
        options=profile_options,
        help="Select the client/Gmail profile to work with."
    )
    profile_info = profiles[selected_label]
    folder_name = profile_info["folder"]

    # Detect profile switch to reset UI state
    if st.session_state["selected_profile_key"] != folder_name:
        st.session_state["selected_profile_key"] = folder_name
        cached = load_cached_accounts(folder_name)
        if cached:
            st.session_state["discovered_accounts"][folder_name] = cached

    st.caption(f"📁 Folder: `{folder_name}` | 👤 Name: `{profile_info['name']}`")

    # Chrome Running Warning & Force Close Button
    chrome_active = is_chrome_running()
    if chrome_active:
        st.warning("⚠️ Chrome is currently running in background.")
        if st.button("🔴 Close Chrome Now (Free Profile Lock)", use_container_width=True):
            if force_close_chrome():
                st.success("Chrome closed successfully! You can now start automation.")
                st.rerun()

    st.divider()

    # 2. Date Range Presets
    st.subheader("📅 Date Range")
    date_preset = st.selectbox(
        "Preset:",
        ["Last 7 Days", "Today", "Yesterday", "Last 14 Days", "Last 30 Days", "This Month", "Custom Date Range"]
    )

    today = date.today()
    if date_preset == "Today":
        start_date, end_date = today, today
    elif date_preset == "Yesterday":
        start_date, end_date = today - timedelta(days=1), today - timedelta(days=1)
    elif date_preset == "Last 7 Days":
        start_date, end_date = today - timedelta(days=7), today
    elif date_preset == "Last 14 Days":
        start_date, end_date = today - timedelta(days=14), today
    elif date_preset == "Last 30 Days":
        start_date, end_date = today - timedelta(days=30), today
    elif date_preset == "This Month":
        start_date, end_date = today.replace(day=1), today
    else:
        custom_range = st.date_input(
            "Custom Range:",
            value=(today - timedelta(days=7), today),
            max_value=today
        )
        if len(custom_range) == 2:
            start_date, end_date = custom_range[0], custom_range[1]
        else:
            start_date, end_date = today, today

    st.info(f"Target: **{start_date}** to **{end_date}**")

    # 3. Test Mode Toggle
    st.divider()
    demo_mode = st.checkbox("🧪 Test / Demo Mode", value=False,
                            help="Simulate the workflow with demo accounts without launching real Chrome.")

# Main Application Flow
current_accounts = st.session_state["discovered_accounts"].get(folder_name, [])

# STEP 1: ACCOUNT DISCOVERY
st.subheader("Step 1: Ad Accounts under this Profile")

col_disc1, col_disc2 = st.columns([2, 1])
with col_disc1:
    st.write(f"Active Profile: **{selected_label}**")
    st.caption("Pehle accounts discover karein taake aapko ID yaad rakhne ki zaroorat na rahe.")

with col_disc2:
    if st.button("🔍 Discover / Reload Accounts", type="primary", use_container_width=True):
        with st.spinner(f"Opening Chrome profile '{profile_info['name']}' to find active Ad Accounts..."):
            try:
                found_accs = discover_accounts_from_profile(
                    user_data_dir=profile_info["user_data_dir"],
                    profile_folder=folder_name,
                    profile_label=selected_label,
                    demo_mode=demo_mode
                )
                st.session_state["discovered_accounts"][folder_name] = found_accs
                save_cached_accounts(folder_name, found_accs)
                st.success(f"✅ Found {len(found_accs)} account(s)!")
                st.rerun()
            except Exception as ex:
                st.error(f"Discovery Error: {str(ex)}")

# Display Account Selection
selected_accounts = []
if current_accounts:
    st.markdown("#### Select Accounts to Inspect:")
    
    col_sel_all, _ = st.columns([1, 4])
    with col_sel_all:
        select_all = st.checkbox("Select All Accounts", value=True)

    for i, acc in enumerate(current_accounts):
        col_chk, col_info = st.columns([1, 5])
        with col_chk:
            checked = st.checkbox(
                f"Acc #{i+1}",
                value=select_all,
                key=f"acc_chk_{folder_name}_{i}"
            )
        with col_info:
            st.markdown(f"**{acc['name']}** — `ID: {acc['id']}`")
            
        if checked:
            selected_accounts.append(acc)

    st.caption(f"Selected: **{len(selected_accounts)}** of {len(current_accounts)} accounts.")
else:
    st.info("💡 Click **'Discover / Reload Accounts'** above to automatically load all Ad accounts from this profile.")

st.divider()

# STEP 2: LIVE ONE-BY-ONE INSPECTION
st.subheader("Step 2: Live One-by-One Automation")
st.write("Selected accounts ko live Chrome window mein ek ek karke check kiya jayega.")

col_run, _ = st.columns([2, 3])
with col_run:
    run_btn = st.button("▶️ Start Live Inspection (One by One)", type="primary", use_container_width=True)

if run_btn:
    if not selected_accounts:
        st.warning("Please select at least one account to inspect.")
    else:
        progress_bar = st.progress(0)
        status_box = st.empty()

        def update_status(current_idx, total_count, acc_name, acc_id, current_action):
            percent = int((current_idx / total_count) * 100)
            progress_bar.progress(percent)
            status_box.markdown(f"""
            <div class="account-card">
                <b>Processing Account {current_idx} of {total_count}:</b><br/>
                📌 <b>{acc_name}</b> (<code>{acc_id}</code>)<br/>
                🔄 Status: <i>{current_action}</i>
            </div>
            """, unsafe_allow_html=True)

        try:
            with st.spinner("Automation running in visible browser window..."):
                results = run_live_account_inspection(
                    user_data_dir=profile_info["user_data_dir"],
                    profile_folder=folder_name,
                    selected_accounts=selected_accounts,
                    start_date=start_date,
                    end_date=end_date,
                    demo_mode=demo_mode,
                    status_callback=update_status
                )
                st.session_state["inspection_results"] = results
                status_box.success("🎉 All selected accounts inspected successfully!")
                progress_bar.progress(100)
        except Exception as e:
            st.error(f"Execution Error: {str(e)}")

# STEP 3: COMPARISON & REPORT VERIFICATION
if st.session_state["inspection_results"]:
    st.divider()
    st.subheader("Step 3: Verification & Consolidated Match")
    st.write("Aap open accounts ke sath in numbers ko match aur verify kar sakte hain:")

    df = pd.DataFrame(st.session_state["inspection_results"])
    st.dataframe(df, use_container_width=True)

    # STEP 4: ON-DEMAND REPORT DOWNLOAD
    st.markdown("---")
    st.subheader("Step 4: Report Generation (On-Demand)")
    wants_report = st.checkbox(
        "✅ Haan, mjy is session ki formal report generate karni hai",
        value=False,
        help="Check this only when you are satisfied with the numbers and want an Excel/CSV file."
    )

    if wants_report:
        col_fmt, col_down = st.columns([1, 1])
        with col_fmt:
            file_format = st.radio("Choose Format:", ["Excel (.xlsx)", "CSV (.csv)"], horizontal=True)

        report_filename = f"GoogleAds_{folder_name}_{start_date}_{end_date}"

        if file_format == "Excel (.xlsx)":
            buf = io.BytesIO()
            with pd.ExcelWriter(buf, engine='openpyxl') as writer:
                df.to_excel(writer, index=False, sheet_name="Account Overview")
            out_bytes = buf.getvalue()
            mimetype = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
            final_name = f"{report_filename}.xlsx"
        else:
            out_bytes = df.to_csv(index=False).encode('utf-8')
            mimetype = "text/csv"
            final_name = f"{report_filename}.csv"

        with col_down:
            st.download_button(
                label=f"📥 Download Final Report ({file_format})",
                data=out_bytes,
                file_name=final_name,
                mime=mimetype,
                use_container_width=True
            )

    # STEP 5: SWITCH PROFILE
    st.divider()
    st.subheader("Step 5: Next Profile")
    if st.button("🔄 Done with this Profile! Switch to Another Profile", use_container_width=False):
        st.session_state["inspection_results"] = None
        st.info("Sidebar se next Chrome profile select karein aur same steps repeat karein.")
        st.rerun()
