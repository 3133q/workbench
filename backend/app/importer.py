"""名单/成绩文件智能识别导入模块"""
import csv
import os
import re

FIELD_LIST = [
    ("seat_no", ["座号", "座次", "学号", "考号", "编号", "序号"]),
    ("name", ["姓名", "名字", "学生姓名"]),
    ("phone1", ["家长电话1", "家长1", "家长一", "电话1", "父亲电话", "爸爸电话", "监护人1"]),
    ("phone2", ["家长电话2", "家长2", "家长二", "电话2", "母亲电话", "妈妈电话", "监护人2"]),
    ("phone3", ["学生本人电话", "学生电话", "本人电话", "学生手机", "本人手机", "电话3"]),
    ("gender", ["性别", "男女"]),
    ("boarding", ["内外宿", "内宿外宿", "住宿情况", "是否内宿"]),
    ("jidu", ["寄读", "借读"]),
    ("address", ["住址", "地址", "家庭住址", "家庭地址"]),
    ("note", ["备注", "注释", "说明", "其他情况", "特殊情况", "其他"]),
    ("class_", ["班级", "班别"]),
]
JIDU_YES = {"是", "√", "对", "有", "1", "true"}


def cell_str(v):
    if v is None:
        return ""
    if isinstance(v, float):
        return str(int(v)) if v.is_integer() else str(v)
    if isinstance(v, bool):
        return "是" if v else "否"
    return str(v).strip()


def read_rows(path, sheet_index=0):
    """读取表格内容。注意：用完必须 close 工作簿，否则 Windows 上临时文件句柄不释放，
      后续 os.remove 会报 PermissionError。"""
    ext = os.path.splitext(path)[1].lower()
    if ext == ".xlsx":
        import openpyxl
        wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
        try:
            names = wb.sheetnames
            idx = min(sheet_index, len(names) - 1)
            ws = wb[names[idx]]
            rows = [list(r) for r in ws.iter_rows(values_only=True)]
            return names, idx, rows
        finally:
            wb.close()
    if ext == ".xls":
        import xlrd
        book = xlrd.open_workbook(path)
        try:
            names = book.sheet_names()
            idx = min(sheet_index, len(names) - 1)
            ws = book.sheet_by_index(idx)
            return names, idx, [ws.row_values(i) for i in range(ws.nrows)]
        finally:
            book.release_resources()
    # csv
    last_err = None
    for enc in ("utf-8-sig", "gbk"):
        try:
            with open(path, "r", encoding=enc, newline="") as f:
                rows = list(csv.reader(f))
            return ["csv"], 0, rows
        except UnicodeDecodeError as e:
            last_err = e
    raise ValueError(f"无法读取 CSV 文件编码: {last_err}")


def guess_header(rows):
    best = None
    for i, row in enumerate(rows[:15]):
        cells = [cell_str(c) for c in row]
        if not any(cells):
            continue
        score = 0
        for c in cells:
            for _, keys in FIELD_LIST:
                if any(k in c for k in keys):
                    score += 1
                    break
        if best is None or score > best[1]:
            best = (i, score)
    if best is None or best[1] == 0:
        return None
    return best[0]


def map_columns(header, sample):
    mapping = {}
    used = set()
    for ci, h in enumerate(header):
        h = cell_str(h)
        if not h:
            continue
        for f, keys in FIELD_LIST:
            if f in used:
                continue
            if any(k in h for k in keys):
                mapping[ci] = f
                used.add(f)
                break
    for ci in range(len(header)):
        if ci in mapping:
            continue
        vals = [cell_str(r[ci]) for r in sample if ci < len(r) and cell_str(r[ci])]
        f = _sniff(vals, used)
        if f:
            mapping[ci] = f
            used.add(f)
    return mapping


def _sniff(vals, used):
    if len(vals) < 3:
        return None
    if all(v in ("男", "女") for v in vals):
        return "gender"
    if all(v in ("内宿", "外宿", "住校", "走读") for v in vals):
        return "boarding"
    if all(v in ("是", "否") for v in vals):
        return "jidu"
    if all(v.isdigit() and len(v) == 11 for v in vals):
        for f in ("phone1", "phone2", "phone3"):
            if f not in used:
                return f
    return None


def parse_rows(rows, header_idx, mapping):
    out = []
    for i in range(header_idx + 1, len(rows)):
        r = rows[i]
        if not any(cell_str(c) for c in r):
            continue
        stu = {}
        for ci, f in mapping.items():
            stu[f] = cell_str(r[ci]) if ci < len(r) else ""
        out.append((i + 1, stu))
    return out


def class_matches(cell, my_name):
    v = cell_str(cell)
    if not v:
        return False
    a = re.sub(r"\D", "", v)
    b = re.sub(r"\D", "", my_name)
    if a and b:
        # 班级编号必须完全相等，避免 "高一(1)班" 误匹配 "高一(13)班"
        if a == b:
            return True
        # 双方都不含编号时不走编号比较，直接比全文
        return False
    x = v.replace(" ", "").replace("(", "").replace(")", "")
    y = my_name.replace(" ", "").replace("(", "").replace(")", "")
    return x in y or y in x
