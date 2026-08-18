@echo off
setlocal
cd /d "%~dp0..\zappora-backend"
if exist package rmdir /s /q package
mkdir package
pip install -r requirements.txt -t package --quiet
xcopy /E /I /Y api package\api >nul
xcopy /E /I /Y services package\services >nul
xcopy /E /I /Y workers package\workers >nul
xcopy /E /I /Y agents package\agents >nul
xcopy /E /I /Y handlers package\handlers >nul
copy /Y index.py package\index.py >nul
copy /Y router.py package\router.py >nul
copy /Y sf2_trigger.py package\sf2_trigger.py >nul
copy /Y sf2_sqs_consumer.py package\sf2_sqs_consumer.py >nul
echo Lambda package ready at zappora-backend\package
