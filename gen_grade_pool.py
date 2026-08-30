# -*- coding: utf-8 -*-
"""生成全年级三次考试成绩（月考/期中/期末），用于测试「成绩分析」板块。

数据设计（尽量贴近真实）：
  - 尖子生 5-6 人：水平接近，每次考试发挥此起彼伏，第一名轮流换人，没人次次第一
  - 中等生大多数：每次考试有 ±小幅波动，排名上下浮动几名
  - 退步生（玩手机/不学的）：3-4 人，第一次成绩还行，之后名次一路下滑（期末掉到班里后半）
  - 进步生：2-3 人，从后面逐渐往前追
年段 = 14 个班（高一(1)~高一(14)班），13班用家校联系表真实名单，其余班姓名随机。
每科满分：语数英 150，物化生政史地 100。总分满分 1050。
"""
import random
import os
from openpyxl import Workbook
from openpyxl.styles import Font, Alignment, PatternFill

random.seed(2026)

FULL = {"语文": 150, "数学": 150, "英语": 150,
        "物理": 100, "化学": 100, "生物": 100,
        "政治": 100, "历史": 100, "地理": 100}
SUBS = ["语文", "数学", "英语", "物理", "化学", "生物", "政治", "历史", "地理"]

ROSTER13 = [
    (1, "涂煜苹"), (2, "钟宇恒"), (3, "李宇凡"), (4, "丁一涵"), (5, "涂阳彬"),
    (6, "华元滔"), (7, "曾若曦"), (8, "丘晓微"), (9, "钟婕文"), (10, "涂宏喜"),
    (11, "李佳清"), (12, "刘淑珍"), (13, "刘思睿"), (14, "陈欣悦"), (15, "兰青"),
    (16, "陈泽熙"), (17, "杨鹏辉"), (18, "张开涵"), (19, "张家诚"), (20, "赖丁宇"),
    (21, "蓝子萱"), (22, "肖舒媛"), (23, "刘文清"), (24, "俞琦珊"), (25, "丘梓棋"),
    (26, "刘诗怡"), (27, "康汇敏"), (28, "吴雨洪"), (29, "巫静怡"), (30, "林瑞煊"),
    (31, "丘依灵"), (32, "吕沁贤"), (33, "黄瑞淘"), (34, "陈世屹"), (35, "李昱都"),
    (36, "王丹萍"), (37, "梁洪彬"), (38, "丘馨怡"), (39, "李佳坤"), (40, "丁如意"),
    (41, "杨坤霖"), (42, "肖烨芳"), (43, "林永祥"), (44, "林子逑"), (45, "林玥颜"),
    (46, "陈不下"), (47, "阙紫涵"), (48, "吴梦琪"), (49, "林泓涛"), (50, "胡如涛"),
    (51, "李梦琪"), (52, "张星语"), (53, "张海雯"), (54, "傅欢欢"), (55, "陈诺轩"),
    (56, "雷富炜"), (57, "俞佳琰"), (58, "黄鹏轩"), (59, "董博"), (60, "李建华"),
    (61, "詹智淳"), (62, "钟梁彬"), (64, "傅蓝屹"), (65, "戴茗先"),
]

SURNAMES = "张李王赵刘陈杨黄周吴徐孙马朱胡郭何高林罗郑梁谢宋唐许韩冯邓曹彭曾肖田董袁潘于蒋蔡余杜叶程苏魏吕丁任沈姚卢姜崔钟谭陆汪范金石廖贾夏韦付方白邹孟熊秦邱江尹薛闫段雷侯龙史陶黎贺顾毛郝龚邵万钱严覃武戴莫孔向汤"
GIVEN = "伟芳娜敏静丽强磊军洋勇艳杰娟涛明超秀兰霞平刚桂英华玉萍红梅峰婷洁琳雪晨宇浩轩子涵欣怡梓萱思远浩然俊杰雨欣嘉怡诗涵欣妍宇航志强天佑晨曦若曦一诺子墨"

def gauss_clamp(mu, sigma, lo, hi):
    v = random.gauss(mu, sigma)
    return max(lo, min(hi, v))

