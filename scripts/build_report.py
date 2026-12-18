"""Generate the Chinese course report from the completed UCI HAR experiment."""
import argparse
import csv
import json
import shutil
import subprocess
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor


ROOT = Path(__file__).resolve().parents[1]
RESULTS = ROOT / "results"
REPORT = ROOT / "机器学习项目报告_李勤飞_20245632.docx"
MODELS = {"LogisticRegression": "逻辑回归", "ExtraTrees": "极端随机树"}
SENSORS = {"both": "加速度＋角速度", "acc_only": "仅加速度", "gyro_only": "仅角速度"}
ACTIVITIES = ["Walk", "Upstairs", "Downstairs", "Sitting", "Standing", "Lying"]
ACTIVITY_ZH = ["平走", "上楼", "下楼", "坐", "站", "卧"]


def read_rows(name):
    with (RESULTS / f"{name}.csv").open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


def set_font(style, east_asia, size, bold=False):
    style.font.name = "Times New Roman"
    style.font.size = Pt(size)
    style.font.bold = bold
    style.font.color.rgb = RGBColor.from_string("000000")
    fonts = style.element.get_or_add_rPr().rFonts
    for name in ("asciiTheme", "hAnsiTheme", "eastAsiaTheme", "cstheme"):
        fonts.attrib.pop(qn("w:" + name), None)
    for name, value in (("ascii", "Times New Roman"), ("hAnsi", "Times New Roman"),
                        ("eastAsia", east_asia)):
        fonts.set(qn("w:" + name), value)


def compact(p, alignment=WD_ALIGN_PARAGRAPH.LEFT, before=0, after=0, line=1.0):
    fmt = p.paragraph_format
    fmt.alignment = alignment
    fmt.first_line_indent = Pt(0)
    fmt.space_before = Pt(before)
    fmt.space_after = Pt(after)
    fmt.line_spacing = line
    if p._p.pPr is not None and p._p.pPr.ind is not None:
        p._p.pPr.ind.set(qn("w:firstLineChars"), "0")
    return p


def setup():
    doc = Document()
    doc.core_properties.author = "李勤飞"
    doc.core_properties.title = "基于时频特征的人体活动识别数据分析项目——以 UCI HAR 数据集为例"
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.top_margin = sec.bottom_margin = Cm(2.54)
    sec.left_margin = sec.right_margin = Cm(3.17)
    sec.header_distance = sec.footer_distance = Cm(1.30)
    grid = sec._sectPr.find(qn("w:docGrid"))
    if grid is not None:
        sec._sectPr.remove(grid)
    body = doc.styles["Normal"]
    set_font(body, "宋体", 12)
    body.paragraph_format.line_spacing = 1.5
    body.paragraph_format.space_after = Pt(0)
    body.paragraph_format.space_before = Pt(0)
    body.paragraph_format.widow_control = True
    body.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    for name, size, alignment, before in (
        ("Heading 1", 16, WD_ALIGN_PARAGRAPH.CENTER, 9),
        ("Heading 2", 14, WD_ALIGN_PARAGRAPH.LEFT, 6),
    ):
        st = doc.styles[name]
        set_font(st, "黑体", size, True)
        st.paragraph_format.alignment = alignment
        st.paragraph_format.line_spacing = 1.18
        st.paragraph_format.space_before = Pt(before)
        st.paragraph_format.space_after = Pt(4)
        st.paragraph_format.keep_with_next = True
    hdr = compact(sec.header.paragraphs[0])
    hdr.paragraph_format.tab_stops.add_tab_stop(Cm(14.66), WD_TAB_ALIGNMENT.RIGHT)
    set_font(hdr.add_run("东北大学人工智能专业课程作业\t李勤飞 20245632"), "宋体", 10)
    # The template Header style carries built-in tab stops. Use a plain paragraph.
    hdr.style = body
    footer = compact(sec.footer.paragraphs[0], WD_ALIGN_PARAGRAPH.CENTER)
    footer.style = body
    field = OxmlElement("w:fldSimple")
    field.set(qn("w:instr"), " PAGE ")
    footer._p.append(field)
    return doc


def para(doc, text):
    p = doc.add_paragraph(text)
    p.paragraph_format.first_line_indent = Pt(24)
    p._p.pPr.ind.set(qn("w:firstLineChars"), "200")
    return p


