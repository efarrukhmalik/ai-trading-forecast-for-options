$ErrorActionPreference = "Stop"

Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

$AppRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $AppRoot

function Resolve-Python {
    $candidates = @(
        (Join-Path $AppRoot ".venv\Scripts\python.exe"),
        (Join-Path (Split-Path -Parent $AppRoot) "py312\python.exe"),
        "python"
    )
    foreach ($candidate in $candidates) {
        if ($candidate -eq "python") {
            $cmd = Get-Command python -ErrorAction SilentlyContinue
            if ($cmd) { return $cmd.Source }
        } elseif (Test-Path $candidate) {
            return $candidate
        }
    }
    throw "Python was not found. Run setup_windows.bat or install Python 3.12."
}

$PythonExe = Resolve-Python
$CliScript = Join-Path $AppRoot "scripts\run_analysis_cli.py"
$OutputRoot = Join-Path $AppRoot "outputs"
$LogRoot = Join-Path $OutputRoot "app_logs"
New-Item -ItemType Directory -Force -Path $LogRoot | Out-Null

$symbols = @("SPY", "QQQ", "IWM", "DIA", "AAPL", "MSFT", "NVDA", "TSLA", "AMD", "META", "AMZN", "NFLX", "GOOGL", "JPM", "XLE", "XLK", "XLF", "GLD", "TLT")
$script:LastOutputDir = ""
$script:LastDocxReport = ""

$form = New-Object System.Windows.Forms.Form
$form.Text = "AI Trading Forecast for Options"
$form.Size = New-Object System.Drawing.Size(1040, 720)
$form.StartPosition = "CenterScreen"
$form.MinimumSize = New-Object System.Drawing.Size(920, 620)
$form.BackColor = [System.Drawing.Color]::FromArgb(245, 247, 251)
$form.ShowInTaskbar = $true
$form.WindowState = [System.Windows.Forms.FormWindowState]::Normal
$form.TopMost = $true
$form.Add_Shown({
    $form.Activate()
    $form.BringToFront()
    $form.TopMost = $false
})

$title = New-Object System.Windows.Forms.Label
$title.Text = "AI Trading Forecast for Options"
$title.Font = New-Object System.Drawing.Font("Segoe UI", 18, [System.Drawing.FontStyle]::Bold)
$title.ForeColor = [System.Drawing.Color]::FromArgb(11, 37, 69)
$title.AutoSize = $true
$title.Location = New-Object System.Drawing.Point(18, 16)
$form.Controls.Add($title)

$subtitle = New-Object System.Windows.Forms.Label
$subtitle.Text = "Forecasts, option-chain filters, strategy scenarios, and paper-trading reports for options traders"
$subtitle.Font = New-Object System.Drawing.Font("Segoe UI", 10)
$subtitle.ForeColor = [System.Drawing.Color]::FromArgb(71, 85, 105)
$subtitle.AutoSize = $true
$subtitle.Location = New-Object System.Drawing.Point(20, 52)
$form.Controls.Add($subtitle)

$symbolLabel = New-Object System.Windows.Forms.Label
$symbolLabel.Text = "Underlying"
$symbolLabel.Location = New-Object System.Drawing.Point(22, 90)
$symbolLabel.Size = New-Object System.Drawing.Size(78, 24)
$form.Controls.Add($symbolLabel)

$symbolCombo = New-Object System.Windows.Forms.ComboBox
$symbolCombo.DropDownStyle = [System.Windows.Forms.ComboBoxStyle]::DropDownList
$symbolCombo.Items.AddRange($symbols)
$symbolCombo.SelectedIndex = 0
$symbolCombo.Location = New-Object System.Drawing.Point(104, 88)
$symbolCombo.Size = New-Object System.Drawing.Size(120, 28)
$form.Controls.Add($symbolCombo)

$customLabel = New-Object System.Windows.Forms.Label
$customLabel.Text = "Custom"
$customLabel.Location = New-Object System.Drawing.Point(244, 90)
$customLabel.Size = New-Object System.Drawing.Size(58, 24)
$form.Controls.Add($customLabel)

$customBox = New-Object System.Windows.Forms.TextBox
$customBox.Location = New-Object System.Drawing.Point(304, 88)
$customBox.Size = New-Object System.Drawing.Size(150, 28)
$form.Controls.Add($customBox)

$runButton = New-Object System.Windows.Forms.Button
$runButton.Text = "Run Analysis"
$runButton.Location = New-Object System.Drawing.Point(476, 84)
$runButton.Size = New-Object System.Drawing.Size(120, 34)
$runButton.BackColor = [System.Drawing.Color]::FromArgb(31, 99, 198)
$runButton.ForeColor = [System.Drawing.Color]::White
$runButton.FlatStyle = [System.Windows.Forms.FlatStyle]::Flat
$form.Controls.Add($runButton)

$openFolderButton = New-Object System.Windows.Forms.Button
$openFolderButton.Text = "Open Output Folder"
$openFolderButton.Location = New-Object System.Drawing.Point(610, 84)
$openFolderButton.Size = New-Object System.Drawing.Size(150, 34)
$form.Controls.Add($openFolderButton)

