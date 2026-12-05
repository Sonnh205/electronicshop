$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$python = Join-Path $projectRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    $pythonCommand = Get-Command python -ErrorAction SilentlyContinue
    if (-not $pythonCommand) {
        throw "Python was not found. Install Python or create the project .venv first."
    }
    $python = $pythonCommand.Source
}

$tmnCode = (Read-Host "Enter the 8-character VNPAY_TMN_CODE").Trim()
if ($tmnCode -notmatch '^[A-Za-z0-9]{8}$') {
    throw "TMN Code must be exactly 8 letters or digits, as issued by VNPAY."
}

$secureSecret = Read-Host "Enter VNPAY_HASH_SECRET (input is hidden)" -AsSecureString
if ($secureSecret.Length -eq 0) {
    throw "Hash Secret cannot be empty."
}
$secretPointer = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($secureSecret)
try {
    $env:VNPAY_HASH_SECRET = [Runtime.InteropServices.Marshal]::PtrToStringBSTR($secretPointer)
}
finally {
    [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($secretPointer)
}

$publicBaseUrl = (Read-Host "Public HTTPS base URL for VNPay return (Enter for localhost)").Trim().TrimEnd("/")
if ($publicBaseUrl -and $publicBaseUrl -notmatch '^https://') {
    Remove-Item Env:VNPAY_HASH_SECRET -ErrorAction SilentlyContinue
    throw "The public base URL must start with https://."
}

$port = 5080
if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) {
    Remove-Item Env:VNPAY_HASH_SECRET -ErrorAction SilentlyContinue
    throw "Port 5080 is already in use. Stop the existing app, then restart it with ngrok http 5080."
}

$env:VNPAY_TMN_CODE = $tmnCode
$env:VNPAY_PAY_URL = "https://sandbox.vnpayment.vn/paymentv2/vpcpay.html"
if ($publicBaseUrl) {
    $env:VNPAY_RETURN_URL = "$publicBaseUrl/payment/vnpay/return"
}
else {
    $env:VNPAY_RETURN_URL = "http://localhost:$port/payment/vnpay/return"
}

Set-Location $projectRoot
Write-Host "Starting the shop at http://127.0.0.1:$port. Press Ctrl+C to stop."
$runner = "from run import app; app.run(host='127.0.0.1', port=$port, debug=False, use_reloader=False)"
try {
    & $python -c $runner
}
finally {
    Remove-Item Env:VNPAY_HASH_SECRET -ErrorAction SilentlyContinue
    Remove-Item Env:VNPAY_TMN_CODE -ErrorAction SilentlyContinue
    Remove-Item Env:VNPAY_RETURN_URL -ErrorAction SilentlyContinue
    Remove-Item Env:VNPAY_PAY_URL -ErrorAction SilentlyContinue
}
