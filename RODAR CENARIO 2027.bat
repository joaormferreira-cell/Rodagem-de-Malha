@echo off
chcp 65001 >nul
title Rodagem de Malha - cenario 2027 sem melhorias
cd /d "%~dp0"

echo ============================================================
echo   RODAGEM DE MALHA - TARGET 2027 SEM MELHORIA NA MALHA
echo ============================================================
echo.

set "PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not exist "%PY%" set "PY=python"

echo [1/3] Preparando os dados (pasta dados_reais)...
"%PY%" teste_local\preparar_dados_reais.py
if errorlevel 1 goto erro
echo.

echo [2/3] Calculando 2027 mes a mes (leva cerca de 6 minutos)...
"%PY%" teste_local\cenario_2027_sem_melhorias.py
if errorlevel 1 goto erro
echo.

echo [3/3] Abrindo o Excel do cenario...
for /f "delims=" %%A in ('dir /b /o-d "saida\Rodagem 2027 sem melhorias*.xlsx" 2^>nul') do (
    start "" "saida\%%A"
    goto fim
)

:fim
echo.
echo Pronto. O resultado esta na pasta "saida".
pause
exit /b 0

:erro
echo.
echo ************************************************************
echo   O cenario parou. Leia as mensagens acima.
echo   Precisa de: dados_reais\forecast_2027_por_estado.csv,
echo   forecast_2027_diagnostico.csv e by_step_realizado.csv
echo ************************************************************
pause
exit /b 1
