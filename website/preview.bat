@echo off
title Previewing FastCut Promotional Website
cd /d "%~dp0"
echo Starting local web server on http://localhost:3000...
start "" "http://localhost:3000"
python -m http.server 3000
