# Opens the deck in Microsoft PowerPoint, exports the PDF and reports slides, animations and text that does not fit.
param([string]$Images = "")
$here = Split-Path -Parent $MyInvocation.MyCommand.Path
$deck = Join-Path $here "BizPilot_AI_Presentation.pptx"
$wasRunning = [bool](Get-Process POWERPNT -ErrorAction SilentlyContinue)
$app = New-Object -ComObject PowerPoint.Application
$pres = $app.Presentations.Open($deck, $true, $false, $false)
"slides: $($pres.Slides.Count)  size: $($pres.PageSetup.SlideWidth) x $($pres.PageSetup.SlideHeight) pt"
foreach ($slide in $pres.Slides) {
    $overflow = @()
    $queue = New-Object System.Collections.Queue
    foreach ($s in $slide.Shapes) { $queue.Enqueue($s) }
    while ($queue.Count) {
        $s = $queue.Dequeue()
        if ($s.Type -eq 6) { foreach ($g in $s.GroupItems) { $queue.Enqueue($g) }; continue }
        if ($s.HasTextFrame -and $s.TextFrame.HasText) {
            if ($s.TextFrame.TextRange.BoundHeight -gt $s.Height + 4) { $overflow += ($s.TextFrame.TextRange.Text -replace "\s+", " ") }
        }
    }
    "slide $($slide.SlideIndex): animations=$($slide.TimeLine.MainSequence.Count) notes=$($slide.NotesPage.Shapes.Placeholders.Item(2).TextFrame.TextRange.Length) overflow=$($overflow -join ' | ')"
}
$pres.SaveAs((Join-Path $here "BizPilot_AI_Presentation.pdf"), 32)
if ($Images) { $pres.Export($Images, "PNG", 1600, 900) }
$pres.Close()
if (-not $wasRunning) { $app.Quit() }