# ---------- 构造各班级名单 ----------
CLASSES = []
for ci in range(1, 15):
    name = f"高一({ci})班"
    if ci == 13:
        CLASSES.append((name, list(ROSTER13)))
    else:
        n = random.randint(52, 64)
        used, roster, seat = set(), [], 1
        while len(roster) < n:
            s = random.choice(SURNAMES)
            g = random.choice(GIVEN) if random.random() < 0.55 else random.choice(GIVEN[:30]) + random.choice(GIVEN[30:60])
            full = s + g
            if full in used or len(full) > 4:
                continue
            used.add(full)
            roster.append((seat, full))
            seat += 1
        CLASSES.append((name, roster))

# ---------- 学生画像 ----------
# 每个学生: {overall: 水平, w: 各科偏科, vol: 波动幅度, trend: 三次考试的偏移量}
def build_profiles():
    prof = {}
    # 先13班后其他班（顺序固定，可复现）
    order = [c for c in CLASSES if c[0] == "高一(13)班"] + [c for c in CLASSES if c[0] != "高一(13)班"]
    # 选定的角色名单（用 班级-座号 定位，13班用真实姓名）
    def key13(name):
        for seat, nm in ROSTER13:
            if nm == name:
                return ("高一(13)班", seat)
        return None

    # 尖子生池（13班 4 人 + 其他班若干）：第一轮流坐庄
    top13 = [key13("丘晓微"), key13("蓝子萱"), key13("詹智淳"), key13("林子逑")]
    top13 = [k for k in top13 if k]
    # 退步生（玩手机/不学了）：13班 2 人 + 其它班 2 人
    slump13 = [key13("涂阳彬"), key13("雷富炜")]
    slump13 = [k for k in slump13 if k]
    # 进步生：13班 2 人
    rise13 = [key13("黄瑞淘"), key13("李梦琪")]
    rise13 = [k for k in rise13 if k]

    top_set = set(top13)
    slump_set = set(slump13)
    rise_set = set(rise13)

    # 其他班的角色：随机挑
    others = [(c, seat, nm) for c, roster in CLASSES if c != "高一(13)班" for seat, nm in roster]
    random.shuffle(others)
    for c, seat, nm in others[:6]:
        top_set.add((c, seat))
    for c, seat, nm in others[6:9]:
        slump_set.add((c, seat))
    for c, seat, nm in others[9:11]:
        rise_set.add((c, seat))

    for cls_name, roster in order:
        for seat, stu_name in roster:
            k = (cls_name, seat)
            if k in top_set:
                overall = gauss_clamp(0.85, 0.025, 0.8, 0.94)
                vol = 0.05
                # 每次考试发挥起伏：此消彼长，保证第一轮流换人
                trend = [random.uniform(-0.05, 0.03),
                         random.uniform(-0.05, 0.05),
                         random.uniform(-0.04, 0.05)]
            elif k in slump_set:
                # 第一次成绩不错，之后大幅下滑
                overall = gauss_clamp(0.62, 0.05, 0.55, 0.72)
                vol = 0.08
                trend = [0.0, -0.12, -0.24]
            elif k in rise_set:
                overall = gauss_clamp(0.38, 0.04, 0.3, 0.46)
                vol = 0.07
                trend = [0.0, 0.1, 0.2]
            else:
                overall = gauss_clamp(0.58, 0.13, 0.3, 0.97)
                vol = 0.06
                trend = [random.uniform(-0.02, 0.02),
                         random.uniform(-0.05, 0.05),
                         random.uniform(-0.06, 0.06)]
            w = {}
            for sub in SUBS:
                if sub in ("语文", "英语"):
                    w[sub] = gauss_clamp(0.05, 0.08, -0.12, 0.15)
                else:
                    w[sub] = gauss_clamp(0.0, 0.12, -0.25, 0.25)
            prof[k] = {"overall": overall, "w": w, "vol": vol, "trend": trend}
    return prof

def gen_exam(prof, exam_idx):
    """exam_idx: 0=月考 1=期中 2=期末"""
    scores, totals = {}, {}
    for k, p in prof.items():
        base = p["overall"] + p["trend"][exam_idx]
        row = {}
        for sub in SUBS:
            full = FULL[sub]
            mu = full * (base + p["w"][sub])
            row[sub] = round(gauss_clamp(mu, full * p["vol"], full * 0.15, full * 0.995), 1)
        scores[k] = row
        totals[k] = round(sum(row.values()), 1)
    return scores, totals

