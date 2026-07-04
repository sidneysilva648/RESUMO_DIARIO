@echo off
REM ============================================================
REM RESUMO_DIARIO - REENVIAR no grupo (sem rodar o SAP)
REM ============================================================
REM Pega:
REM   - resumo_diario.jpg  (a imagem ja gerada na pasta)
REM   - _ultima_legenda.txt (o texto que acompanha a imagem)
REM e envia pro grupo configurado em enviar_whatsapp.py
REM
REM O Chrome abre VISIVEL para voce ver o envio acontecendo.
REM ============================================================

cd /d "C:\Users\21039\OneDrive - BEMOL S A\automacao\RESUMO_DIARIO"

echo. >> execucoes.log
echo ============================================================ >> execucoes.log
echo REENVIO MANUAL: %date% %time% >> execucoes.log
echo ============================================================ >> execucoes.log

REM -u = sem buffer; Tee-Object espelha no CMD + log
"C:\Program Files\Python312\python.exe" -u enviar_whatsapp.py --teste-visivel 2>&1 ^
 | powershell -NoLogo -NoProfile -Command "$input | Tee-Object -FilePath 'execucoes.log' -Append"

echo. >> execucoes.log
echo FIM REENVIO: %date% %time% >> execucoes.log
echo ============================================================ >> execucoes.log

echo.
echo ============================================================
echo Reenvio finalizado. Pressione qualquer tecla.
echo ============================================================
pause >nul
