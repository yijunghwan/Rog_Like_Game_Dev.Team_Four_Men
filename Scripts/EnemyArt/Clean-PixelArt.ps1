<#
.SYNOPSIS
  AI가 만든 "확대 도트풍" 그림을 진짜 1배 도트(픽셀마다 색 하나)로 다시 찍는다.

.DESCRIPTION
  1. 배경(#FF00FF 마젠타)을 찾는다.
  2. 색이 바뀌는 위치들로 도트 한 칸의 크기(Scale)와 격자 시작점을 자동으로 찾는다.
  3. 칸마다 가운데 부분의 색 중앙값을 그 칸의 색으로 정한다(가장자리 번짐 무시).
  4. 색을 최대 MaxColors개로 묶는다(k-means). -Palette를 주면 그 팔레트 색으로만 찍는다.
  5. 외톨이 점·잡티를 정리하고, 지정 칸(CanvasW×CanvasH)에 발 기준(가운데, 아래 2px)으로 놓는다.
  6. 1배 PNG(투명 배경)와 ×8 확대 미리보기 PNG를 저장한다.

.EXAMPLE
  .\Clean-PixelArt.ps1 -In gpt_raw\GoblinWarrior_Idle_E.png -OutDir keyposes -CanvasW 32 -CanvasH 32
  .\Clean-PixelArt.ps1 -In gpt_raw -OutDir keyposes -CanvasW 48 -CanvasH 64 -MaxColors 16
  .\Clean-PixelArt.ps1 -In a.png -OutDir out -Scale 16          # 칸 크기를 직접 지정
  .\Clean-PixelArt.ps1 -In a.png -OutDir out -Palette palette.txt # HEX 한 줄에 하나
#>
param(
  [Parameter(Mandatory)][string]$In,
  [Parameter(Mandatory)][string]$OutDir,
  [int]$CanvasW = 0,
  [int]$CanvasH = 0,
  [int]$MaxColors = 16,
  [double]$Scale = 0,
  [string]$Palette = '',
  [int]$Baseline = 2,
  [switch]$NoDespeckle
)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Drawing

if (-not ('PixelClean' -as [type])) {
Add-Type -ReferencedAssemblies System.Drawing -TypeDefinition @'
using System;
using System.Collections.Generic;
using System.Drawing;
using System.Drawing.Imaging;
using System.Runtime.InteropServices;

public static class PixelClean
{
    public static int[] Load(string path, out int w, out int h)
    {
        using (var src = new Bitmap(path))
        using (var bmp = new Bitmap(src.Width, src.Height, PixelFormat.Format32bppArgb))
        {
            using (var g = Graphics.FromImage(bmp)) g.DrawImage(src, 0, 0, src.Width, src.Height);
            w = bmp.Width; h = bmp.Height;
            var d = bmp.LockBits(new Rectangle(0, 0, w, h), ImageLockMode.ReadOnly, PixelFormat.Format32bppArgb);
            var px = new int[w * h];
            Marshal.Copy(d.Scan0, px, 0, px.Length);
            bmp.UnlockBits(d);
            return px;
        }
    }

    public static void Save(string path, int[] px, int w, int h, int zoom, bool darkBg)
    {
        using (var bmp = new Bitmap(w * zoom, h * zoom, PixelFormat.Format32bppArgb))
        {
            var outPx = new int[w * zoom * h * zoom];
            for (int y = 0; y < h * zoom; y++)
                for (int x = 0; x < w * zoom; x++)
                {
                    int c = px[(y / zoom) * w + (x / zoom)];
                    if (darkBg && ((uint)c >> 24) == 0)
                        c = (((x / zoom) + (y / zoom)) % 2 == 0) ? unchecked((int)0xFF2A2A30) : unchecked((int)0xFF35353D);
                    outPx[y * w * zoom + x] = c;
                }
            var d = bmp.LockBits(new Rectangle(0, 0, w * zoom, h * zoom), ImageLockMode.WriteOnly, PixelFormat.Format32bppArgb);
            Marshal.Copy(outPx, 0, d.Scan0, outPx.Length);
            bmp.UnlockBits(d);
            bmp.Save(path, ImageFormat.Png);
        }
    }

    static int R(int c) { return (c >> 16) & 255; }
    static int G(int c) { return (c >> 8) & 255; }
    static int B(int c) { return c & 255; }
    static int A(int c) { return (int)((uint)c >> 24); }
    static int Dist(int a, int b) { return Math.Abs(R(a) - R(b)) + Math.Abs(G(a) - G(b)) + Math.Abs(B(a) - B(b)); }

    public static bool IsBg(int c)
    {
        if (A(c) < 128) return true;
        // magenta-ish background (tolerant to AI noise)
        return R(c) > 170 && G(c) < 110 && B(c) > 170 && Math.Abs(R(c) - B(c)) < 90;
    }

    // Find the dot size. Sum colour-change strength per column (and per row): real dot borders repeat
    // every s pixels, noise does not. Pick the period/phase whose sampled positions have the strongest edges.
    public static double DetectScale(int[] px, int w, int h, out double ox, out double oy)
    {
        var ex = new double[w]; var ey = new double[h];
        for (int y = 0; y < h; y++)
            for (int x = 1; x < w; x++)
            {
                int a = px[y * w + x - 1], b = px[y * w + x];
                bool ba = IsBg(a), bb = IsBg(b);
                if (ba && bb) continue;
                ex[x] += (ba != bb) ? 300 : Dist(a, b);
            }
        for (int x = 0; x < w; x++)
            for (int y = 1; y < h; y++)
            {
                int a = px[(y - 1) * w + x], b = px[y * w + x];
                bool ba = IsBg(a), bb = IsBg(b);
                if (ba && bb) continue;
                ey[y] += (ba != bb) ? 300 : Dist(a, b);
            }
        Denoise(ex); Denoise(ey);
        double sx, sy;
        var scoresX = Periods(ex, out sx); var scoresY = Periods(ey, out sy);
        // combine both axes (dots are square)
        double best = 0, bestScore = -1;
        var comb = new Dictionary<double, double>();
        foreach (var kv in scoresX)
        {
            double v = kv.Value * (scoresY.ContainsKey(kv.Key) ? scoresY[kv.Key] : 0);
            comb[kv.Key] = v;
            if (v > bestScore) { bestScore = v; best = kv.Key; }
        }
        double chosen = best;
        ox = BestPhase(ex, chosen); oy = BestPhase(ey, chosen);
        return bestScore <= 0 ? 0 : chosen;
    }

    // Noise (AI texture, JPEG-like grain) adds roughly the same edge energy at every position.
    // Remove that floor so only the repeating dot borders remain.
    static void Denoise(double[] e)
    {
        var vals = new List<double>();
        foreach (double v in e) if (v > 0) vals.Add(v);
        if (vals.Count == 0) return;
        vals.Sort();
        double floor = vals[vals.Count / 2] * 1.5;
        for (int i = 0; i < e.Length; i++) e[i] = Math.Max(0, e[i] - floor);
    }

    static double PeakAt(double[] e, double p)
    {
        int c = (int)Math.Round(p); double m = 0;
        for (int i = c - 1; i <= c + 1; i++) if (i >= 0 && i < e.Length) m = Math.Max(m, e[i]);
        return m;
    }

    static double ScoreFor(double[] e, double s, double o)
    {
        double sum = 0; int n = 0;
        for (double p = o; p < e.Length; p += s) { sum += PeakAt(e, p); n++; }
        return n == 0 ? 0 : sum / n;
    }

    static double BestPhase(double[] e, double s)
    {
        double bo = 0, bs = -1;
        for (double o = 0; o < s; o += 0.25) { double v = ScoreFor(e, s, o); if (v > bs) { bs = v; bo = o; } }
        return bo;
    }

    static Dictionary<double, double> Periods(double[] e, out double best)
    {
        // baseline: average 3-window peak over all positions
        double baseSum = 0; for (int i = 0; i < e.Length; i++) baseSum += PeakAt(e, i);
        double baseline = baseSum / Math.Max(1, e.Length) + 1e-6;
        double total = 0; foreach (double v0 in e) total += v0;
        var res = new Dictionary<double, double>(); best = 0; double bv = -1;
        var mark = new bool[e.Length];
        for (double s = 4; s <= 80; s += 0.1)
        {
            s = Math.Round(s, 1);
            double prec = 0, bo = 0;
            for (double o = 0; o < s; o += 0.5) { double v1 = ScoreFor(e, s, o); if (v1 > prec) { prec = v1; bo = o; } }
            prec /= baseline;
            // recall: share of all edge energy lying within 1px of this grid's lines
            Array.Clear(mark, 0, mark.Length);
            for (double p = bo; p < e.Length; p += s)
            {
                int c = (int)Math.Round(p);
                for (int i = c - 1; i <= c + 1; i++) if (i >= 0 && i < e.Length) mark[i] = true;
            }
            double cap = 0; for (int i = 0; i < e.Length; i++) if (mark[i]) cap += e[i];
            double recall = total > 0 ? cap / total : 0;
            double v = prec * recall;
            res[s] = v;
            if (v > bv) { bv = v; best = s; }
        }
        return res;
    }

    // Sample each grid cell: median colour of the inner 50% area. Transparent if mostly background.
    public static int[] Sample(int[] px, int w, int h, double s, double ox, double oy, out int gw, out int gh)
    {
        double sx0 = ox - Math.Floor(ox / s) * s, sy0 = oy - Math.Floor(oy / s) * s;
        if (sx0 > 0.01) sx0 -= s; if (sy0 > 0.01) sy0 -= s;
        gw = (int)Math.Ceiling((w - sx0) / s); gh = (int)Math.Ceiling((h - sy0) / s);
        var outPx = new int[gw * gh];
        var rr = new List<int>(); var gg = new List<int>(); var bb = new List<int>();
        for (int j = 0; j < gh; j++)
            for (int i = 0; i < gw; i++)
            {
                int x0 = (int)Math.Ceiling(sx0 + i * s + s * 0.25), x1 = (int)Math.Floor(sx0 + i * s + s * 0.75);
                int y0 = (int)Math.Ceiling(sy0 + j * s + s * 0.25), y1 = (int)Math.Floor(sy0 + j * s + s * 0.75);
                x0 = Math.Max(0, x0); y0 = Math.Max(0, y0); x1 = Math.Min(w - 1, x1); y1 = Math.Min(h - 1, y1);
                rr.Clear(); gg.Clear(); bb.Clear(); int bgN = 0, n = 0;
                for (int y = y0; y <= y1; y++)
                    for (int x = x0; x <= x1; x++)
                    {
                        int c = px[y * w + x]; n++;
                        if (IsBg(c)) { bgN++; continue; }
                        rr.Add(R(c)); gg.Add(G(c)); bb.Add(B(c));
                    }
                if (n == 0 || bgN * 2 >= n) { outPx[j * gw + i] = 0; continue; }
                rr.Sort(); gg.Sort(); bb.Sort();
                int m = rr.Count / 2;
                outPx[j * gw + i] = unchecked((int)0xFF000000) | (rr[m] << 16) | (gg[m] << 8) | bb[m];
            }
        return outPx;
    }

    public static int MergeDist = 45;

    // Reduce to at most k colours (k-means, farthest-point init). If palette given, snap to it instead.
    public static int Quantize(int[] px, int k, int[] palette)
    {
        var cols = new List<int>();
        foreach (int c in px) if (A(c) != 0) cols.Add(c);
        if (cols.Count == 0) return 0;
        int[] centers;
        if (palette != null && palette.Length > 0) centers = palette;
        else
        {
            var cs = new List<int>();
            cs.Add(cols[0]);
            while (cs.Count < k)
            {
                int far = -1, farD = -1;
                foreach (int c in cols)
                {
                    int dmin = int.MaxValue;
                    foreach (int ce in cs) dmin = Math.Min(dmin, Dist(c, ce));
                    if (dmin > farD) { farD = dmin; far = c; }
                }
                if (farD < 18) break; // nothing really different left
                cs.Add(far);
            }
            centers = cs.ToArray();
            for (int it = 0; it < 12; it++)
            {
                var sr = new long[centers.Length]; var sg = new long[centers.Length]; var sb = new long[centers.Length]; var cnt = new int[centers.Length];
                foreach (int c in cols)
                {
                    int bi = Nearest(c, centers);
                    sr[bi] += R(c); sg[bi] += G(c); sb[bi] += B(c); cnt[bi]++;
                }
                for (int i = 0; i < centers.Length; i++)
                    if (cnt[i] > 0)
                        centers[i] = unchecked((int)0xFF000000) | ((int)(sr[i] / cnt[i]) << 16) | ((int)(sg[i] / cnt[i]) << 8) | (int)(sb[i] / cnt[i]);
            }
            // merge shades that differ only by noise (sum of RGB differences under MergeDist)
            var merged = new List<int>(centers);
            bool again = true;
            while (again)
            {
                again = false;
                for (int i = 0; i < merged.Count && !again; i++)
                    for (int j = i + 1; j < merged.Count && !again; j++)
                        if (Dist(merged[i], merged[j]) < MergeDist)
                        {
                            int a = merged[i], b = merged[j];
                            merged[i] = unchecked((int)0xFF000000) | (((R(a) + R(b)) / 2) << 16) | (((G(a) + G(b)) / 2) << 8) | ((B(a) + B(b)) / 2);
                            merged.RemoveAt(j); again = true;
                        }
            }
            centers = merged.ToArray();
        }
        var used = new HashSet<int>();
        for (int i = 0; i < px.Length; i++)
            if (A(px[i]) != 0) { px[i] = unchecked((int)0xFF000000) | (centers[Nearest(px[i], centers)] & 0xFFFFFF); used.Add(px[i]); }
        return used.Count;
    }

    static int Nearest(int c, int[] centers)
    {
        int bi = 0, bd = int.MaxValue;
        for (int i = 0; i < centers.Length; i++) { int d = Dist(c, centers[i]); if (d < bd) { bd = d; bi = i; } }
        return bi;
    }

    // Remove lonely dots and single-pixel colour specks.
    public static int Despeckle(int[] px, int w, int h)
    {
        int changed = 0;
        var src = (int[])px.Clone();
        for (int y = 0; y < h; y++)
            for (int x = 0; x < w; x++)
            {
                int c = src[y * w + x];
                var nb = new List<int>();
                int opaqueN8 = 0;
                for (int dy = -1; dy <= 1; dy++)
                    for (int dx = -1; dx <= 1; dx++)
                    {
                        if (dx == 0 && dy == 0) continue;
                        int nx = x + dx, ny = y + dy;
                        int nc = (nx < 0 || ny < 0 || nx >= w || ny >= h) ? 0 : src[ny * w + nx];
                        if (A(nc) != 0) opaqueN8++;
                        if (Math.Abs(dx) + Math.Abs(dy) == 1) nb.Add(nc);
                    }
                if (A(c) != 0 && opaqueN8 == 0) { px[y * w + x] = 0; changed++; continue; }
                if (A(c) == 0) continue;
                // 3 or 4 of the 4-neighbours share one colour that differs only a little from this pixel
                // -> it is noise, take the neighbour colour. Strongly different single dots (eyes, gems) stay.
                foreach (int cand in nb)
                {
                    if (cand == c || A(cand) == 0) continue;
                    int same = 0; foreach (int o in nb) if (o == cand) same++;
                    if (same >= 3 && Dist(cand, c) < 90) { px[y * w + x] = cand; changed++; break; }
                }
            }
        return changed;
    }

    public static int[] Crop(int[] px, int w, int h, out int cw, out int ch)
    {
        int minX = w, minY = h, maxX = -1, maxY = -1;
        for (int y = 0; y < h; y++) for (int x = 0; x < w; x++)
            if (A(px[y * w + x]) != 0) { minX = Math.Min(minX, x); maxX = Math.Max(maxX, x); minY = Math.Min(minY, y); maxY = Math.Max(maxY, y); }
        if (maxX < 0) { cw = 0; ch = 0; return new int[0]; }
        cw = maxX - minX + 1; ch = maxY - minY + 1;
        var o = new int[cw * ch];
        for (int y = 0; y < ch; y++) for (int x = 0; x < cw; x++) o[y * cw + x] = px[(y + minY) * w + x + minX];
        return o;
    }

    // Place cropped sprite in canvas: horizontally centred, bottom row on (H-1-baseline).
    public static int[] Place(int[] c, int cw, int ch, int W, int H, int baseline)
    {
        var o = new int[W * H];
        int ox = (W - cw) / 2, oy = H - baseline - ch;
        for (int y = 0; y < ch; y++) for (int x = 0; x < cw; x++)
        {
            int tx = x + ox, ty = y + oy;
            if (tx < 0 || ty < 0 || tx >= W || ty >= H) continue;
            o[ty * W + tx] = c[y * cw + x];
        }
        return o;
    }
}
'@
}

function Read-Palette($path) {
  if (-not $path) { return $null }
  $list = @()
  foreach ($l in Get-Content $path) {
    $m = [regex]::Match($l, '#?([0-9A-Fa-f]{6})')
    if ($m.Success) { $list += [Convert]::ToInt32('FF' + $m.Groups[1].Value, 16) }
  }
  return [int[]]$list
}

New-Item -ItemType Directory -Force $OutDir | Out-Null
$pal = Read-Palette $Palette
$files = if (Test-Path $In -PathType Container) { Get-ChildItem $In -Filter *.png } else { Get-Item $In }

foreach ($f in $files) {
  $w = 0; $h = 0
  $px = [PixelClean]::Load($f.FullName, [ref]$w, [ref]$h)
  $ox = 0.0; $oy = 0.0
  $s = $Scale
  if ($s -le 0) { $s = [PixelClean]::DetectScale($px, $w, $h, [ref]$ox, [ref]$oy) }
  if ($s -le 0) { Write-Warning "$($f.Name): 도트 칸 크기를 찾지 못함. -Scale 로 직접 지정하세요."; continue }
  $gw = 0; $gh = 0
  $grid = [PixelClean]::Sample($px, $w, $h, $s, $ox, $oy, [ref]$gw, [ref]$gh)
  $colors = [PixelClean]::Quantize($grid, $MaxColors, $pal)
  $fixed = 0
  if (-not $NoDespeckle) { $fixed = [PixelClean]::Despeckle($grid, $gw, $gh) }
  $cw = 0; $ch = 0
  $crop = [PixelClean]::Crop($grid, $gw, $gh, [ref]$cw, [ref]$ch)
  $cvW = if ($CanvasW -gt 0) { $CanvasW } else { $cw }
  $cvH = if ($CanvasH -gt 0) { $CanvasH } else { $ch + $Baseline }
  $warn = ''
  if ($cw -gt $cvW -or ($ch + $Baseline) -gt $cvH) { $warn = " ⚠ 그림($cw×$ch)이 칸($cvW×$cvH)보다 큼 → 잘림" }
  $final = [PixelClean]::Place($crop, $cw, $ch, $cvW, $cvH, $Baseline)
  $base = [IO.Path]::GetFileNameWithoutExtension($f.Name)
  [PixelClean]::Save((Join-Path $OutDir "$base.png"), $final, $cvW, $cvH, 1, $false)
  [PixelClean]::Save((Join-Path $OutDir "${base}_x8.png"), $final, $cvW, $cvH, 8, $true)
  "{0}: 원본 {1}×{2}, 도트 칸 {3:N2}px → 1배 {4}×{5}(몸 {6}×{7}), 색 {8}개, 잡티 정리 {9}{10}" -f $f.Name, $w, $h, $s, $cvW, $cvH, $cw, $ch, $colors, $fixed, $warn
}