def build_ranks(pairs):
    srt = sorted(pairs, key=lambda x: x[1], reverse=True)
    ranks = {}
    last_val, last_rank = None, 1
    for pos, (key, val) in enumerate(srt, 1):
        if last_val is not None and val == last_val:
            ranks[key] = last_rank
        else:
            ranks[key] = pos
            last_rank, last_val = pos, val
    return ranks

def make_file(path, exam_name, prof, exam_idx):
    scores, totals = gen_exam(prof, exam_idx)
    total_rank = build_ranks(list(totals.items()))
    # 班内排名：按班级分组排名
    class_rank = {}
    for cls_name, roster in CLASSES:
        keys = [(cls_name, seat) for seat, _ in roster]
        cr = build_ranks([(k, totals[k]) for k in keys])
        class_rank.update(cr)
    sub_ranks = {sub: build_ranks([(k, scores[k][sub]) for k in totals]) for sub in SUBS}

    wb = Workbook()
    ws = wb.active
    ws.title = "原始成绩"
    header = ["班级", "座号", "姓名"] + SUBS + ["总分", "班级排名", "年级排名"] + [s + "名次" for s in SUBS]
    ws.append(header)
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF")
        c.fill = PatternFill("solid", fgColor="305496")
        c.alignment = Alignment(horizontal="center")
    for cls_name, roster in CLASSES:
        for seat, stu_name in roster:
            k = (cls_name, seat)
            row = [cls_name, seat, stu_name]
            for sub in SUBS:
                row.append(scores[k][sub])
            row += [totals[k], class_rank[k], total_rank[k]]
            for sub in SUBS:
                row.append(sub_ranks[sub][k])
            ws.append(row)
    for r in ws.iter_rows(min_row=2):
        for c in r:
            c.alignment = Alignment(horizontal="center")
    ws.freeze_panes = "D2"
    widths = {"A": 12, "B": 8, "C": 10}
    for i in range(len(SUBS)):
        widths[chr(ord("D") + i)] = 9
    for i in range(len(SUBS)):
        widths[chr(ord("D") + len(SUBS) + i)] = 11
    for col, w in widths.items():
        ws.column_dimensions[col].width = w
    wb.save(path)
    return totals, total_rank

if __name__ == "__main__":
    prof = build_profiles()
    here = os.path.dirname(os.path.abspath(__file__))
    files = {
        "13班_月考_全年级.xlsx": ("月考", 0),
        "13班_期中_全年级.xlsx": ("期中考", 1),
        "13班_期末_全年级.xlsx": ("期末考", 2),
    }
    all_totals = {}
    for fn, (name, idx) in files.items():
        totals, ranks = make_file(os.path.join(here, fn), name, prof, idx)
        all_totals[name] = totals
    total_count = sum(len(r) for _, r in CLASSES)
    print(f"年段 {len(CLASSES)} 班 {total_count} 人")

    # 展示 13班 三次考试前 8 名，验证排名有变化
    def c13_rank(totals):
        c13 = [(seat, t) for (cls, seat), t in totals.items() if cls == "高一(13)班"]
        return sorted(c13, key=lambda x: -x[1])[:8]
    for name in ["月考", "期中考", "期末考"]:
        top = c13_rank(all_totals[name])
        print(f"\n[{name}] 13班前8:", ", ".join(f"{dict(ROSTER13).get(seat)}({tot:.0f})" for seat, tot in top))

    # 验证退步生
    for nm in ["涂阳彬", "雷富炜"]:
        k = None
        for seat, n in ROSTER13:
            if n == nm:
                k = ("高一(13)班", seat)
        line = []
        for name in ["月考", "期中考", "期末考"]:
            c13 = sorted([(seat, t) for (cls, seat), t in all_totals[name].items() if cls == "高一(13)班"], key=lambda x: -x[1])
            r = [i + 1 for i, (s, _) in enumerate(c13) if s == k[1]][0]
            line.append(f"{name}:{r}名")
        print(f"退步生 {nm}: " + " -> ".join(line))
    print("\n完成。")