@echo off
REM ============================================================
REM RESUMO_DIARIO — script chamado pelo Agendador de Tarefas
REM ============================================================
REM Garante UTF-8 (evita erro 'charmap' ao gravar emojis no log).
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1

cd /d "C:\Users\21039\OneDrive - BEMOL S A\automacao\RESUMO_DIARIO"

REM Log com timestamp
echo. >> execucoes.log
echo ============================================================ >> execucoes.log
echo INICIO: %date% %time% >> execucoes.log
echo ============================================================ >> execucoes.log

"C:\Program Files\Python312\python.exe" -X utf8 extrair_montagens_dia_anterior.py >> execucoes.log 2>&1

echo. >> execucoes.log
echo FIM: %date% %time% (codigo %errorlevel%) >> execucoes.log
echo ============================================================ >> execucoes.log

exit /b %errorlevel%
