from __future__ import annotations

import hashlib
import logging
import os
import re
from pathlib import Path
from typing import Any

import chromadb
from chromadb.config import Settings
from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)
logging.getLogger("chromadb.telemetry.product.posthog").setLevel(logging.CRITICAL)
logging.getLogger("chromadb.telemetry.product.events").setLevel(logging.CRITICAL)
logging.getLogger("sentence_transformers.SentenceTransformer").setLevel(logging.ERROR)

EMBEDDING_MODEL_NAME = os.getenv(
    "EMBEDDING_MODEL_NAME",
    "sentence-transformers/paraphrase-MiniLM-L3-v2",
)
TOP_K_RETRIEVAL = int(os.getenv("TOP_K_RETRIEVAL", "5"))
FALLBACK_EMBED_DIM = int(os.getenv("FALLBACK_EMBED_DIM", "256"))
EMBEDDING_LOCAL_ONLY = os.getenv("EMBEDDING_LOCAL_ONLY", "1").lower() not in {"0", "false", "no"}

SKILL_PATTERNS: list[tuple[str, str]] = [
    ("Python", r"\bpython\b"),
    ("Java", r"\bjava\b"),
    ("C++", r"\bc\+\+\b"),
    ("C", r"(?<!\w)c(?![\w+])"),
    ("Go", r"\bgo(lang)?\b"),
    ("Rust", r"\brust\b"),
    ("JavaScript", r"\bjavascript\b|\bjs\b"),
    ("TypeScript", r"\btypescript\b|\bts\b"),
    ("HTML", r"\bhtml\b"),
    ("CSS", r"\bcss\b"),
    ("Bootstrap", r"\bbootstrap\b"),
    ("FastAPI", r"\bfastapi\b"),
    ("Flask", r"\bflask\b"),
    ("Django", r"\bdjango\b"),
    ("Spring Boot", r"\bspring\s*boot\b"),
    ("Vue", r"\bvue\b"),
    ("React", r"\breact\b"),
    ("Node.js", r"\bnode\.?js\b"),
    ("MySQL", r"\bmysql\b"),
    ("PostgreSQL", r"\bpostgres(ql)?\b"),
    ("Redis", r"\bredis\b"),
    ("MongoDB", r"\bmongodb\b"),
    ("Elasticsearch", r"\belasticsearch\b|\bes\b"),
    ("SQLite", r"\bsqlite\b"),
    ("Git", r"\bgit\b"),
    ("Linux", r"\blinux\b"),
    ("Docker", r"\bdocker\b"),
    ("Kubernetes", r"\bkubernetes\b|\bk8s\b"),
    ("Nginx", r"\bnginx\b"),
    ("REST API", r"\brest\b|\bapi\b"),
    ("PyTorch", r"\bpytorch\b"),
    ("TensorFlow", r"\btensorflow\b"),
    ("Scikit-learn", r"\bscikit-learn\b|\bsklearn\b"),
    ("NLP", r"\bnlp\b|自然语言处理"),
    ("机器学习", r"机器学习"),
    ("深度学习", r"深度学习"),
    ("推荐系统", r"推荐系统"),
    ("数据分析", r"数据分析"),
    ("RAG", r"\brag\b|检索增强"),
    ("向量检索", r"向量检索|embedding|向量化"),
    ("ChromaDB", r"\bchroma(db)?\b"),
    ("Milvus", r"\bmilvus\b"),
    ("FAISS", r"\bfaiss\b"),
    ("Sentence-BERT", r"sentence[- ]?bert|sbert"),
    ("大模型", r"大模型|llm"),
    ("Prompt Engineering", r"prompt"),
    ("CI/CD", r"ci/cd|持续集成|持续部署"),
    ("测试", r"pytest|unittest|测试开发|自动化测试"),
    ("算法", r"算法|复杂度|优化策略"),
]

GENERIC_KEYWORDS = {
    "负责",
    "参与",
    "熟悉",
    "掌握",
    "了解",
    "能够",
    "进行",
    "以及",
    "相关",
    "项目",
    "经验",
    "岗位",
    "优先",
    "工作",
    "能力",
    "技术",
    "系统",
    "开发",
    "设计",
    "实现",
    "平台",
}

METRIC_PATTERN = re.compile(
    r"\d+(?:\.\d+)?\s*(?:%|ms|s|分钟|小时|天|周|月|年|次|个|万|千|MB|GB|QPS|TPS|人|行)",
    re.IGNORECASE,
)
CHINESE_TOKEN_PATTERN = re.compile("[\u4e00-\u9fff]{2,8}")
ENGLISH_TOKEN_PATTERN = re.compile(r"[A-Za-z][A-Za-z0-9_+./-]{1,24}")

