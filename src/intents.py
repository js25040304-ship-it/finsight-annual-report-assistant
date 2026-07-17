"""Guided research topics and lightweight ambiguity detection."""

from __future__ import annotations


INVESTMENT_TOPICS = {
    "overview": {
        "label": "全部概览",
        "description": "先看投资收益总体变化，再归纳增减幅度最大的项目。",
        "question": (
            "对比东方财富2024年和2025年的投资收益。请按总体变化、"
            "主要增加项、主要减少项组织，并说明最值得关注的变化。"
        ),
        "retrieval_query": "投资收益 本期发生额 上期发生额 合计",
    },
    "total": {
        "label": "投资收益整体变化",
        "description": "比较两年投资收益合计及主要构成。",
        "question": (
            "东方财富2025年相比2024年的投资收益整体发生了什么变化？"
            "请先比较合计金额，再说明主要构成。"
        ),
        "retrieval_query": "投资收益 本期发生额 上期发生额 合计",
    },
    "increases": {
        "label": "增加最多的项目",
        "description": "找出金额增加最明显的投资收益项目。",
        "question": (
            "2025年相比2024年，东方财富哪些投资收益项目增加最多？"
            "请按变化金额排序说明。"
        ),
        "retrieval_query": "投资收益 本期发生额 上期发生额 合计",
    },
    "decreases": {
        "label": "减少最多的项目",
        "description": "找出下降或由正转负的投资收益项目。",
        "question": (
            "2025年相比2024年，东方财富哪些投资收益项目减少最多？"
            "请重点说明下降和由正转负的项目。"
        ),
        "retrieval_query": "投资收益 本期发生额 上期发生额 合计",
    },
    "cash_flow": {
        "label": "投资活动现金流",
        "description": "比较投资活动现金流入、流出及净额变化。",
        "question": (
            "对比东方财富2024年和2025年的投资活动现金流，"
            "重点说明现金流入、现金流出和投资活动现金流量净额的变化。"
        ),
        "retrieval_query": "投资活动产生的现金流量 收回投资 投资支付 现金流量净额",
    },
    "long_term_equity": {
        "label": "长期股权投资",
        "description": "查看长期股权投资及相关收益的年度变化。",
        "question": (
            "对比东方财富2024年和2025年的长期股权投资及相关投资收益，"
            "说明主要变化并区分合并口径与母公司口径。"
        ),
        "retrieval_query": "长期股权投资 成本法 权益法 投资收益",
    },
}

BUSINESS_TOPICS = {
    "overview": {
        "label": "全部概览",
        "description": "概括两年主要业务构成、共同点和重要变化。",
        "question": (
            "对比东方财富2024年和2025年的主要业务。请先说明业务构成，"
            "再归纳保持不变的部分和发生变化的重点。"
        ),
        "retrieval_query": "主要业务 证券业务 金融电子商务服务 金融数据服务",
    },
    "structure": {
        "label": "核心业务构成",
        "description": "查看公司由哪些业务板块构成，以及各板块提供什么服务。",
        "question": (
            "东方财富2024年和2025年的核心业务由哪些板块构成？"
            "请分别说明各业务板块的主要服务，并比较两年是否发生变化。"
        ),
        "retrieval_query": "主要业务 具体服务内容 证券业务 金融电子商务服务 金融数据服务",
    },
    "securities": {
        "label": "证券业务",
        "description": "比较证券经纪、信用、资产管理和固定收益等业务重点。",
        "question": (
            "对比东方财富2024年和2025年的证券业务，说明经纪、信用、"
            "资产管理、固定收益等业务重点发生了哪些变化。"
        ),
        "retrieval_query": "证券业务 东方财富证券 经纪业务 信用业务 资产管理 固定收益",
    },
    "fund_sales": {
        "label": "基金销售业务",
        "description": "查看天天基金及金融电子商务服务业务的年度变化。",
        "question": (
            "对比东方财富2024年和2025年的基金销售业务，"
            "重点说明天天基金和金融电子商务服务业务的变化。"
        ),
        "retrieval_query": "金融电子商务服务业务 天天基金 基金销售",
    },
    "financial_data": {
        "label": "金融数据服务",
        "description": "查看金融数据终端、数据服务对象与产品方向的变化。",
        "question": (
            "对比东方财富2024年和2025年的金融数据服务业务，"
            "说明产品、服务对象和业务方向有哪些共同点与变化。"
        ),
        "retrieval_query": "金融数据服务业务 金融数据终端 服务 用户",
    },
    "technology": {
        "label": "AI 与技术布局",
        "description": "查看人工智能、大模型和技术平台在业务中的应用。",
        "question": (
            "对比东方财富2024年和2025年在人工智能、大模型和技术平台方面"
            "的业务布局，说明新增进展和应用方向。"
        ),
        "retrieval_query": "人工智能 大模型 妙想 技术平台 应用",
    },
}

