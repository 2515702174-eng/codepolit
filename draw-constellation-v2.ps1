Add-Type -AssemblyName System.Drawing
$paths = @(
 @(@(566,234),@(307,345),@(305,690),@(575,810),@(697,772)),
 @(@(500,420),@(640,375),@(743,440),@(750,590),@(605,640))
)
$parts=[System.Collections.Generic.List[string]]::new()
$parts.Add('<svg xmlns="http://www.w3.org/2000/svg" width="2048" height="2048" viewBox="0 0 1024 1024"><title>Logo constellation - marked key points</title><g fill="none" stroke="#48E0DD" stroke-opacity="0.58" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round">')
foreach($shape in $paths){$coords=($shape|ForEach-Object{'{0},{1}' -f $_[0],$_[1]}) -join ' ';$parts.Add('<polyline points="'+$coords+'"/>')}
$parts.Add('</g>')
foreach($shape in $paths){foreach($p in $shape){$parts.Add('<circle cx="'+$p[0]+'" cy="'+$p[1]+'" r="8" fill="#48E0DD"/><circle cx="'+$p[0]+'" cy="'+$p[1]+'" r="10.5" fill="none" stroke="#48E0DD" stroke-width="1"/>')}}
$parts.Add('</svg>')
[IO.File]::WriteAllText('D:/codepolit/logo-constellation-v2.svg',($parts -join "`n"))
foreach($dark in @($false,$true)){
 $bmp=[System.Drawing.Bitmap]::new(2048,2048);$g=[System.Drawing.Graphics]::FromImage($bmp);$g.SmoothingMode=[System.Drawing.Drawing2D.SmoothingMode]::AntiAlias
 if($dark){$g.Clear([System.Drawing.ColorTranslator]::FromHtml('#080F16'))}else{$g.Clear([System.Drawing.Color]::Transparent)}
 $g.ScaleTransform(2,2)
 $pen=[System.Drawing.Pen]::new([System.Drawing.Color]::FromArgb(148,72,224,221),1.5)
 $ring=[System.Drawing.Pen]::new([System.Drawing.ColorTranslator]::FromHtml('#48E0DD'),1)
 $brush=[System.Drawing.SolidBrush]::new([System.Drawing.ColorTranslator]::FromHtml('#48E0DD'))
 foreach($shape in $paths){$pts=[System.Drawing.PointF[]]@($shape|ForEach-Object{[System.Drawing.PointF]::new($_[0],$_[1])});$g.DrawLines($pen,$pts)}
 foreach($shape in $paths){foreach($p in $shape){$g.FillEllipse($brush,[single]($p[0]-8),[single]($p[1]-8),16,16);$g.DrawEllipse($ring,[single]($p[0]-10.5),[single]($p[1]-10.5),21,21)}}
 $name=if($dark){'logo-constellation-v2-dark.png'}else{'logo-constellation-v2.png'}
 $bmp.Save(('D:/codepolit/'+$name),[System.Drawing.Imaging.ImageFormat]::Png)
 $g.Dispose();$bmp.Dispose();$pen.Dispose();$ring.Dispose();$brush.Dispose()
}
