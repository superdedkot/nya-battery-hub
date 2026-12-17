$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [System.Text.UTF8Encoding]::new($false)
$all = @(Get-PnpDevice -Class Bluetooth -ErrorAction Stop)
$present = @{}
Get-PnpDevice -Class Bluetooth -PresentOnly -ErrorAction Stop | ForEach-Object { $present[$_.InstanceId] = $true }
$rows = @()
$warnings = @()
foreach ($device in $all) {
    # Physical Bluetooth endpoints only: exclude protocol/service duplicates.
    if ($device.InstanceId -notmatch '^(BTHENUM|BTHLE)\\DEV_') { continue }
    try {
        $props = @(Get-PnpDeviceProperty -InstanceId $device.InstanceId -KeyName 'DEVPKEY_Device_ContainerId','{104EA319-6EE2-4701-BD47-8DDBF425BBE5} 2' -ErrorAction SilentlyContinue)
        $container = ($props | Where-Object KeyName -eq 'DEVPKEY_Device_ContainerId' | Select-Object -First 1).Data
        $battery = $props | Where-Object { $_.KeyName -match 'Battery' -or $_.KeyName -eq '{104EA319-6EE2-4701-BD47-8DDBF425BBE5} 2' } | Select-Object -First 1
        $rows += [pscustomobject]@{
            id = $device.InstanceId; name = $device.FriendlyName
            container = [string]$container; present = [bool]$present[$device.InstanceId]
            battery = $(if ($null -ne $battery) { $battery.Data } else { $null })
            source = $(if ($null -ne $battery) { $battery.KeyName } else { '' })
        }
    } catch { $warnings += "Не удалось прочитать свойства: $($device.FriendlyName)" }
}
# Battery properties can belong to child nodes in the same device container.
$cache = @{}
foreach ($row in $rows) {
    if ($null -ne $row.battery -or -not $row.container) { continue }
    foreach ($child in $all) {
        if ($child.InstanceId -notmatch '^(BTH|HID)') { continue }
        try {
            if (-not $cache.ContainsKey($child.InstanceId)) {
                $cache[$child.InstanceId] = @(Get-PnpDeviceProperty -InstanceId $child.InstanceId -KeyName 'DEVPKEY_Device_ContainerId','{104EA319-6EE2-4701-BD47-8DDBF425BBE5} 2' -ErrorAction SilentlyContinue)
            }
            $props = $cache[$child.InstanceId]
            $container = ($props | Where-Object KeyName -eq 'DEVPKEY_Device_ContainerId' | Select-Object -First 1).Data
            if ([string]$container -ne $row.container) { continue }
            $battery = $props | Where-Object { $_.KeyName -match 'Battery' -or $_.KeyName -eq '{104EA319-6EE2-4701-BD47-8DDBF425BBE5} 2' } | Select-Object -First 1
            if ($null -ne $battery) { $row.battery = $battery.Data; $row.source = $battery.KeyName; break }
        } catch { }
    }
}
ConvertTo-Json -Depth 5 -Compress -InputObject @{ devices = @($rows); warnings = @($warnings) }