FINANCIAL_TOPICS = {
    "overview": {
        "label": "全部概览",
        "description": "集中查看收入、利润、现金流、收益率和资产规模。",
        "question": (
            "对比东方财富2024年和2025年的核心经营数据，"
            "概括收入、利润、经营现金流、每股收益、净资产收益率和资产规模变化。"
        ),
        "retrieval_query": "主要会计数据 财务指标 营业总收入 净利润 资产总额",
    },
    "revenue_profit": {
        "label": "收入与利润",
        "description": "比较营业总收入、归母净利润和扣非净利润。",
        "question": (
            "对比东方财富2024年和2025年的营业总收入、归母净利润"
            "和扣非净利润，并说明增长情况。"
        ),
        "retrieval_query": "主要会计数据 营业总收入 净利润 扣除非经常性损益",
    },
    "earnings_quality": {
        "label": "利润质量",
        "description": "对照归母净利润与扣非净利润，观察非经常性损益影响。",
        "question": (
            "对比东方财富2024年和2025年的归母净利润与扣非净利润，"
            "分析两者差距及利润质量变化。"
        ),
        "retrieval_query": "主要会计数据 净利润 扣除非经常性损益 利润质量",
    },
    "shareholder_returns": {
        "label": "每股收益与 ROE",
        "description": "查看基本每股收益、稀释每股收益和净资产收益率。",
        "question": (
            "对比东方财富2024年和2025年的基本每股收益、稀释每股收益"
            "和加权平均净资产收益率。"
        ),
        "retrieval_query": "主要会计数据 每股收益 加权平均净资产收益率",
    },
    "asset_scale": {
        "label": "资产规模",
        "description": "比较资产总额和归属于上市公司股东的净资产。",
        "question": (
            "对比东方财富2024年末和2025年末的资产总额"
            "及归属于上市公司股东的净资产，并说明规模变化。"
        ),
        "retrieval_query": "主要会计数据 资产总额 归属于上市公司股东的净资产",
    },
    "cash_flow": {
        "label": "经营现金流",
        "description": "将经营现金流量净额与归母净利润放在一起观察。",
        "question": (
            "对比东方财富2024年和2025年的经营活动现金流量净额，"
            "并结合归母净利润说明现金流与盈利表现的变化。"
        ),
        "retrieval_query": "主要会计数据 经营活动产生的现金流量净额 净利润",
    },
}

RISK_TOPICS = {
    "overview": {
        "label": "全部风险概览",
        "description": "查看两年风险类别、排序、表述和应对措施变化。",
        "question": (
            "对比东方财富2024年和2025年披露的主要风险。"
            "请按风险类别说明共同点、排序或表述变化以及应对措施变化。"
        ),
        "retrieval_query": "主要风险 风险因素 应对措施",
    },
    "market": {
        "label": "资本市场波动",
        "description": "查看市场景气度变化对证券、基金等业务的影响。",
        "question": (
            "对比东方财富2024年和2025年披露的资本市场景气度波动风险，"
            "说明风险影响和应对措施是否发生变化。"
        ),
        "retrieval_query": "资本市场景气度波动风险 应对措施",
    },
    "system_security": {
        "label": "系统与网络安全",
        "description": "比较信息传输、交易系统和安全运行相关风险。",
        "question": (
            "对比东方财富2024年和2025年的互联网信息传输及交易系统安全运行风险，"
            "说明风险表述与应对措施的变化。"
        ),
        "retrieval_query": "互联网信息传输 交易系统 安全运行风险 应对措施",
    },
    "policy": {
        "label": "宏观经济与政策",
        "description": "查看宏观环境和行业政策变化带来的影响。",
        "question": (
            "对比东方财富2024年和2025年的宏观经济及行业政策风险，"
            "说明风险来源、可能影响和应对措施。"
        ),
        "retrieval_query": "宏观经济 行业政策风险 应对措施",
    },
    "competition": {
        "label": "行业竞争",
        "description": "比较行业竞争加剧风险及公司的应对重点。",
        "question": (
            "对比东方财富2024年和2025年的行业竞争加剧风险，"
            "说明竞争压力和应对重点是否发生变化。"
        ),
        "retrieval_query": "行业竞争进一步加剧风险 应对措施",
    },
    "compliance": {
        "label": "法律与合规",
        "description": "查看监管要求、法律合规风险和管理措施。",
        "question": (
            "对比东方财富2024年和2025年的法律合规风险，"
            "说明监管环境、风险表述和合规管理措施的变化。"
        ),
        "retrieval_query": "法律合规风险 监管 合规管理 应对措施",
    },
}

