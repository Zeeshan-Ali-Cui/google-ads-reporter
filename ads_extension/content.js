// Google Ads Live Reporter & Controller Extension
console.log("[AdsReporter 2.0] Initialized on ads.google.com");

let currentConfig = null;
let isExecuting = false;
let lastProcessedAction = "";

function createFloatingToolbar() {
    let bar = document.getElementById("ads-reporter-toolbar");
    if (!bar) {
        bar = document.createElement("div");
        bar.id = "ads-reporter-toolbar";
        bar.style.position = "fixed";
        bar.style.bottom = "24px";
        bar.style.right = "24px";
        bar.style.zIndex = "9999999";
        bar.style.backgroundColor = "#1e293b";
        bar.style.color = "#ffffff";
        bar.style.padding = "12px 18px";
        bar.style.borderRadius = "10px";
        bar.style.fontFamily = "Segoe UI, Arial, sans-serif";
        bar.style.fontSize = "13px";
        bar.style.boxShadow = "0 8px 24px rgba(0,0,0,0.35)";
        bar.style.border = "1px solid #3b82f6";
        bar.style.display = "flex";
        bar.style.alignItems = "center";
        bar.style.gap = "12px";

        bar.innerHTML = `
            <span style="font-weight:bold;color:#60a5fa;">⚡ Google Ads Reporter</span>
            <span id="ads-reporter-status" style="color:#94a3b8;font-size:12px;">Connecting to App...</span>
            <button id="ads-reporter-btn-sync" style="background:#2563eb;color:white;border:none;padding:5px 12px;border-radius:6px;cursor:pointer;font-weight:600;font-size:12px;">Sync Live DOM</button>
        `;
        document.body.appendChild(bar);

        document.getElementById("ads-reporter-btn-sync").addEventListener("click", () => {
            executeDateAndReportSync("Last 7 Days");
        });
    }
    return bar;
}

function updateToolbarStatus(text, color = "#94a3b8") {
    createFloatingToolbar();
    const el = document.getElementById("ads-reporter-status");
    if (el) {
        el.innerText = text;
        el.style.color = color;
    }
}

// 1. Detect Campaigns from Google Ads DOM
function detectLiveCampaigns() {
    const campaigns = new Set();

    // Check Insights text (e.g. "Your campaign BMR FAST FIX RESEDA...")
    const insights = Array.from(document.querySelectorAll('.card-content, .top-insights, div, p')).map(e => e.innerText || '');
    for (let txt of insights) {
        const m = txt.match(/campaign\s+([A-Z0-9\s\-_()\/]+?)(?:\s+top contributor|\s+had an increase|\.|\n|$)/i);
        if (m && m[1] && m[1].length > 3 && !m[1].toLowerCase().includes('across') && !m[1].toLowerCase().includes('enabled')) {
            campaigns.add(m[1].trim());
        }
    }

    // Check Campaigns table rows
    document.querySelectorAll('table tr, [role="row"], .particle-table-row').forEach(row => {
        const cells = Array.from(row.querySelectorAll('td, [role="cell"], .particle-table-cell')).map(c => (c.innerText || '').trim()).filter(Boolean);
        if (cells.length >= 2) {
            const first = cells[0];
            if (first && first.length > 3 && !first.toLowerCase().includes('total') && !first.toLowerCase().includes('campaign')) {
                campaigns.add(first);
            }
        }
    });

    return Array.from(campaigns);
}

