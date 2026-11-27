Add-Type -AssemblyName UIAutomationClient
Add-Type -AssemblyName UIAutomationTypes

$proc = Get-Process chrome -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -like '*Google Ads*' } | Select-Object -First 1

if (-not $proc) {
    $proc = Get-Process chrome -ErrorAction SilentlyContinue | Where-Object { $_.MainWindowTitle -ne '' } | Select-Object -First 1
}

if ($proc) {
    Write-Host "Found Chrome Window: $($proc.MainWindowTitle)"
    $rootEl = [System.Windows.Automation.AutomationElement]::FromHandle($proc.MainWindowHandle)
    
    # Find all text elements
    $cond = New-Object System.Windows.Automation.PropertyCondition([System.Windows.Automation.AutomationElement]::ControlTypeProperty, [System.Windows.Automation.ControlType]::Text)
    $elements = $rootEl.FindAll([System.Windows.Automation.TreeScope]::Descendants, $cond)
    
    Write-Host "Total text elements found: $($elements.Count)"
    foreach ($el in $elements) {
        $name = $el.Current.Name
        if ($name -match 'Clicks|Cost|Phone calls|Impressions|\$|\d{2,}') {
            Write-Host "Text: $name"
        }
    }
} else {
    Write-Host "Chrome process not found."
}