R_AND_D_TOPICS = {
    "overview": {
        "label": "全部概览",
        "description": "综合查看研发投入、研发人员和重点项目变化。",
        "question": (
            "对比东方财富2024年和2025年的研发情况，"
            "概括研发投入、研发人员、重点项目和技术方向变化。"
        ),
        "retrieval_query": "研发投入 研发人员 主要研发项目 人工智能",
        "comparison_table": True,
    },
    "investment": {
        "label": "研发投入金额",
        "description": "比较研发投入金额及研发支出资本化情况。",
        "question": (
            "对比东方财富2024年和2025年的研发投入金额"
            "及研发支出资本化情况，并说明变化。"
        ),
        "retrieval_query": "研发投入金额 研发支出资本化",
        "comparison_table": False,
    },
    "intensity": {
        "label": "研发投入强度",
        "description": "查看研发投入占营业总收入比例及其变化。",
        "question": (
            "对比东方财富2024年和2025年的研发投入占营业总收入比例，"
            "并结合研发支出资本化比例说明研发投入强度。"
        ),
        "retrieval_query": "研发投入占营业总收入比例 资本化研发支出",
        "comparison_table": False,
    },
    "headcount": {
        "label": "研发人员",
        "description": "比较研发人员数量及其占公司总人数的比例。",
        "question": (
            "对比东方财富2024年和2025年的研发人员数量"
            "及研发人员数量占比，并说明变化。"
        ),
        "retrieval_query": "研发人员数量 研发人员数量占比",
        "comparison_table": False,
    },
    "structure": {
        "label": "研发人员结构",
        "description": "比较研发人员学历和年龄结构。",
        "question": (
            "对比东方财富2024年和2025年研发人员的学历和年龄结构，"
            "说明硕士、博士及各年龄段人数变化。"
        ),
        "retrieval_query": "研发人员学历 年龄构成 本科 硕士 博士",
        "comparison_table": False,
    },
    "projects": {
        "label": "重点项目与 AI",
        "description": "比较重点研发项目、大模型和智能化应用方向。",
        "question": (
            "对比东方财富2024年和2025年的重点研发项目，"
            "说明妙想金融大模型、智能化产品和技术平台方向的变化。"
        ),
        "retrieval_query": "主要研发项目 妙想金融大模型 智能化产品 技术平台",
        "comparison_table": True,
    },
}

