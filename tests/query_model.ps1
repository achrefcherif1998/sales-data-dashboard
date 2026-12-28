# Run a command against the model of the report currently open in Power BI Desktop.
#   -Refresh        reload the data
#   -QueryFile x    run the DAX in that file and print the result rows as JSON
param([string]$QueryFile, [switch]$Refresh)
$ErrorActionPreference = "Stop"

$process = Get-Process msmdsrv -ErrorAction SilentlyContinue | Select-Object -First 1
if (-not $process) { throw "Open dashboard\sales.pbip in Power BI Desktop first." }
$port = (Get-NetTCPConnection -OwningProcess $process.Id -State Listen | Select-Object -First 1).LocalPort

# The client library ships with Power BI Desktop (Store version).
$dll = Join-Path (Get-AppxPackage Microsoft.MicrosoftPowerBIDesktop).InstallLocation "bin\Microsoft.PowerBI.AdomdClient.dll"
[void][System.Reflection.Assembly]::LoadFrom($dll)
$connection = New-Object Microsoft.AnalysisServices.AdomdClient.AdomdConnection("Data Source=localhost:$port")
$connection.Open()
try {
    $command = $connection.CreateCommand()
    if ($Refresh) {
        $command.CommandText = 'SELECT [CATALOG_NAME] FROM $SYSTEM.DBSCHEMA_CATALOGS'
        $reader = $command.ExecuteReader()
        [void]$reader.Read()
        $database = $reader.GetString(0)
        $reader.Close()
        $command.CommandText = '{"refresh":{"type":"full","objects":[{"database":"' + $database + '"}]}}'
        [void]$command.ExecuteNonQuery()
        "Refreshed"
    }
    if ($QueryFile) {
        $command.CommandText = Get-Content $QueryFile -Raw
        $reader = $command.ExecuteReader()
        $rows = @()
        while ($reader.Read()) {
            $row = [ordered]@{}
            for ($i = 0; $i -lt $reader.FieldCount; $i++) { $row[$reader.GetName($i)] = $reader.GetValue($i) }
            $rows += [pscustomobject]$row
        }
        $reader.Close()
        ConvertTo-Json @($rows) -Compress
    }
}
finally { $connection.Close() }
