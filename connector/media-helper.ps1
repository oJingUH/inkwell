# Inkwell media helper - resident child process speaking JSON lines.
# Reads Windows media sessions (SMTC) + system volume (Core Audio), emits one
# state JSON line per tick on stdout and accepts commands on stdin.
param()
$ErrorActionPreference = 'Continue'
$ProgressPreference = 'SilentlyContinue'
try { $OutputEncoding = New-Object System.Text.UTF8Encoding($false) } catch { }
try { [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding($false) } catch { }

Add-Type -AssemblyName System.Runtime.WindowsRuntime

$cs = @'
using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Runtime.InteropServices;
using System.Threading;

public static class StdinLines
{
    static readonly ConcurrentQueue<string> Q = new ConcurrentQueue<string>();
    static Thread _t;
    static readonly object _lock = new object();
    public static void Start()
    {
        lock (_lock)
        {
            if (_t != null) return;
            _t = new Thread(delegate()
            {
                try
                {
                    string line;
                    while ((line = Console.In.ReadLine()) != null)
                    {
                        if (line.Length > 0) Q.Enqueue(line);
                    }
                }
                catch { }
            });
            _t.IsBackground = true;
            _t.Start();
        }
    }
    public static bool TryDequeue(out string line)
    {
        return Q.TryDequeue(out line);
    }
}

public static class AudioVol
{
    [ComImport, Guid("BCDE0395-E52F-467C-8E3D-C4579291692E")]
    class MMDeviceEnumeratorComObject { }

    [Guid("A95664D2-9614-4F35-A746-DE8DB63617E6"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IMMDeviceEnumerator
    {
        [PreserveSig] int EnumAudioEndpoints(int dataFlow, int stateMask, out IntPtr devices);
        [PreserveSig] int GetDefaultAudioEndpoint(int dataFlow, int role, out IMMDevice device);
    }

    [Guid("D666063F-1587-4E43-81F1-B948E807363F"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IMMDevice
    {
        [PreserveSig] int Activate(ref Guid iid, int clsCtx, IntPtr activationParams, [MarshalAs(UnmanagedType.IUnknown)] out object iface);
    }

    [Guid("5CDF2C82-841E-4546-9722-0CF74078229A"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
    interface IAudioEndpointVolume
    {
        [PreserveSig] int RegisterControlChangeNotify(IntPtr pNotify);
        [PreserveSig] int UnregisterControlChangeNotify(IntPtr pNotify);
        [PreserveSig] int GetChannelCount(out uint count);
        [PreserveSig] int SetMasterVolumeLevel(float level, ref Guid ctx);
        [PreserveSig] int SetMasterVolumeLevelScalar(float level, ref Guid ctx);
        [PreserveSig] int GetMasterVolumeLevel(out float level);
        [PreserveSig] int GetMasterVolumeLevelScalar(out float level);
        [PreserveSig] int SetChannelVolumeLevel(uint ch, float level, ref Guid ctx);
        [PreserveSig] int SetChannelVolumeLevelScalar(uint ch, float level, ref Guid ctx);
        [PreserveSig] int GetChannelVolumeLevel(uint ch, out float level);
        [PreserveSig] int GetChannelVolumeLevelScalar(uint ch, out float level);
        [PreserveSig] int SetMute([MarshalAs(UnmanagedType.Bool)] bool mute, ref Guid ctx);
        [PreserveSig] int GetMute([MarshalAs(UnmanagedType.Bool)] out bool mute);
    }

    static IAudioEndpointVolume _ep;
    static bool _tried;
    static string _err = "";

    static void Ensure()
    {
        if (_ep != null) return;
        if (_tried) throw new InvalidOperationException(_err);
        _tried = true;
        try
        {
            object comObj = new MMDeviceEnumeratorComObject();
            IMMDeviceEnumerator en = (IMMDeviceEnumerator)comObj;
            IMMDevice dev = null;
            int hr = en.GetDefaultAudioEndpoint(0, 1, out dev);
            if (hr != 0 || dev == null) throw new Exception("no default render endpoint hr=" + hr);
            Guid iid = typeof(IAudioEndpointVolume).GUID;
            object iface = null;
            hr = dev.Activate(ref iid, 23, IntPtr.Zero, out iface);
            if (hr != 0 || iface == null) throw new Exception("activate failed hr=" + hr);
            _ep = (IAudioEndpointVolume)iface;
        }
        catch (Exception ex)
        {
            _err = ex.Message;
            throw;
        }
    }

    public static bool Available()
    {
        try { Ensure(); return true; } catch { return false; }
    }

    public static float GetVolume()
    {
        Ensure();
        float v = 0f;
        Guid g = Guid.Empty;
        int hr = _ep.GetMasterVolumeLevelScalar(out v);
        if (hr != 0) throw new Exception("GetMasterVolumeLevelScalar hr=" + hr);
        return v;
    }

    public static bool GetMuted()
    {
        Ensure();
        bool m = false;
        Guid g = Guid.Empty;
        int hr = _ep.GetMute(out m);
        if (hr != 0) throw new Exception("GetMute hr=" + hr);
        return m;
    }

    public static void SetVolumeScalar(float level)
    {
        Ensure();
        Guid g = Guid.Empty;
        int hr = _ep.SetMasterVolumeLevelScalar(level, ref g);
        if (hr != 0) throw new Exception("SetMasterVolumeLevelScalar hr=" + hr);
    }

    public static void SetMuted(bool mute)
    {
        Ensure();
        Guid g = Guid.Empty;
        int hr = _ep.SetMute(mute, ref g);
        if (hr != 0) throw new Exception("SetMute hr=" + hr);
    }
}
'@
Add-Type -TypeDefinition $cs -Language CSharp

[StdinLines]::Start()

$script:asTaskGeneric = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'
})[0]
function Await($WinRtTask, $ResultType) {
    if ($null -eq $WinRtTask) { return $null }
    $m = $script:asTaskGeneric.MakeGenericMethod($ResultType)
    $t = $m.Invoke($null, @($WinRtTask))
    $t.Wait(-1) | Out-Null
    return $t.Result
}
$script:asStreamM = ([System.IO.WindowsRuntimeStreamExtensions].GetMethods() | Where-Object {
    $_.Name -eq 'AsStreamForRead' -and $_.GetParameters().Count -eq 1
})[0]

$script:mgrType = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager, Windows.Media.Control, ContentType=WindowsRuntime]
$script:mpType = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionMediaProperties, Windows.Media.Control, ContentType=WindowsRuntime]
$script:stType = [Windows.Storage.Streams.IRandomAccessStreamWithContentType, Windows.Storage.Streams, ContentType=WindowsRuntime]

$script:artDir = Join-Path $env:LOCALAPPDATA 'Inkwell\art'
try { if (-not (Test-Path -LiteralPath $script:artDir)) { New-Item -ItemType Directory -Path $script:artDir -Force | Out-Null } } catch { }

$script:mgr = $null
$script:session = $null
$script:lastArtKey = ''
$script:artHash = $null
$script:artFile = $null
$script:tickMs = 500
$script:maxArt = 20

function Get-Manager {
    if ($null -eq $script:mgr) {
        try {
            $script:mgr = Await ($script:mgrType::RequestAsync()) $script:mgrType
        } catch { $script:mgr = $null }
    }
    return $script:mgr
}

function Get-PlayingFlag($pb) {
    if ($null -eq $pb) { return $false }
    $s = [string]$pb.PlaybackStatus
    return ($s -eq 'Playing' -or $s -eq '4')
}

function Select-Session($mgr) {
    $sessions = @()
    try { $sessions = @($mgr.GetSessions()) } catch { $sessions = @() }
    if ($sessions.Count -eq 0) { return $null }
    foreach ($s in $sessions) {
        try {
            $pb = $s.GetPlaybackInfo()
            if (Get-PlayingFlag $pb) { return $s }
        } catch { }
    }
    try {
        $cur = $mgr.GetCurrentSession()
        if ($null -ne $cur) { return $cur }
    } catch { }
    return $sessions[0]
}

function Ext-ForBytes($bytes) {
    if ($null -eq $bytes -or $bytes.Length -lt 4) { return 'jpg' }
    $b0 = $bytes[0]; $b1 = $bytes[1]; $b2 = $bytes[2]; $b3 = $bytes[3]
    if ($b0 -eq 0x89 -and $b1 -eq 0x50 -and $b2 -eq 0x4E -and $b3 -eq 0x47) { return 'png' }
    if ($b0 -eq 0xFF -and $b1 -eq 0xD8) { return 'jpg' }
    if ($b0 -eq 0x47 -and $b1 -eq 0x49 -and $b2 -eq 0x46) { return 'gif' }
    if ($b0 -eq 0x52 -and $b1 -eq 0x49 -and $b2 -eq 0x46 -and $b3 -eq 0x46 -and $bytes.Length -ge 12 -and $bytes[8] -eq 0x57 -and $bytes[9] -eq 0x45 -and $bytes[10] -eq 0x42 -and $bytes[11] -eq 0x50) { return 'webp' }
    return 'jpg'
}

function Prune-Art {
    try {
        $files = @(Get-ChildItem -LiteralPath $script:artDir -File -ErrorAction SilentlyContinue | Sort-Object LastWriteTime -Descending)
        if ($files.Count -gt $script:maxArt) {
            for ($i = $script:maxArt; $i -lt $files.Count; $i++) {
                try { Remove-Item -LiteralPath $files[$i].FullName -Force -ErrorAction SilentlyContinue } catch { }
            }
        }
    } catch { }
}

function Update-Art($mp, $key) {
    if ($key -eq $script:lastArtKey -and $null -ne $script:artHash) { return }
    $script:lastArtKey = $key
    $hash = $null
    $file = $null
    try {
        $thumb = $mp.Thumbnail
        if ($null -ne $thumb) {
            $st = Await ($thumb.OpenReadAsync()) $script:stType
            if ($null -ne $st) {
                $net = $script:asStreamM.Invoke($null, @($st))
                $ms = New-Object System.IO.MemoryStream
                $net.CopyTo($ms)
                $net.Dispose()
                try { $st.Dispose() } catch { }
                $bytes = $ms.ToArray()
                if ($bytes.Length -gt 0) {
                    $sha = [System.Security.Cryptography.SHA1]::Create()
                    $hb = $sha.ComputeHash($bytes)
                    $sb = New-Object System.Text.StringBuilder
                    for ($i = 0; $i -lt 8; $i++) { [void]$sb.Append($hb[$i].ToString('x2')) }
                    $hash = $sb.ToString()
                    $ext = Ext-ForBytes $bytes
                    $path = Join-Path $script:artDir ($hash + '.' + $ext)
                    if (-not (Test-Path -LiteralPath $path)) {
                        [System.IO.File]::WriteAllBytes($path, $bytes)
                        Prune-Art
                    }
                    $file = $path
                }
                try { $ms.Dispose() } catch { }
            }
        }
    } catch {
        $hash = $null; $file = $null
    }
    $script:artHash = $hash
    $script:artFile = $file
}

function Get-Media($mgr) {
    $s = Select-Session $mgr
    $script:session = $s
    if ($null -eq $s) {
        $script:lastArtKey = ''
        $script:artHash = $null
        $script:artFile = $null
        return $null
    }
    $pb = $null
    try { $pb = $s.GetPlaybackInfo() } catch { $pb = $null }
    $playing = Get-PlayingFlag $pb
    $canSeek = $false
    try { if ($null -ne $pb.Controls) { $canSeek = [bool]$pb.Controls.IsPlaybackPositionEnabled } } catch { $canSeek = $false }
    $mp = $null
    try { $mp = Await ($s.TryGetMediaPropertiesAsync()) $script:mpType } catch { $mp = $null }
    if ($null -eq $mp) { return $null }
    $title = ''
    $artist = ''
    $album = ''
    try { if ($null -ne $mp.Title) { $title = [string]$mp.Title } } catch { }
    try { if ($null -ne $mp.Artist) { $artist = [string]$mp.Artist } } catch { }
    try { if ($null -ne $mp.AlbumTitle) { $album = [string]$mp.AlbumTitle } } catch { }
    $posMs = 0
    $durMs = 0
    try {
        $tl = $s.GetTimelineProperties()
        $start = [double]$tl.StartTime.TotalMilliseconds
        $end = [double]$tl.EndTime.TotalMilliseconds
        $pos = [double]$tl.Position.TotalMilliseconds
        if ($playing) {
            try {
                $elapsed = ([DateTimeOffset]::UtcNow - $tl.LastUpdatedTime).TotalMilliseconds
                if ($elapsed -gt 0 -and $elapsed -lt 120000) { $pos = $pos + $elapsed }
            } catch { }
        }
        if ($end -gt 0) {
            $durMs = [int][Math]::Max(0, ($end - $start))
            if ($pos -gt $end) { $pos = $end }
        }
        if ($pos -lt 0) { $pos = 0 }
        $posMs = [int]$pos
    } catch { }
    $key = $title + '|' + $artist + '|' + $album
    Update-Art $mp $key
    $m = [ordered]@{
        title = $title
        artist = $artist
        album = $album
        playing = [bool]$playing
        posMs = $posMs
        durMs = $durMs
        canSeek = [bool]$canSeek
        artHash = $script:artHash
        artFile = $script:artFile
    }
    return $m
}

function Get-VolumeInfo {
    $info = [ordered]@{ volume = 0; muted = $false; canControl = $false }
    try {
        if ([AudioVol]::Available()) {
            $info.canControl = $true
            $v = 0.0
            try { $v = [double][AudioVol]::GetVolume() } catch { $v = 0.0 }
            $lvl = [int][Math]::Round($v * 100.0)
            if ($lvl -lt 0) { $lvl = 0 }
            if ($lvl -gt 100) { $lvl = 100 }
            $info.volume = $lvl
            $info.muted = [bool][AudioVol]::GetMuted()
        }
    } catch { }
    return $info
}

function Handle-Command($line) {
    $cmd = $null
    try { $cmd = $line | ConvertFrom-Json } catch { return }
    if ($null -eq $cmd -or $null -eq $cmd.cmd) { return }
    $name = [string]$cmd.cmd
    if ($name -eq 'volume') {
        try {
            if ($null -ne $cmd.level) {
                $lvl = [double]$cmd.level
                if ($lvl -lt 0) { $lvl = 0 }
                if ($lvl -gt 100) { $lvl = 100 }
                [AudioVol]::SetVolumeScalar([float]($lvl / 100.0))
            }
            if ($null -ne $cmd.mute) {
                [AudioVol]::SetMuted([bool]$cmd.mute)
            }
        } catch { }
        return
    }
    $mgr = Get-Manager
    if ($null -eq $mgr) { return }
    $s = $script:session
    if ($null -eq $s) {
        try { $s = Select-Session $mgr } catch { $s = $null }
    }
    if ($null -eq $s) { return }
    try {
        if ($name -eq 'playpause') {
            $op = $s.TryTogglePlayPauseAsync()
            $null = Await $op ([bool])
        } elseif ($name -eq 'next') {
            $op = $s.TrySkipNextAsync()
            $null = Await $op ([bool])
        } elseif ($name -eq 'prev') {
            $op = $s.TrySkipPreviousAsync()
            $null = Await $op ([bool])
        } elseif ($name -eq 'seek') {
            $ms = 0
            if ($null -ne $cmd.ms) { $ms = [long]$cmd.ms }
            if ($ms -lt 0) { $ms = 0 }
            $op = $s.TryChangePlaybackPositionAsync([long]($ms * 10000))
            $null = Await $op ([bool])
        }
    } catch { }
}

function Write-State {
    $mgr = Get-Manager
    $media = $null
    if ($null -ne $mgr) {
        try { $media = Get-Media $mgr } catch { $media = $null }
    }
    $vi = Get-VolumeInfo
    $state = [ordered]@{
        ok = $true
        media = $media
        volume = $vi.volume
        muted = $vi.muted
        canControl = $vi.canControl
    }
    try {
        $json = $state | ConvertTo-Json -Compress -Depth 6
        [Console]::Out.WriteLine($json)
        [Console]::Out.Flush()
    } catch { }
}

while ($true) {
    $line = $null
    $had = $false
    while ([StdinLines]::TryDequeue([ref]$line)) {
        Handle-Command $line
        $had = $true
    }
    Write-State
    $deadline = [DateTime]::UtcNow.AddMilliseconds($script:tickMs)
    while ([DateTime]::UtcNow -lt $deadline) {
        $line = $null
        while ([StdinLines]::TryDequeue([ref]$line)) {
            Handle-Command $line
            $had = $true
        }
        if ($had) { break }
        Start-Sleep -Milliseconds 25
    }
}