FUTURE_PLAN_TOPICS = {
    "overview": {
        "label": "全部概览",
        "description": "对照两年总体战略、经营重点和新增方向。",
        "question": (
            "对比东方财富2024年和2025年年报披露的未来发展战略与下一年度经营计划。"
            "请归纳保持不变的方向、重点发生的变化和新增举措。"
        ),
        "retrieval_query": "公司未来发展的展望 未来发展战略 年度经营计划",
    },
    "strategy": {
        "label": "战略重点",
        "description": "查看长期主义、用户中心和财富管理生态圈等战略主线。",
        "question": (
            "对比东方财富2024年和2025年披露的未来发展战略，"
            "说明公司的长期战略主线、保持不变的重点和表述变化。"
        ),
        "retrieval_query": "未来发展战略 战略定力 长期主义 用户需求 财富管理生态圈",
    },
    "securities": {
        "label": "证券与资管计划",
        "description": "比较证券、资管、研究和机构服务的发展重点。",
        "question": (
            "对比东方财富2024年和2025年经营计划中的证券与资产管理业务，"
            "说明财富管理、资管产品、研究及机构服务方向有哪些变化。"
        ),
        "retrieval_query": (
            "深耕数字金融领域 综合服务生态 财富管理 资管业务 "
            "研究团队 机构客户"
        ),
    },
    "fund_service": {
        "label": "基金销售与用户服务",
        "description": "查看天天基金、智慧服务和投资者陪伴体系的变化。",
        "question": (
            "对比东方财富2024年和2025年经营计划中的基金销售与用户服务，"
            "说明智能化服务、投资者陪伴和产品体验方面的变化。"
        ),
        "retrieval_query": (
            "推动基金销售发展 基金理财 智慧服务 AI "
            "投资者陪伴 用户体验"
        ),
    },
    "technology": {
        "label": "AI 与技术建设",
        "description": "比较大模型、算力、数据和智能化应用规划。",
        "question": (
            "对比东方财富2024年和2025年经营计划中的人工智能与技术建设，"
            "说明金融大模型、算力、数据资源和业务应用方向的变化。"
        ),
        "retrieval_query": "年度经营计划 人工智能 金融大模型 多元算力 数据资源 智能化",
    },
    "governance": {
        "label": "治理与投资者关系",
        "description": "查看公司治理、长期投资价值和投资者沟通计划。",
        "question": (
            "对比东方财富2024年和2025年经营计划中的公司治理与投资者关系安排，"
            "说明内控合规、长期投资价值和投资者沟通重点的变化。"
        ),
        "retrieval_query": "年度经营计划 公司治理 内控合规 长期投资价值 投资者沟通",
    },
    "risk_response": {
        "label": "风险与应对",
        "description": "结合未来规划查看主要经营风险及对应措施。",
        "question": (
            "结合东方财富2024年和2025年的未来经营计划，"
            "对比公司面临的主要经营风险及应对措施，并说明应对重点是否变化。"
        ),
        "retrieval_query": "公司未来发展的展望 可能面临的行业风险 应对措施 经营计划",
    },
}

GUIDED_AREAS = {
    "investment": {
        "label": "投资与收益",
        "index": "01",
        "description": "从固定口径查看两年投资相关数据，避免不同问法带来的偏差。",
        "topics": INVESTMENT_TOPICS,
        "comparison_table": False,
    },
    "business": {
        "label": "主要业务",
        "index": "02",
        "description": "按业务板块查看两年业务构成、经营重点和技术布局。",
        "topics": BUSINESS_TOPICS,
        "comparison_table": True,
    },
    "financial": {
        "label": "核心经营数据",
        "index": "03",
        "description": "按统一财务口径查看两年收入、利润、现金流和资产变化。",
        "topics": FINANCIAL_TOPICS,
        "comparison_table": False,
    },
    "risk": {
        "label": "风险因素",
        "index": "04",
        "description": "按风险类别对照两年表述、排序和应对措施变化。",
        "topics": RISK_TOPICS,
        "comparison_table": True,
    },
    "research": {
        "label": "研发与技术投入",
        "index": "05",
        "description": "对照两年研发投入、人员结构和重点技术项目。",
        "topics": R_AND_D_TOPICS,
        "comparison_table": False,
    },
    "future": {
        "label": "未来经营计划",
        "index": "06",
        "description": "对照两年未来战略、业务安排、技术建设和风险应对。",
        "topics": FUTURE_PLAN_TOPICS,
        "comparison_table": True,
    },
}


def needs_investment_clarification(question: str) -> bool:
    """Return True when 'investment' could refer to several report sections."""
    compact = "".join(question.split())
    if "投资" not in compact:
        return False
    specific_phrases = {
        "投资收益",
        "投资活动现金流",
        "投资活动产生的现金流",
        "长期股权投资",
        "证券投资",
        "自营投资",
        "投资支付",
        "收回投资",
    }
    return not any(phrase in compact for phrase in specific_phrases)


def topic_question(topic_key: str, area_key: str = "investment") -> str:
    if area_key not in GUIDED_AREAS:
        raise ValueError(f"Unknown guided area: {area_key}")
    topics = GUIDED_AREAS[area_key]["topics"]
    if topic_key not in topics:
        raise ValueError(f"Unknown {area_key} topic: {topic_key}")
    return topics[topic_key]["question"]


def topic_retrieval_query(topic_key: str, area_key: str = "investment") -> str:
    if area_key not in GUIDED_AREAS:
        raise ValueError(f"Unknown guided area: {area_key}")
    topics = GUIDED_AREAS[area_key]["topics"]
    if topic_key not in topics:
        raise ValueError(f"Unknown {area_key} topic: {topic_key}")
    return topics[topic_key]["retrieval_query"]
