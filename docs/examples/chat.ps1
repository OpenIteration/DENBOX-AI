# One question to the local API with PowerShell. Before: $env:DENBOX_KEY = '…'  (denbox keys new powershell)
$ErrorActionPreference = 'Stop'   # a refusal ends the script with an error
$url = if ($env:DENBOX_URL) { $env:DENBOX_URL } else { 'http://127.0.0.1:11633' }
$ask = @{ model = 'denbox'; max_tokens = 200; messages = @(@{ role = 'user'; content = 'Name three colours.' }) } | ConvertTo-Json -Depth 5
$answer = Invoke-RestMethod -Method Post -Uri "$url/v1/chat/completions" -Headers @{ Authorization = "Bearer $env:DENBOX_KEY" } -ContentType 'application/json; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes($ask))
$answer.choices[0].message.content