def h(doc, number, title):
    return doc.add_heading(f"{number}　{title}", level=2 if "." in number else 1)


def caption(doc, text, above=False):
    p = compact(doc.add_paragraph(), WD_ALIGN_PARAGRAPH.CENTER, 4, 4, 1.1)
    set_font(p.add_run(text), "宋体", 10.5)
    p.paragraph_format.keep_with_next = above


def figure(doc, filename, label, width=14.0):
    p = compact(doc.add_paragraph(), WD_ALIGN_PARAGRAPH.CENTER, 3)
    p.add_run().add_picture(str(RESULTS / "figures" / filename), width=Cm(width))
    p.paragraph_format.keep_with_next = True
    caption(doc, label)


def table(doc, caption_text, headers, rows, widths):
    caption(doc, caption_text, above=True)
    t = doc.add_table(rows=1 + len(rows), cols=len(headers))
    t.alignment, t.autofit = WD_TABLE_ALIGNMENT.CENTER, False
    for col, width in zip(t.columns, widths):
        col.width = Cm(width)
    for n, (r, values) in enumerate(zip(t.rows, [headers, *rows])):
        if n == 0:
            r._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
        r._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
        for j, (cell, value, width) in enumerate(zip(r.cells, values, widths)):
            cell.width = Cm(width)
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            p = compact(cell.paragraphs[0], WD_ALIGN_PARAGRAPH.LEFT if j == 0
                        else WD_ALIGN_PARAGRAPH.CENTER, 3, 3, 1.05)
            set_font(p.add_run(str(value)), "宋体", 10.5, bold=(n == 0))
            p.paragraph_format.keep_with_next = n == 0
            pr = cell._tc.get_or_add_tcPr()
            if n == 0:
                shade = OxmlElement("w:shd")
                shade.set(qn("w:fill"), "E1EAF0")
                pr.append(shade)
            edges = OxmlElement("w:tcBorders")
            edge = OxmlElement("w:bottom")
            edge.set(qn("w:val"), "single")
            edge.set(qn("w:sz"), "5")
            edge.set(qn("w:color"), "B9C7D2")
            edges.append(edge)
            pr.append(edges)


def rate(x):
    return f"{100 * float(x):.2f}"


