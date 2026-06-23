@echo off
chcp 65001 >nul
title Envio WhatsApp - Natura

echo ============================================
echo   Envio WhatsApp - Natura
echo   Verificando dependencias...
echo ============================================
echo.

:: Verifica se Python esta instalado
python --version >nul 2>&1
if errorlevel 1 (
    echo [ERRO] Python nao encontrado!
    echo.
    echo Instale o Python em: https://www.python.org/downloads/
    echo IMPORTANTE: marque "Add Python to PATH" durante a instalacao.
    echo.
    pause
    exit /b 1
)

echo [OK] Python encontrado:
python --version
echo.

:: Atualiza o pip silenciosamente
echo Atualizando pip...
python -m pip install --upgrade pip --quiet

:: Instala as dependencias
echo Instalando dependencias (pode demorar na primeira vez)...
echo.
python -m pip install -r "%~dp0requirements.txt"

if errorlevel 1 (
    echo.
    echo [ERRO] Falha ao instalar dependencias.
    echo Verifique sua conexao com a internet e tente novamente.
    pause
    exit /b 1
)

echo.
echo ============================================
echo   Tudo instalado! Iniciando o programa...
echo ============================================
echo.

python "%~dp0envio.py"

if errorlevel 1 (
    echo.
    echo [ERRO] O programa encerrou com erro.
    pause
)
