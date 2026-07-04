@echo off
REM ============================================================
REM RESUMO_DIARIO - EXECUCAO MANUAL (debug)
REM ============================================================
REM Diferenas em relacao ao executar_resumo_diario.bat (agendador):
REM   1) Mostra TUDO no CMD em tempo real (alem de gravar no log)
REM   2) Abre o Chrome VISIVEL durante o envio (off-screen sumia)
REM   3) Faz PAUSE no final pra voce ler o resultado antes de fechar
REM ============================================================

cd /d "C:\Users\21039\OneDrive - BEMOL S A\automacao\RESUMO_DIARIO"

REM Sinaliza para o orquestrador rodar com Chrome visivel.
set RESUMO_DIARIO_VISIVEL=1

REM Marca inicio no log
echo. >> execucoes.log
echo ============================================================ >> execucoes.log
echo INICIO MANUAL: %date% %time% >> execucoes.log
echo ============================================================ >> execucoes.log

REM Roda Python com -u (stdout sem buffer) e usa PowerShell Tee-Object
REM para ESPELHAR no CMD e no arquivo de log ao mesmo tempo.
"C:\Program Files\Python312\python.exe" -u extrair_montagens_dia_anterior.py 2>&1 ^
 | powershell -NoLogo -NoProfile -Command "$input | Tee-Object -FilePath 'execucoes.log' -Append"

echo. >> execucoes.log
echo FIM MANUAL: %date% %time% >> execucoes.log
echo ============================================================ >> execucoes.log

echo.
echo ============================================================
echo Execucao manual finalizada. Pressione qualquer tecla.
echo ============================================================
pause >nul
