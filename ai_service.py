from __future__ import annotations

import json
import logging
import os
from typing import Any

from rag_service import ResumeRAGService

logger = logging.getLogger(__name__)

try:
    from openai import OpenAI
except ImportError:  # pragma: no cover - optional dependency at runtime
    OpenAI = None


SECTION_LABELS = {
    "education": "教育经历",
    "projects": "项目经历",
    "internships": "实习/工作经历",
    "skills": "技能栈",
    "awards": "奖项/竞赛",
    "summary": "个人总结",
}

COURSE_LIBRARY = [
    {
        "title": "Python 官方教程",
        "provider": "Python Docs",
        "url": "https://docs.python.org/3/tutorial/",
        "tags": {"后端开发", "AI应用/RAG开发", "算法/机器学习", "软件研发"},
        "reason": "适合补齐语法、标准库和工程写法基础。",
    },
    {
        "title": "FastAPI 官方教程",
        "provider": "FastAPI",
        "url": "https://fastapi.tiangolo.com/tutorial/",
        "tags": {"后端开发", "AI应用/RAG开发"},
        "reason": "适合直接补接口设计、参数校验、服务部署等后端能力。",
    },
    {
        "title": "Docker Get Started",
        "provider": "Docker Docs",
        "url": "https://docs.docker.com/get-started/",
        "tags": {"后端开发", "AI应用/RAG开发", "软件研发"},
        "reason": "适合把项目从“能跑”推进到“能部署、能演示”。",
    },
    {
        "title": "Hugging Face NLP Course",
        "provider": "Hugging Face",
        "url": "https://huggingface.co/learn/nlp-course/chapter1/1",
        "tags": {"AI应用/RAG开发", "算法/机器学习"},
        "reason": "适合系统补齐 Transformer、向量表示、文本任务等基础。",
    },
    {
        "title": "Machine Learning Specialization",
        "provider": "DeepLearning.AI / Coursera",
        "url": "https://www.coursera.org/specializations/machine-learning-introduction",
        "tags": {"算法/机器学习", "AI应用/RAG开发"},
        "reason": "适合建立机器学习、模型评估和优化的完整知识框架。",
    },
]

PROJECT_LIBRARY = {
    "AI应用/RAG开发": [
        {
            "title": "企业知识库问答系统",
            "reason": "和简历分析、检索增强这类项目连续性强，适合强化向量检索和服务落地。",
            "highlights": [
                "实现文档切分、Embedding、召回与重排链路",
                "补上多轮问答、引用依据展示和延迟指标",
                "配套 Docker 部署、日志监控和压测结果",
            ],
        },
        {
            "title": "多版本简历诊断与改写平台",
            "reason": "贴近求职场景，适合把已有项目升级成更完整的产品化作品。",
            "highlights": [
                "支持多份简历对比、岗位关键词映射和优化建议",
                "增加导出、历史记录和评分解释模块",
                "让每条建议绑定原文片段和改写示例",
            ],
        },
    ],
    "算法/机器学习": [
        {
            "title": "岗位匹配排序模型",
            "reason": "适合把“关键词匹配”升级成更像算法岗会追问的项目。",
            "highlights": [
                "构建岗位和简历特征工程或向量表示",
                "实现召回、排序、评估指标和误差分析",
                "补充 AUC、NDCG、准确率等量化结果",
            ],
        },
        {
            "title": "文本分类或信息抽取系统",
            "reason": "适合软件工程硕士转算法/AI 应用方向时建立模型训练闭环。",
            "highlights": [
                "完成数据清洗、模型训练、推理接口和误差分析",
                "比较传统方法与深度学习方法的效果差异",
                "输出部署流程和线上调用方式",
            ],
        },
    ],
    "后端开发": [
        {
            "title": "面向校园场景的服务平台",
            "reason": "适合补齐权限、接口设计、数据库建模和部署能力。",
            "highlights": [
                "完成用户、权限、日志、缓存和异步任务模块",
                "补充数据库设计、接口性能和容器化部署",
                "增加监控和异常处理，避免只停留在 CRUD 展示",
            ],
        },
        {
            "title": "AI 服务网关与任务调度平台",
            "reason": "适合把大模型调用包装成工程化项目，而不是单纯调 API。",
            "highlights": [
                "加入鉴权、限流、任务重试和调用日志",
                "展示系统架构图、接口链路和稳定性指标",
                "补充多模型切换与成本控制设计",
            ],
        },
    ],
    "软件研发": [
        {
            "title": "求职工具链工作台",
            "reason": "适合作为软件工程方向的完整作品集项目。",
            "highlights": [
                "串起简历分析、岗位匹配、知识库问答和导出能力",
                "增加账户体系、历史记录和配置管理",
                "重点展示系统设计、模块拆分和交付流程",
            ],
        }
    ],
}

