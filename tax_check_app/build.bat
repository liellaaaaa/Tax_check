@echo off
cd /d "%~dp0"
echo ========================================
echo   退税资料智能审核助手 - 打包工具
echo ========================================
echo.

echo [1/3] 安装打包依赖...
pip install pyinstaller >nul 2>&1
echo       OK

echo [2/3] 定位 RapidOCR 模型文件...
python -c "import rapidocr_onnxruntime; import os; print(os.path.dirname(rapidocr_onnxruntime.__file__))" > _ocr_path.txt 2>nul
set /p OCR_DIR=<_ocr_path.txt
del _ocr_path.txt
if "%OCR_DIR%"=="" (
    echo       ERROR: 找不到 rapidocr_onnxruntime，请先 pip install -r requirements.txt
    pause
    exit /b 1
)
echo       OCR 模型路径: %OCR_DIR%

echo [3/3] 打包中（约 2-3 分钟）...
pyinstaller --onefile --name TaxCheck ^
    --add-data "templates;templates" ^
    --add-data "static;static" ^
    --add-data "%OCR_DIR%\models;rapidocr_onnxruntime\models" ^
    --hidden-import uvicorn.logging ^
    --hidden-import uvicorn.loops ^
    --hidden-import uvicorn.loops.auto ^
    --hidden-import uvicorn.protocols ^
    --hidden-import uvicorn.protocols.http ^
    --hidden-import uvicorn.protocols.http.auto ^
    --hidden-import uvicorn.protocols.websockets ^
    --hidden-import uvicorn.protocols.websockets.auto ^
    --hidden-import uvicorn.lifespan ^
    --hidden-import uvicorn.lifespan.on ^
    --hidden-import xlrd ^
    --hidden-import rapidocr_onnxruntime ^
    --hidden-import onnxruntime ^
    --hidden-import PIL ^
    --hidden-import numpy ^
    --collect-all rapidocr_onnxruntime ^
    --collect-all onnxruntime ^
    main.py

echo.
if exist "dist\TaxCheck.exe" (
    echo ========================================
    echo   打包成功！
    echo   输出: dist\TaxCheck.exe
    echo   大小:
    for %%A in (dist\TaxCheck.exe) do echo   %%~zA bytes
    echo ========================================
    echo.
    echo 把 dist\TaxCheck.exe 发给同事，双击即可使用。
) else (
    echo 打包失败，请检查上方错误信息。
)
echo.
pause
