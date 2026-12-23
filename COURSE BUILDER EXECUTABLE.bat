@echo off
cd /d "%~dp0"
set /p COURSE=Paste course here:
"C:\ProgramData\anaconda3\python.exe" COWES_WEEK_COURSE_BUILDER.py "%COURSE%"
pause