// 2. Adjust Google Ads Date Range Visibly
async function setGoogleAdsDateRange(targetPreset) {
    updateToolbarStatus(`Setting Date to: ${targetPreset}...`, "#f59e0b");

    const dateButtons = Array.from(document.querySelectorAll('material-button, button, [role="button"]')).filter(b => {
        const t = (b.innerText || '').toLowerCase();
        return t.includes('last 7 days') || t.includes('last 30 days') || t.includes('this month') || 
               t.includes('today') || t.includes('yesterday') || t.includes('days') || /\d{1,2}\s*-\s*\d{1,2}/.test(t);
    });

    if (dateButtons.length > 0) {
        const currentBtn = dateButtons[0];
        const curText = (currentBtn.innerText || '').toLowerCase();

        if (!curText.includes(targetPreset.toLowerCase())) {
            console.log("[AdsReporter] Opening date picker for:", targetPreset);
            currentBtn.click();
            await new Promise(r => setTimeout(r, 900));

            // Find matching preset
            const menuItems = Array.from(document.querySelectorAll('material-select-item, [role="menuitem"], [role="option"], .menu-item, div, span'));
            const targetOption = menuItems.find(el => {
                const t = (el.innerText || '').trim().toLowerCase();
                return t === targetPreset.toLowerCase() || t.startsWith(targetPreset.toLowerCase());
            });

            if (targetOption) {
                console.log("[AdsReporter] Clicking preset option:", targetPreset);
                targetOption.click();
                await new Promise(r => setTimeout(r, 700));

                // Find Apply button
                const applyBtn = Array.from(document.querySelectorAll('material-button, button')).find(b => (b.innerText || '').trim().toLowerCase() === 'apply');
                if (applyBtn) {
                    console.log("[AdsReporter] Clicking Apply...");
                    applyBtn.click();
                }
                // Wait for reload
                await new Promise(r => setTimeout(r, 2500));
            }
        }
    }
}

// 3. Extract Scorecards & Campaign Data
function extractLiveScorecardsAndCampaigns() {
    let clicks = "0", cost = "$0.00", calls = "0", imp = "0", cpc = "$0.00";

    // Scorecard cards (blue, red, yellow, green)
    document.querySelectorAll('.card-content, .metric-container, overview-card, .scorecard').forEach(c => {
        const t = (c.innerText || '').toLowerCase();
        const full = c.innerText || '';
        if (t.includes('click') && clicks === "0") {
            const m = full.match(/\b\d{1,6}\b/);
            if (m) clicks = m[0];
        }
        if (t.includes('cost') && cost === "$0.00") {
            const m = full.match(/\$[0-9,.]+/);
            if (m) cost = m[0];
        }
        if ((t.includes('call') || t.includes('phone')) && calls === "0") {
            const m = full.match(/\b\d{1,5}\b/);
            if (m) calls = m[0];
        }
        if (t.includes('impr') && imp === "0") {
            const m = full.match(/\b[0-9,.]+[kKmM]?\b/);
            if (m) imp = m[0];
        }
    });

    // Strategy 2: Body text fallback
    if (clicks === "0" || cost === "$0.00") {
        const bodyText = document.body.innerText || '';
        const lines = bodyText.split('\n').map(l => l.trim()).filter(Boolean);
        for (let i = 0; i < lines.length - 1; i++) {
            const line = lines[i].toLowerCase();
            const nextVal = lines[i + 1];
            if (line === 'clicks' && clicks === "0" && /^\d+$/.test(nextVal)) clicks = nextVal;
            if (line === 'cost' && cost === "$0.00" && nextVal.startsWith('$')) cost = nextVal;
            if ((line === 'phone calls' || line === 'calls') && calls === "0" && /^\d+$/.test(nextVal)) calls = nextVal;
            if (line === 'impressions' && imp === "0" && /^[0-9,.]+[kKmM]?$/.test(nextVal)) imp = nextVal;
        }
    }

    // Avg CPC calculation
    if (clicks !== "0" && cost !== "$0.00") {
        try {
            const clkNum = parseFloat(clicks.replace(/,/g, ''));
            const costNum = parseFloat(cost.replace(/[$,]/g, ''));
            if (clkNum > 0) cpc = `$${(costNum / clkNum).toFixed(2)}`;
        } catch (e) {}
    }

    // Extract real campaign breakdown rows
    const campaignRows = [];
    document.querySelectorAll('table tr, [role="row"]').forEach(r => {
        const cells = Array.from(r.querySelectorAll('td, [role="cell"]')).map(c => (c.innerText || '').trim()).filter(Boolean);
        if (cells.length >= 2) {
            const cName = cells[0];
            const isHeader = cName.toLowerCase().includes('campaign') || cName.toLowerCase().includes('total');
            if (!isHeader && cName.length > 2) {
                let cClicks = "0", cCost = "$0.00", cCalls = "0";
                for (let cell of cells) {
                    if (cell.startsWith('$') && cCost === "$0.00") cCost = cell;
                    else if (/^\d{1,6}$/.test(cell) && cClicks === "0") cClicks = cell;
                    else if (/^\d{1,4}$/.test(cell) && cClicks !== "0" && cCalls === "0") cCalls = cell;
                }
                campaignRows.push({
                    "name": cName,
                    "clicks": cClicks,
                    "cost": cCost,
                    "calls": cCalls
                });
            }
        }
    });

    return {
        "clicks": clicks,
        "cost": cost,
        "calls": calls,
        "avg_cpc": cpc,
        "impressions": imp,
        "campaigns": campaignRows
    };
}