$openDocButton = New-Object System.Windows.Forms.Button
$openDocButton.Text = "Open Word Report"
$openDocButton.Location = New-Object System.Drawing.Point(774, 84)
$openDocButton.Size = New-Object System.Drawing.Size(145, 34)
$openDocButton.Enabled = $false
$form.Controls.Add($openDocButton)

$status = New-Object System.Windows.Forms.Label
$status.Text = "Ready. Choose an underlying and run analysis. Output report will be a .docx Word file."
$status.Location = New-Object System.Drawing.Point(22, 132)
$status.Size = New-Object System.Drawing.Size(970, 24)
$status.ForeColor = [System.Drawing.Color]::FromArgb(71, 85, 105)
$form.Controls.Add($status)

$outputBox = New-Object System.Windows.Forms.TextBox
$outputBox.Multiline = $true
$outputBox.ScrollBars = [System.Windows.Forms.ScrollBars]::Vertical
$outputBox.ReadOnly = $true
$outputBox.Font = New-Object System.Drawing.Font("Consolas", 10)
$outputBox.Location = New-Object System.Drawing.Point(22, 164)
$outputBox.Size = New-Object System.Drawing.Size(980, 450)
$outputBox.Anchor = "Top,Bottom,Left,Right"
$outputBox.Text = "Run an analysis to generate charts, CSV/JSON data, and a Word .docx report."
$form.Controls.Add($outputBox)

$footer = New-Object System.Windows.Forms.Label
$footer.Text = "Educational and paper-trading tool only. No broker connection, live order placement, or guaranteed outcome claims."
$footer.Location = New-Object System.Drawing.Point(22, 628)
$footer.Size = New-Object System.Drawing.Size(980, 24)
$footer.Anchor = "Bottom,Left,Right"
$footer.ForeColor = [System.Drawing.Color]::FromArgb(71, 85, 105)
$form.Controls.Add($footer)

$openFolderButton.Add_Click({
    $folder = if ($script:LastOutputDir -and (Test-Path $script:LastOutputDir)) { $script:LastOutputDir } else { $OutputRoot }
    New-Item -ItemType Directory -Force -Path $folder | Out-Null
    Start-Process explorer.exe $folder
})

$openDocButton.Add_Click({
    if ($script:LastDocxReport -and (Test-Path $script:LastDocxReport)) {
        Start-Process $script:LastDocxReport
    } else {
        [System.Windows.Forms.MessageBox]::Show("Run an analysis first. The Word report path will appear after completion.", "AI Trading Forecast for Options") | Out-Null
    }
})

$runButton.Add_Click({
    $symbol = $customBox.Text.Trim()
    if (-not $symbol) { $symbol = [string]$symbolCombo.SelectedItem }
    if (-not $symbol) {
        [System.Windows.Forms.MessageBox]::Show("Please choose or type an underlying symbol.", "AI Trading Forecast for Options") | Out-Null
        return
    }

    $runButton.Enabled = $false
    $openDocButton.Enabled = $false
    $status.Text = "Running analysis for $symbol..."
    $outputBox.Text = "Running analysis for $symbol. This may take a moment while data is loaded.`r`n"
    $form.Refresh()

    $stamp = Get-Date -Format "yyyyMMdd_HHmmss"
    $jsonOut = Join-Path $LogRoot "last_run_$stamp.json"
    $logOut = Join-Path $LogRoot "last_run_$stamp.log"

    $env:PYTHONPATH = Join-Path $AppRoot "src"
    $env:MPLCONFIGDIR = Join-Path $OutputRoot "_matplotlib_cache"
    New-Item -ItemType Directory -Force -Path $env:MPLCONFIGDIR | Out-Null

    $args = @($CliScript, "--symbol", $symbol, "--output-root", $OutputRoot, "--cache-dir", (Join-Path $AppRoot "data\market_cache"), "--json-out", $jsonOut)
    & $PythonExe @args *> $logOut
    $exitCode = $LASTEXITCODE

    $logText = if (Test-Path $logOut) { Get-Content $logOut -Raw } else { "" }
    $result = $null
    if (Test-Path $jsonOut) {
        try { $result = Get-Content $jsonOut -Raw | ConvertFrom-Json } catch { $result = $null }
    }

    if ($exitCode -eq 0 -and $result -and $result.ok) {
        $script:LastOutputDir = [string]$result.output_dir
        $script:LastDocxReport = [string]$result.docx_report_path
        $openDocButton.Enabled = (Test-Path $script:LastDocxReport)
        $status.Text = "Completed $($result.symbol). Word report generated."
        $outputBox.Text = @"
Completed analysis.

Symbol: $($result.symbol)
Final decision: $($result.final_decision)

Word .docx report:
$($result.docx_report_path)

Output folder:
$($result.output_dir)

Warnings:
$($result.warnings -join "`r`n")
"@
    } else {
        $status.Text = "Analysis failed. See log below."
        $outputBox.Text = if ($result -and $result.error) { "$($result.error)`r`n`r`n$($result.traceback)" } else { $logText }
    }
    $runButton.Enabled = $true
})

[System.Windows.Forms.Application]::EnableVisualStyles()
[System.Windows.Forms.Application]::Run($form)
