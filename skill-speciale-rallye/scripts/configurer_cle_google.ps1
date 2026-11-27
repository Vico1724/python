<#
.SYNOPSIS
  Enregistre la clé Google Street View sur ce PC et vérifie qu'elle marche (requête gratuite).

.DESCRIPTION
  À lancer une fois, par le directeur lui-même, dans un terminal PowerShell :
      powershell -ExecutionPolicy Bypass -File configurer_cle_google.ps1
  La clé est collée dans la fenêtre (elle ne s'affiche pas), puis enregistrée dans
  %USERPROFILE%\.cle_google_streetview.txt, hors de tout dépôt. Elle n'est jamais écrite dans le projet ni dans le mod.
  Le test interroge les « métadonnées » Street View, qui sont gratuites : aucune image n'est téléchargée.
  Pour changer de clé, relancer le script. Pour l'effacer : -Effacer.
#>
param([switch]$Effacer)

$fichier = Join-Path $env:USERPROFILE '.cle_google_streetview.txt'

if ($Effacer) {
    if (Test-Path $fichier) { Remove-Item $fichier; Write-Host "Clé effacée de ce PC." -ForegroundColor Green }
    else { Write-Host "Aucune clé enregistrée." }
    return
}

Write-Host ""
Write-Host "Collez la clé Google (clic droit ou Ctrl+V dans cette fenêtre), puis appuyez sur Entrée." -ForegroundColor Cyan
Write-Host "Elle ne s'affiche pas pendant la saisie : c'est normal."
$secure = Read-Host -AsSecureString "Clé"
$cle = [Runtime.InteropServices.Marshal]::PtrToStringBSTR([Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)).Trim()
if (-not $cle) { Write-Host "Rien n'a été collé. Relancer le script." -ForegroundColor Red; exit 1 }
if ($cle -notmatch '^AIza[0-9A-Za-z_\-]{30,}$') {
    Write-Host "Ce texte ne ressemble pas à une clé Google (elle commence par « AIza » et fait 39 caractères)." -ForegroundColor Yellow
    Write-Host "Vérifiez la copie. Je fais quand même le test."
}

# Test gratuit : métadonnées au départ du Grand Caunet (route publique)
$url = "https://maps.googleapis.com/maps/api/streetview/metadata?location=43.23485,5.67076&radius=50&source=outdoor&key=$cle"
try {
    $r = Invoke-RestMethod -Uri $url -TimeoutSec 30
} catch {
    Write-Host "Pas de réponse de Google (connexion internet ?) : $($_.Exception.Message)" -ForegroundColor Red; exit 1
}

switch ($r.status) {
    'OK' {
        Set-Content -Path $fichier -Value $cle -Encoding UTF8 -NoNewline
        Write-Host ""
        Write-Host "C'EST BON : la clé marche et elle est enregistrée sur ce PC." -ForegroundColor Green
        Write-Host "Image de test trouvée, prise en $($r.date). Vous pouvez fermer cette fenêtre."
    }
    'REQUEST_DENIED' {
        Write-Host ""
        Write-Host "GOOGLE REFUSE LA CLÉ." -ForegroundColor Red
        if ($r.error_message) { Write-Host "Message de Google : $($r.error_message)" }
        Write-Host "Causes habituelles, dans l'ordre :"
        Write-Host "  1. la « Street View Static API » n'est pas activée dans le projet (étape 4 du guide) ;"
        Write-Host "  2. aucun compte de facturation n'est associé au projet (étape 3) ;"
        Write-Host "  3. la clé est restreinte à une autre API (étape 6 : cocher Street View Static API)."
        Write-Host "Après une correction, attendre 2 à 5 minutes puis relancer ce script."
        exit 1
    }
    'OVER_QUERY_LIMIT' { Write-Host "Quota du jour atteint : réessayer demain, ou relever le plafond (étape 7)." -ForegroundColor Yellow; exit 1 }
    default {
        Write-Host "Réponse inattendue de Google : $($r.status) $($r.error_message)" -ForegroundColor Yellow
        Write-Host "La clé n'a pas été enregistrée."
        exit 1
    }
}
