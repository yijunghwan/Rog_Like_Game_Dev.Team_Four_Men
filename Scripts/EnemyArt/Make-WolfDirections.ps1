# Wolf E/N/W idle from the front base sheet (S) palette.
# E and N are painted from shape spans + fur noise + auto outline; W = mirror of E (wolf is symmetric).
param(
    [string]$Src = "ArtSource\Characters\Enemies\Ch1\Wolf\FrontStudy_v01\Wolf_Idle_S.png",
    [string]$Out = "ArtSource\Characters\Enemies\Ch1\Wolf\Directions_Claude_v01"
)
Add-Type -AssemblyName System.Drawing
$W = 64; $H = 48

# S palette (light -> dark): i h e j d k f g l c b a
$Pal = @{
    i = 'DED4CE'; h = 'B9B1B7'; e = '9993A3'; j = '7F7E98'; d = '6F6D89'; k = '5C5E7F'
    f = '494969'; g = '373353'; l = '311A44'; c = '170B29'; b = '0D051A'; a = '070012'
}

function New-Grid { $g = New-Object 'char[,]' $W, $H; for ($y = 0; $y -lt $H; $y++) { for ($x = 0; $x -lt $W; $x++) { $g[$x, $y] = '.' } }; return , $g }
function Noise([int]$x, [int]$y, [int]$seed) { $n = ($x * 73856093) -bxor ($y * 19349663) -bxor ($seed * 83492791); return [math]::Abs($n) % 100 }

# paint span x0..x1 on row y, toneA with toneB mixed at pct %
function Span($g, [int]$y, [int]$x0, [int]$x1, [char]$a, [char]$b, [int]$pct = 30, [int]$seed = 1) {
    for ($x = $x0; $x -le $x1; $x++) { if ($x -ge 0 -and $x -lt $W -and $y -ge 0 -and $y -lt $H) { $g[$x, $y] = if ((Noise $x $y $seed) -lt $pct) { $b } else { $a } } }
}
function Px($g, [int]$x, [int]$y, [char]$t) { $g[$x, $y] = $t }
function Disc($g, [double]$cx, [double]$cy, [double]$r, [char]$a, [char]$b, [int]$pct = 30) {
    for ($y = [int][math]::Floor($cy - $r); $y -le [math]::Ceiling($cy + $r); $y++) {
        for ($x = [int][math]::Floor($cx - $r); $x -le [math]::Ceiling($cx + $r); $x++) {
            if ((($x - $cx) * ($x - $cx) + ($y - $cy) * ($y - $cy)) -le $r * $r) { Span $g $y $x $x $a $b $pct 7 }
        }
    }
}
# auto outline: opaque pixel touching transparent (4-neighbour) becomes outline
function Outline($g) {
    $o = New-Grid
    for ($y = 0; $y -lt $H; $y++) { for ($x = 0; $x -lt $W; $x++) {
        $o[$x, $y] = $g[$x, $y]
        if ($g[$x, $y] -eq '.') { continue }
        foreach ($d in @(@(1, 0), @(-1, 0), @(0, 1), @(0, -1))) {
            $nx = $x + $d[0]; $ny = $y + $d[1]
            if ($nx -lt 0 -or $ny -lt 0 -or $nx -ge $W -or $ny -ge $H -or $g[$nx, $ny] -eq '.') { $o[$x, $y] = if ($y -ge 42) { 'l' } else { 'c' }; break }
        }
    } }
    return , $o
}
function Mirror($g) { $o = New-Grid; for ($y = 0; $y -lt $H; $y++) { for ($x = 0; $x -lt $W; $x++) { $o[($W - 1 - $x), $y] = $g[$x, $y] } }; return , $o }

