@echo off
setlocal
node "%~dp0..\..\..\..\scripts\experiments\demo2_first_review.cjs" --human
if errorlevel 1 pause