// 4. Execution Pipeline
async function executeDateAndReportSync(targetPreset) {
    if (isExecuting) return;
    isExecuting = true;

    try {
        // Step A: Set Date Range
        await setGoogleAdsDateRange(targetPreset);

        // Step B: Extract live metrics
        const metrics = extractLiveScorecardsAndCampaigns();
        console.log("[AdsReporter] Extracted Live Metrics:", metrics);

        const payload = {
            "google_ads_sync": true,
            "date_preset": targetPreset,
            "timestamp": new Date().toISOString(),
            "metrics": metrics,
            "campaigns": metrics.campaigns
        };

        // Step C: Send to Desktop App via HTTP
        try {
            await fetch("http://127.0.0.1:8765/api/report", {
                method: "POST",
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify(payload)
            });
            updateToolbarStatus(`✅ Synced: ${metrics.clicks} Clicks | ${metrics.cost} | ${metrics.calls} Calls`, "#10b981");
        } catch (err) {
            // Step D: Write to clipboard as reliable fallback
            await navigator.clipboard.writeText(JSON.stringify(payload));
            updateToolbarStatus(`✅ Copied: ${metrics.clicks} Clicks | ${metrics.cost}`, "#10b981");
        }
    } catch (e) {
        console.error("[AdsReporter] Error in sync:", e);
        updateToolbarStatus("⚠️ Sync error", "#ef4444");
    } finally {
        isExecuting = false;
    }
}

// 5. Polling Loop with Desktop App
async function pollDesktopApp() {
    createFloatingToolbar();

    try {
        const resp = await fetch("http://127.0.0.1:8765/api/status", { cache: "no-store" });
        if (resp.ok) {
            const data = await resp.json();
            currentConfig = data;
            updateToolbarStatus(`Connected 🟢 (Action: ${data.action || 'Idle'})`, "#10b981");

            // Handle requested action
            if (data.action === "detect_campaigns" && lastProcessedAction !== "detect_campaigns") {
                lastProcessedAction = "detect_campaigns";
                const found = detectLiveCampaigns();
                await fetch("http://127.0.0.1:8765/api/campaigns", {
                    method: "POST",
                    headers: { "Content-Type": "application/json" },
                    body: JSON.stringify({ "campaigns": found })
                });
                updateToolbarStatus(`✅ Detected ${found.length} campaigns`, "#3b82f6");
            } else if (data.action === "sync_report" && lastProcessedAction !== ("sync_report_" + data.date_preset)) {
                lastProcessedAction = "sync_report_" + data.date_preset;
                await executeDateAndReportSync(data.date_preset || "Last 7 Days");
            }
        } else {
            updateToolbarStatus("Desktop App Offline ⚪", "#94a3b8");
        }
    } catch (e) {
        updateToolbarStatus("Desktop App Waiting 🟡", "#94a3b8");
    }

    setTimeout(pollDesktopApp, 2000);
}

// Start
if (window.location.hostname.includes("ads.google.com")) {
    setTimeout(pollDesktopApp, 1500);
}