# ---------- E (side, facing right) ----------
function Make-E {
    $g = New-Grid
    # far legs (dark, behind body)
    foreach ($r in @(@(31, 21, 25), @(32, 21, 25), @(33, 21, 25), @(34, 20, 24), @(35, 20, 24), @(36, 20, 23), @(37, 20, 23), @(38, 20, 23), @(39, 20, 23), @(40, 20, 23), @(41, 20, 23), @(42, 20, 23), @(43, 20, 24), @(44, 20, 25))) { Span $g $r[0] $r[1] $r[2] 'f' 'g' 35 3 }
    foreach ($r in @(@(31, 41, 45), @(32, 41, 45), @(33, 41, 45), @(34, 42, 45), @(35, 42, 45), @(36, 42, 45), @(37, 42, 45), @(38, 42, 45), @(39, 42, 45), @(40, 42, 45), @(41, 42, 45), @(42, 42, 45), @(43, 42, 46), @(44, 42, 47))) { Span $g $r[0] $r[1] $r[2] 'f' 'g' 35 4 }
    # bushy tail raised behind (S shows the tail curling up)
    Disc $g 15 21.5 3.2 'd' 'k' 35
    Disc $g 12.5 18.5 3.6 'd' 'j' 35
    Disc $g 10.5 15 3.6 'j' 'd' 30
    Disc $g 9.5 11.5 3.4 'e' 'j' 35
    Disc $g 10 8.5 2.8 'h' 'e' 30
    Disc $g 11 6.5 1.6 'i' 'h' 30
    foreach ($p in @(@(7, 17), @(8, 18), @(9, 19), @(10, 20), @(11, 21), @(12, 22), @(6, 14), @(6, 15), @(7, 16))) { Px $g $p[0] $p[1] 'k' }
    # body: dark back, flank, tucked light belly
    $start = @{ 19 = 18; 20 = 16; 21 = 14; 22 = 13 }
    foreach ($y in 19..30) {
        $x0 = if ($start.ContainsKey($y)) { $start[$y] } else { 13 }
        if ($y -le 20) { Span $g $y $x0 40 'j' 'e' 30 11 }
        elseif ($y -le 23) { Span $g $y $x0 40 'd' 'j' 35 12 }
        elseif ($y -le 27) { Span $g $y $x0 40 'k' 'd' 35 13 }
        else { Span $g $y $x0 40 'f' 'k' 35 14 }
    }
    Span $g 31 13 23 'k' 'f' 30 15; Span $g 31 24 30 'e' 'h' 30 15; Span $g 31 31 41 'h' 'e' 30 15
    Span $g 32 14 22 'k' 'f' 30 16; Span $g 32 32 41 'h' 'i' 35 16
    Span $g 33 15 22 'd' 'k' 30 17; Span $g 33 34 41 'h' 'e' 30 17
    Span $g 30 23 31 'e' 'k' 40 19
    # thick neck ruff, light throat / chest like the front sheet
    $ruff = @(@(16, 39, 41), @(17, 37, 42), @(18, 35, 43), @(19, 34, 44), @(20, 34, 45), @(21, 34, 46), @(22, 35, 46), @(23, 35, 47), @(24, 36, 47), @(25, 36, 47), @(26, 36, 47), @(27, 37, 46), @(28, 37, 46), @(29, 38, 45), @(30, 38, 44))
    foreach ($r in $ruff) {
        Span $g $r[0] $r[1] ([math]::Min($r[2], 41)) 'd' 'j' 35 21
        if ($r[2] -gt 41) { Span $g $r[0] 42 $r[2] 'h' 'i' 40 22 }
    }
    foreach ($p in @(@(48, 24), @(48, 26), @(47, 28), @(46, 30), @(45, 31))) { Px $g $p[0] $p[1] 'h' }   # ruff tufts
    # head: big skull like the front sheet, muzzle to the right
    $head = @(@(13, 44, 50), @(14, 42, 52), @(15, 41, 53), @(16, 40, 54), @(17, 40, 55), @(18, 40, 57), @(19, 40, 59), @(20, 41, 59), @(21, 41, 58), @(22, 42, 57), @(23, 43, 55), @(24, 44, 53), @(25, 45, 51))
    foreach ($r in $head) {
        $y = $r[0]
        if ($y -le 15) { Span $g $y $r[1] $r[2] 'd' 'j' 35 31 }
        elseif ($y -le 18) { Span $g $y $r[1] $r[2] 'j' 'e' 35 32 }
        else { Span $g $y $r[1] $r[2] 'h' 'i' 40 33 }
    }
    Span $g 18 50 56 'e' 'h' 40 34; Span $g 17 52 55 'j' 'e' 30 34   # muzzle bridge
    Span $g 19 41 45 'e' 'j' 40 35                                   # cheek fur
    # ears: far (dark) then near (light inside)
    Px $g 44 8 'g'; Span $g 9 43 45 'f' 'g' 30 41; Span $g 10 42 45 'f' 'g' 30 41; Span $g 11 42 46 'f' 'g' 30 41; Span $g 12 42 46 'f' 'g' 30 41
    Px $g 49 7 'd'; Span $g 8 48 50 'd' 'j' 30 42; Span $g 9 47 50 'd' 'j' 30 42; Span $g 10 47 51 'd' 'j' 30 42; Span $g 11 46 51 'd' 'j' 30 42; Span $g 12 46 52 'd' 'j' 30 42
    Px $g 49 9 'h'; Px $g 48 10 'h'; Px $g 49 10 'i'; Px $g 48 11 'e'; Px $g 49 11 'h'
    # near legs (front right, hind right), 4-5 px thick
    foreach ($r in @(@(31, 36, 41), @(32, 36, 41), @(33, 36, 41), @(34, 36, 41), @(35, 37, 41), @(36, 37, 41), @(37, 37, 41), @(38, 37, 40), @(39, 37, 40), @(40, 37, 40), @(41, 37, 40), @(42, 37, 41), @(43, 37, 42), @(44, 37, 43))) {
        Span $g $r[0] $r[1] $r[2] 'j' 'd' 35 51
    }
    for ($y = 33; $y -le 41; $y++) { Px $g 40 $y 'e' }
    Span $g 43 39 42 'h' 'e' 20 52; Span $g 44 38 43 'h' 'e' 20 52
    foreach ($r in @(@(30, 13, 22), @(31, 13, 22), @(32, 14, 22), @(33, 15, 22), @(34, 16, 22), @(35, 17, 21), @(36, 16, 20), @(37, 15, 19), @(38, 14, 18), @(39, 14, 17), @(40, 14, 17), @(41, 14, 17), @(42, 14, 17), @(43, 14, 18), @(44, 14, 19))) {
        Span $g $r[0] $r[1] $r[2] 'd' 'k' 35 53
    }
    for ($y = 31; $y -le 35; $y++) { Px $g 22 $y 'e' }
    Span $g 43 15 18 'h' 'e' 20 54; Span $g 44 15 19 'h' 'e' 20 54
    $g = Outline $g
    # details after outline
    Px $g 49 15 'k'; Px $g 50 15 'k'; Px $g 51 15 'k'; Px $g 50 16 'b'; Px $g 51 16 'b'; Px $g 52 16 'g'   # brow + eye
    Px $g 58 18 'b'; Px $g 59 18 'b'; Px $g 59 19 'b'                                                      # nose
    for ($x = 52; $x -le 57; $x++) { Px $g $x 21 'g' }                                                     # mouth line
    Px $g 42 44 'g'; Px $g 17 44 'g'                                                                       # toes
    Px $g 36 30 'g'; Px $g 36 31 'f'; Px $g 22 30 'f'                                                      # leg seams
    return , $g
}

