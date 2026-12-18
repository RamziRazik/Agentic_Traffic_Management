@echo off
rem Opens the project database (backend\data\traffic.db) in DB Browser for SQLite.
rem -R  = read-only, so the running backend's data is never changed by mistake.
rem -S  = keep the app's settings in .tools\DB4S\settings.ini (on D drive, not in the C drive registry).
set "ROOT=%~dp0"
set "TEMP=%ROOT%.tmp"
set "TMP=%ROOT%.tmp"
start "" "%ROOT%.tools\DB4S\DB Browser for SQLite.exe" -S "%ROOT%.tools\DB4S\settings.ini" -R "%ROOT%backend\data\traffic.db"
