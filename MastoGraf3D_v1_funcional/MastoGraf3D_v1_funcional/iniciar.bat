@echo off
rem MastoGraf3D - Inicia el servidor (entorno virtual + uvicorn en el puerto 8080)
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\activate.bat" (
    echo No se encontro el entorno virtual .venv
    echo Crealo con:  py -3.12 -m venv .venv
    echo Luego instala dependencias:  .venv\Scripts\pip install -r backend\requirements.txt
    pause
    exit /b 1
)

call ".venv\Scripts\activate.bat"

rem Genera el fantoma si todavia no existe
if not exist "backend\data\phantom.npy" (
    echo Generando fantoma sintetico...
    pushd backend
    python generate_phantom.py
    popd
)

echo.
echo Servidor en http://localhost:8080  (Ctrl+C para detener)
echo.
cd backend
python -m uvicorn main:app --host 0.0.0.0 --port 8080

pause