SKILL_LIBRARY = {
    "AI应用/RAG开发": [
        {
            "name": "检索增强链路设计",
            "reason": "这类岗位会追问切分、召回、重排、评估和幻觉控制。",
            "practice": "至少独立实现 1 条“文档切分 -> 向量检索 -> 依据回显”的链路。",
        },
        {
            "name": "Embedding 与向量库使用",
            "reason": "能区分模型、索引策略和召回效果，项目说服力会明显提升。",
            "practice": "对比两种 Embedding 或两种检索策略，并记录效果差异。",
        },
        {
            "name": "AI 服务工程化",
            "reason": "只会调用模型接口很难体现研究生阶段的工程深度。",
            "practice": "给现有项目补上部署、日志、限流、失败重试和压测。",
        },
    ],
    "算法/机器学习": [
        {
            "name": "模型评估与误差分析",
            "reason": "算法岗会看是否会用指标解释模型效果，而不是只会训练。",
            "practice": "为一个文本任务输出准确率、召回率、F1 或排序指标。",
        },
        {
            "name": "特征工程/向量表示",
            "reason": "这是把“会做项目”升级成“会解释方法”的关键能力。",
            "practice": "把简历或岗位文本表示成可比较的特征或向量，并分析差异。",
        },
        {
            "name": "实验记录与复现",
            "reason": "研究生项目更需要实验闭环和结果可复现。",
            "practice": "给训练脚本补充参数管理、实验日志和结果对比表。",
        },
    ],
    "后端开发": [
        {
            "name": "接口设计与异常处理",
            "reason": "这决定了简历能不能体现真实后端工作感。",
            "practice": "把核心接口补齐校验、错误码、日志和超时控制。",
        },
        {
            "name": "数据库与缓存设计",
            "reason": "后端岗位会关注数据模型是否合理，而不是页面能不能跑。",
            "practice": "补一版表结构设计、索引思路和 Redis 使用场景。",
        },
        {
            "name": "容器化部署与监控",
            "reason": "能把项目部署出来，比单纯展示页面更能打动面试官。",
            "practice": "至少完成 Docker 部署、基础监控和一次简单压测。",
        },
    ],
    "软件研发": [
        {
            "name": "系统设计表达",
            "reason": "软件工程方向的简历需要写清模块边界、技术选型和权衡。",
            "practice": "给项目补 1 张架构图和 3 条关键模块说明。",
        }
    ],
}


