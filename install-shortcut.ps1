$ErrorActionPreference='Stop'
$target=Join-Path $PSScriptRoot '.venv\Scripts\pythonw.exe'
if (!(Test-Path $target)){throw 'Python environment missing'}
$desktop=[Environment]::GetFolderPath('DesktopDirectory')
$link=(New-Object -ComObject WScript.Shell).CreateShortcut((Join-Path $desktop 'FrameForge Studio.lnk'))
$link.TargetPath=$target
$link.Arguments='"'+(Join-Path $PSScriptRoot 'launch.pyw')+'"'
$link.WorkingDirectory=$PSScriptRoot
$link.Description='FrameForge Studio'
$link.Save()