# ---------- N (back view) ----------
function Make-N {
    $g = New-Grid
    # glimpse of front legs between the hind legs
    foreach ($y in 38..44) { Span $g $y 29 30 'g' 'f' 30 61; Span $g $y 35 36 'g' 'f' 30 61 }
    # ear backs: triangles mirrored around x 32.5
    foreach ($r in @(@(8, 27, 27), @(9, 26, 28), @(10, 25, 28), @(11, 25, 29), @(12, 24, 29), @(13, 24, 30))) {
        Span $g $r[0] $r[1] $r[2] 'd' 'k' 30 64; Span $g $r[0] (65 - $r[2]) (65 - $r[1]) 'd' 'k' 30 65
    }
    # head from behind, rounded
    foreach ($r in @(@(13, 28, 37), @(14, 25, 40), @(15, 24, 41), @(16, 24, 41), @(17, 24, 41), @(18, 24, 41), @(19, 24, 41), @(20, 24, 41), @(21, 25, 40), @(22, 26, 39))) { Span $g $r[0] $r[1] $r[2] 'd' 'j' 35 62 }
    Span $g 14 29 36 'j' 'e' 35 63; Span $g 15 28 37 'j' 'e' 35 63; Span $g 16 29 36 'j' 'e' 30 63
    # neck ruff sticking out on both sides (light fringe like the front sheet)
    foreach ($y in 20..25) { Span $g $y 22 24 'e' 'h' 40 66; Span $g $y 41 43 'e' 'h' 40 66 }
    # back -> wide rounded rump
    foreach ($r in @(@(23, 22, 43), @(24, 21, 44), @(25, 21, 44), @(26, 21, 44), @(27, 21, 44), @(28, 21, 44), @(29, 21, 44), @(30, 21, 44), @(31, 21, 44), @(32, 21, 44), @(33, 22, 43), @(34, 22, 43), @(35, 23, 42), @(36, 24, 41))) {
        $y = $r[0]
        if ($y -le 25) { Span $g $y $r[1] $r[2] 'j' 'd' 35 71 } elseif ($y -le 30) { Span $g $y $r[1] $r[2] 'd' 'k' 35 72 } else { Span $g $y $r[1] $r[2] 'k' 'f' 35 73 }
    }
    for ($y = 22; $y -le 27; $y++) { Px $g 32 $y 'k'; Px $g 33 $y 'k' }   # spine
    # hind legs, 5 px, light inner edge
    foreach ($y in 37..44) {
        $o = if ($y -ge 39 -and $y -le 42) { 1 } else { 0 }
        Span $g $y (22 + $o) (27 - $o) 'd' 'k' 35 81; Span $g $y (38 + $o) (43 - $o) 'd' 'k' 35 82
    }
    for ($y = 33; $y -le 41; $y++) { Px $g 27 $y 'e'; Px $g 38 $y 'e' }
    Span $g 44 23 27 'h' 'e' 20 83; Span $g 44 38 42 'h' 'e' 20 83
    # bushy tail hanging toward the viewer, light tip
    foreach ($r in @(@(26, 30, 35, 'd', 'j'), @(27, 29, 36, 'd', 'j'), @(28, 29, 36, 'j', 'd'), @(29, 28, 37, 'j', 'd'), @(30, 28, 37, 'j', 'e'), @(31, 28, 37, 'j', 'e'), @(32, 28, 37, 'e', 'j'), @(33, 28, 37, 'e', 'h'), @(34, 28, 37, 'e', 'h'), @(35, 29, 36, 'h', 'e'), @(36, 29, 36, 'h', 'i'), @(37, 30, 35, 'i', 'h'), @(38, 31, 34, 'i', 'h'))) {
        Span $g $r[0] $r[1] $r[2] $r[3] $r[4] 35 91
    }
    $g = Outline $g
    for ($y = 28; $y -le 36; $y++) { Px $g 28 $y 'g'; Px $g 37 $y 'g' }   # tail edge against rump
    for ($x = 26; $x -le 39; $x++) { if ($g[$x, 23] -ne '.') { Px $g $x 23 'f' } }   # head / shoulder seam
    return , $g
}