class ResumeAIService:
    """Blend RAG retrieval with optional LLM generation for resume analysis."""

    def __init__(self, rag_service: ResumeRAGService) -> None:
        self.rag_service = rag_service

    @staticmethod
    def _priority_label(index: int) -> str:
        if index == 0:
            return "高"
        if index == 1:
            return "中高"
        if index == 2:
            return "中"
        return "中低"

    @staticmethod
    def _shorten(text: str, limit: int = 44) -> str:
        compact = " ".join((text or "").split()).strip()
        if len(compact) <= limit:
            return compact
        return f"{compact[: limit - 1]}…"

    @staticmethod
    def _unique_non_empty(items: list[str], limit: int | None = None) -> list[str]:
        values: list[str] = []
        seen: set[str] = set()
        for item in items:
            normalized = " ".join((item or "").split()).strip()
            if not normalized or normalized in seen:
                continue
            values.append(normalized)
            seen.add(normalized)
            if limit and len(values) >= limit:
                break
        return values

    def _infer_target_track(self, profile: dict[str, Any], job_description: str) -> str:
        inferred = self.rag_service.infer_target_role(
            job_description=job_description,
            skills=profile.get("skills", []),
            major=profile.get("major", ""),
        )
        return inferred or profile.get("target_role", "软件研发")

    def _build_resume_diagnostics(
        self,
        profile: dict[str, Any],
        match_analysis: dict[str, Any],
    ) -> dict[str, Any]:
        weak_bullets = profile.get("weak_bullets", [])
        strong_bullets = profile.get("strong_bullets", [])
        project_bullets = profile.get("project_bullets", [])
        missing_sections = profile.get("missing_sections", [])
        section_presence = profile.get("section_presence", {})
        evidence = match_analysis.get("evidence", [])

        anchor_line = (
            weak_bullets[0]
            if weak_bullets
            else strong_bullets[0]
            if strong_bullets
            else project_bullets[0]
            if project_bullets
            else evidence[0]["excerpt"]
            if evidence
            else ""
        )

        return {
            "section_presence": section_presence,
            "missing_sections": missing_sections,
            "weak_bullets": weak_bullets[:4],
            "strong_bullets": strong_bullets[:4],
            "anchor_line": anchor_line,
            "content_quality": profile.get("content_quality", {}),
        }

    def _compose_project_rewrite(
        self,
        original_line: str,
        profile: dict[str, Any],
        match_analysis: dict[str, Any],
    ) -> str:
        skills = profile.get("skills", [])
        missing = match_analysis.get("missing_skills", [])
        preferred_keywords = missing[:2] or skills[:3] or ["核心技术", "结果指标"]
        keyword_text = "、".join(preferred_keywords[:3])

        if any(item in skills for item in ["RAG", "ChromaDB", "Sentence-BERT", "向量检索"]):
            return (
                f"基于 FastAPI、ChromaDB 与 Sentence-BERT 搭建简历分析服务，完成文本分块、"
                f"向量检索与依据回显，并围绕 {keyword_text} 补充 1 项可量化结果。"
            )

        return (
            f"围绕 {keyword_text} 重写为“动作 + 技术方案 + 结果”结构，"
            "明确该项目负责的模块、采用的方法和产出指标。"
        )

    def _build_local_suggestions(
        self,
        profile: dict[str, Any],
        match_analysis: dict[str, Any],
        diagnostics: dict[str, Any],
    ) -> list[dict[str, Any]]:
        suggestions: list[dict[str, Any]] = []
        evidence = match_analysis["evidence"] or self.rag_service.retrieve_evidence(
            "提取体现项目表达、技能清晰度和量化结果的简历依据",
            profile["resume_id"],
            top_k=4,
        )

        missing_skills = match_analysis["missing_skills"]
        weak_bullets = diagnostics["weak_bullets"]
        missing_sections = diagnostics["missing_sections"]
        anchor_line = diagnostics["anchor_line"]
        content_quality = diagnostics.get("content_quality", {})

        if content_quality.get("is_insufficient"):
            suggestions.append(
                {
                    "title": "先补齐可读正文，再做深度优化",
                    "priority": "高",
                    "reason": "当前能分析到的简历正文过少，继续做岗位匹配会失真。",
                    "action": "优先补全教育、技能、项目和实习模块的文字内容，每个核心项目至少写 2-4 条具体描述。",
                    "evidence": evidence[:1],
                    "target_section": "整体内容",
                }
            )

        if missing_skills:
            target_section = "项目经历" if profile.get("section_presence", {}).get("projects") else "技能栈"
            suggestions.append(
                {
                    "title": "把岗位高频关键词写进真实经历里",
                    "priority": "高",
                    "reason": "当前目标岗位在看重的关键词，没有在正文里被清楚承接。",
                    "action": (
                        f"建议在{target_section}中补写 {', '.join(missing_skills[:5])}，"
                        f"优先改写“{self._shorten(anchor_line)}”这类已有内容，而不是单独堆在自我评价里。"
                    ),
                    "evidence": evidence[:2],
                    "target_section": target_section,
                }
            )

        if weak_bullets:
            original_line = weak_bullets[0]
            suggestions.append(
                {
                    "title": "重写最弱的一条项目描述",
                    "priority": "高",
                    "reason": "这条内容更像职责记录，技术动作、方法和结果都不够具体。",
                    "action": (
                        f"建议将“{self._shorten(original_line)}”重写成“做了什么 + 用了什么 + 结果如何”的结构，"
                        "让面试官能顺着这条经历继续追问。"
                    ),
                    "evidence": evidence[:2],
                    "target_section": "项目经历",
                }
            )

        if not profile["quantified_achievements"]:
            quantified_anchor = weak_bullets[0] if weak_bullets else anchor_line or "核心项目条目"
            suggestions.append(
                {
                    "title": "补上量化结果，别只写完成了什么",
                    "priority": "高",
                    "reason": "没有结果指标时，项目贡献很难显得可信，也不容易在面试里展开。",
                    "action": (
                        f"建议在“{self._shorten(quantified_anchor)}”后补充至少 1 项结果指标，"
                        "例如耗时、准确率、召回率、吞吐量、稳定性或用户规模。"
                    ),
                    "evidence": evidence[:2],
                    "target_section": "项目经历",
                }
            )

        if len(suggestions) < 4 and missing_sections:
            suggestions.append(
                {
                    "title": "把结构改完整，让筛选更友好",
                    "priority": self._priority_label(len(suggestions)),
                    "reason": "当前结构信息不完整，机器筛选和人工扫读的效率都偏低。",
                    "action": f"建议补齐 {', '.join(missing_sections[:3])} 等栏目，并拆成独立小节。",
                    "evidence": evidence[:1],
                    "target_section": "整体结构",
                }
            )

        if len(suggestions) < 4:
            focus_text = "项目表达" if weak_bullets else "亮点聚焦"
            suggestions.append(
                {
                    "title": f"统一这份简历的{focus_text}方式",
                    "priority": self._priority_label(len(suggestions)),
                    "reason": "当前简历不同条目之间的表达风格不统一，会削弱整体专业感。",
                    "action": "建议把最关键的 2-4 条经历统一成结果导向句式，并优先保留最贴合目标岗位的内容。",
                    "evidence": evidence[:1],
                    "target_section": "项目经历",
                }
            )

        return suggestions[:4]

    def _build_rewrite_examples(
        self,
        profile: dict[str, Any],
        match_analysis: dict[str, Any],
        diagnostics: dict[str, Any],
    ) -> list[dict[str, str]]:
        examples: list[dict[str, str]] = []
        weak_bullets = diagnostics["weak_bullets"]
        strong_bullets = diagnostics["strong_bullets"]
        missing_skills = match_analysis.get("missing_skills", [])

        original_line = weak_bullets[0] if weak_bullets else diagnostics["anchor_line"]
        if original_line:
            examples.append(
                {
                    "original_excerpt": original_line,
                    "rewrite_template": self._compose_project_rewrite(
                        original_line=original_line,
                        profile=profile,
                        match_analysis=match_analysis,
                    ),
                }
            )

        second_original = strong_bullets[0] if strong_bullets else "负责项目后端开发与部署。"
        second_focus = "、".join(missing_skills[:2]) if missing_skills else "技术动作、结果指标"
        examples.append(
            {
                "original_excerpt": second_original,
                "rewrite_template": (
                    f"建议改写为：围绕 {second_focus} 写出具体技术动作与结果，"
                    "例如“完成接口设计、异常处理与部署链路搭建，并将核心流程耗时控制在 X 秒内”。"
                ),
            }
        )

        return examples[:2]

    def _build_growth_recommendations(
        self,
        profile: dict[str, Any],
        match_analysis: dict[str, Any],
        job_description: str,
    ) -> dict[str, Any]:
        target_track = self._infer_target_track(profile, job_description)
        major = profile.get("major", "") or "当前专业"
        degree = profile.get("degree", "") or "当前学历"
        school = profile.get("school", "")
        school_prefix = f"{school} " if school else ""

        skill_items = SKILL_LIBRARY.get(target_track, SKILL_LIBRARY["软件研发"])
        project_items = PROJECT_LIBRARY.get(target_track, PROJECT_LIBRARY["软件研发"])
        course_items = [
            item
            for item in COURSE_LIBRARY
            if target_track in item["tags"] or "软件研发" in item["tags"]
        ][:4]

        summary = (
            f"从 {school_prefix}{major}{degree} 的背景和当前目标方向看，"
            f"接下来更适合往“{target_track}”继续补项目、补技能和补课程。"
        ).strip()

        return {
            "summary": summary,
            "target_track": target_track,
            "projects": project_items,
            "skills": skill_items,
            "courses": course_items,
        }

    def _build_profile_summary(
        self,
        profile: dict[str, Any],
        growth: dict[str, Any],
    ) -> str:
        parts: list[str] = []
        if profile.get("school") or profile.get("major") or profile.get("degree"):
            parts.append(
                " / ".join(
                    item
                    for item in [profile.get("school", ""), profile.get("major", ""), profile.get("degree", "")]
                    if item
                )
            )
        parts.append(growth["target_track"])
        if profile.get("skills"):
            parts.append(f"已识别技能 {min(len(profile['skills']), 10)} 项")
        return " · ".join(item for item in parts if item)

    def _build_optimized_resume(
        self,
        profile: dict[str, Any],
        match_analysis: dict[str, Any],
        diagnostics: dict[str, Any],
        report: dict[str, Any],
        growth: dict[str, Any],
    ) -> dict[str, Any]:
        name = profile.get("candidate_name", "") or "姓名待补充"
        target_track = growth["target_track"]
        school = profile.get("school", "")
        major = profile.get("major", "")
        degree = profile.get("degree", "")
        contact = profile.get("contact", {})
        phone = contact.get("phone", "") or "电话待补充"
        email = contact.get("email", "") or "邮箱待补充"
        skills = self._unique_non_empty(profile.get("skills", []), limit=12)
        project_titles = profile.get("project_titles", []) or ["核心项目（建议替换为真实项目名）"]
        rewrite_examples = report.get("rewrite_examples", [])
        strong_bullets = diagnostics.get("strong_bullets", [])
        weak_bullets = diagnostics.get("weak_bullets", [])

        summary_lines = self._unique_non_empty(
            [
                f"{major or '软件相关专业'}{degree or ''}，目标方向为 {target_track}。",
                report.get("executive_summary", "").replace("这份简历", "简历版本").replace("该简历", "简历版本"),
                "优先展示与目标岗位最贴近的项目、技能和量化结果。",
            ],
            limit=2,
        )

        project_bullets = self._unique_non_empty(
            [item.get("rewrite_template", "") for item in rewrite_examples]
            + strong_bullets
            + weak_bullets,
            limit=4,
        )
        if not project_bullets:
            project_bullets = [
                "【待补充真实项目经历】建议围绕一个最贴近目标岗位的项目，写清动作、技术方案和量化结果。"
            ]

        section_lines = [
            name,
            f"{phone} | {email}",
            "",
            "求职方向",
            target_track,
            "",
            "教育经历",
            " | ".join(item for item in [school, major, degree] if item) or "教育信息待补充",
            "",
            "个人亮点",
        ]
        section_lines.extend([f"- {line}" for line in summary_lines])
        section_lines.extend(["", "核心技能", "、".join(skills) if skills else "技能待补充"])
        section_lines.extend(["", "项目经历", project_titles[0]])
        section_lines.extend([f"- {line}" for line in project_bullets])
        section_lines.extend(["", "进一步优化建议"])
        section_lines.extend([f"- {item['title']}：{item['action']}" for item in report.get("suggestions", [])[:3]])

        sections = [
            {
                "title": "求职方向",
                "items": [target_track],
            },
            {
                "title": "教育经历",
                "items": [" | ".join(item for item in [school, major, degree] if item) or "教育信息待补充"],
            },
            {
                "title": "个人亮点",
                "items": summary_lines or ["亮点待补充"],
            },
            {
                "title": "核心技能",
                "items": skills or ["技能待补充"],
            },
            {
                "title": project_titles[0],
                "items": project_bullets,
            },
        ]

        return {
            "title": f"{name} - 优化版简历草稿",
            "summary": "该版本会优先保留已出现的真实信息；如原文信息不足，使用“待补充”标记提醒补齐。",
            "markdown": "\n".join(section_lines).strip(),
            "sections": sections,
        }

    def _build_local_analysis(
        self,
        profile: dict[str, Any],
        match_analysis: dict[str, Any],
        diagnostics: dict[str, Any],
        growth: dict[str, Any],
    ) -> dict[str, Any]:
        suggestions = self._build_local_suggestions(
            profile=profile,
            match_analysis=match_analysis,
            diagnostics=diagnostics,
        )

        content_quality = profile.get("content_quality", {})
        score = match_analysis["match_score"]
        target_score = match_analysis.get("target_match_score", 0)
        resume_quality = match_analysis.get("resume_quality_score", 0)
        missing_skills = match_analysis["missing_skills"]

        if content_quality.get("is_insufficient"):
            executive_summary = (
                f"当前提取到的简历正文较少，暂时只能做基础判断。"
                f" 现阶段更适合先补全项目、技能和教育信息，再进行岗位匹配。"
            )
        else:
            summary_parts = [
                f"这份简历当前的整体完成度为 {resume_quality} 分，和目标岗位的贴合度为 {score} 分。"
            ]
            summary_parts.append(f"其中岗位关键词承接度约为 {target_score} 分。")

            core_issues: list[str] = []
            if diagnostics["weak_bullets"]:
                core_issues.append("项目条目偏职责化")
            if missing_skills:
                core_issues.append(f"未明确承接 {', '.join(missing_skills[:4])}")
            if not profile["quantified_achievements"]:
                core_issues.append("量化结果不足")
            if diagnostics["missing_sections"]:
                core_issues.append(f"结构上缺少 {', '.join(diagnostics['missing_sections'][:2])}")
            if core_issues:
                summary_parts.append(f"目前最影响投递效果的是：{'；'.join(core_issues)}。")

            if profile["strengths"]:
                summary_parts.append(f"现有基础里，{profile['strengths'][0]}")
            executive_summary = " ".join(summary_parts).strip()

        strengths = self._unique_non_empty(
            list(profile["strengths"][:3])
            + ([f"已有可保留亮点，如“{self._shorten(diagnostics['strong_bullets'][0])}”。"] if diagnostics["strong_bullets"] else []),
            limit=4,
        )

        gaps = self._unique_non_empty(
            list(profile["concerns"][:3])
            + ([f"建议优先重写“{self._shorten(diagnostics['weak_bullets'][0])}”这类弱描述。"] if diagnostics["weak_bullets"] else [])
            + ([f"结构上建议补齐 {', '.join(diagnostics['missing_sections'][:3])}。"] if diagnostics["missing_sections"] else []),
            limit=4,
        )

        report = {
            "executive_summary": executive_summary,
            "strengths": strengths,
            "gaps": gaps,
            "suggestions": suggestions,
            "rewrite_examples": self._build_rewrite_examples(
                profile=profile,
                match_analysis=match_analysis,
                diagnostics=diagnostics,
            ),
            "resume_diagnostics": diagnostics,
            "growth_recommendations": growth,
        }
        report["optimized_resume"] = self._build_optimized_resume(
            profile=profile,
            match_analysis=match_analysis,
            diagnostics=diagnostics,
            report=report,
            growth=growth,
        )
        return report

    def _get_client(self) -> OpenAI | None:
        api_key = os.getenv("OPENAI_API_KEY", "").strip()
        if not api_key or OpenAI is None:
            return None

        base_url = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").strip()
        return OpenAI(api_key=api_key, base_url=base_url)

    def _try_llm_refinement(
        self,
        local_report: dict[str, Any],
        profile: dict[str, Any],
        match_analysis: dict[str, Any],
        job_description: str,
    ) -> tuple[dict[str, Any], str]:
        client = self._get_client()
        if client is None:
            return local_report, "local-rag"

        model_name = os.getenv("OPENAI_MODEL", "gpt-4o-mini").strip()
        evidence = json.dumps(match_analysis["evidence"][:4], ensure_ascii=False)
        prompt = f"""
你是研究生求职简历改写助手，请基于检索到的简历原文依据，对下面的分析做精炼重写。
必须满足：
1. 所有建议都要基于 evidence；
2. 输出必须是 JSON 对象；
3. 保留字段：executive_summary、strengths、gaps、suggestions、rewrite_examples、resume_diagnostics、growth_recommendations、optimized_resume；
4. suggestions 最多 4 条，每条包含 title、priority、reason、action、evidence；
5. 建议必须面向“这份简历/该简历”的修改动作，不要使用“你/你的”；
6. optimized_resume 必须保留真实信息优先，缺失信息要明确标注待补充，不要编造；
7. growth_recommendations 需要保留链接，不要删掉 url；
8. 不要编造简历里没有的信息。

岗位描述：
{job_description or "软件工程/算法工程岗位"}

简历画像：
{json.dumps(profile, ensure_ascii=False)}

基础分析：
{json.dumps(local_report, ensure_ascii=False)}

检索依据：
{evidence}
"""
        try:
            response = client.chat.completions.create(
                model=model_name,
                temperature=0.2,
                response_format={"type": "json_object"},
                messages=[
                    {
                        "role": "system",
                        "content": "你是严谨的中文简历分析助手，只能输出 JSON，且不得使用第二人称。",
                    },
                    {"role": "user", "content": prompt},
                ],
            )
            content = response.choices[0].message.content or "{}"
            refined = json.loads(content)
            return refined, "llm-rag"
        except Exception:
            logger.exception("LLM refinement failed, fallback to local report")
            return local_report, "local-rag"

    def analyze_resume(
        self,
        resume_text: str,
        job_description: str,
        resume_name: str = "这份简历",
    ) -> dict[str, Any]:
        profile = self.rag_service.index_resume(resume_text, resume_name)
        profile["target_role"] = self._infer_target_track(profile, job_description)
        match_analysis = self.rag_service.score_resume_against_job(
            resume_text=resume_text,
            resume_id=profile["resume_id"],
            job_description=job_description,
        )
        diagnostics = self._build_resume_diagnostics(profile, match_analysis)
        growth = self._build_growth_recommendations(profile, match_analysis, job_description)
        local_report = self._build_local_analysis(
            profile=profile,
            match_analysis=match_analysis,
            diagnostics=diagnostics,
            growth=growth,
        )
        final_report, generation_mode = self._try_llm_refinement(
            local_report=local_report,
            profile=profile,
            match_analysis=match_analysis,
            job_description=job_description,
        )

        return {
            "resume_id": profile["resume_id"],
            "resume_name": profile["resume_name"],
            "generation_mode": generation_mode,
            "profile_summary": self._build_profile_summary(profile, growth),
            "executive_summary": final_report.get("executive_summary", local_report["executive_summary"]),
            "profile": profile,
            "match_analysis": match_analysis,
            "strengths": final_report.get("strengths", local_report["strengths"]),
            "gaps": final_report.get("gaps", local_report["gaps"]),
            "suggestions": final_report.get("suggestions", local_report["suggestions"]),
            "rewrite_examples": final_report.get("rewrite_examples", local_report["rewrite_examples"]),
            "resume_diagnostics": final_report.get(
                "resume_diagnostics",
                local_report["resume_diagnostics"],
            ),
            "growth_recommendations": final_report.get(
                "growth_recommendations",
                local_report["growth_recommendations"],
            ),
            "optimized_resume": final_report.get(
                "optimized_resume",
                local_report["optimized_resume"],
            ),
            "evidence": match_analysis["evidence"],
        }

    def compare_resumes(
        self,
        resumes: list[dict[str, str]],
        job_description: str,
    ) -> dict[str, Any]:
        comparison = self.rag_service.compare_resumes(resumes, job_description)
        ranking = comparison["ranking"]
        best_fit = ranking[0] if ranking else None

        summary = "已完成多份简历版本对比。"
        if best_fit:
            summary = (
                f"当前更适合投递的是“{best_fit['resume_name']}”，综合得分 {best_fit['match_score']} 分。"
                f" 该版本的优势为：{'；'.join(best_fit['strengths'][:2]) or '结构更完整'}。"
            )
            if comparison["common_gaps"]:
                summary += f" 这些版本普遍还缺：{', '.join(comparison['common_gaps'][:5])}。"

        recommendations: list[str] = []
        if comparison["common_gaps"]:
            recommendations.append(
                f"建议所有版本统一补齐 {', '.join(comparison['common_gaps'][:5])} 等岗位高频要求。"
            )
        if comparison["shared_skills"]:
            recommendations.append(
                f"共有优势技能为 {', '.join(comparison['shared_skills'][:6])}，建议保留为通用亮点。"
            )
        recommendations.append("最优版本用于通投，其余版本围绕目标岗位做关键词和项目表达定制。")

        return {
            "generation_mode": "local-rag",
            "summary": summary,
            "best_fit_resume": best_fit,
            "shared_skills": comparison["shared_skills"],
            "common_gaps": comparison["common_gaps"],
            "ranking": ranking,
            "recommendations": recommendations[:3],
        }