def write_report():
    audit = json.loads((RESULTS / "audit.json").read_text(encoding="utf-8"))
    models = read_rows("model_metrics")
    ablation = {row["sensors"]: row for row in read_rows("ablation")}
    classes = read_rows("class_metrics")
    people = sorted(read_rows("subject_metrics"), key=lambda r: float(r["macro_f1"]))
    matrix = read_rows("confusion_matrix")
    best = next(r for r in models if r["model"] == audit["primary_model"])
    best_name = MODELS[best["model"]]
    train, test, peak = audit["train"], audit["test"], audit["peak_audit"]
    doc = setup()
    p = compact(doc.add_paragraph(), WD_ALIGN_PARAGRAPH.CENTER, 0, 4, 1.25)
    set_font(p.add_run("基于时频特征的人体活动识别数据分析项目\n——以 UCI HAR 数据集为例"), "黑体", 18, True)
    p = compact(doc.add_paragraph(), WD_ALIGN_PARAGRAPH.CENTER, 1, 6, 1.15)
    set_font(p.add_run("东北大学计算机系统与工程学院　人工智能专业　李勤飞（20245632）"), "宋体", 10.5)
    h(doc, "1", "项目概述")
    para(doc, "穿戴全下肢外骨骼时，同一条腿在平地行走与上下楼梯中需要完成不同的动作。如果只在腰部布置一个惯性测量单元，能否从短时信号判断使用者正在做什么？本项目将问题限定为六类活动识别，模型每次读取一个窗口，输出平走、上楼、下楼、坐、站或卧中的一个标签。")
    para(doc, "实验重点是模型换到新使用者后能否维持识别能力，以及加入陀螺仪能否弥补单用加速度的不足。为此，先用同一套时频特征对比两种模型，再逐一移除传感器并重新调参。对于今后的外骨骼仿真，分类结果可作为上层策略的候选观测量。这里检验的是活动信息能否从腰部信号中读出，策略是否改善助行效果需要另做闭环实验。")
    h(doc, "2", "数据层面")
    h(doc, "2.1", "采集方式与样本构成")
    para(doc, "数据取自 UCI Human Activity Recognition Using Smartphones。30 名 19～48 岁志愿者腰佩 Samsung Galaxy S II，按实验流程完成六类活动，采集者依据录像人工标注。加速度计和陀螺仪的采样率均为 50 Hz。发布者完成滤波，以 128 帧（2.56 s）切窗，相邻窗重叠 50%，共得到 10 299 个已标注窗口[1-2]。")
    figure(doc, "class_distribution.png", "图 1　六类活动的窗口数（蓝色为开发集，橙色为测试集）", 13.5)

    doc.add_page_break()
    h(doc, "2.2", "质量检查与异常峰值")
    para(doc, f"通过下载脚本从 UCI 获取压缩包并核验哈希值。每窗选用三轴总加速度（g）与三轴角速度（rad/s），输入矩阵为 6×128。逐轴检查非有限值，开发集检出 {train['raw_nonfinite']} 个，测试集检出 {test['raw_nonfinite']} 个。清洗逻辑可在单窗单轴内对缺测点作线性插值，端点沿用最近有效值。整轴缺失时保留空值，特征层使用训练折的中位数填补。")
    para(doc, f"对每窗各轴的绝对峰值，以开发集的第三四分位数加三倍四分位距为警戒线。至少一轴越线的开发窗有 {peak['train_flagged_windows']} 个，测试窗有 {peak['test_flagged_windows']} 个。快速下楼等动作也会产生峰值，现有标注难以区分冲击与仪器误差，因此保留这些窗口。峰值标记仅用于描述，各轴阈值随审计结果一同保存。")
    h(doc, "2.3", "由时序构造特征")
    para(doc, "六个轴向序列保留了朝向信息。另对每种传感器逐帧计算三轴欧氏模长，以保留对坐标旋转不敏感的幅值。对八条序列分别提取均值、标准差、均方根、极差、四分位距、相邻差绝对值的均值、去均值后的非直流主频和频带功率比，共 64 维。频带功率比取 0.75～3.25 Hz 的功率占所有正频率功率的比例，用于描述节律性。短窗的频率间隔约为 0.391 Hz，主频只能粗略描述周期。")
    h(doc, "2.4", "按受试者隔离训练、验证与测试")
    para(doc, "保留官方 21 人开发集（7 352 窗）和 9 人测试集（2 947 窗）。用种子 42 打乱开发集受试者编号，分成三组轮流验证，每次以 14 人训练、7 人验证。脚本核验各集合受试者互斥，确保同一人的重叠窗只出现在同一侧。超参数确定后，以全部 21 人重新拟合，再对留出的 9 人预测。")
    table(doc, "表 1　开发集三折的实际划分", ["折次", "训练人数", "验证人数", "训练窗数", "验证窗数"],
          [(f["fold"], len(f["training_subjects"]), len(f["validation_subjects"]),
            f["train_windows"], f["val_windows"]) for f in audit["folds"]], [2.2, 2.8, 2.8, 3.3, 3.3])

    doc.add_page_break()
    h(doc, "3", "方法层面")
    h(doc, "3.1", "模型与类权重")
    para(doc, "多项逻辑回归以各类线性得分估计活动概率。它提供了一个可解释的起点，可以检验腰部朝向、振动强度和节律等信息经过特征变换后能否通过线性边界区分。均值、功率比和频率的量纲不同，因此在训练折拟合中位数填补器和标准化器，再将同一变换用于验证折。")
    para(doc, "极端随机树（ExtraTrees）在各节点从候选特征与随机阈值中选择划分，并汇总多棵树的类别概率，适合检验特征间的非线性交互[3]。树模型同样使用训练折的中位数填补器。开发集中下楼有 986 窗，卧有 1 407 窗。两模型均按当前训练数据中类别频数的倒数赋权，让少数类在拟合中获得更大权重。")
    h(doc, "3.2", "网格搜索与传感器对照")
    lr_params = json.loads(next(r for r in models if r["model"] == "LogisticRegression")["params"])
    et_params = json.loads(next(r for r in models if r["model"] == "ExtraTrees")["params"])
    para(doc, "逻辑回归的逆正则化强度 C 取 0.1、1、10，最多迭代 2 000 次。极端随机树固定为 120 棵，叶节点最少样本数取 1 或 3，每次划分考虑的特征数取维度的平方根或 70%。所有组合使用相同三折，以验证宏 F1 的算术平均值选优。模型支持的随机状态均设为 42。")
    para(doc, f"在双传感器条件下，逻辑回归选出的 C 为 {lr_params['logisticregression__C']}，树模型选出的叶节点最少样本数为 {et_params['extratreesclassifier__min_samples_leaf']}，候选特征设置为 {et_params['extratreesclassifier__max_features']}。两者中验证均值较高的{best_name}作为主模型。仅保留加速度或仅保留角速度时，各有 32 维特征，沿用主模型和同一组受试者折，在原网格重新选参。整个选择过程在读取测试集前完成。")
    h(doc, "4", "分析层面")
    h(doc, "4.1", "评价指标与模型对比")
    para(doc, "准确率按全部测试窗口计数。精确率 P、召回率 R 与 F1 先逐类计算，再对六类等权平均。表 2 的验证列给出最优配置三折宏 F1 的均值与标准差，其余列为一次独立测试结果。折间波动反映更换验证受试者后的差异。")
    table(doc, "表 2　双传感器模型比较（单位为 %）", ["模型", "验证宏 F1", "准确率", "宏 P", "宏 R", "宏 F1"],
          [(MODELS[r["model"]], rate(r["cv_f1"]) + "±" + rate(r["cv_sd"]),
            rate(r["accuracy"]), rate(r["macro_precision"]), rate(r["macro_recall"]), rate(r["macro_f1"]))
           for r in models], [2.9, 3.2, 2.1, 2.0, 2.0, 2.2])

    doc.add_page_break()
    h(doc, "4.2", "同一批测试窗上的传感器消融")
    table(doc, "表 3　主模型在不同传感器配置下的表现（单位为 %）",
          ["输入", "维度", "验证宏 F1", "测试准确率", "测试宏 F1"],
          [(SENSORS[k], r["dimensions"], rate(r["cv_f1"]), rate(r["accuracy"]), rate(r["macro_f1"]))
           for k, r in ablation.items()], [3.6, 1.4, 3.1, 3.2, 3.1])
    def delta(key):
        diff = 100 * (float(ablation["both"]["macro_f1"]) - float(ablation[key]["macro_f1"]))
        return ("高" if diff >= 0 else "低") + f" {abs(diff):.2f} 个百分点"
    para(doc, f"在相同测试人群上，融合模型的宏 F1 比仅用加速度{delta('acc_only')}，比仅用角速度{delta('gyro_only')}。加速度中含有重力在各轴上的投影，能提供静态姿势线索。角速度记录腰部转动，在静止时缺少这一方向参照。消融结果刻画了两种观测的贡献，具体动作依赖哪一轴，还需要进一步控制佩戴朝向来验证。")
    h(doc, "4.3", "错误集中在哪些活动")
    figure(doc, "confusion_matrix.png", "图 2　主模型测试混淆矩阵（行为真实标签，列为预测标签，数字为窗口数）", 13.6)
    i, j = max(((i, j) for i in range(6) for j in range(6) if i != j),
               key=lambda ij: int(matrix[ij[0]][ACTIVITIES[ij[1]]]))
    errors = test["windows"] - sum(int(matrix[k][a]) for k, a in enumerate(ACTIVITIES))
    stair_walk = sum(int(matrix[k]["Walk"]) for k in (1, 2))
    stairs = sum(test["class_counts"][ACTIVITIES[k]] for k in (1, 2))
    para(doc, f"主模型在 {test['windows']:,} 窗中错判 {errors} 窗。最大单向混淆为“{ACTIVITY_ZH[i]}”判成“{ACTIVITY_ZH[j]}”，共 {matrix[i][ACTIVITIES[j]]} 窗。对外骨骼运动模式选择尤其值得留意的是，{stairs} 个真实上下楼窗口中有 {stair_walk} 个被判为平走（{stair_walk / stairs:.2%}）。相邻窗口存在重叠，这些计数不能换算成同等数量的独立步次或模式切换事件。")
    weakest = min(range(6), key=lambda k: float(classes[k]["recall"]))
    para(doc, f"六类中召回率最低的是{ACTIVITY_ZH[weakest]}（{rate(classes[weakest]['recall'])}%）。在 {test['class_counts']['Downstairs']} 个下楼窗中，{matrix[2]['Upstairs']} 个被判成上楼。这类方向相反的错误提示，仅识别出“正在走楼梯”仍不足以选择辅助模式。9 名测试者的宏 F1 从 {rate(people[0]['macro_f1'])}% 到 {rate(people[-1]['macro_f1'])}%，复现实验保留了逐人指标和逐窗预测。")

    doc.add_page_break()
    h(doc, "5", "讨论与局限")
    other = next(r for r in models if r["model"] != best["model"])
    cv_gap = (float(best["cv_f1"]) - float(other["cv_f1"])) * 100
    best_test = max(models, key=lambda r: float(r["macro_f1"]))
    test_gap = abs(float(best["macro_f1"]) - float(other["macro_f1"])) * 100
    para(doc, f"{best_name}在分组验证中仅领先 {cv_gap:.2f} 个百分点，测试集上则以{MODELS[best_test['model']]}得分最高（宏 F1 为 {rate(best_test['macro_f1'])}%，领先 {test_gap:.2f} 个百分点）。这样的排序变化说明仅凭本次划分不足以判断哪种模型普遍占优。坐与站可能呈现相近的腰部朝向，现有标注无法把这些混淆归因于某一人的动作习惯或设备偏移。")
    para(doc, "外骨骼应用还面临时间尺度差异。一个窗口长 2.56 s，按官方切窗方式每 1.28 s 更新一次，动作转换附近可能同时包含两类运动。数据没有足底接触事件、肌电或关节力矩，也没有穿戴外骨骼后的响应。后续可先在仿真中用更短的因果窗口识别模式，以切换延迟和误切换次数评价，再加入足底接触或关节编码器，与现有腰部方案做受试者独立对照。")
    h(doc, "6", "结论与复现说明")
    para(doc, f"以开发集三折结果选择的{best_name}在 9 名独立受试者上取得 {rate(best['accuracy'])}% 准确率和 {rate(best['macro_f1'])}% 宏 F1。逐模态对照为后续仿真中保留哪些传感器提供了实验依据。GitHub 链接状态为“仓库上传后补充”。")
    para(doc, f"实验使用 Python {audit['python']}，随机种子为 {audit['seed']}。在项目根目录建立虚拟环境后，依次执行下列命令。结果表、混淆矩阵和逐窗预测位于 results 目录，可直接核对表 2、表 3 及图 2。")
    for cmd in ("python -m pip install -r requirements.txt", "python src/download_data.py",
                "python src/run_experiment.py", "python scripts/build_report.py"):
        p = compact(doc.add_paragraph(), before=1, line=1.1)
        p.paragraph_format.left_indent = Cm(.84)
        set_font(p.add_run(cmd), "宋体", 11)
    h(doc, "7", "参考文献")
    refs = [
        "REYES-ORTIZ J, ANGUITA D, GHIO A, et al. Human activity recognition using smartphones[DS/OL]. UCI Machine Learning Repository, 2013[2026-12-12]. https://doi.org/10.24432/C54S4K.",
        "ANGUITA D, GHIO A, ONETO L, et al. A public domain dataset for human activity recognition using smartphones[C]//Proceedings of the 21st European Symposium on Artificial Neural Networks, Computational Intelligence and Machine Learning. Bruges: i6doc.com, 2013: 437-442.",
        "GEURTS P, ERNST D, WEHENKEL L. Extremely randomized trees[J]. Machine Learning, 2006, 63(1): 3-42. DOI:10.1007/s10994-006-6226-1.",
    ]
    for no, ref in enumerate(refs, 1):
        p = compact(doc.add_paragraph(), before=2, line=1.1)
        p.paragraph_format.left_indent, p.paragraph_format.first_line_indent = Cm(.58), Cm(-.58)
        p._p.pPr.ind.attrib.pop(qn("w:firstLineChars"), None)
        set_font(p.add_run(f"[{no}]  {ref}"), "宋体", 10.5)
    doc.save(REPORT)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--docx-only", action="store_true")
    args = parser.parse_args()
    write_report()
    if not args.docx_only:
        soffice = shutil.which("soffice") or shutil.which("libreoffice")
        if soffice:
            subprocess.run([soffice, "--headless", "--convert-to", "pdf", "--outdir",
                            str(ROOT), str(REPORT)], check=True)
        else:
            from docx2pdf import convert
            convert(str(REPORT), keep_active=True)
        pdf = REPORT.with_suffix(".pdf")
        if not pdf.is_file() or pdf.stat().st_size == 0:
            raise RuntimeError("No PDF was produced")
        print(pdf.name)
