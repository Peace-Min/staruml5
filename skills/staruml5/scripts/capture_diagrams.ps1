<#
.SYNOPSIS
  Export diagrams of a StarUML 5.0 project (.uml) as PNG, drawn by StarUML itself.

.DESCRIPTION
  Starts its own minimized copy of StarUML 5.0 through COM automation, opens the project,
  and asks StarUML to render each diagram (IDiagramView.ExportDiagramAsBitmap).
  The picture is what StarUML draws, including its own layout fix-ups, so it is the
  right thing to review after staruml5_edit.py wrote a file.

  Needs StarUML 5.0 installed and registered on this machine. Never saves the project.

  If StarUML is already open, COM connects to that window instead of starting a copy.
  Then the script only works when that window has this same project open (it exports
  from it and leaves it alone). With another project open it stops and changes nothing.

  This file is ASCII only on purpose: Windows PowerShell 5.1 reads a script without a
  BOM in the ANSI code page, which would garble Korean text in it.

.EXAMPLE
  powershell -NoProfile -ExecutionPolicy Bypass -File capture_diagrams.ps1 model.uml -List
  powershell -NoProfile -ExecutionPolicy Bypass -File capture_diagrams.ps1 model.uml -OutDir shots
  powershell -NoProfile -ExecutionPolicy Bypass -File capture_diagrams.ps1 model.uml -OutDir shots -Kind UMLSequenceDiagram
  powershell -NoProfile -ExecutionPolicy Bypass -File capture_diagrams.ps1 model.uml -OutDir shots -Guid 8TdxFQo9SKuPiZKbCk9pzgAA
  powershell -NoProfile -ExecutionPolicy Bypass -File capture_diagrams.ps1 model.uml -OutDir shots -NameLike "*Loan*"
  powershell -NoProfile -ExecutionPolicy Bypass -File capture_diagrams.ps1 model.uml -OutDir shots -Kind UMLSequenceDiagram -Check

.NOTES
  Exit codes: 0 ok, 1 unexpected error, 2 bad arguments, 3 StarUML not registered,
              4 StarUML did not answer in time, 5 StarUML is open with another project.
#>
param(
    [Parameter(Position = 0)][string]$Project,
    [string]$OutDir,
    [string]$Kind,                 # e.g. UMLSequenceDiagram, UMLClassDiagram
    [string[]]$Guid,               # diagram guid(s); ASCII, so safe to pass on any command line
    [string]$NameLike,             # wildcard on the diagram name, e.g. "*Loan*"
    [switch]$List,                 # only list diagrams, export nothing
    [switch]$Check,                # sequence and class diagrams: report overlaps, from the geometry StarUML computed
    [int]$TimeoutSec = 180,
    [switch]$SelfTest              # check the parts that do not need StarUML
)