ALGORITHM_TERMS = [
    "算法",
    "检索",
    "向量",
    "召回",
    "排序",
    "优化",
    "NLP",
    "机器学习",
    "深度学习",
    "RAG",
    "推荐",
    "复杂度",
]
ENGINEERING_TERMS = [
    "FastAPI",
    "Docker",
    "Kubernetes",
    "CI/CD",
    "Linux",
    "Nginx",
    "部署",
    "监控",
    "日志",
    "压测",
    "上线",
    "接口",
]
PROJECT_TERMS = ["项目", "系统", "平台", "模块", "服务", "接口", "架构", "pipeline"]
DEFAULT_JOB_KEYWORDS = [
    "Python",
    "FastAPI",
    "项目",
    "部署",
    "Docker",
    "Linux",
    "算法",
    "日志",
]
FALLBACK_TOKEN_PATTERN = re.compile("[\u4e00-\u9fff]{1,3}|[A-Za-z][A-Za-z0-9_+./-]*|\\d+")
SECTION_PATTERNS: dict[str, list[str]] = {
    "education": ["教育经历", "教育背景", "学历背景", "教育", "education"],
    "projects": ["项目经历", "项目经验", "科研经历", "科研项目", "项目实践", "projects"],
    "internships": ["实习经历", "工作经历", "实践经历", "internship", "experience"],
    "skills": ["专业技能", "技能栈", "技术栈", "核心技能", "技能清单", "skills"],
    "awards": ["获奖经历", "荣誉奖项", "荣誉奖励", "竞赛经历", "awards"],
    "summary": ["个人评价", "自我评价", "个人总结", "个人优势", "summary"],
}
BULLET_PATTERN = re.compile(r"^(?:[-*•●▪◦]|[0-9]{1,2}[.)、]|[一二三四五六七八九十]+[、.])\s*")
GENERIC_BULLET_HINTS = [
    "负责",
    "参与",
    "协助",
    "完成相关",
    "进行开发",
    "相关工作",
    "熟悉",
    "了解",
]
MAJOR_HINTS = [
    "软件工程",
    "计算机科学与技术",
    "计算机技术",
    "人工智能",
    "数据科学",
    "信息安全",
    "网络工程",
    "电子信息",
    "自动化",
]
DEGREE_HINTS = [
    ("博士研究生", "博士"),
    ("博士", "博士"),
    ("硕士研究生", "硕士"),
    ("硕士", "硕士"),
    ("本科", "本科"),
    ("学士", "本科"),
    ("大专", "大专"),
]
PHONE_PATTERN = re.compile(r"(?<!\d)(1[3-9]\d{9})(?!\d)")
EMAIL_PATTERN = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
SCHOOL_PATTERN = re.compile("[\u4e00-\u9fff]{2,24}(大学|学院)")
TARGET_ROLE_KEYWORDS: dict[str, list[str]] = {
    "AI应用/RAG开发": ["rag", "llm", "向量", "embedding", "检索", "大模型", "prompt", "nlp"],
    "算法/机器学习": ["算法", "机器学习", "深度学习", "推荐", "排序", "召回", "pytorch", "tensorflow"],
    "后端开发": ["fastapi", "django", "flask", "spring", "mysql", "redis", "docker", "接口", "部署"],
    "数据开发/分析": ["数据分析", "etl", "sql", "bi", "报表", "warehouse"],
}


