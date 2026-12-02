"""Safely add S8 research page to the CURRENT SmartSignal app in place.

Run from project root: python apply_s8_expansion.py
Creates backups before each modification; never touches data/smartsignal.db.
"""
from pathlib import Path
from datetime import datetime
import ast
import shutil
import sys

ROOT=Path(__file__).resolve().parent
SOURCE=ROOT/'scripts'
TARGET=ROOT/'scripts'/'smart_radar_app.py'
MODULES=('s8_expansion.py','s8_expansion_page.py')
PAGE='Khám phá mẫu hình giá'

def insertion(code,old,new,label):
    if new in code:return code
    count=code.count(old)
    if count!=1:raise RuntimeError(f'{label}: tìm thấy {count} vị trí dự kiến; file hiện tại khác cấu trúc. Không thay đổi.')
    return code.replace(old,new,1)

def patch(code):
    if ("'Khám phá mẫu hình giá': 'Khám phá các mẫu hình giá mở rộng'" in code
        and 'render_s8_expansion(DB)' in code):return code
    code=insertion(code,
        'from learning_sim_pages import render_scenarios, render_paper, render_lessons, render_explainer',
        'from learning_sim_pages import render_scenarios, render_paper, render_lessons, render_explainer\nfrom s8_expansion_page import render_s8_expansion',
        'Import')
    old='"Thư viện kiến thức", "Hướng dẫn"]'
    code=insertion(code,old,'"Thư viện kiến thức", "Khám phá mẫu hình giá", "Hướng dẫn"]','Danh sách PAGES')
    old="    st.button('▤  Bắt đầu & Hướng dẫn'"
    code=insertion(code,old,
        "    st.button('◇  Khám phá 68 mẫu hình giá', use_container_width=True, type='primary' if st.session_state.page_d5 == 'Khám phá mẫu hình giá' else 'secondary', key='nav_s8_expand', on_click=chuyen_trang, args=('Khám phá mẫu hình giá',))\n"+old,
        'Nút menu')
    old="    'Thư viện kiến thức': 'Thư viện kiến thức 32 mẫu hình',"
    code=insertion(code,old,old+"\n    'Khám phá mẫu hình giá': 'Khám phá các mẫu hình giá mở rộng',",'Tiêu đề')
    old="    'Thư viện kiến thức': 'Tra cứu và học đủ 13 mẫu hình nến Nhật cùng 19 mẫu hình giá, có ví dụ nhận diện và điều kiện xác nhận.',"
    code=insertion(code,old,old+"\n    'Khám phá mẫu hình giá': 'Thư viện 68 nhóm mẫu hình, trong đó các thuật toán mới đang ở chế độ nghiên cứu.',",'Phụ đề')
    old='elif page == "Thư viện kiến thức":'
    code=insertion(code,old,'elif page == "Khám phá mẫu hình giá":\n    render_s8_expansion(DB)\n\n'+old,'Trang nội dung')
    ast.parse(code)
    return code

def main():
    if not TARGET.exists():raise FileNotFoundError(f'Không thấy app chính: {TARGET}')
    for f in MODULES:
        if not (SOURCE/f).exists():raise FileNotFoundError(f'Cần copy file mới vào scripts: {f}')
    original=TARGET.read_text(encoding='utf-8-sig')
    updated=patch(original)
    if updated==original:
        print('Trang S8 đã được tích hợp. Không sửa thêm.');return
    stamp=datetime.now().strftime('%Y%m%d_%H%M%S')
    backup=TARGET.with_name('smart_radar_app.backup_before_s8_'+stamp+'.py')
    shutil.copy2(TARGET,backup)
    tmp=TARGET.with_suffix('.s8_tmp')
    tmp.write_text(updated,encoding='utf-8')
    tmp.replace(TARGET)
    print('OK: Đã thêm trang Khám phá mẫu hình giá vào app hiện có')
    print('Sao lưu tại:',backup)
    print('Không chỉnh sửa dữ liệu, D3, D6, D7, D8 hoặc SSI API.')
if __name__=='__main__':
    try:main()
    except Exception as e:
        print('CHƯA CẬP NHẬT:',str(e),file=sys.stderr)
        sys.exit(1)
