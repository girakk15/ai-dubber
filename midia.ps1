# Conta ao Dublador o que o Windows diz que esta tocando (os mesmos dados do quadrinho de midia do volume).
# Nao altera o navegador; so pausa, se o programa pedir, o mesmo video esquecido em outra aba. Escreve uma linha JSON quando algo muda, ou a cada 400 ms.
param([int]$Pai = 0)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$asTask = ([System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object {
  $_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' })[0]
function Wait-Op($op, $tipo, $limite) {
  $t = $asTask.MakeGenericMethod($tipo).Invoke($null, @($op))
  if (-not $t.Wait($limite)) { throw 'demorou' }
  $t.Result
}
$mgrT = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionManager, Windows.Media.Control, ContentType = WindowsRuntime]
$propT = [Windows.Media.Control.GlobalSystemMediaTransportControlsSessionMediaProperties, Windows.Media.Control, ContentType = WindowsRuntime]
$mgr = Wait-Op ($mgrT::RequestAsync()) $mgrT 5000
# cada linha que chega e a duracao do video a pausar
$entrada = New-Object IO.StreamReader ([Console]::OpenStandardInput())
$pedido = $entrada.ReadLineAsync()
$relogio = [Diagnostics.Stopwatch]::StartNew()
$nomes = @{}; $quantas = -1; $antes = ''; $escrito = -1000; $visto = -5000
while ($true) {
  $ms = $relogio.ElapsedMilliseconds
  if ($Pai -and $ms - $visto -gt 2000) {
    if (-not (Get-Process -Id $Pai -ErrorAction SilentlyContinue)) { exit }  # o Dublador fechou
    $visto = $ms
  }
  $sessoes = @($mgr.GetSessions())
  if ($pedido.IsCompleted -and $null -ne $pedido.Result) {
    $alvo = [double]::Parse($pedido.Result, [Globalization.CultureInfo]::InvariantCulture)
    foreach ($s in $sessoes) {
      try {
        if ([Math]::Abs($s.GetTimelineProperties().EndTime.TotalSeconds - $alvo) -lt 0.6 -and "$($s.GetPlaybackInfo().PlaybackStatus)" -eq 'Playing') { [void]$s.TryPauseAsync() }
      } catch { }
    }
    $pedido = $entrada.ReadLineAsync()
  }
  if ($sessoes.Count -ne $quantas) { $nomes = @{}; $quantas = $sessoes.Count }  # a ordem pode ter mudado
  $lista = @(); $marca = ''; $n = 0
  foreach ($s in $sessoes) {
    $n++
    try {
      $i = $s.GetPlaybackInfo()
      $l = $s.GetTimelineProperties()
      $app = $s.SourceAppUserModelId; $dur = $l.EndTime.TotalSeconds
      $c = $nomes["$n$app"]
      # o titulo e a parte lenta: so e pedido de novo de vez em quando, ou se a duracao mudou (outro video ou anuncio)
      if (-not $c -or $c.dur -ne $dur -or $ms -gt $c.ate) {
        try {
          $p = Wait-Op ($s.TryGetMediaPropertiesAsync()) $propT 300
          $c = @{ titulo = $p.Title; canal = $p.Artist; dur = $dur; ate = $ms + 700 }
        } catch {
          if (-not $c -or $c.dur -ne $dur) { continue }
          $c.ate = $ms + 3000  # esta nao responde: nao deixa ela atrasar as outras
        }
        $nomes["$n$app"] = $c
      }
      $vel = if ($null -ne $i.PlaybackRate) { [double]$i.PlaybackRate } else { 1.0 }
      $tocando = "$($i.PlaybackStatus)" -eq 'Playing'
      $marca += "$app|$($c.titulo)|$tocando|$vel|$($l.LastUpdatedTime.Ticks)|$dur;"
      $lista += @{ app = $app; titulo = $c.titulo; canal = $c.canal; tocando = $tocando
        vel = $vel; pos = $l.Position.TotalSeconds; dur = $dur
        idade = ([DateTimeOffset]::UtcNow - $l.LastUpdatedTime).TotalSeconds }
    } catch { }
  }
  if ($marca -ne $antes -or $relogio.ElapsedMilliseconds - $escrito -gt 400) {
    [Console]::Out.WriteLine((ConvertTo-Json @{ sessoes = $lista } -Compress -Depth 4))
    [Console]::Out.Flush()
    $antes = $marca; $escrito = $relogio.ElapsedMilliseconds
  }
  Start-Sleep -Milliseconds 50
}
