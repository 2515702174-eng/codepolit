Add-Type -AssemblyName System.Drawing
$paths = @(
 @(@(245,315),@(560,180),@(680,235),@(355,390),@(355,665),@(600,765),@(710,720),@(710,810),@(565,870),@(245,745),@(240,700),@(240,350)),
 @(@(445,395),@(610,320),@(665,320),@(780,435),@(780,630),@(755,680),@(550,680),@(550,590),@(670,590),@(670,435),@(445,435))
)
$inv = [System.Globalization.CultureInfo]::InvariantCulture
$parts = [System.Collections.Generic.List[string]]::new()
$parts.Add('<svg xmlns="http://www.w3.org/2000/svg" width="2048" height="2048" viewBox="0 0 1024 1024"><title>Logo constellation</title><g fill="none" stroke="#48E0DD" stroke-opacity="0.58" stroke-width="1.5" stroke-linejoin="round">')
foreach($shape in $paths) {
 $coords = ($shape | ForEach-Object { '{0},{1}' -f $_[0],$_[1] }) -join ' '
 $parts.Add('<polygon points="'+$coords+'"/>')
}
$parts.Add('</g><g fill="#48E0DD">')
$i=0
foreach($shape in $paths) { foreach($p in $shape) { $r=@(4,4.5,3.8,4.2)[$i%4]; $parts.Add('<circle cx="'+$p[0]+'" cy="'+$p[1]+'" r="'+$r.ToString($inv)+'"/>'); $i++ } }
$parts.Add('</g></svg>')
[IO.File]::WriteAllText('D:/codepolit/logo-constellation.svg',($parts -join "`n"))
foreach($dark in @($false,$true)) {
 $bmp=[System.Drawing.Bitmap]::new(2048,2048)
 $g=[System.Drawing.Graphics]::FromImage($bmp)
 $g.SmoothingMode=[System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
 if($dark){$g.Clear([System.Drawing.ColorTranslator]::FromHtml('#080F16'))}else{$g.Clear([System.Drawing.Color]::Transparent)}
 $g.ScaleTransform(2,2)
 $pen=[System.Drawing.Pen]::new([System.Drawing.Color]::FromArgb(148,72,224,221),1.5)
 $brush=[System.Drawing.SolidBrush]::new([System.Drawing.ColorTranslator]::FromHtml('#48E0DD'))
 $i=0
 foreach($shape in $paths) {
  $pts=[System.Drawing.PointF[]]@($shape | ForEach-Object { [System.Drawing.PointF]::new($_[0],$_[1]) })
  $g.DrawPolygon($pen,$pts)
  foreach($p in $shape){$r=@(4,4.5,3.8,4.2)[$i%4]; $g.FillEllipse($brush,[single]($p[0]-$r),[single]($p[1]-$r),[single](2*$r),[single](2*$r)); $i++}
 }
 $name=if($dark){'logo-constellation-dark.png'}else{'logo-constellation.png'}
 $bmp.Save(('D:/codepolit/'+$name),[System.Drawing.Imaging.ImageFormat]::Png)
 $g.Dispose();$bmp.Dispose();$pen.Dispose();$brush.Dispose()
}

