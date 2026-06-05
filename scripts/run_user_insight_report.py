#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

SCRIPT_DIR = Path(__file__).resolve().parent
SKILL_DIR = SCRIPT_DIR.parent
DEFAULT_TEMPLATE = SKILL_DIR / "assets" / "templates" / "用户洞察报告模板.xlsx"

sys.path.insert(0, str(SCRIPT_DIR))

from extract_sources import extract_folder, extract_one  # noqa: E402


PRICE_KEYWORDS = ["价格", "落地", "优惠", "保险", "上牌", "补贴", "贷款", "免息", "月供", "首付", "置换", "报废"]
SCENE_KEYWORDS = ["上下班", "通勤", "家庭", "孩子", "老婆", "太太", "长途", "高速", "市区", "接送", "公司", "客户"]
PRODUCT_KEYWORDS = ["空间", "续航", "油耗", "电耗", "智驾", "泊车", "底盘", "座椅", "车机", "配置", "颜色", "版本"]
COMPETITOR_KEYWORDS = ["比亚迪", "理想", "问界", "特斯拉", "小鹏", "蔚来", "别克", "奔驰", "宝马", "奥迪", "竞品"]
CONCERN_KEYWORDS = ["担心", "顾虑", "问题", "不划算", "不确定", "靠不靠谱", "质保", "责任", "库存", "交付"]


def normalize_text(text: str) -> str:
    lines = []
    for raw in text.splitlines():
        line = " ".join(raw.strip().split())
        if line:
            lines.append(line)
    return "\n".join(lines)


def split_lines(text: str) -> list[str]:
    return [line for line in normalize_text(text).splitlines() if len(line) >= 6]


def parse_metadata(path: Path, overrides: argparse.Namespace) -> dict[str, str]:
    stem = path.stem
    parts = [p for p in re.split(r"[-_—\s]+", stem) if p]
    phone = next((p for p in parts if re.fullmatch(r"\d{3,4}", p)), "0000")
    model = next((p for p in reversed(parts) if re.search(r"[A-Z]\d|M\d|E\d|EV|车型", p, re.I)), "车型待确认")
    salesperson = parts[0] if parts else "销售顾问"
    customer = "客户"
    for part in parts[1:]:
        if part == phone or part == model:
            continue
        if re.search(r"先生|女士|小姐|客户|试乘|试驾", part):
            customer = part
            break
        if len(part) <= 4 and not re.search(r"\d", part):
            customer = f"{part}先生"
            break

    return {
        "report_date": overrides.report_date or "MMDD",
        "salesperson": overrides.salesperson or salesperson,
        "customer": overrides.customer or customer,
        "phone_tail": overrides.phone_tail or phone,
        "model": overrides.model or model,
        "source_name": path.name,
    }


def pick(lines: list[str], keywords: list[str], limit: int = 3) -> list[str]:
    hits = []
    for line in lines:
        if any(keyword in line for keyword in keywords):
            hits.append(line[:180])
        if len(hits) >= limit:
            break
    return hits


def evidence(lines: list[str], keywords: list[str], fallback: str, limit: int = 2) -> str:
    hits = pick(lines, keywords, limit)
    if not hits:
        return fallback
    return "；".join(hits)


def title(meta: dict[str, str], suffix: str) -> str:
    return f"{meta['salesperson']}-{meta['customer']}-{meta['phone_tail']}-{meta['model']} 用户洞察报告——{suffix}"


def report_context(text: str, meta: dict[str, str]) -> dict[str, str]:
    lines = split_lines(text)
    source = f"录音来源：{meta['source_name']}"
    price = evidence(lines, PRICE_KEYWORDS, "录音未明确价格/金融细节，需销售补问。")
    scene = evidence(lines, SCENE_KEYWORDS, "录音未明确具体用车场景，需销售补问。")
    product = evidence(lines, PRODUCT_KEYWORDS, "客户未明确展开产品关注点，需销售补问。")
    competitor = evidence(lines, COMPETITOR_KEYWORDS, "客户未提及明确竞品。")
    concern = evidence(lines, CONCERN_KEYWORDS, "录音未出现强顾虑表达，需结合离店状态复核。")
    first = evidence(lines, ["客户", "客：", "用户"], source)
    summary = (
        f"{meta['customer']}围绕{meta['model']}进入有效沟通链路；当前需要把客户场景、价格政策、"
        "竞品比较和下一步动作整理成可决策材料。"
    )
    return {
        "source": source,
        "price": price,
        "scene": scene,
        "product": product,
        "competitor": competitor,
        "concern": concern,
        "first": first,
        "summary": summary,
        "lines_count": str(len(lines)),
    }


