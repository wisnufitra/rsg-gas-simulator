@echo off
rem Memasang lingkungan Python khusus simulator di folder .venv (tidak mengubah Python lain di laptop ini).
setlocal
set "D=%~dp0"
set "V=%D%.venv"
echo Memasang simulator (sekali saja, perlu internet)...
if exist "%V%" rmdir /s /q "%V%"
where uv >nul 2>nul
if not errorlevel 1 goto dengan_uv
set "PY="
for %%v in (3.12 3.13 3.14) do if not defined PY ( py -%%v -c "1" >nul 2>nul && set "PY=py -%%v" )
if not defined PY python -c "import sys;sys.exit(not (3,12)<=sys.version_info[:2]<=(3,14))" >nul 2>nul && set "PY=python"
if not defined PY goto tanpa_python
%PY% -m venv "%V%" || goto gagal
"%V%\Scripts\python.exe" -m pip install --disable-pip-version-check -q --only-binary :all: -r "%D%requirements_mesin.txt" || goto gagal
goto selesai
:dengan_uv
uv venv -q --python 3.12 "%V%" || goto gagal
uv pip install -q --python "%V%\Scripts\python.exe" --only-binary :all: -r "%D%requirements_mesin.txt" || goto gagal
:selesai
echo ok> "%V%\siap_%COMPUTERNAME%.txt"
echo Pemasangan selesai.
exit /b 0
:tanpa_python
echo Python 3.12, 3.13, atau 3.14 (64-bit) belum ada. Pasang dari https://www.python.org/downloads/
echo Centang "Add python.exe to PATH" saat memasang, buka terminal baru, lalu ulangi.
exit /b 1
:gagal
echo Pemasangan gagal. Periksa sambungan internet dan pesan di atas, lalu ulangi.
exit /b 1
