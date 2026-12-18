$project = Join-Path $PSScriptRoot '..\app\Harmonize\Harmonize\Harmonize.csproj'
dotnet build $project -c Debug -f net10.0-windows10.0.19041.0 -p:WindowsPackageType=None
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

$exe = Get-ChildItem (Join-Path $PSScriptRoot '..\app\Harmonize\Harmonize\bin\Debug\net10.0-windows10.0.19041.0') -Filter Harmonize.exe -Recurse | Select-Object -First 1
if (-not $exe) { throw 'Harmonize.exe was not found after the build.' }
& $exe.FullName
