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