$ErrorActionPreference = 'Stop'
$ProgId = 'StarUML.StarUMLApplication'
try { [Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch { }
Add-Type -AssemblyName System.Drawing
Add-Type -Namespace StarUmlCapture -Name Win -MemberDefinition '[DllImport("user32.dll")] public static extern bool ShowWindow(IntPtr handle, int command); [DllImport("user32.dll")] public static extern uint GetWindowThreadProcessId(IntPtr handle, out uint processId);'
Add-Type -TypeDefinition @'
using System;
using System.Drawing;
using System.Runtime.InteropServices;
namespace StarUmlCapture {
    public static class Shot {
        [StructLayout(LayoutKind.Sequential)] struct RECT { public int Left, Top, Right, Bottom; }
        [StructLayout(LayoutKind.Sequential)] struct POINT { public int X, Y; }
        [StructLayout(LayoutKind.Sequential)] struct PLACEMENT { public int length, flags, showCmd; public POINT min, max; public RECT normal; }
        [DllImport("user32.dll")] static extern bool SetWindowPlacement(IntPtr h, ref PLACEMENT p);
        [DllImport("user32.dll")] static extern bool PrintWindow(IntPtr h, IntPtr dc, uint flags);
        [DllImport("user32.dll")] static extern bool GetWindowRect(IntPtr h, out RECT r);
        delegate bool EnumProc(IntPtr h, IntPtr data);
        [DllImport("user32.dll")] static extern bool EnumWindows(EnumProc f, IntPtr data);
        [DllImport("user32.dll")] static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
        [DllImport("user32.dll", CharSet = CharSet.Unicode)] static extern int GetClassName(IntPtr h, System.Text.StringBuilder s, int n);
        [DllImport("user32.dll")] static extern IntPtr GetWindow(IntPtr h, uint cmd);
        // A Delphi program has a hidden application window (the one COM reports) and a main form
        // owned by it. Only the main form draws the diagram.
        public static IntPtr MainForm(uint processId) {
            IntPtr found = IntPtr.Zero;
            EnumWindows(delegate (IntPtr h, IntPtr data) {
                uint pid; GetWindowThreadProcessId(h, out pid);
                if (pid != processId) return true;
                System.Text.StringBuilder name = new System.Text.StringBuilder(256);
                GetClassName(h, name, 256);
                if (name.ToString() == "TApplication") return true;
                if (GetWindow(h, 4) == IntPtr.Zero) return true;     // GW_OWNER: the main form is owned
                if (name.ToString().StartsWith("TMain")) { found = h; return false; }
                if (found == IntPtr.Zero) found = h;
                return true;
            }, IntPtr.Zero);
            return found;
        }
        // Shows the window off the screen without activating it, so nothing flashes in front of
        // the user, and draws it into a bitmap.
        public static Bitmap Take(IntPtr h, int width, int height) {
            PLACEMENT p = new PLACEMENT();
            p.length = Marshal.SizeOf(typeof(PLACEMENT));
            p.showCmd = 4;
            p.normal.Left = -width - 200; p.normal.Top = 0; p.normal.Right = -200; p.normal.Bottom = height;
            SetWindowPlacement(h, ref p);
            System.Threading.Thread.Sleep(1500);
            RECT r; GetWindowRect(h, out r);
            Bitmap b = new Bitmap(Math.Max(1, r.Right - r.Left), Math.Max(1, r.Bottom - r.Top));
            using (Graphics g = Graphics.FromImage(b)) { IntPtr dc = g.GetHdc(); PrintWindow(h, dc, 2); g.ReleaseHdc(dc); }
            return b;
        }
    }
}
'@ -ReferencedAssemblies System.Drawing

function Get-SafeFileName([string]$Text) {
    $invalid = [System.IO.Path]::GetInvalidFileNameChars()
    $clean = -join ($Text.ToCharArray() | ForEach-Object { if ($invalid -contains $_) { '_' } else { $_ } })
    $clean = $clean.Trim().TrimEnd('.')
    if ($clean.Length -gt 60) { $clean = $clean.Substring(0, 60) }
    if ($clean -eq '') { $clean = 'diagram' }
    return $clean
}

function Convert-BmpToPng([string]$BmpPath, [string]$PngPath) {
    # StarUML only writes BMP, JPEG or metafile. PNG is lossless and readable by an LLM.
    $image = [System.Drawing.Image]::FromFile($BmpPath)
    try {
        $size = @{ Width = $image.Width; Height = $image.Height }
        $image.Save($PngPath, [System.Drawing.Imaging.ImageFormat]::Png)
    }
    finally { $image.Dispose() }
    return $size
}

function Test-BoxOverlap($a, $b) {
    return ($a.l -lt $b.r) -and ($b.l -lt $a.r) -and ($a.t -lt $b.b) -and ($b.t -lt $a.b)
}

function Get-LabelOverlaps($diagramView) {
    # A .uml file does not store where a message label ends up: StarUML works that out while
    # drawing, from the font. So ask StarUML for the boxes, after it has drawn the diagram.
    $labels = @(); $segments = @(); $found = @()
    for ($k = 0; $k -lt $diagramView.GetOwnedViewCount(); $k++) {
        $shape = $diagramView.GetOwnedViewAt($k)
        if ($null -eq $shape) { continue }          # combined fragments come back empty
        $class = [string]$shape.GetClassName()
        if ($class -ne 'UMLSeqStimulusView' -and $class -ne 'UMLSeqMessageView') { continue }
        $name = [string]$shape.NameLabel.Text
        foreach ($slot in 'NameLabel', 'StereotypeLabel') {
            $label = $shape.$slot
            if ($null -eq $label -or -not $label.Visible -or [string]$label.Text -eq '') { continue }
            $labels += @{ text = [string]$label.Text; arrow = $k
                l = [int]$label.Left; t = [int]$label.Top
                r = [int]$label.Left + [int]$label.Width; b = [int]$label.Top + [int]$label.Height }
        }
        $points = $shape.Points
        for ($j = 0; $j + 1 -lt $points.GetPointCount(); $j++) {
            $x1 = [int]$points.GetPointX($j); $y1 = [int]$points.GetPointY($j)
            $x2 = [int]$points.GetPointX($j + 1); $y2 = [int]$points.GetPointY($j + 1)
            # A line has no area, so give it one pixel on each side.
            $segments += @{ text = $name
                l = [Math]::Min($x1, $x2) - 1; r = [Math]::Max($x1, $x2) + 1
                t = [Math]::Min($y1, $y2) - 1; b = [Math]::Max($y1, $y2) + 1 }
        }
    }
    for ($i = 0; $i -lt $labels.Count; $i++) {
        $on = @($segments | Where-Object { Test-BoxOverlap $labels[$i] $_ } | ForEach-Object { $_.text } | Select-Object -Unique)
        foreach ($text in $on) { $found += [ordered]@{ label = $labels[$i].text; on = 'arrow'; of = $text } }
        for ($j = $i + 1; $j -lt $labels.Count; $j++) {
            if (Test-BoxOverlap $labels[$i] $labels[$j]) { $found += [ordered]@{ label = $labels[$i].text; on = 'label'; of = $labels[$j].text } }
        }
    }
    return $found
}

function Test-SegmentInBox([double]$x1, [double]$y1, [double]$x2, [double]$y2, $box) {
    # Liang-Barsky clipping against the box shrunk by one pixel, so that a line which only
    # touches the border does not count.
    $u0 = 0.0; $u1 = 1.0; $dx = $x2 - $x1; $dy = $y2 - $y1
    $tests = @(@(-$dx, ($x1 - ($box.l + 1))), @($dx, (($box.r - 1) - $x1)), @(-$dy, ($y1 - ($box.t + 1))), @($dy, (($box.b - 1) - $y1)))
    foreach ($pq in $tests) {
        $p = [double]$pq[0]; $q = [double]$pq[1]
        if ($p -eq 0) { if ($q -lt 0) { return $false } }
        else {
            $u = $q / $p
            if ($p -lt 0) { if ($u -gt $u1) { return $false }; if ($u -gt $u0) { $u0 = $u } }
            else { if ($u -lt $u0) { return $false }; if ($u -lt $u1) { $u1 = $u } }
        }
    }
    return $true
}

function Test-SharedRun($a, $b) {
    # True when two arrows lie on top of each other for more than 25 pixels, which makes them
    # look like one arrow.
    for ($i = 0; $i + 1 -lt $a.path.Count; $i++) {
        for ($j = 0; $j + 1 -lt $b.path.Count; $j++) {
            foreach ($along in 0, 1) {
                $across = 1 - $along
                $p = $a.path[$i]; $q = $a.path[$i + 1]; $r = $b.path[$j]; $s = $b.path[$j + 1]
                if ($p[$across] -ne $q[$across] -or $r[$across] -ne $s[$across]) { continue }
                if ([Math]::Abs($p[$across] - $r[$across]) -gt 2) { continue }
                $low = [Math]::Max([Math]::Min($p[$along], $q[$along]), [Math]::Min($r[$along], $s[$along]))
                $high = [Math]::Min([Math]::Max($p[$along], $q[$along]), [Math]::Max($r[$along], $s[$along]))
                if ($high - $low -gt 25) { return $true }
            }
        }
    }
    return $false
}

function Get-ShapeOverlaps($diagramView, [bool]$apart = $false, [bool]$labelsOffLines = $false) {
    # Every kind but sequence diagrams: two boxes must not overlap, a line must not run
    # through a box it does not end at, and a label must not lie on a box. StarUML resizes the
    # boxes and moves the line ends while drawing, so the numbers come from StarUML and not from
    # the file. A swimlane holds other boxes and is crossed by lines on purpose, so it is
    # measured but left out of the tests.
    $script:LastUnmeasured = 0
    $boxes = @(); $holders = @(); $lines = @(); $labels = @(); $arrows = @(); $found = @()
    for ($k = 0; $k -lt $diagramView.GetOwnedViewCount(); $k++) {
        # StarUML has no automation class for object, signal and flow final boxes of an activity
        # diagram. They cannot be measured, so they are counted and reported instead. The system
        # boundary of a use case diagram has none either, but nothing needs to be tested for it.
        $shape = $null; try { $shape = $diagramView.GetOwnedViewAt($k) } catch { }
        if ($null -eq $shape) { if ($apart) { $script:LastUnmeasured++ }; continue }
        $name = ''; try { $name = [string]$shape.Model.Name } catch { }
        $points = $null; try { $points = $shape.Points } catch { }
        if ($null -eq $points) {
            $kind = ''; try { $kind = [string]$shape.GetClassName() } catch { }
            $box = @{ text = $name; kind = $kind; index = $k; l = [int]$shape.Left; t = [int]$shape.Top
                r = [int]$shape.Left + [int]$shape.Width; b = [int]$shape.Top + [int]$shape.Height }
            if ($kind -eq 'UMLColStimulusView' -or $kind -eq 'UMLColMessageView') {
                # A collaboration message is a short arrow beside its link with a label further out.
                # It is not a box: its own link runs right next to it on purpose.
                $arrows += $box
                foreach ($slot in 'NameLabel', 'StereotypeLabel') {
                    $label = $null; try { $label = $shape.$slot } catch { }
                    if ($null -eq $label -or -not $label.Visible -or [string]$label.Text -eq '') { continue }
                    $labels += @{ text = [string]$label.Text
                        l = [int]$label.Left; t = [int]$label.Top
                        r = [int]$label.Left + [int]$label.Width; b = [int]$label.Top + [int]$label.Height }
                }
                continue
            }
            if ($kind -eq 'UMLSwimlaneView') { $holders += $box } else { $boxes += $box }
            if ($kind -eq 'UMLInterfaceView') {
                # An interface drawn as a circle has its name below the circle, inside its own box.
                # A line that ends at the circle from below runs through that name, and the box test
                # above cannot see it, so the name is tested as a label of its own.
                $icon = $false; try { $icon = ([int]$shape.StereotypeDisplay -eq 1) } catch { }
                $label = $null; try { $label = $shape.NameCompartment.NameLabel } catch { }
                if ($icon -and $null -ne $label -and $label.Visible) {
                    $labels += @{ text = [string]$label.Text; owner = $k
                        l = [int]$label.Left; t = [int]$label.Top
                        r = [int]$label.Left + [int]$label.Width; b = [int]$label.Top + [int]$label.Height }
                }
            }
            continue
        }
        $from = ''; $to = ''
        try { $from = [string]$shape.Tail.Model.Name; $to = [string]$shape.Head.Model.Name } catch { }
        $path = @()
        for ($j = 0; $j -lt $points.GetPointCount(); $j++) { $path += , @([int]$points.GetPointX($j), [int]$points.GetPointY($j)) }
        $lines += @{ text = "$from -> $to"; path = $path }
        foreach ($slot in 'NameLabel', 'StereotypeLabel', 'PropertyLabel', 'HeadRoleNameLabel', 'TailRoleNameLabel', 'HeadMultiplicityLabel', 'TailMultiplicityLabel') {
            $label = $null; try { $label = $shape.$slot } catch { }
            if ($null -eq $label -or -not $label.Visible -or [string]$label.Text -eq '') { continue }
            $labels += @{ text = [string]$label.Text
                l = [int]$label.Left; t = [int]$label.Top
                r = [int]$label.Left + [int]$label.Width; b = [int]$label.Top + [int]$label.Height }
        }
    }
    # Kept for captures.json: the size StarUML gave each box after measuring its text.
    $script:LastBoxes = @(($boxes + $holders) | ForEach-Object { [ordered]@{ name = $_.text; kind = $_.kind; left = $_.l; top = $_.t; width = $_.r - $_.l; height = $_.b - $_.t } })
    for ($i = 0; $i -lt $boxes.Count; $i++) {
        for ($j = $i + 1; $j -lt $boxes.Count; $j++) {
            $a = $boxes[$i]; $b = $boxes[$j]
            if (-not (Test-BoxOverlap $a $b)) { continue }
            # One box wholly inside another is nesting (a class drawn inside a package).
            $nested = (($a.l -le $b.l) -and ($a.t -le $b.t) -and ($a.r -ge $b.r) -and ($a.b -ge $b.b)) -or (($b.l -le $a.l) -and ($b.t -le $a.t) -and ($b.r -ge $a.r) -and ($b.b -ge $a.b))
            if (-not $nested) { $found += [ordered]@{ label = $a.text; on = 'box'; of = $b.text; text = "box '$($a.text)' overlaps box '$($b.text)'" } }
        }
    }
    foreach ($line in $lines) {
        $first = $line.path[0]; $last = $line.path[$line.path.Count - 1]
        foreach ($box in $boxes) {
            # The boxes a line ends at hold its end points on their border.
            $own = $false
            foreach ($end in @($first, $last)) {
                if (($end[0] -ge $box.l - 3) -and ($end[0] -le $box.r + 3) -and ($end[1] -ge $box.t - 3) -and ($end[1] -le $box.b + 3)) { $own = $true }
            }
            if ($own) { continue }
            for ($j = 0; $j + 1 -lt $line.path.Count; $j++) {
                if (Test-SegmentInBox $line.path[$j][0] $line.path[$j][1] $line.path[$j + 1][0] $line.path[$j + 1][1] $box) {
                    $found += [ordered]@{ label = $line.text; on = 'line'; of = $box.text; text = "line '$($line.text)' runs through box '$($box.text)'" }
                    break
                }
            }
        }
    }
    for ($i = 0; $i -lt $arrows.Count; $i++) {
        foreach ($box in $boxes) {
            if (Test-BoxOverlap $arrows[$i] $box) { $found += [ordered]@{ label = $arrows[$i].text; on = 'box'; of = $box.text; text = "message arrow '$($arrows[$i].text)' lies on box '$($box.text)'" } }
        }
        for ($j = $i + 1; $j -lt $arrows.Count; $j++) {
            if (Test-BoxOverlap $arrows[$i] $arrows[$j]) { $found += [ordered]@{ label = $arrows[$i].text; on = 'arrow'; of = $arrows[$j].text; text = "message arrow '$($arrows[$i].text)' lies on message arrow '$($arrows[$j].text)'" } }
        }
        foreach ($label in $labels) {
            if ($label.text -notlike "*$($arrows[$i].text)*" -and (Test-BoxOverlap $arrows[$i] $label)) { $found += [ordered]@{ label = $label.text; on = 'arrow'; of = $arrows[$i].text; text = "label '$($label.text)' lies on message arrow '$($arrows[$i].text)'" } }
        }
    }
    # Class diagrams join their inheritance lines on purpose, so this is for activity and state diagrams only.
    for ($i = 0; $apart -and $i -lt $lines.Count; $i++) {
        for ($j = $i + 1; $j -lt $lines.Count; $j++) {
            if (Test-SharedRun $lines[$i] $lines[$j]) { $found += [ordered]@{ label = $lines[$i].text; on = 'line'; of = $lines[$j].text; text = "line '$($lines[$i].text)' lies on line '$($lines[$j].text)'" } }
        }
    }
    for ($i = 0; $i -lt $labels.Count; $i++) {
        foreach ($box in $boxes) {
            if ($null -ne $labels[$i].owner -and $labels[$i].owner -eq $box.index) { continue }
            if (Test-BoxOverlap $labels[$i] $box) { $found += [ordered]@{ label = $labels[$i].text; on = 'label-box'; of = $box.text; text = "label '$($labels[$i].text)' lies on box '$($box.text)'" } }
        }
        # A label on somebody else's line reads as if it belonged to that line.
        foreach ($line in $lines) {
            if (-not $labelsOffLines) { break }
            for ($j = 0; $j + 1 -lt $line.path.Count; $j++) {
                if (Test-SegmentInBox $line.path[$j][0] $line.path[$j][1] $line.path[$j + 1][0] $line.path[$j + 1][1] $labels[$i]) {
                    $found += [ordered]@{ label = $labels[$i].text; on = 'line'; of = $line.text; text = "label '$($labels[$i].text)' lies on line '$($line.text)'" }
                    break
                }
            }
        }
        for ($j = $i + 1; $j -lt $labels.Count; $j++) {
            if (Test-BoxOverlap $labels[$i] $labels[$j]) { $found += [ordered]@{ label = $labels[$i].text; on = 'label'; of = $labels[$j].text; text = "label '$($labels[$i].text)' lies on label '$($labels[$j].text)'" } }
        }
    }
    return $found
}

# Remembers the StarUML copy a run started, so the next run can clean up after a killed one.
$Marker = Join-Path ([System.IO.Path]::GetTempPath()) 'staruml_capture_own_copy.txt'

function Stop-LeftoverCopy {
    # A run that is killed (Ctrl+C, a tool timeout) cannot clean up and leaves its minimized
    # StarUML behind. The next run would connect to that copy and show a stale project.
    if (-not (Test-Path -LiteralPath $Marker)) { return }
    try {
        $parts = ([System.IO.File]::ReadAllText($Marker)).Trim().Split('|')
        $process = Get-Process -Id ([int]$parts[0]) -ErrorAction SilentlyContinue
        # The start time proves it is the same process and not a reused process id.
        if ($process -and $process.ProcessName -like 'StarUML*' -and "$($process.StartTime.Ticks)" -eq $parts[1]) {
            Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
            [void]$process.WaitForExit(5000)
            Write-Output "stopped the StarUML copy an interrupted earlier run left behind (pid $($process.Id))."
        }
    }
    catch { }
    Remove-Item -LiteralPath $Marker -Force -ErrorAction SilentlyContinue
}

function Get-StarUmlPids {
    return @(Get-Process -ErrorAction SilentlyContinue | Where-Object { $_.ProcessName -like 'StarUML*' } | ForEach-Object { $_.Id })
}

if ($SelfTest) {
    $dir = Join-Path ([System.IO.Path]::GetTempPath()) ("staruml_capture_selftest_" + [Guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $dir | Out-Null
    try {
        $bmp = Join-Path $dir 'a.bmp'
        $png = Join-Path $dir ((Get-SafeFileName 'a/b:c*d?.') + '.png')
        $bitmap = New-Object System.Drawing.Bitmap 120, 80
        $bitmap.Save($bmp, [System.Drawing.Imaging.ImageFormat]::Bmp)
        $bitmap.Dispose()
        $size = Convert-BmpToPng $bmp $png
        $header = [System.IO.File]::ReadAllBytes($png)[0..3]
        $ok = ($size.Width -eq 120) -and ($size.Height -eq 80) -and ($header[1] -eq 0x50) -and ((Split-Path $png -Leaf) -eq 'a_b_c_d_.png')
        Write-Output ("selftest: png conversion and file naming " + $(if ($ok) { 'ok' } else { 'FAILED' }))
        Write-Output ("selftest: StarUML registered on this machine: " + (Test-Path "Registry::HKEY_CLASSES_ROOT\$ProgId"))
        if (-not $ok) { exit 1 }
    }
    finally { Remove-Item -Recurse -Force $dir }
    exit 0
}

if (-not $Project) { Write-Error 'Give the path of a .uml project.' -ErrorAction Continue; exit 2 }
if (-not (Test-Path -LiteralPath $Project -PathType Leaf)) { Write-Error "Project not found: $Project" -ErrorAction Continue; exit 2 }
$projectPath = (Resolve-Path -LiteralPath $Project).ProviderPath
if ($List -and $Check) { Write-Error '-Check needs the diagrams to be drawn. Use it with -OutDir, not with -List.' -ErrorAction Continue; exit 2 }
if (-not $List -and -not $OutDir) { Write-Error 'Give -OutDir for the pictures, or use -List.' -ErrorAction Continue; exit 2 }

if (-not (Test-Path "Registry::HKEY_CLASSES_ROOT\$ProgId")) {
    Write-Error ("StarUML 5.0 is not registered on this machine (no COM class '$ProgId'). " +
        "Install StarUML 5.0, or run 'StarUML.exe /regserver' once as administrator.") -ErrorAction Continue
    exit 3
}

# "-Guid a,b" through -File arrives as one string. Split it so several diagrams can be picked at once.
if ($Guid) { $Guid = @($Guid | ForEach-Object { $_ -split ',' } | ForEach-Object { $_.Trim() } | Where-Object { $_ }) }

if (-not $List) {
    New-Item -ItemType Directory -Force -Path $OutDir | Out-Null
    $outPath = (Resolve-Path -LiteralPath $OutDir).ProviderPath
    # Numbering starts at 001 on every run, so pictures of an earlier run into the same folder would
    # mix with this one. Remove only the files the earlier run listed in its captures.json.
    $oldManifest = Join-Path $outPath 'captures.json'
    if (Test-Path -LiteralPath $oldManifest) {
        try {
            $old = [System.IO.File]::ReadAllText($oldManifest) | ConvertFrom-Json
            foreach ($one in @($old.diagrams)) {
                if (-not $one.file) { continue }
                $leaf = Split-Path -Leaf ([string]$one.file)
                $stale = Join-Path $outPath $leaf
                if (Test-Path -LiteralPath $stale -PathType Leaf) { Remove-Item -LiteralPath $stale -Force }
            }
        }
        catch { Write-Output "NOTE     could not read the earlier captures.json; older pictures may remain in $outPath" }
    }
}

$app = $null
$watchdog = $null
$started = @()
$exitCode = 0
$results = New-Object System.Collections.ArrayList
# StarUML is an ANSI program. Let it write to an ASCII path, then move the result with .NET.
$scratch = Join-Path ([System.IO.Path]::GetTempPath()) ("staruml_capture_" + [Guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $scratch | Out-Null
# Two runs at the same time would share one StarUML and mix up each other's projects, so a
# second run waits for the first. Windows releases the lock if a run is killed.
$lock = New-Object System.Threading.Mutex($false, 'Local\staruml_capture')
$locked = $false

try {
    try { $locked = $lock.WaitOne(600000) } catch [System.Threading.AbandonedMutexException] { $locked = $true }
    if (-not $locked) { throw 'another capture has been running for 10 minutes' }
    Stop-LeftoverCopy
    $before = Get-StarUmlPids
    $app = New-Object -ComObject $ProgId
    $started = @(Get-StarUmlPids | Where-Object { $before -notcontains $_ })
    $ownCopy = $started.Count -gt 0
    if (-not $ownCopy -and -not $app.Visible) {
        # Nobody can be working in an invisible StarUML. It is what a run killed during
        # start-up leaves behind (before the marker was written), so take it over.
        [uint32]$ownerId = 0
        [void][StarUmlCapture.Win]::GetWindowThreadProcessId([IntPtr]$app.Handle, [ref]$ownerId)
        if ($ownerId -ne 0) { $started = @([int]$ownerId); $ownCopy = $true }
    }
    $ready = $true

    if ($ownCopy) {
        $own = Get-Process -Id $started[0] -ErrorAction SilentlyContinue
        if ($own) { [System.IO.File]::WriteAllText($Marker, "$($own.Id)|$($own.StartTime.Ticks)") }
        # A StarUML that shows a message box would block the COM call forever.
        # The watchdog ends the copy this script started, which makes the blocked call fail.
        $watchdog = Start-Job -ArgumentList $started, $TimeoutSec -ScriptBlock {
            param($ids, $seconds)
            Start-Sleep -Seconds $seconds
            foreach ($id in $ids) { Stop-Process -Id $id -Force -ErrorAction SilentlyContinue }
        }
        # A copy started by COM is invisible, and an invisible StarUML dies inside OpenProject
        # ("The remote procedure call failed"). It has to be visible; minimized is enough.
        $app.Visible = $true
        [void][StarUmlCapture.Win]::ShowWindow([IntPtr]$app.Handle, 7)     # 7 = minimized, not activated
        $app.ProjectManager.OpenProject($projectPath)
    }
    else {
        # COM handed over the window the user already has open. Opening a project there would
        # replace what they are working on, so only go on if it already shows this project.
        $openFile = [string]$app.ProjectManager.FileName
        if ($openFile -eq '' -or ([System.IO.Path]::GetFullPath($openFile) -ne [System.IO.Path]::GetFullPath($projectPath))) {
            $shown = $(if ($openFile) { $openFile } else { 'an unsaved project' })
            Write-Error ("StarUML is already open with $shown. Close StarUML, or open this project in it, then run again. Nothing was changed.") -ErrorAction Continue
            $exitCode = 5
            $ready = $false
        }
        elseif ($app.ProjectManager.Modified) { Write-Output 'using the open StarUML window. warning: it has unsaved changes; the pictures show them, not the file on disk.' }
        else { Write-Output 'using the StarUML window that already has this project open.' }
    }

    if ($ready) {
        $metaClass = $app.MetaModel.FindMetaClass('Diagram')
        $count = $metaClass.GetInclusiveInstanceCount()
        $number = 0
        for ($i = 0; $i -lt $count; $i++) {
            $diagram = $metaClass.GetInclusiveInstanceAt($i)
            $entry = [ordered]@{
                name = [string]$diagram.Name; kind = [string]$diagram.GetClassName()
                guid = [string]$diagram.GetGuid(); pathname = [string]$diagram.Pathname
            }
            if ($Kind -and $entry.kind -ne $Kind) { continue }
            if ($Guid -and ($Guid -notcontains $entry.guid)) { continue }
            if ($NameLike -and ($entry.name -notlike $NameLike)) { continue }
            $number++

            $view = $diagram.DiagramView
            if ($null -eq $view) {
                # StarUML 5 has no automation class for some diagram views (composite structure).
                # The picture can only come from the window itself, and nothing can be measured.
                $entry.views = -1
                if ($List) { }
                elseif (-not $ownCopy) { $entry.status = 'not exported: StarUML cannot export this diagram kind from the open window' }
                else {
                    $app.OpenDiagram($diagram)
                    $form = [StarUmlCapture.Shot]::MainForm([uint32]$started[0])
                    if ($form -eq [IntPtr]::Zero) { throw 'could not find the StarUML main window' }
                    $shot = [StarUmlCapture.Shot]::Take($form, 1400, 900)
                    [void][StarUmlCapture.Win]::ShowWindow($form, 7)
                    $app.CloseDiagram($diagram)
                    $file = "{0:000}_{1}.png" -f $number, (Get-SafeFileName $entry.name)
                    try { $shot.Save((Join-Path $outPath $file), [System.Drawing.Imaging.ImageFormat]::Png); $entry.width = $shot.Width; $entry.height = $shot.Height }
                    finally { $shot.Dispose() }
                    $entry.file = $file
                    $entry.status = 'window'
                }
                [void]$results.Add($entry)
                Write-Output ("{0,3}  {1,-28} {2,-10} {3}" -f $number, $entry.kind, $(if ($entry.status) { $entry.status } else { 'views ?' }), $entry.name)
                if ($Check -and $entry.status -eq 'window') { Write-Output '       NOTE     whole StarUML window captured; StarUML gives no numbers for this kind, so it was not checked' }
                continue
            }
            $entry.views = [int]$view.GetOwnedViewCount()
            if (-not $List) {
                if ($entry.views -le 0) {
                    $entry.status = 'empty'
                }
                else {
                    # Opening the diagram first makes StarUML lay it out, which gives a tightly
                    # cropped picture. In the user's own window their tabs are left alone instead.
                    if ($ownCopy) { $app.OpenDiagram($diagram) }
                    $bmp = Join-Path $scratch ("d{0:000}.bmp" -f $number)
                    $view.ExportDiagramAsBitmap($bmp)
                    # Sequence diagrams have lifelines that every message crosses, so only their labels
                    # are tested. Every other kind is boxes and lines.
                    $sequence = $entry.kind -eq 'UMLSequenceDiagram' -or $entry.kind -eq 'UMLSequenceRoleDiagram'
                    if ($Check -and $sequence) { $entry.overlaps = @(Get-LabelOverlaps $view) }
                    if ($Check -and -not $sequence) {
                        $flow = $entry.kind -eq 'UMLActivityDiagram' -or $entry.kind -eq 'UMLStatechartDiagram'
                        $entry.overlaps = @(Get-ShapeOverlaps $view $flow ($entry.kind -ne 'UMLClassDiagram'))
                        $entry.boxes = @($script:LastBoxes); $entry.unmeasured = $script:LastUnmeasured
                    }
                    if ($ownCopy) { $app.CloseDiagram($diagram) }
                    if (Test-Path -LiteralPath $bmp) {
                        $file = "{0:000}_{1}.png" -f $number, (Get-SafeFileName $entry.name)
                        $size = Convert-BmpToPng $bmp (Join-Path $outPath $file)
                        Remove-Item -LiteralPath $bmp -Force
                        $entry.file = $file; $entry.width = $size.Width; $entry.height = $size.Height
                        $entry.status = 'ok'
                    }
                    else { $entry.status = 'no image written' }
                }
            }
            [void]$results.Add($entry)
            Write-Output ("{0,3}  {1,-28} {2,-10} {3}" -f $number, $entry.kind, $(if ($entry.status) { $entry.status } else { "$($entry.views) views" }), $entry.name)
            foreach ($hit in @($entry.overlaps)) {
                if (-not $hit) { continue }
                if ($hit.Contains('text')) { Write-Output ("       OVERLAP  " + $hit.text) }
                else { Write-Output ("       OVERLAP  label '{0}' lies on the {1} of '{2}'" -f $hit.label, $hit.on, $hit.of) }
            }
            if ($entry.Contains('unmeasured') -and $entry.unmeasured -gt 0) {
                Write-Output ("       NOTE     {0} box(es) left out of the check: StarUML does not expose object, signal and flow final boxes" -f $entry.unmeasured)
            }
        }

        if ($results.Count -eq 0) {
            # Nothing was checked. Say so loudly: "0 overlap(s)" here would read as a pass.
            Write-Output 'no diagram matched: nothing was exported or checked. Use -List to see names and guids.'
            $exitCode = 6
        }
        elseif (-not $List) {
            $manifest = [ordered]@{ project = $projectPath; diagrams = $results }
            [System.IO.File]::WriteAllText((Join-Path $outPath 'captures.json'), ($manifest | ConvertTo-Json -Depth 5), (New-Object System.Text.UTF8Encoding $false))
            $okCount = @($results | Where-Object { $_.status -eq 'ok' -or $_.status -eq 'window' }).Count
            Write-Output "exported $okCount of $($results.Count) diagram(s) to $outPath"
            if ($Check) {
                $checked = @($results | Where-Object { $_.Contains('overlaps') })
                $hitCount = 0; foreach ($one in $checked) { $hitCount += @($one.overlaps).Count }
                Write-Output "checked $($checked.Count) diagram(s): $hitCount overlap(s)"
            }
            if ($okCount -lt @($results | Where-Object { $_.status -ne 'empty' }).Count) { $exitCode = 1 }
        }
    }
}
catch {
    $alive = @($started | Where-Object { Get-Process -Id $_ -ErrorAction SilentlyContinue })
    if ($started.Count -gt 0 -and $alive.Count -eq 0) {
        Write-Error "StarUML stopped answering (limit $TimeoutSec s). It probably showed a dialog, for example about a file it could not open." -ErrorAction Continue
        $exitCode = 4
    }
    else {
        Write-Error ("StarUML automation failed: " + $_.Exception.Message) -ErrorAction Continue
        $exitCode = 1
    }
}
finally {
    if ($watchdog) { Stop-Job $watchdog -ErrorAction SilentlyContinue; Remove-Job $watchdog -Force -ErrorAction SilentlyContinue }
    # Never call $app.Exit(): while this script still holds COM objects StarUML answers with a
    # modal "COM Server Warning" and waits for a click. Let go of the objects instead.
    $view = $null; $diagram = $null; $metaClass = $null; $shape = $null; $label = $null; $points = $null
    if ($app) { try { [void][System.Runtime.InteropServices.Marshal]::FinalReleaseComObject($app) } catch { } }
    $app = $null
    [GC]::Collect(); [GC]::WaitForPendingFinalizers(); [GC]::Collect()
    # A copy made visible does not close by itself. Nothing was changed or saved in it, so end it.
    # Only the copy started here is ever stopped; a window the user had open is left running.
    foreach ($id in $started) {
        $process = Get-Process -Id $id -ErrorAction SilentlyContinue
        if ($process) { Stop-Process -Id $id -Force -ErrorAction SilentlyContinue; [void]$process.WaitForExit(5000) }
    }
    if ($started.Count -gt 0) { Remove-Item -LiteralPath $Marker -Force -ErrorAction SilentlyContinue }
    Remove-Item -Recurse -Force $scratch -ErrorAction SilentlyContinue
    if ($locked) { $lock.ReleaseMutex() }
    $lock.Dispose()
}
exit $exitCode