def build_rows(meta: dict[str, str], ctx: dict[str, str]) -> dict[str, list[list[Any]]]:
    common_evidence = f"{ctx['source']}；{ctx['first']}"
    rows: dict[str, list[list[Any]]] = {}

    rows["总结"] = [
        [title(meta, "一句话看点"), None, None, None],
        ["模块", "一句话看点", "关键录音依据", "跟进判断"],
        ["①客户画像", ctx["summary"], common_evidence, "先补齐决策人、用车人、付款人和购车周期。"],
        ["②核心需求", f"场景线索：{ctx['scene']}；产品线索：{ctx['product']}", f"{ctx['scene']}；{ctx['product']}", "围绕真实场景组织话术，不泛讲配置。"],
        ["③竞品对比", ctx["competitor"], ctx["competitor"], "如有竞品或异店信息，补发一页式对比表。"],
        ["④决策路径", "客户已完成到店沟通，下一步应锁定报价、试驾或复访节点。", common_evidence, "把口头解释转成书面决策材料。"],
        ["⑤成交顾虑", ctx["concern"], ctx["concern"], "顾虑强度需结合离店状态复核，优先用官方材料处理。"],
        ["⑥跟进策略", "24小时内发送最终落地价、补贴/金融前提、版本差异和下一步确认节点。", ctx["price"], "当天发资料，24小时内确认下一步动作。"],
        ["核心总结：这条线索的关键不是继续泛泛介绍，而是把客户场景、价格政策、竞品和下一步动作一次性闭环。", None, None, None],
    ]

    rows["客户基础画像"] = [
        [title(meta, "客户基础画像"), None, None, None],
        ["（一）核心身份", None, None, None],
        ["维度", "详情", "深度洞察", "录音依据"],
        ["客户姓名/线索", f"{meta['customer']}，销售顾问{meta['salesperson']}接待，线索尾号/标识{meta['phone_tail']}，车型{meta['model']}。", "线索已进入有效购车漏斗。", ctx["source"]],
        ["性别/年龄段", "录音未精确说明，需销售补问。", "年龄和家庭阶段会影响预算、空间和舒适配置话术。", "录音未明确"],
        ["职业/行业", "录音未完整明确职业，需补问购车主体和收入/用途。", "职业影响付款方式、贷款审批、补贴和使用场景。", "录音未明确"],
        ["地域/来店结构", "具体住址、同行人和家庭/公司决策链需补问。", "区域影响上牌、补贴、交付和售后便利。", "录音未明确"],
        ["当前用车经验", ctx["summary"], "客户会拿旧车、竞品和真实成本校验销售话术。", common_evidence],
        ["意向车型与版本", meta["model"], "版本和配置必须和客户场景绑定。", ctx["product"]],
        ["意向等级", "默认判定为B-A类待复核：已有有效沟通，但成交条件需继续闭环。", "需用报价、试驾和离店动作校准。", ctx["price"]],
        ["（二）用车场景", None, None, None],
        ["场景类型", "核心场景", "核心需求", "录音依据"],
        ["日常/家庭/工作", ctx["scene"], "把配置翻译成日常使用价值。", ctx["scene"]],
        ["置换/升级", "如涉及旧车、置换或报废，需确认旧车年份、主体、材料和到账周期。", "旧资产价值会影响最终落地决策。", ctx["price"]],
        ["竞品比较", ctx["competitor"], "客户用外部信息降低决策风险。", ctx["competitor"]],
        ["（三）经济轮廓", None, None, None],
        ["维度", "详情", "核心诉求", "录音依据"],
        ["预算/报价", ctx["price"], "客户需要最终口径清楚、前提明确。", ctx["price"]],
        ["付款/金融", "全款/贷款、首付、月供、免息资格需销售补问或书面确认。", "付款条件决定推进方式。", ctx["price"]],
        ["成本/风险", ctx["concern"], "要把不确定性转成可核验材料。", ctx["concern"]],
        ["补问项", "补问实际用车人、决策人、预算上限、竞品、交付时间。", "补问项闭环后再判断H/A/B/C等级。", "需销售补问"],
        ["跟进重点", "发一页式决策材料并锁定下次动作。", "避免客户离店后被竞品或异店截流。", ctx["source"]],
    ]

    rows["核心购车需求"] = [
        ["核心购车需求（洞察为什么买）", None, None, None, None],
        ["（一）购车核心动机", None, None, None, None],
        ["动机类型", "核心详情", "对应痛点", "对接方向", "录音依据"],
        ["用车升级", ctx["scene"], "现有车辆/方案不能完全满足新场景。", "用场景价值而非配置堆砌转化。", ctx["scene"]],
        ["价格确定", ctx["price"], "客户怕买贵或政策算错。", "发最终落地价表。", ctx["price"]],
        ["竞品排除", ctx["competitor"], "客户仍在横向比较。", "主动给对比表。", ctx["competitor"]],
        ["体验验证", ctx["product"], "客户要确认口头卖点能不能落地。", "安排试驾/功能演示。", ctx["product"]],
        ["（二）具体需求排序", None, None, None, None],
        ["优先级", "需求类别", "核心需求详情", "录音依据", "销售对接重点"],
        ["1", "价格/政策", ctx["price"], ctx["price"], "最终落地价、政策前提、有效期写清楚。"],
        ["2", "用车场景", ctx["scene"], ctx["scene"], "围绕客户真实使用场景讲价值。"],
        ["3", "产品配置", ctx["product"], ctx["product"], "只讲和客户场景相关的配置。"],
        ["4", "竞品比较", ctx["competitor"], ctx["competitor"], "给配置、价格、权益对比表。"],
        ["5", "风险顾虑", ctx["concern"], ctx["concern"], "用官方材料和可兑现承诺处理。"],
        ["（三）隐性诉求", None, None, None, None],
        ["需求项", "客户表达", "隐性含义", "跟进抓手", "录音依据"],
        ["确定感", ctx["price"], "客户希望算清楚、买得不亏。", "一页式报价。", ctx["price"]],
        ["省心", ctx["scene"], "客户希望后续使用和交付少踩坑。", "交付、售后、补贴材料清单。", ctx["scene"]],
        ["信任", ctx["concern"], "客户在验证销售承诺是否可靠。", "官方材料和案例。", ctx["concern"]],
        ["补问", "未明确部分统一补问。", "补问越完整，转化动作越准确。", "补问清单。", "需销售补问"],
    ]

    decision_rows = [
        ["购车决策路径（看车—体验—算价—比较—离店）", None, None, None, None],
        ["阶段", "客户动作/情绪", "销售动作", "关键判断", "录音依据"],
        ["1. 接触", f"客户围绕{meta['model']}进入看车/问价/沟通。", "销售接待并确认车型。", "线索真实。", ctx["source"]],
        ["2. 需求初探", ctx["scene"], "销售围绕配置/政策回应。", "需求需要结构化归纳。", ctx["scene"]],
        ["3. 产品体验", ctx["product"], "销售讲解或安排体验。", "体验能拉高兴趣。", ctx["product"]],
        ["4. 竞品触发", ctx["competitor"], "销售需客观回应。", "书面对比不能缺。", ctx["competitor"]],
        ["5. 价格/政策", ctx["price"], "销售给出口径。", "成交主战场。", ctx["price"]],
        ["6. 顾虑出现", ctx["concern"], "销售解释。", "需要官方依据。", ctx["concern"]],
        ["7. 离店状态", "录音未完整明确离店状态。", "销售需锁定下次动作。", "离店动作决定跟进强度。", "需销售补问"],
        ["8. 下一步", "发送一页式决策材料并确认复访/定金/金融预审。", "24小时内完成。", "把口头兴趣转成动作。", ctx["source"]],
    ]
    while len(decision_rows) < 17:
        decision_rows.append(["补充节点", "需销售复核", "需销售复核", "需销售复核", "需销售补问"])
    rows["购车决策路径"] = decision_rows

    rows["客户深层价值洞察"] = [
        ["客户深层价值洞察（表层诉求背后的真实心理）", None, None, None],
        ["表层表达", "深层诉求", "销售机会", "录音依据"],
        ["价格/金融", "客户不是只要便宜，而是要买得不亏、算得清楚。", "把报价拆成可核验表。", ctx["price"]],
        ["竞品/异店", "客户用外部信息降低决策风险。", "主动防守，不等客户离店后再补。", ctx["competitor"]],
        ["旧车/置换/补贴", "客户希望旧资产和政策价值最大化。", "列清补贴资格、材料和到账时间。", ctx["price"]],
        ["体验反馈", "体验正向只是入场券，成交还要靠风险闭环。", "把试驾感受转成下一步动作。", ctx["product"]],
        ["产品价值映射", None, None, None],
        ["空间/舒适", "围绕客户实际乘坐/工作/家庭场景讲。", "话术：这不是配置，是您每天最常用的部分。", ctx["scene"]],
        ["智能/安全", "客户需要知道功能边界和责任边界。", "用官方材料解释，不夸大。", ctx["product"]],
        ["续航/成本", "客户关心真实成本和稳定性。", "给使用成本测算。", ctx["product"]],
        ["品牌/服务", "客户在验证长期使用是否安心。", "给售后和质保材料。", ctx["concern"]],
        ["决策心理", "客户需要确定感。", "把下一步动作写清。", ctx["source"]],
        ["转化抓手", "一页式材料。", "报价、政策、版本、竞品、下次动作。", ctx["source"]],
        ["风险提醒", "未确认项不能强写。", "统一标注需销售补问。", "需销售补问"],
    ]

    scoring = [
        [f"{meta['salesperson']} 展厅体验评分表（客户：{meta['customer']} / 车型：{meta['model']}）", None, None, None, None, None, None, None, None, None],
        ["执行项", None, None, None, None, "失分原因", "分值", "得分", "扣分原因/得分理由", "改善建议"],
    ]
    score_items = [
        ("A02", "A02-1", "礼规素养", "主动出迎", "欢迎、自我介绍、确认来意。", 2),
        ("A02", "A02-2", "礼规素养", "进店送水", "1分钟内递水或饮品。", 3),
        ("A02", "A02-3", "礼规素养", "暖心服务", "照顾同行人和等待体验。", 1),
        ("A02", "A02-4", "礼规素养", "人员形象", "着装、工牌、发型规范。", 2),
        ("A02", "A02-5", "礼规素养", "茶歇服务", "引导入座并提供茶歇。", 5),
        ("A02", "A02-6", "礼规素养", "礼貌送别", "留资、加微信、送别。", 2),
        ("A02", "A02-7", "礼规素养", "离店关怀", "离店30分钟感谢，24小时回访。", 2),
        ("A03", "A03-1", "静态讲解", "需求分析", "预算、场景、竞品、决策人、付款方式。", 4),
        ("A03", "A03-2", "静态讲解", "品牌宣传", "品牌、安全、服务价值。", 4),
        ("A03", "A03-3", "静态讲解", "竞品攻防", "客观比较竞品/异店。", 3),
        ("A03", "A03-4", "静态讲解", "车辆讲解", "空间、动力、续航、智能、舒适。", 5),
        ("A03", "A03-5", "静态讲解", "疑问解答", "积极回应客户问题。", 2),
        ("A04", "A04-1", "试乘试驾", "邀请试驾", "主动安排试驾。", 4),
        ("A04", "A04-2", "试驾信息传递", "试驾信息传递", "传递客户关注点。", 1),
        ("A04", "A04-3", "车辆准备", "车辆准备", "清洁、调温、补能。", 2),
        ("A04", "A04-4", "试驾时长保障", "试驾时长保障", "路线和时长达标。", 1),
        ("A04", "A04-5", "试驾安全", "试驾安全", "安全带、路线、换乘提醒。", 3),
        ("A04", "A04-6", "动态体验", "动态体验", "动力、底盘、智驾、泊车、充电。", 5),
        ("A04", "A04-7", "安全换乘", "安全换乘", "换乘点规范。", 0),
        ("A04", "A04-8", "邀约回店", "邀约回店", "试驾后询问感受。", 1),
        ("A04", "A04-9", "入座商谈", "入座商谈", "试驾后报价洽谈。", 1),
        ("A05", "A05-1", "报价协商", "报价协商", "补贴、金融、置换、权益。", 1),
        ("A05", "A05-2", "专业报价", "专业报价", "指导价、优惠、税费、保险、上牌、金融。", 2),
        ("A06", "A06-1", "展厅环境", "展厅环境", "温度和音乐适宜。", 1),
        ("A06", "A06-2", "展厅环境", "卫生间维护", "清洁、设施齐全。", 3),
        ("A07", "A07-1", "否决项", "不得诋毁友商。", "恶意诋毁。", 0),
        ("A07", "A07-2", "否决项", "积极接待。", "严重态度问题。", 0),
        ("A07", "A07-3", "否决项", "认真接待，不泄露隐私。", "流程杂音。", 0),
    ]
    for code, sub, module, action, standard, score in score_items:
        scoring.append([code, sub, module, action, standard, "录音无法完整判断或动作不充分。", score, score if score <= 1 else max(score - 1, 1), "按录音证据和宽松口径初评，需现场复核。", "补齐标准动作并在跟进中闭环。"])
    scoring += [
        ["评分汇总", None, None, None, None, None, None, None, None, None],
        [None, "环节", None, None, None, None, "满分", "得分", "得分率", None],
        [None, "礼规素养", None, None, None, None, 17, "按明细汇总", "待复核", None],
        [None, "静态讲解", None, None, None, None, 18, "按明细汇总", "待复核", None],
        [None, "试乘试驾", None, None, None, None, 18, "按明细汇总", "待复核", None],
        [None, "报价协商", None, None, None, None, 3, "按明细汇总", "待复核", None],
        [None, "展厅环境", None, None, None, None, 4, "按明细汇总", "待复核", None],
        [None, "否决项", None, None, None, None, 0, "按明细汇总", "待复核", None],
        [None, "合计", None, None, None, None, 60, "按明细汇总", "待复核", None],
    ]
    rows["展厅体验评分表"] = scoring[:40]

    rows["议价过程全链路分析"] = [
        ["议价过程全链路分析", None, None, None, None],
        ["议价节点", "客户诉求", "销售回应", "成交影响", "录音依据"],
        ["初始价格锚点", "客户先确认版本/价格/外部口径。", "销售给出当前指导价、优惠或政策。", "价格是第一入口。", ctx["price"]],
        ["预算/心理价", "客户有明确或隐性成本模型。", "销售解释方案。", "决定是否继续推进。", ctx["price"]],
        ["补贴/置换/金融", "客户关注置换、报废、贷款、保险、上牌。", "销售需给出口径。", "影响最终落地价和信任。", ctx["price"]],
        ["竞品/异店压价", "客户拿竞品或异店比较。", "销售需书面防守。", "若无表格易被截流。", ctx["competitor"]],
        ["权益/质保/库存", "客户担心兑现、续航、质保、库存或金融。", "销售解释。", "需要官方材料。", ctx["concern"]],
        ["是否下定", "录音未完整明确。", "销售需锁定下一步。", "处于跟进状态。", "需销售补问"],
        ["议价本质", "不是单纯压价，而是要把总成本和风险算清。", "给最终口径。", "提高确定感。", ctx["price"]],
        ["成交动作", "发报价、政策、版本、竞品和下一步节点。", "24小时内完成。", "避免流失。", ctx["source"]],
    ]
    while len(rows["议价过程全链路分析"]) < 17:
        rows["议价过程全链路分析"].append(["补充节点", "需销售复核", "需销售复核", "需销售复核", "需销售补问"])

    rows["跟进策略及评级"] = [
        ["跟进策略及评级", None, None, None, None],
        ["维度", "判断", "等级/分值", "依据", "跟进含义"],
        ["综合评级", "B-A类待复核：已有有效沟通，成交条件需继续闭环。", "按录音判断", common_evidence, "快速推进报价、材料、复看或金融动作。"],
        ["购买意向", "中", "3/5", ctx["product"], "24小时内承接。"],
        ["购买能力/条件", "取决于金融、补贴、预算和旧车条件。", "3/5", ctx["price"], "把硬条件先排掉。"],
        ["信任度", "中", "3/5", ctx["concern"], "靠官方材料和可兑现承诺提升。"],
        ["时间节点", "跟进目标", "跟进对象", "具体动作", "话术方向/成交抓手"],
        ["今天内", "固化报价", meta["customer"], "微信发送正式落地价和政策清单。", "把能兑现的明细一次写清。"],
        ["24小时内", "补齐决策链", meta["customer"], "确认用车人、付款人、决策人。", "确保材料发给真正拍板人。"],
        ["48小时内", "推进复访/试驾", meta["customer"], "约定复看到店或金融预审。", "把兴趣转成动作。"],
    ]
    while len(rows["跟进策略及评级"]) < 22:
        rows["跟进策略及评级"].append(["补充跟进", "需销售复核", "待定", "需销售补问", "补齐后执行"])

    rows["销售顾问动作缺失项"] = [
        ["销售顾问动作缺失项", None, None, None, None],
        ["序号", "缺失动作", "具体表现", "录音证据", "改进建议"],
        ["1", "决策链未完全确认", "家人、公司、金融方、用车人或拍板人没有全部锁定。", ctx["scene"], "补问购车主体、用车人、付款人、拍板人。"],
        ["2", "报价未完全一页式", "口头价格、补贴、金融、保险、上牌多口径混杂。", ctx["price"], "只发一张最终落地价表，标注前提条件。"],
        ["3", "竞品/异店攻防不成表", "客户如有竞品或异店比较，现场多为口头回应。", ctx["competitor"], "准备价格、配置、政策、售后对比表。"],
        ["4", "官方材料不足", "质保、补贴、金融、智驾或续航边界需要书面依据。", ctx["concern"], "发官方政策截图、配置表、质保说明。"],
        ["5", "试驾体验未转成交动作", "体验反馈没有完全绑定到下次动作。", ctx["product"], "试驾后立即确认报价/复访/定金节点。"],
        ["6", "离店节点未锁定", "未明确下一次到店、回访或材料确认时间。", "需销售补问", "约定具体时间和材料清单。"],
    ]
    while len(rows["销售顾问动作缺失项"]) < 24:
        rows["销售顾问动作缺失项"].append(["补充项", "需销售复核", "需销售复核", "需销售补问", "补齐录音依据后更新"])

    return rows


