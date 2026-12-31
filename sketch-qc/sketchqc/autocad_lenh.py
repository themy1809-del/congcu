"""Cài sẵn lệnh dồn số điểm đo vào AutoCAD (thư mục ApplicationPlugins của người dùng, AutoCAD tự nạp khi mở).
DXF/DWG không chứa được lệnh, nên app cài một lần vào máy khi xuất sketch; chỉ ghi thư mục QC_DON_SO.bundle."""
import os, sys
BAN = "1.2"
XML = f'''<?xml version="1.0" encoding="utf-8"?>
<ApplicationPackage SchemaVersion="1.0" AutodeskProduct="AutoCAD" ProductType="Application" Name="QC Don So" Description="Renumber QC measuring points after a label is erased" AppVersion="{BAN}" Author="Sketch QC" ProductCode="{{4D0C3E52-6C0B-4E0B-9C55-7A1C52B6E911}}" UpgradeCode="{{A7E1B1C4-52F3-4D3C-8E07-3B9D1F0C6A22}}">
  <CompanyDetails Name="Sketch QC" />
  <Components>
    <RuntimeRequirements OS="Win64" Platform="AutoCAD*" SeriesMin="R19.0" />
    <ComponentEntry AppName="QC_DON_SO" Version="{BAN}" ModuleName="./Contents/QC_DON_SO.lsp" AppDescription="QCXOA, QCDON, QCTUDONG" LoadOnAutoCADStartup="True" />
  </Components>
</ApplicationPackage>
'''
def _lsp():
    for g in (getattr(sys, "_MEIPASS", ""), os.path.dirname(os.path.dirname(os.path.abspath(__file__)))):
        p = os.path.join(g, "lisp", "QC_DON_SO.lsp")
        if g and os.path.isfile(p): return open(p, encoding="ascii").read()
def ghi(goc):
    """ghi bundle vào thư mục goc (ApplicationPlugins); True nếu có thay đổi"""
    s = _lsp()
    if not s: return False
    b = os.path.join(goc, "QC_DON_SO.bundle"); doi = False
    for p, t in ((os.path.join(b, "Contents", "QC_DON_SO.lsp"), s), (os.path.join(b, "PackageContents.xml"), XML)):
        t = t.replace("\r\n", "\n").replace("\n", "\r\n").encode("utf-8")
        if os.path.isfile(p) and open(p, "rb").read() == t: continue
        os.makedirs(os.path.dirname(p), exist_ok=True); open(p, "wb").write(t); doi = True
    return doi
def cai(log=print):
    """chỉ trên Windows đã có AutoCAD (có thư mục Autodesk của người dùng)"""
    a = os.path.join(os.environ.get("APPDATA", ""), "Autodesk")
    if os.name != "nt" or not os.path.isdir(a): return False
    try:
        if ghi(os.path.join(a, "ApplicationPlugins")): log("Đã cài lệnh dồn số điểm đo vào AutoCAD (mở lại AutoCAD để dùng): xoá nhãn là số tự dồn; QCTUDONG để tắt/bật"); return True
    except OSError as ex: log(f"! Chưa cài được lệnh dồn số vào AutoCAD: {ex}")
    return False

BAT = r'''@echo off
setlocal disabledelayedexpansion
title Cai lenh don so diem do QC cho AutoCAD
echo.
echo   CAI LENH DON SO DIEM DO QC CHO AUTOCAD - BAN @BAN@
echo.
if not exist "%APPDATA%\Autodesk\" (
  echo   KHONG THAY AUTOCAD tren tai khoan Windows nay.
  echo   Hay cai va mo AutoCAD mot lan, roi bam lai file nay.
  goto loi
)
set "B=%APPDATA%\Autodesk\ApplicationPlugins\QC_DON_SO.bundle"
if not exist "%B%\Contents\" mkdir "%B%\Contents"
if not exist "%B%\Contents\" goto khongghi
(for /f "tokens=1* delims=|" %%a in ('findstr /b /c:"L#|" "%~f0"') do echo(%%b)>"%B%\Contents\QC_DON_SO.lsp" || goto khongghi
(for /f "tokens=1* delims=|" %%a in ('findstr /b /c:"X#|" "%~f0"') do echo(%%b)>"%B%\PackageContents.xml" || goto khongghi
findstr /c:"QC DON SO @BAN@" "%B%\Contents\QC_DON_SO.lsp" >nul || goto khongghi
findstr /c:"/ApplicationPackage" "%B%\PackageContents.xml" >nul || goto khongghi
echo   DA CAI XONG. Chi can cai mot lan cho may nay.
echo.
echo   1. Tat AutoCAD roi mo lai.
echo   2. Mo sketch, xoa nhan do bang phim Delete: cac so sau tu don len.
echo   3. Go QCTUDONG de tat hoac bat.
echo.
if /i not "%~1"=="/q" pause
exit /b 0
:khongghi
echo   KHONG GHI DUOC vao thu muc:
echo   "%B%"
echo   Hay bao lai nguoi gui file.
:loi
echo.
if /i not "%~1"=="/q" pause
exit /b 1

'''
def tao_bat(duong):
    """file cài bấm đúp cho máy không dùng app: một file .bat, lệnh nằm ngay bên trong dạng chữ"""
    s = _lsp().replace("\r\n", "\n").rstrip("\n").split("\n"); x = XML.rstrip("\n").split("\n")
    t = BAT.replace("@BAN@", BAN) + "\n".join(["L#|" + d for d in s] + ["X#|" + d for d in x]) + "\n"
    assert max(map(len, t.split("\n"))) < 8000 and not any(d.startswith("|") for d in s + x)
    open(duong, "wb").write(t.replace("\n", "\r\n").encode("ascii"))
    return duong

if __name__ == "__main__": print(tao_bat(sys.argv[1]))
