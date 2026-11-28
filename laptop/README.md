# Laptop helper (Windows)

The RRC blocks cloud servers, so a laptop on home internet fetches the daily file at
12:20 AM and uploads it to GitHub; GitHub then updates the app. Sleeping is fine
(it wakes the laptop), but it must be plugged in and not shut down.

1. Install Python from python.org (check "Add Python to PATH").
2. Download this repository: GitHub > Code > Download ZIP, unzip to e.g. C:\PadRunner.
3. Create a token: github.com/settings/personal-access-tokens/new
   - Name: PadRunner laptop, Expiration: 1 year
   - Repository access: Only select repositories > PadRunner
   - Permissions > Repository > Contents: Read and write
   - Generate, copy it.
4. Right-click laptop\setup.ps1 > Run with PowerShell, paste the token when asked.
   If Windows blocks the script, first run in PowerShell:
   Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
