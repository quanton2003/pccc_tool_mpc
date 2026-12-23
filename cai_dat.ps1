# Cài MCP Server AutoCAD PCCC trên một máy Windows (Windows PowerShell 5.1, không cần quyền Administrator).
#   powershell -ExecutionPolicy Bypass -File cai_dat.ps1                 # cài thư viện + cấu hình Claude Desktop
#   powershell -ExecutionPolicy Bypass -File cai_dat.ps1 -GoiCucBo D:\goi # cài không cần Internet
#   powershell -ExecutionPolicy Bypass -File cai_dat.ps1 -ThuMucTieuChuan D:\TieuChuan   # chỉ khi muốn dùng thư mục PDF khác thư mục kèm gói
# Gói có sẵn du_lieu_tieu_chuan\tieu_chuan.db thì phần tra cứu tiêu chuẩn luôn được cài, không OCR lại.
#   powershell -ExecutionPolicy Bypass -File cai_dat.ps1 -Go             # gỡ khỏi Claude Desktop
param(
    [string]$ThuMucXuat = (Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'PCCC_AutoCAD'),
    [string]$ThuMucTieuChuan = '',       # thư mục PDF tiêu chuẩn; để trống = chỉ dùng kho kèm sẵn (nếu gói có)
    [string]$GoiCucBo = '',
    [string]$FileCauHinhClaude = '',     # chỉ định khi máy có nhiều bản Claude Desktop
    [switch]$Go
)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$goc = $PSScriptRoot
$venv = Join-Path $goc '.venv'
$py = Join-Path $venv 'Scripts\python.exe'
$chonFile = @(if ($FileCauHinhClaude) { '--file'; $FileCauHinhClaude })

function Test-LenhCuoi([string]$viec) {
    if ($LASTEXITCODE -ne 0) { throw "$viec thất bại (mã $LASTEXITCODE)." }
}

if ($Go) {
    if (-not (Test-Path $py)) { throw "Chưa cài: không thấy $py" }
    & $py (Join-Path $goc 'cau_hinh_claude.py') --go @chonFile
    Test-LenhCuoi 'Gỡ cấu hình'
    return
}

Write-Host '1/5 Kiểm tra AutoCAD và Python'
if (-not (Test-Path 'Registry::HKEY_CLASSES_ROOT\AutoCAD.Application.24')) {
    Write-Warning 'Không thấy AutoCAD 2021/2022 (COM 24). Vẫn cài tiếp, nhưng cần AutoCAD bản đầy đủ, không phải LT.'
}
$nen = $null
foreach ($ung in @(@('py', '-3.14'), @('python'), @('py', '-3'))) {
    if (-not (Get-Command $ung[0] -ErrorAction SilentlyContinue)) { continue }
    $them = @($ung | Select-Object -Skip 1)
    $kq = & $ung[0] @them -c "import sys,struct; print(sys.executable if sys.version_info >= (3,12) and struct.calcsize('P')==8 else '')"
    if ($LASTEXITCODE -eq 0 -and $kq) { $nen = "$kq".Trim(); break }
}
if (-not $nen) { throw 'Cần Python 3.12 trở lên, 64-bit (nên dùng 3.14 như máy gốc). Tải tại python.org, cài xong chạy lại.' }
Write-Host "    Python: $nen"
& $nen (Join-Path $goc 'kiem_goi.py')
Test-LenhCuoi 'Đối chiếu file trong gói (hãy giải nén lại gói)'

Write-Host '2/5 Tạo môi trường riêng (.venv) và cài thư viện: mcp, pywin32'
if (-not (Test-Path $py)) { & $nen -m venv $venv; Test-LenhCuoi 'Tạo .venv' }
$ts = @('-m', 'pip', 'install', '--disable-pip-version-check', '-q', '-r', (Join-Path $goc 'requirements_khoa.txt'))
if ($GoiCucBo) { $ts += @('--no-index', '--find-links', $GoiCucBo) }
& $py @ts
Test-LenhCuoi 'Cài thư viện'
$coKho = Test-Path (Join-Path $goc 'du_lieu_tieu_chuan\tieu_chuan.db')
if ($ThuMucTieuChuan -or $coKho) {
    if ($ThuMucTieuChuan -and -not (Test-Path -LiteralPath $ThuMucTieuChuan -PathType Container)) { throw "Không thấy thư mục tiêu chuẩn: $ThuMucTieuChuan" }
    $kiem = @(if ($GoiCucBo -or (Test-Path (Join-Path $goc 'mo_hinh\e5\model.onnx'))) { '--kiem' })   # mô hình kèm sẵn: chỉ kiểm SHA-256
    & $py (Join-Path $goc 'tai_mo_hinh.py') @kiem
    Test-LenhCuoi 'Tải mô hình OCR và embedding'
}

Write-Host '3/5 Tạo cau_hinh.json'
$ch = Join-Path $goc 'cau_hinh.json'
if (Test-Path $ch) {
    Write-Host '    Đã có, giữ nguyên.'
    if ($ThuMucTieuChuan) { Write-Warning 'Kiểm tra mục tieu_chuan.thu_muc_pdf trong cau_hinh.json có đúng thư mục PDF không.' }
} else {
    $nd = [ordered]@{ thu_muc_xuat = $ThuMucXuat; thu_muc_kien_thuc = ''; thu_muc_block = ''
                      o_mang_cho_phep = @(); block_cong_ty = @{}
                      tieu_chuan = @{ thu_muc_pdf = $ThuMucTieuChuan } } | ConvertTo-Json
    [IO.File]::WriteAllText($ch, $nd, (New-Object Text.UTF8Encoding($false)))
}

Write-Host '4/5 Kiểm thử'
& $py (Join-Path $goc 'tests\test_don_vi.py')
Test-LenhCuoi 'Kiểm thử đơn vị'
& $py (Join-Path $goc 'tests\test_autocad.py')
Test-LenhCuoi 'Kiểm thử giao tiếp MCP'
if ($ThuMucTieuChuan -or $coKho) {
    & $py (Join-Path $goc 'tests\test_tieu_chuan.py')
    Test-LenhCuoi 'Kiểm thử kho tiêu chuẩn'
    if (-not $coKho) { Write-Host '    Kho tiêu chuẩn sẽ được lập ở nền khi Claude Desktop bật server lần đầu (trang scan mất vài giây mỗi trang).' }
}

Write-Host '5/5 Cấu hình Claude Desktop (tự sao lưu file cũ)'
& $py (Join-Path $goc 'cau_hinh_claude.py') --cai @chonFile
Test-LenhCuoi 'Cấu hình Claude Desktop'
Write-Host 'XONG. Mở AutoCAD, thoát hẳn Claude Desktop rồi mở lại.'