class ResumeRAGService:
    """Provide lightweight indexing, retrieval and profile extraction for resumes."""

    def __init__(
        self,
        db_path: str | Path,
        collection_name: str = "resume_knowledge",
        model_name: str = EMBEDDING_MODEL_NAME,
        top_k: int = TOP_K_RETRIEVAL,
    ) -> None:
        self.db_path = Path(db_path)
        self.db_path.mkdir(parents=True, exist_ok=True)
        self.collection_name = collection_name
        self.model_name = model_name
        self.top_k = top_k
        self._client = chromadb.PersistentClient(
            path=str(self.db_path),
            settings=Settings(
                anonymized_telemetry=False,
                chroma_product_telemetry_impl="chroma_telemetry.NoOpProductTelemetryClient",
                chroma_telemetry_impl="chroma_telemetry.NoOpProductTelemetryClient",
            ),
        )
        self._collection = self._client.get_or_create_collection(
            name=self.collection_name,
            metadata={"hnsw:space": "cosine"},
        )
        self._embedder: SentenceTransformer | None = None
        self._use_local_fallback = False

    def _get_embedder(self) -> SentenceTransformer:
        if self._use_local_fallback:
            raise RuntimeError("SentenceTransformer unavailable; using local fallback embeddings")
        if self._embedder is None:
            try:
                logger.info("Loading embedding model: %s", self.model_name)
                self._embedder = SentenceTransformer(
                    self.model_name,
                    local_files_only=EMBEDDING_LOCAL_ONLY,
                )
            except Exception:
                self._use_local_fallback = True
                logger.warning(
                    "Embedding model unavailable in current environment, fallback retrieval will be used"
                )
                raise
        return self._embedder

    @staticmethod
    def _normalize_vector(values: list[float]) -> list[float]:
        norm = sum(value * value for value in values) ** 0.5
        if norm == 0:
            return values
        return [value / norm for value in values]

    def _fallback_embed_text(self, text: str) -> list[float]:
        vector = [0.0] * FALLBACK_EMBED_DIM
        tokens = FALLBACK_TOKEN_PATTERN.findall(text.lower())
        if not tokens:
            tokens = [text.lower()[:64]]

        for token in tokens:
            digest = hashlib.sha1(token.encode("utf-8")).digest()
            index = int.from_bytes(digest[:4], "big") % FALLBACK_EMBED_DIM
            sign = 1.0 if digest[4] % 2 == 0 else -1.0
            weight = 1.0 + (digest[5] / 255.0)
            vector[index] += sign * weight

        return self._normalize_vector(vector)

    def _fallback_embed_texts(self, texts: list[str]) -> list[list[float]]:
        return [self._fallback_embed_text(text) for text in texts]

    def _embed_texts(self, texts: list[str]) -> list[list[float]]:
        if not texts:
            return []
        if self._use_local_fallback:
            return self._fallback_embed_texts(texts)

        try:
            embeddings = self._get_embedder().encode(
                texts,
                convert_to_numpy=True,
                normalize_embeddings=True,
                show_progress_bar=False,
            )
            return embeddings.tolist()
        except Exception:
            self._use_local_fallback = True
            logger.warning("Embedding generation unavailable, switching to local fallback embeddings")
            return self._fallback_embed_texts(texts)

    @staticmethod
    def normalize_text(text: str) -> str:
        normalized = text.replace("\r\n", "\n").replace("\r", "\n")
        normalized = re.sub(r"\n{3,}", "\n\n", normalized)
        normalized = re.sub(r"[ \t]{2,}", " ", normalized)
        return normalized.strip()

    @staticmethod
    def build_resume_id(resume_name: str, resume_text: str) -> str:
        digest = hashlib.sha1(f"{resume_name}\n{resume_text}".encode("utf-8")).hexdigest()[:16]
        return f"resume-{digest}"

    def chunk_text(self, text: str, chunk_size: int = 380, overlap_sentences: int = 1) -> list[str]:
        cleaned = self.normalize_text(text)
        if not cleaned:
            return []

        sentences = [
            sentence.strip()
            for sentence in re.split(r"(?<=[。！？!?\n；;])", cleaned)
            if sentence.strip()
        ]
        if not sentences:
            return [cleaned[:chunk_size]]

        chunks: list[str] = []
        current: list[str] = []
        current_length = 0

        for sentence in sentences:
            sentence_length = len(sentence)
            if current and current_length + sentence_length > chunk_size:
                chunk = " ".join(current).strip()
                if chunk:
                    chunks.append(chunk)
                current = current[-overlap_sentences:] if overlap_sentences else []
                current_length = sum(len(item) for item in current)
            current.append(sentence)
            current_length += sentence_length

        if current:
            chunk = " ".join(current).strip()
            if chunk:
                chunks.append(chunk)

        deduped: list[str] = []
        seen: set[str] = set()
        for chunk in chunks:
            if chunk not in seen:
                seen.add(chunk)
                deduped.append(chunk)
        return deduped or [cleaned[:chunk_size]]

    def extract_skills(self, text: str) -> list[str]:
        lowered = text.lower()
        skills: list[str] = []

        for label, pattern in SKILL_PATTERNS:
            if re.search(pattern, lowered, re.IGNORECASE):
                skills.append(label)

        for token in ENGLISH_TOKEN_PATTERN.findall(text):
            normalized = token.strip()
            if len(normalized) < 3:
                continue
            if normalized.lower() in {item.lower() for item in GENERIC_KEYWORDS}:
                continue
            candidate = normalized.upper() if normalized.upper() in {"API", "SDK", "SQL", "NLP", "RAG"} else normalized
            if candidate not in skills and re.search(r"[A-Za-z]", candidate):
                skills.append(candidate)

        return skills[:20]

    def extract_job_keywords(self, job_description: str) -> list[str]:
        keywords = self.extract_skills(job_description)
        seen = {item.lower() for item in keywords}

        for token in CHINESE_TOKEN_PATTERN.findall(job_description):
            token = token.strip()
            if token in GENERIC_KEYWORDS or len(token) <= 2:
                continue
            if token.lower() not in seen:
                keywords.append(token)
                seen.add(token.lower())

        return keywords[:18]

    def extract_contact_info(self, text: str) -> dict[str, str]:
        phone_match = PHONE_PATTERN.search(text)
        email_match = EMAIL_PATTERN.search(text)
        return {
            "phone": phone_match.group(1) if phone_match else "",
            "email": email_match.group(0) if email_match else "",
        }

    def infer_education_info(self, text: str, sections: dict[str, list[str]]) -> dict[str, str]:
        focus_lines = self.split_resume_lines(text)[:16] + sections.get("education", [])[:8]
        joined = " ".join(focus_lines)

        school_match = SCHOOL_PATTERN.search(joined)
        school = school_match.group(0) if school_match else ""

        degree = ""
        for token, normalized in DEGREE_HINTS:
            if token in joined:
                degree = normalized
                break

        major = ""
        for hint in MAJOR_HINTS:
            if hint in joined:
                major = hint
                break

        return {
            "school": school,
            "degree": degree,
            "major": major,
        }

    def infer_target_role(self, job_description: str, skills: list[str], major: str) -> str:
        search_space = f"{job_description} {' '.join(skills)} {major}".lower()
        for label, keywords in TARGET_ROLE_KEYWORDS.items():
            if any(keyword.lower() in search_space for keyword in keywords):
                return label
        if "软件" in major or "计算机" in major:
            return "后端开发"
        return "软件研发"

    def extract_search_tokens(self, text: str) -> list[str]:
        candidates = self.extract_skills(text)
        candidates.extend(CHINESE_TOKEN_PATTERN.findall(text))
        candidates.extend(ENGLISH_TOKEN_PATTERN.findall(text))

        tokens: list[str] = []
        seen: set[str] = set()
        for token in candidates:
            normalized = token.strip()
            if not normalized:
                continue
            lowered = normalized.lower()
            if lowered in seen:
                continue
            if normalized in GENERIC_KEYWORDS or lowered in {"with", "from", "that", "this", "resume", "project"}:
                continue
            if len(normalized) <= 1:
                continue
            tokens.append(normalized)
            seen.add(lowered)

        return tokens[:24]

    @staticmethod
    def split_resume_lines(text: str) -> list[str]:
        return [line.strip() for line in text.splitlines() if line.strip()]

    def match_section_heading(self, line: str) -> str | None:
        normalized = re.sub(r"[\s:：|·•*()\[\]\-_/]+", "", line).lower()
        if len(normalized) > 18:
            return None

        for section_key, patterns in SECTION_PATTERNS.items():
            if any(pattern.lower() in normalized for pattern in patterns):
                return section_key
        return None

    def extract_resume_sections(self, text: str) -> dict[str, list[str]]:
        sections = {key: [] for key in SECTION_PATTERNS}
        current_section: str | None = None

        for line in self.split_resume_lines(text):
            section_key = self.match_section_heading(line)
            if section_key:
                current_section = section_key
                continue

            if current_section:
                sections[current_section].append(line)

        return sections

    def extract_project_titles(self, sections: dict[str, list[str]]) -> list[str]:
        titles: list[str] = []
        seen: set[str] = set()

        for line in sections.get("projects", []):
            normalized = BULLET_PATTERN.sub("", line).strip(" -")
            if not normalized or normalized in seen:
                continue
            if len(normalized) > 32:
                continue
            if METRIC_PATTERN.search(normalized):
                continue
            if "项目" not in normalized and "系统" not in normalized and "平台" not in normalized:
                continue
            titles.append(normalized)
            seen.add(normalized)

        return titles[:4]

    def extract_resume_bullets(self, lines: list[str]) -> list[str]:
        bullets: list[str] = []

        for line in lines:
            normalized = BULLET_PATTERN.sub("", line).strip(" -")
            if len(normalized) < 8:
                continue
            bullets.append(normalized)

        return bullets

    def build_resume_diagnostics(self, text: str) -> dict[str, Any]:
        sections = self.extract_resume_sections(text)
        section_presence = {key: bool(value) for key, value in sections.items()}

        bullets = self.extract_resume_bullets(
            sections.get("projects", [])
            + sections.get("internships", [])
            + sections.get("summary", [])
        )
        if not bullets:
            bullets = self.extract_resume_bullets(self.split_resume_lines(text))

        weak_bullets: list[str] = []
        strong_bullets: list[str] = []
        for bullet in bullets:
            has_metric = bool(METRIC_PATTERN.search(bullet))
            has_skill = bool(self.extract_skills(bullet))
            has_depth = self._contains_any(bullet, ALGORITHM_TERMS + ENGINEERING_TERMS)
            is_generic = any(token in bullet for token in GENERIC_BULLET_HINTS)

            if has_metric or (has_depth and len(bullet) >= 18):
                strong_bullets.append(bullet)
            elif is_generic or (not has_skill and len(bullet) < 26):
                weak_bullets.append(bullet)

        missing_sections = []
        if not section_presence["education"]:
            missing_sections.append("教育经历")
        if not section_presence["projects"]:
            missing_sections.append("项目经历")
        if not section_presence["skills"]:
            missing_sections.append("技能栈")
        if not section_presence["internships"]:
            missing_sections.append("实习/工作经历")

        return {
            "section_presence": section_presence,
            "missing_sections": missing_sections,
            "weak_bullets": weak_bullets[:4],
            "strong_bullets": strong_bullets[:4],
            "project_bullets": bullets[:6],
        }

    def assess_content_quality(
        self,
        text: str,
        sections: dict[str, list[str]],
        diagnostics: dict[str, Any],
        skills: list[str],
        quantified: list[str],
    ) -> dict[str, Any]:
        line_count = len(self.split_resume_lines(text))
        char_count = len(text.strip())
        section_count = sum(1 for value in diagnostics["section_presence"].values() if value)
        project_count = len(diagnostics["project_bullets"])
        strong_count = len(diagnostics["strong_bullets"])
        weak_count = len(diagnostics["weak_bullets"])

        score = (
            min(30, char_count // 12)
            + section_count * 10
            + min(18, len(skills) * 2)
            + min(16, project_count * 4)
            + min(12, len(quantified) * 4)
            + min(10, strong_count * 5)
            - min(12, weak_count * 3)
        )
        score = int(max(0, min(score, 100)))

        issues: list[str] = []
        if char_count < 120:
            issues.append("可读正文较少")
        if project_count == 0:
            issues.append("项目经历信息不足")
        if not skills:
            issues.append("技能栈表达不清晰")
        if not quantified:
            issues.append("缺少量化结果")

        if score >= 75:
            label = "信息较完整"
        elif score >= 50:
            label = "基础可分析"
        elif score >= 28:
            label = "可读但较粗糙"
        else:
            label = "文本不足"

        return {
            "score": score,
            "label": label,
            "char_count": char_count,
            "line_count": line_count,
            "section_count": section_count,
            "issues": issues,
            "is_insufficient": score < 28,
        }

    def infer_candidate_name(self, text: str, resume_name: str) -> str:
        first_lines = [line.strip() for line in text.splitlines() if line.strip()]
        if not first_lines:
            return resume_name
        first_line = first_lines[0]
        if 1 <= len(first_line) <= 18 and not re.search(r"[：:]", first_line):
            return first_line
        return resume_name

    @staticmethod
    def _contains_any(text: str, keywords: list[str]) -> bool:
        lowered = text.lower()
        return any(keyword.lower() in lowered for keyword in keywords)

    def build_resume_profile(self, text: str, resume_name: str, resume_id: str) -> dict[str, Any]:
        skills = self.extract_skills(text)
        quantified = METRIC_PATTERN.findall(text)
        sections = self.extract_resume_sections(text)
        diagnostics = self.build_resume_diagnostics(text)
        education_info = self.infer_education_info(text, sections)
        contacts = self.extract_contact_info(text)
        content_quality = self.assess_content_quality(text, sections, diagnostics, skills, quantified)
        project_titles = self.extract_project_titles(sections)
        strengths: list[str] = []
        concerns: list[str] = []

        if skills:
            strengths.append(f"技术栈覆盖较广，识别到 {min(len(skills), 8)} 个核心技术关键词。")
        if quantified:
            strengths.append("简历中包含量化结果，有利于支撑项目贡献。")
        if diagnostics["strong_bullets"]:
            strengths.append("项目中存在较完整的技术动作或结果描述，具备继续打磨的基础。")
        if self._contains_any(text, ALGORITHM_TERMS):
            strengths.append("存在算法、检索或模型相关表述，能体现研究生阶段的技术深度。")
        if self._contains_any(text, ENGINEERING_TERMS):
            strengths.append("涉及部署、接口或工程化关键词，具备一定落地能力。")

        if not quantified:
            concerns.append("量化指标不足，建议补充性能提升、准确率、吞吐量等结果。")
        if not self._contains_any(text, ALGORITHM_TERMS):
            concerns.append("算法或模型深度表述偏弱，容易被认为仅是接口调用型项目。")
        if not self._contains_any(text, ENGINEERING_TERMS):
            concerns.append("工程化/部署信息偏少，建议补充上线、容器化、压测或日志监控细节。")
        if len(skills) < 6:
            concerns.append("可显式写出的技术栈偏少，建议加强技术标签和模块职责描述。")
        if diagnostics["weak_bullets"]:
            concerns.append("部分项目描述偏职责化，建议直接重写为“动作 + 技术方案 + 结果”的表达。")
        if diagnostics["missing_sections"]:
            concerns.append(f"结构信息不完整，建议补齐 {', '.join(diagnostics['missing_sections'][:3])} 等栏目。")
        if content_quality["is_insufficient"]:
            concerns.insert(0, "当前提取到的可读正文偏少，建议优先补全简历正文，再做岗位匹配和深度优化。")

        return {
            "resume_id": resume_id,
            "resume_name": resume_name,
            "candidate_name": self.infer_candidate_name(text, resume_name),
            "contact": contacts,
            "school": education_info["school"],
            "degree": education_info["degree"],
            "major": education_info["major"],
            "target_role": self.infer_target_role("", skills, education_info["major"]),
            "skills": skills,
            "strengths": strengths,
            "concerns": concerns,
            "quantified_achievements": quantified[:8],
            "has_algorithm_depth": self._contains_any(text, ALGORITHM_TERMS),
            "has_engineering_depth": self._contains_any(text, ENGINEERING_TERMS),
            "project_keywords": [term for term in PROJECT_TERMS if term.lower() in text.lower()],
            "section_presence": diagnostics["section_presence"],
            "missing_sections": diagnostics["missing_sections"],
            "weak_bullets": diagnostics["weak_bullets"],
            "strong_bullets": diagnostics["strong_bullets"],
            "project_bullets": diagnostics["project_bullets"],
            "project_titles": project_titles,
            "resume_sections": sections,
            "content_quality": content_quality,
        }

    def index_resume(self, resume_text: str, resume_name: str) -> dict[str, Any]:
        normalized = self.normalize_text(resume_text)
        if not normalized:
            raise ValueError("resume_text cannot be empty")

        resume_id = self.build_resume_id(resume_name, normalized)
        chunks = self.chunk_text(normalized)
        profile = self.build_resume_profile(normalized, resume_name, resume_id)

        try:
            self._collection.delete(where={"resume_id": resume_id})
        except Exception:
            logger.debug("Skip deleting old chunks for %s", resume_id, exc_info=True)

        embeddings = self._embed_texts(chunks)
        metadatas = [
            {
                "resume_id": resume_id,
                "resume_name": resume_name,
                "chunk_index": index,
                "candidate_name": profile["candidate_name"],
                "skills": ",".join(profile["skills"][:8]),
                "source_type": "resume",
            }
            for index, _ in enumerate(chunks)
        ]
        ids = [f"{resume_id}-chunk-{index}" for index, _ in enumerate(chunks)]

        self._collection.add(
            ids=ids,
            documents=chunks,
            metadatas=metadatas,
            embeddings=embeddings,
        )

        profile["chunk_count"] = len(chunks)
        profile["indexed"] = True
        return profile

    def _lexical_overlap_score(self, document: str, query: str) -> float:
        query_tokens = self.extract_search_tokens(query)
        if not query_tokens:
            return 0.0

        document_lower = document.lower()
        score = 0.0
        for token in query_tokens:
            if token.lower() in document_lower:
                score += 2.4 if len(token) >= 4 or re.search(r"[A-Za-z]", token) else 1.2

        if METRIC_PATTERN.search(document) and any(term in query for term in ["量化", "结果", "指标", "性能"]):
            score += 1.0
        if self._contains_any(document, ALGORITHM_TERMS) and self._contains_any(query, ALGORITHM_TERMS):
            score += 0.8
        if self._contains_any(document, ENGINEERING_TERMS) and self._contains_any(query, ENGINEERING_TERMS):
            score += 0.8

        return round(score, 3)

    def _build_evidence_item(
        self,
        resume_id: str,
        document: str,
        metadata: dict[str, Any],
        similarity: float,
        index: int,
    ) -> dict[str, Any]:
        return {
            "chunk_id": f"{resume_id}-chunk-{metadata.get('chunk_index', index)}",
            "resume_id": metadata.get("resume_id", resume_id),
            "resume_name": metadata.get("resume_name", ""),
            "chunk_index": metadata.get("chunk_index", index),
            "similarity": round(max(0.0, min(similarity, 1.0)), 3),
            "excerpt": document[:260].strip(),
            "text": document.strip(),
        }

    def _retrieve_evidence_lexically(
        self,
        query: str,
        resume_id: str,
        top_k: int,
    ) -> list[dict[str, Any]]:
        try:
            results = self._collection.get(
                where={"resume_id": resume_id},
                include=["documents", "metadatas"],
            )
        except Exception:
            logger.exception("Failed to read chunks from chroma for lexical retrieval")
            return []

        documents = results.get("documents", [])
        metadatas = results.get("metadatas", [])
        if not documents:
            return []

        scored_rows: list[tuple[float, str, dict[str, Any], int]] = []
        for index, document in enumerate(documents):
            metadata = metadatas[index] if index < len(metadatas) else {}
            score = self._lexical_overlap_score(document, query)
            scored_rows.append((score, document, metadata, index))

        scored_rows.sort(key=lambda item: (item[0], -int(item[2].get("chunk_index", item[3]))), reverse=True)
        best_score = scored_rows[0][0] if scored_rows else 0.0
        evidence: list[dict[str, Any]] = []

        for score, document, metadata, index in scored_rows[:top_k]:
            similarity = 0.35 if best_score <= 0 else max(0.35, score / best_score)
            evidence.append(self._build_evidence_item(resume_id, document, metadata, similarity, index))

        return evidence

    def _rerank_evidence(self, evidence: list[dict[str, Any]], query: str, top_k: int) -> list[dict[str, Any]]:
        if not evidence:
            return []

        scored = []
        for index, item in enumerate(evidence):
            score = self._lexical_overlap_score(item.get("text", "") or item.get("excerpt", ""), query)
            similarity = item.get("similarity", 0.0)
            scored.append((score, similarity, index, item))

        scored.sort(key=lambda row: (row[0], row[1], -row[2]), reverse=True)
        return [row[3] for row in scored[:top_k]]

    def retrieve_evidence(self, query: str, resume_id: str, top_k: int | None = None) -> list[dict[str, Any]]:
        if not query.strip():
            return []

        limit = top_k or self.top_k
        if self._use_local_fallback:
            return self._retrieve_evidence_lexically(query, resume_id, limit)

        try:
            results = self._collection.query(
                query_embeddings=self._embed_texts([query]),
                n_results=limit,
                where={"resume_id": resume_id},
                include=["documents", "metadatas", "distances"],
            )
        except Exception:
            logger.exception("Failed to query chroma, fallback to lexical retrieval")
            return self._retrieve_evidence_lexically(query, resume_id, limit)

        documents = results.get("documents", [[]])[0]
        metadatas = results.get("metadatas", [[]])[0]
        distances = results.get("distances", [[]])[0]

        evidence: list[dict[str, Any]] = []
        for index, document in enumerate(documents):
            metadata = metadatas[index] if index < len(metadatas) else {}
            distance = distances[index] if index < len(distances) else 1.0
            similarity = round(max(0.0, 1 - (float(distance) / 2)), 3)
            evidence.append(self._build_evidence_item(resume_id, document, metadata, similarity, index))
        return self._rerank_evidence(evidence, query, limit)

    def score_resume_against_job(
        self,
        resume_text: str,
        resume_id: str,
        job_description: str,
    ) -> dict[str, Any]:
        diagnostics = self.build_resume_diagnostics(resume_text)
        job_keywords = self.extract_job_keywords(job_description) or DEFAULT_JOB_KEYWORDS
        resume_skills = self.extract_skills(resume_text)
        resume_lower = resume_text.lower()
        line_count = len(self.split_resume_lines(resume_text))
        section_presence = diagnostics["section_presence"]
        quantified = METRIC_PATTERN.findall(resume_text)

        matched_skills = [
            keyword
            for keyword in job_keywords
            if keyword.lower() in resume_lower or keyword in resume_skills
        ]
        missing_skills = [keyword for keyword in job_keywords if keyword not in matched_skills]
        target_match = round((len(matched_skills) / max(len(job_keywords), 1)) * 100)
        keyword_clarity = min(
            100,
            8
            + min(len(resume_skills) * 8, 46)
            + min(len(matched_skills) * 6, 24)
            + (8 if section_presence.get("skills") else 0),
        )
        project_expression = min(
            100,
            (18 if section_presence.get("projects") else 4)
            + min(len(diagnostics["project_bullets"]) * 8, 24)
            + min(len(diagnostics["strong_bullets"]) * 16, 32)
            - min(len(diagnostics["weak_bullets"]) * 8, 20),
        )
        result_strength = min(
            100,
            (12 if quantified else 4)
            + min(len(quantified) * 14, 42)
            + min(len(diagnostics["strong_bullets"]) * 10, 26),
        )
        structure_completion = min(
            100,
            10
            + sum(18 for value in section_presence.values() if value)
            + min(line_count * 2, 18),
        )
        resume_quality = round(
            (keyword_clarity + project_expression + result_strength + structure_completion) / 4
        )
        match_score = round(target_match * 0.42 + resume_quality * 0.58)

        evidence_query = (
            f"围绕简历内容和岗位要求提取最相关依据：{job_description[:300] or '关注项目表达、技能清晰度、量化结果和结构完整度'}"
        )
        evidence = self.retrieve_evidence(evidence_query, resume_id, top_k=self.top_k)

        return {
            "match_score": int(min(match_score, 100)),
            "resume_quality_score": resume_quality,
            "target_match_score": target_match,
            "dimension_scores": {
                "keyword_clarity": keyword_clarity,
                "project_expression": project_expression,
                "result_strength": result_strength,
                "structure_completion": structure_completion,
            },
            "job_keywords": job_keywords,
            "matched_skills": matched_skills[:10],
            "missing_skills": missing_skills[:10],
            "evidence": evidence,
        }

    def compare_resumes(
        self,
        resumes: list[dict[str, str]],
        job_description: str,
    ) -> dict[str, Any]:
        reports: list[dict[str, Any]] = []
        skill_sets: list[set[str]] = []

        for item in resumes:
            resume_name = item["resume_name"].strip()
            resume_text = self.normalize_text(item["resume_text"])
            profile = self.index_resume(resume_text, resume_name)
            match = self.score_resume_against_job(resume_text, profile["resume_id"], job_description)
            reports.append(
                {
                    "resume_name": resume_name,
                    "resume_id": profile["resume_id"],
                    "profile": profile,
                    "match": match,
                }
            )
            skill_sets.append(set(profile["skills"]))

        shared_skills = sorted(set.intersection(*skill_sets)) if skill_sets else []
        ranking = sorted(reports, key=lambda item: item["match"]["match_score"], reverse=True)

        comparison_rows: list[dict[str, Any]] = []
        for report in ranking:
            current_skills = set(report["profile"]["skills"])
            other_skills = set().union(
                *[
                    set(item["profile"]["skills"])
                    for item in ranking
                    if item["resume_id"] != report["resume_id"]
                ]
            )
            unique_skills = sorted(current_skills - other_skills)
            next_action = (
                "优先补齐岗位关键词，并把项目结果改成量化表述。"
                if report["match"]["missing_skills"]
                else "继续强化项目深度，把检索链路、部署链路写得更完整。"
            )
            comparison_rows.append(
                {
                    "resume_name": report["resume_name"],
                    "resume_id": report["resume_id"],
                    "candidate_name": report["profile"]["candidate_name"],
                    "match_score": report["match"]["match_score"],
                    "matched_skills": report["match"]["matched_skills"],
                    "missing_skills": report["match"]["missing_skills"],
                    "unique_skills": unique_skills[:8],
                    "strengths": report["profile"]["strengths"][:4],
                    "concerns": report["profile"]["concerns"][:4],
                    "evidence": report["match"]["evidence"][:3],
                    "next_action": next_action,
                }
            )

        common_gap_counter: dict[str, int] = {}
        for report in comparison_rows:
            for keyword in report["missing_skills"]:
                common_gap_counter[keyword] = common_gap_counter.get(keyword, 0) + 1
        common_gaps = [
            keyword
            for keyword, _count in sorted(
                common_gap_counter.items(),
                key=lambda item: item[1],
                reverse=True,
            )
        ][:8]

        return {
            "ranking": comparison_rows,
            "shared_skills": shared_skills[:12],
            "common_gaps": common_gaps,
        }