function Save-Grid($g, [string]$path) {
    $bmp = New-Object System.Drawing.Bitmap $W, $H, ([System.Drawing.Imaging.PixelFormat]::Format32bppArgb)
    for ($y = 0; $y -lt $H; $y++) { for ($x = 0; $x -lt $W; $x++) {
        $ch = [string]$g[$x, $y]
        if ($ch -eq '.') { $bmp.SetPixel($x, $y, [System.Drawing.Color]::Transparent) }
        else { $hx = $Pal[$ch]; $bmp.SetPixel($x, $y, [System.Drawing.Color]::FromArgb(255, [Convert]::ToInt32($hx.Substring(0, 2), 16), [Convert]::ToInt32($hx.Substring(2, 2), 16), [Convert]::ToInt32($hx.Substring(4, 2), 16))) }
    } }
    $bmp.Save($path, [System.Drawing.Imaging.ImageFormat]::Png); $bmp.Dispose()
}

New-Item -ItemType Directory -Force $Out | Out-Null
$E = Make-E; $N = Make-N; $Wst = Mirror $E
Copy-Item $Src (Join-Path $Out 'Wolf_Idle_S.png') -Force
Save-Grid $E (Join-Path $Out 'Wolf_Idle_E.png')
Save-Grid $N (Join-Path $Out 'Wolf_Idle_N.png')
Save-Grid $Wst (Join-Path $Out 'Wolf_Idle_W.png')

# review sheet x8: S E N W
$sc = 8; $sheet = New-Object System.Drawing.Bitmap ($W * 4 * $sc), ($H * $sc)
$gr = [System.Drawing.Graphics]::FromImage($sheet); $gr.Clear([System.Drawing.Color]::FromArgb(28, 32, 40))
$gr.InterpolationMode = 'NearestNeighbor'; $gr.PixelOffsetMode = 'Half'
$i = 0
foreach ($d in 'S', 'E', 'N', 'W') {
    $im = [System.Drawing.Image]::FromFile((Resolve-Path (Join-Path $Out "Wolf_Idle_$d.png")))
    $gr.DrawImage($im, $i * $W * $sc, 0, $W * $sc, $H * $sc); $im.Dispose(); $i++
}
$sheet.Save((Join-Path $Out 'Wolf_Review_x8.png'), [System.Drawing.Imaging.ImageFormat]::Png); $gr.Dispose(); $sheet.Dispose()
"done -> $Out"