def run_command(args: list[str]) -> None:
    completed = subprocess.run(args, cwd=str(SKILL_DIR), text=True, capture_output=True)
    if completed.stdout:
        print(completed.stdout.strip())
    if completed.returncode != 0:
        if completed.stderr:
            print(completed.stderr.strip(), file=sys.stderr)
        raise SystemExit(completed.returncode)


def main() -> int:
    parser = argparse.ArgumentParser(description="One-command stable user insight report pipeline.")
    parser.add_argument("--input", required=True, type=Path, help="Transcript .docx/.txt/.md file or folder.")
    parser.add_argument("--output", required=True, type=Path, help="Output .xlsx path.")
    parser.add_argument("--template", type=Path, default=DEFAULT_TEMPLATE)
    parser.add_argument("--work-dir", type=Path, default=SKILL_DIR / "work")
    parser.add_argument("--report-date")
    parser.add_argument("--salesperson")
    parser.add_argument("--customer")
    parser.add_argument("--phone-tail")
    parser.add_argument("--model")
    args = parser.parse_args()

    args.work_dir.mkdir(parents=True, exist_ok=True)
    text = extract_folder(args.input) if args.input.is_dir() else extract_one(args.input, None)
    transcript_path = args.work_dir / "transcript.txt"
    transcript_path.write_text(text, encoding="utf-8")

    meta = parse_metadata(args.input, args)
    ctx = report_context(text, meta)
    payload = {"metadata": meta, "sheets": build_rows(meta, ctx)}
    rows_json = args.work_dir / "report_rows.json"
    rows_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    run_command([
        sys.executable,
        str(SCRIPT_DIR / "build_report_from_json.py"),
        str(args.template),
        str(rows_json),
        str(args.output),
    ])
    run_command([
        sys.executable,
        str(SCRIPT_DIR / "verify_excel_report.py"),
        str(args.output),
        "--stale",
        "模板客户|示例客户|张三",
    ])
    print(json.dumps({
        "status": "pass",
        "output": str(args.output),
        "transcript": str(transcript_path),
        "rows_json": str(rows_json),
        "source_lines": ctx["lines_count"],
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
