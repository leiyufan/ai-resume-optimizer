const globalNotice = document.getElementById("global-notice");

const analyzeForm = document.getElementById("analyze-form");
const resumeFileInput = document.getElementById("resume-file");
const resumeNameInput = document.getElementById("resume-name");
const resumeTextInput = document.getElementById("resume-text");
const jobDescriptionInput = document.getElementById("job-description");
const fillDemoButton = document.getElementById("fill-demo-btn");
const analysisPlaceholder = document.getElementById("analysis-placeholder");
const analysisResult = document.getElementById("analysis-result");
const analysisMode = document.getElementById("analysis-mode");

const compareInputs = document.getElementById("compare-inputs");
const addResumeButton = document.getElementById("add-resume-btn");
const compareButton = document.getElementById("compare-btn");
const compareJobDescriptionInput = document.getElementById("compare-job-description");
const comparePlaceholder = document.getElementById("compare-placeholder");
const compareResult = document.getElementById("compare-result");
const compareMode = document.getElementById("compare-mode");
const compareCardTemplate = document.getElementById("compare-card-template");

const SECTION_LABELS = {
    education: "教育经历",
    projects: "项目经历",
    internships: "实习/工作经历",
    skills: "技能栈",
    awards: "奖项/竞赛",
    summary: "个人总结",
};

const DIMENSION_LABELS = {
    keyword_clarity: "关键词表达",
    project_expression: "项目表达",
    result_strength: "结果量化",
    structure_completion: "结构完整度",
};

const MODE_LABELS = {
    "local-rag": "本地分析",
    "llm-rag": "增强分析",
    idle: "等待分析",
    parsing: "解析文件",
    analyzing: "正在分析",
    comparing: "正在对比",
    failed: "处理失败",
};

function escapeHtml(value) {
    return String(value ?? "")
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#39;");
}

function safeArray(value) {
    return Array.isArray(value) ? value : [];
}

function safeObject(value) {
    return value && typeof value === "object" ? value : {};
}

function getModeLabel(mode) {
    return MODE_LABELS[mode] || mode || "等待分析";
}

function setMode(element, mode) {
    element.textContent = getModeLabel(mode);
}

function showNotice(message, tone = "info") {
    if (!globalNotice) {
        return;
    }

    globalNotice.className = "notice-bar";
    if (tone === "success") {
        globalNotice.classList.add("notice-bar--success");
    }
    if (tone === "error") {
        globalNotice.classList.add("notice-bar--error");
    }
    globalNotice.textContent = message;
    globalNotice.classList.remove("d-none");
}

function hideNotice() {
    if (!globalNotice) {
        return;
    }
    globalNotice.className = "notice-bar d-none";
    globalNotice.textContent = "";
}

function downloadText(filename, text) {
    const blob = new Blob([text], { type: "text/plain;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    link.click();
    URL.revokeObjectURL(url);
}

function downloadBlob(filename, blob) {
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = filename;
    link.click();
    URL.revokeObjectURL(url);
}

function listToChips(items, cssClass, emptyText = "暂无内容") {
    const values = safeArray(items);
    if (!values.length) {
        return `<div class="empty-muted">${escapeHtml(emptyText)}</div>`;
    }

    return `
        <div class="chip-list">
            ${values.map((item) => `<span class="${cssClass}">${escapeHtml(item)}</span>`).join("")}
        </div>
    `;
}

function listToCards(items, emptyText = "暂无内容") {
    const values = safeArray(items);
    if (!values.length) {
        return `<div class="empty-muted">${escapeHtml(emptyText)}</div>`;
    }

    return `
        <div class="simple-list">
            ${values.map((item) => `<div class="rewrite-card">${escapeHtml(item)}</div>`).join("")}
        </div>
    `;
}

function renderDimensionCards(dimensionScores) {
    const entries = Object.entries(safeObject(dimensionScores));
    if (!entries.length) {
        return `<div class="empty-muted">暂无维度评分</div>`;
    }

    return `
        <div class="dimension-grid">
            ${entries.map(([key, value]) => {
                const score = Math.max(0, Math.min(Number(value) || 0, 100));
                return `
                    <div class="dimension-card">
                        <div class="d-flex justify-content-between align-items-center gap-2">
                            <span>${escapeHtml(DIMENSION_LABELS[key] || key)}</span>
                            <strong>${score}</strong>
                        </div>
                        <div class="progress mt-3">
                            <div class="progress-bar" role="progressbar" style="width: ${score}%;"></div>
                        </div>
                    </div>
                `;
            }).join("")}
        </div>
    `;
}

function renderEvidenceList(evidence, emptyText = "暂无检索依据") {
    const values = safeArray(evidence);
    if (!values.length) {
        return `<div class="empty-muted">${escapeHtml(emptyText)}</div>`;
    }

    return `
        <div class="evidence-list">
            ${values.map((item) => `
                <div class="evidence-card p-3">
                    <div class="d-flex justify-content-between align-items-center gap-2 flex-wrap">
                        <strong>${escapeHtml(item.resume_name || "简历原文片段")}</strong>
                        <span class="tag">相关度 ${Math.round((item.similarity || 0) * 100)}%</span>
                    </div>
                    <p class="evidence-text">${escapeHtml(item.excerpt || item.text || "")}</p>
                </div>
            `).join("")}
        </div>
    `;
}

function renderSuggestions(items) {
    const suggestions = safeArray(items);
    if (!suggestions.length) {
        return `<div class="empty-muted">暂无修改建议</div>`;
    }

    return `
        <div class="suggestion-list">
            ${suggestions.map((item) => `
                <div class="suggestion-card">
                    <div class="suggestion-card-head">
                        <strong>${escapeHtml(item.title || "修改建议")}</strong>
                        <span class="tag">优先级 ${escapeHtml(item.priority || "中")}</span>
                    </div>
                    ${item.target_section ? `<div class="tag-row mt-3"><span class="chip-pill chip-pill--neutral">建议栏目 ${escapeHtml(item.target_section)}</span></div>` : ""}
                    <p class="evidence-text"><strong>为什么改：</strong>${escapeHtml(item.reason || "暂无")}</p>
                    <p class="evidence-text"><strong>怎么改：</strong>${escapeHtml(item.action || "暂无")}</p>
                    ${safeArray(item.evidence).length ? `
                        <div class="mt-3">
                            <div class="panel-title">参考原文</div>
                            ${renderEvidenceList(item.evidence, "暂无对应原文")}
                        </div>
                    ` : ""}
                </div>
            `).join("")}
        </div>
    `;
}

function renderRewriteExamples(items) {
    const examples = safeArray(items);
    if (!examples.length) {
        return `<div class="empty-muted">暂无改写示例</div>`;
    }

    return `
        <div class="rewrite-list">
            ${examples.map((item) => `
                <div class="rewrite-card">
                    <div class="panel-title">原句</div>
                    <p class="evidence-text">${escapeHtml(item.original_excerpt || "暂无")}</p>
                    <div class="panel-title mt-3">优化写法</div>
                    <p class="evidence-text">${escapeHtml(item.rewrite_template || "暂无")}</p>
                </div>
            `).join("")}
        </div>
    `;
}

function renderDiagnostics(diagnostics) {
    const detail = safeObject(diagnostics);
    const quality = safeObject(detail.content_quality);
    const sectionPresence = safeObject(detail.section_presence);
    const missingSections = safeArray(detail.missing_sections);
    const weakBullets = safeArray(detail.weak_bullets);
    const strongBullets = safeArray(detail.strong_bullets);
    const qualityIssues = safeArray(quality.issues);

    const sectionChips = Object.entries(SECTION_LABELS)
        .map(([key, label]) => {
            const chipClass = sectionPresence[key] ? "skill-chip" : "gap-chip";
            return `<span class="${chipClass}">${escapeHtml(label)}</span>`;
        })
        .join("");

    return `
        <div class="diagnostic-grid">
            <div class="diagnostic-card">
                <div class="panel-title">正文完整度</div>
                <div class="metric-value metric-value--sm">${escapeHtml(quality.score ?? "--")}</div>
                <p class="evidence-text">当前状态：${escapeHtml(quality.label || "暂无")}</p>
                ${qualityIssues.length ? `<div class="tag-row mt-3">${qualityIssues.map((item) => `<span class="gap-chip">${escapeHtml(item)}</span>`).join("")}</div>` : ""}
            </div>
            <div class="diagnostic-card">
                <div class="panel-title">栏目结构</div>
                <div class="chip-list">${sectionChips}</div>
                <p class="evidence-text mt-3">${missingSections.length ? `建议优先补齐：${escapeHtml(missingSections.join("、"))}` : "基础结构已经完整，可以继续打磨条目质量。"}</p>
            </div>
            <div class="diagnostic-card">
                <div class="panel-title">最该先改的条目</div>
                ${listToCards(weakBullets, "暂未识别到明显弱描述")}
            </div>
            <div class="diagnostic-card">
                <div class="panel-title">已经不错的内容</div>
                ${listToCards(strongBullets, "暂未识别到强结果型条目")}
            </div>
        </div>
    `;
}

function renderGrowthRecommendations(data) {
    const growth = safeObject(data);
    const projects = safeArray(growth.projects);
    const skills = safeArray(growth.skills);
    const courses = safeArray(growth.courses);

    return `
        <div class="journey-grid">
            <div class="journey-card">
                <div class="panel-title">下一步更适合补什么项目</div>
                <p class="evidence-text">${escapeHtml(growth.summary || "暂无成长建议")}</p>
                <div class="resource-list mt-3">
                    ${projects.map((item) => `
                        <div class="resource-card">
                            <strong>${escapeHtml(item.title || "项目建议")}</strong>
                            <p class="evidence-text">${escapeHtml(item.reason || "")}</p>
                            <div class="simple-list mt-3">
                                ${safeArray(item.highlights).map((line) => `<div class="resource-line">${escapeHtml(line)}</div>`).join("")}
                            </div>
                        </div>
                    `).join("") || '<div class="empty-muted">暂无项目建议</div>'}
                </div>
            </div>

            <div class="journey-card">
                <div class="panel-title">建议优先补练的技能</div>
                <div class="resource-list">
                    ${skills.map((item) => `
                        <div class="resource-card">
                            <strong>${escapeHtml(item.name || "技能建议")}</strong>
                            <p class="evidence-text"><strong>为什么：</strong>${escapeHtml(item.reason || "")}</p>
                            <p class="evidence-text"><strong>怎么练：</strong>${escapeHtml(item.practice || "")}</p>
                        </div>
                    `).join("") || '<div class="empty-muted">暂无技能建议</div>'}
                </div>
            </div>

            <div class="journey-card journey-card--wide">
                <div class="panel-title">推荐课程与学习链接</div>
                <div class="resource-list resource-list--courses">
                    ${courses.map((item) => `
                        <div class="resource-card">
                            <div class="d-flex justify-content-between align-items-center gap-3 flex-wrap">
                                <strong>${escapeHtml(item.title || "课程推荐")}</strong>
                                <span class="tag">${escapeHtml(item.provider || "学习资源")}</span>
                            </div>
                            <p class="evidence-text">${escapeHtml(item.reason || "")}</p>
                            <a class="resource-link" href="${escapeHtml(item.url || "#")}" target="_blank" rel="noopener noreferrer">打开学习链接</a>
                        </div>
                    `).join("") || '<div class="empty-muted">暂无课程推荐</div>'}
                </div>
            </div>
        </div>
    `;
}

function renderOptimizedResume(data) {
    const draft = safeObject(data);
    const sections = safeArray(draft.sections);

    return `
        <div class="draft-card">
            <div class="draft-toolbar">
                <div>
                    <div class="panel-title">${escapeHtml(draft.title || "新的简历优化版本")}</div>
                    <p class="evidence-text">${escapeHtml(draft.summary || "这是一版便于继续改写和投递的简历草稿。")}</p>
                </div>
                <div class="action-row">
                    <button class="btn btn-ghost btn-sm" id="copy-optimized-btn" type="button">复制内容</button>
                    <button class="btn btn-solid btn-sm" id="download-optimized-btn" type="button">下载文本</button>
                    <button class="btn btn-ghost btn-sm" id="download-optimized-docx-btn" type="button">下载 DOCX</button>
                    <button class="btn btn-ghost btn-sm" id="download-optimized-pdf-btn" type="button">下载 PDF</button>
                </div>
            </div>

            <div class="draft-sections">
                ${sections.map((section) => `
                    <div class="draft-section">
                        <div class="draft-section-title">${escapeHtml(section.title || "简历模块")}</div>
                        <div class="simple-list">
                            ${safeArray(section.items).map((item) => `<div class="resource-line">${escapeHtml(item)}</div>`).join("")}
                        </div>
                    </div>
                `).join("")}
            </div>

            <pre class="draft-text" id="optimized-resume-text">${escapeHtml(draft.markdown || "")}</pre>
        </div>
    `;
}

async function exportOptimizedResume(format, data) {
    const response = await fetch("/api/export-resume", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
            resume_name: data.resume_name || "优化版简历",
            format,
            optimized_resume: safeObject(data.optimized_resume),
        }),
    });

    if (!response.ok) {
        const error = await response.json().catch(() => ({}));
        throw new Error(error.detail || `导出 ${format.toUpperCase()} 失败`);
    }

    return response.blob();
}

function attachOptimizedResumeActions(data) {
    const draft = safeObject(data.optimized_resume);
    const markdown = draft.markdown || "";
    const filenameBase = (data.resume_name || "优化版简历").replace(/[\\\\/:*?\"<>|]/g, "_");

    const copyButton = document.getElementById("copy-optimized-btn");
    const downloadButton = document.getElementById("download-optimized-btn");
    const downloadDocxButton = document.getElementById("download-optimized-docx-btn");
    const downloadPdfButton = document.getElementById("download-optimized-pdf-btn");

    if (copyButton) {
        copyButton.addEventListener("click", async () => {
            try {
                await navigator.clipboard.writeText(markdown);
                showNotice("新的简历优化版本已复制到剪贴板。", "success");
            } catch (_error) {
                showNotice("复制失败，可以手动选中文本复制。", "error");
            }
        });
    }

    if (downloadButton) {
        downloadButton.addEventListener("click", () => {
            downloadText(`${filenameBase}-优化版.txt`, markdown);
            showNotice("优化版简历文本已开始下载。", "success");
        });
    }

    if (downloadDocxButton) {
        downloadDocxButton.addEventListener("click", async () => {
            try {
                downloadDocxButton.disabled = true;
                const blob = await exportOptimizedResume("docx", data);
                downloadBlob(`${filenameBase}-优化版简历.docx`, blob);
                showNotice("优化版简历 DOCX 已开始下载。", "success");
            } catch (error) {
                showNotice(error.message, "error");
            } finally {
                downloadDocxButton.disabled = false;
            }
        });
    }

    if (downloadPdfButton) {
        downloadPdfButton.addEventListener("click", async () => {
            try {
                downloadPdfButton.disabled = true;
                const blob = await exportOptimizedResume("pdf", data);
                downloadBlob(`${filenameBase}-优化版简历.pdf`, blob);
                showNotice("优化版简历 PDF 已开始下载。", "success");
            } catch (error) {
                showNotice(error.message, "error");
            } finally {
                downloadPdfButton.disabled = false;
            }
        });
    }
}

function renderAnalysis(data) {
    const profile = safeObject(data.profile);
    const match = safeObject(data.match_analysis);
    const diagnostics = safeObject(data.resume_diagnostics);
    const contentQuality = safeObject(profile.content_quality);
    const quantifiedCount = safeArray(profile.quantified_achievements).length;
    const isInsufficient = Boolean(contentQuality.is_insufficient);

    setMode(analysisMode, data.generation_mode || "local-rag");
    analysisPlaceholder.classList.add("d-none");
    analysisResult.classList.remove("d-none");
    analysisResult.innerHTML = `
        <div class="result-stack">
            <div class="result-hero">
                <div class="summary-grid">
                    <div class="metric-card">
                        <div class="metric-label">整体完成度</div>
                        <div class="metric-value">${escapeHtml(match.resume_quality_score ?? contentQuality.score ?? "--")}</div>
                    </div>
                    <div class="metric-card">
                        <div class="metric-label">岗位贴合度</div>
                        <div class="metric-value">${escapeHtml(match.match_score ?? "--")}</div>
                    </div>
                    <div class="metric-card">
                        <div class="metric-label">文本完整度</div>
                        <div class="metric-value">${escapeHtml(contentQuality.score ?? "--")}</div>
                    </div>
                    <div class="metric-card">
                        <div class="metric-label">已识别技能</div>
                        <div class="metric-value">${escapeHtml(safeArray(profile.skills).length)}</div>
                    </div>
                </div>

                <div class="summary-banner">
                    <div class="summary-title">${escapeHtml(data.resume_name || "该简历")} 的当前状态</div>
                    ${data.profile_summary ? `<div class="profile-pill">${escapeHtml(data.profile_summary)}</div>` : ""}
                    <p class="evidence-text">${escapeHtml(data.executive_summary || "暂无结论")}</p>
                </div>

                ${isInsufficient ? `
                    <div class="friendly-banner">
                        <strong>先别急着看分数，这份简历当前更需要补正文。</strong>
                        <p class="evidence-text">系统已经能读到文件，但有效信息还不够多。先补教育、技能、项目和实习的可读文本，再做更准确的岗位分析会更有意义。</p>
                    </div>
                ` : ""}
            </div>

            <div class="analysis-grid">
                <div class="panel-card">
                    <div class="panel-title">这份简历现在的亮点</div>
                    ${listToCards(data.strengths, "暂未提炼出明显亮点")}
                </div>
                <div class="panel-card">
                    <div class="panel-title">最影响投递效果的问题</div>
                    ${listToCards(data.gaps, "暂未识别到主要问题")}
                </div>
                <div class="panel-card">
                    <div class="panel-title">已承接的岗位关键词</div>
                    ${listToChips(match.matched_skills, "skill-chip", "当前还没有明显承接的关键词")}
                </div>
                <div class="panel-card">
                    <div class="panel-title">还需要补进简历的关键词</div>
                    ${listToChips(match.missing_skills, "gap-chip", "当前没有明显关键词缺口")}
                </div>
            </div>

            <div class="panel-card">
                <div class="panel-title">这份简历的四个维度</div>
                <p class="evidence-text">这里看的不是“技术有多炫”，而是这份简历本身写得够不够清楚、够不够像一份能投递的版本。</p>
                ${renderDimensionCards(match.dimension_scores)}
            </div>

            <div class="panel-card">
                <div class="panel-title">先从这些地方开始改</div>
                ${renderDiagnostics(diagnostics)}
            </div>

            <div class="panel-card">
                <div class="panel-title">针对这份简历的修改动作</div>
                ${renderSuggestions(data.suggestions)}
            </div>

            <div class="panel-card">
                <div class="panel-title">改写示例</div>
                ${renderRewriteExamples(data.rewrite_examples)}
            </div>

            <div class="panel-card">
                <div class="panel-title">适合继续补的项目、技能和课程</div>
                ${renderGrowthRecommendations(data.growth_recommendations)}
            </div>

            <div class="panel-card">
                <div class="panel-title">新的简历优化版本</div>
                ${renderOptimizedResume(data.optimized_resume)}
            </div>

            <div class="panel-card">
                <div class="panel-title">分析时参考到的简历原文</div>
                ${renderEvidenceList(data.evidence)}
            </div>
        </div>
    `;

    attachOptimizedResumeActions(data);
}

function renderCompareRow(item, index) {
    return `
        <div class="compare-row">
            <div class="compare-row-title">
                <div>
                    <div class="compare-rank">#${index + 1} ${escapeHtml(item.resume_name || `简历版本 ${index + 1}`)}</div>
                    <p class="evidence-text">${escapeHtml(item.next_action || "暂无下一步动作")}</p>
                </div>
                <span class="status-chip">综合得分 ${escapeHtml(item.match_score ?? "--")}</span>
            </div>

            <div class="analysis-grid mt-3">
                <div class="panel-card">
                    <div class="panel-title">独有技能</div>
                    ${listToChips(item.unique_skills, "skill-chip", "暂无明显独有技能")}
                </div>
                <div class="panel-card">
                    <div class="panel-title">还差的关键词</div>
                    ${listToChips(item.missing_skills, "gap-chip", "当前版本缺口较少")}
                </div>
                <div class="panel-card">
                    <div class="panel-title">版本亮点</div>
                    ${listToCards(item.strengths, "暂无明显亮点")}
                </div>
                <div class="panel-card">
                    <div class="panel-title">版本风险</div>
                    ${listToCards(item.concerns, "暂无明显风险")}
                </div>
            </div>

            <div class="mt-3">
                <div class="panel-title">参考原文</div>
                ${renderEvidenceList(item.evidence)}
            </div>
        </div>
    `;
}

function renderCompareResult(data) {
    const bestFit = safeObject(data.best_fit_resume);
    const ranking = safeArray(data.ranking);

    setMode(compareMode, data.generation_mode || "local-rag");
    comparePlaceholder.classList.add("d-none");
    compareResult.classList.remove("d-none");
    compareResult.innerHTML = `
        <div class="result-stack">
            <div class="result-hero">
                <div class="summary-grid">
                    <div class="metric-card">
                        <div class="metric-label">对比版本数</div>
                        <div class="metric-value">${escapeHtml(ranking.length)}</div>
                    </div>
                    <div class="metric-card">
                        <div class="metric-label">最高得分</div>
                        <div class="metric-value">${escapeHtml(bestFit.match_score ?? "--")}</div>
                    </div>
                    <div class="metric-card">
                        <div class="metric-label">共有技能</div>
                        <div class="metric-value">${escapeHtml(safeArray(data.shared_skills).length)}</div>
                    </div>
                    <div class="metric-card">
                        <div class="metric-label">共性缺口</div>
                        <div class="metric-value">${escapeHtml(safeArray(data.common_gaps).length)}</div>
                    </div>
                </div>

                <div class="summary-banner">
                    <div class="summary-title">多版本对比结论</div>
                    <p class="evidence-text">${escapeHtml(data.summary || "暂无结论")}</p>
                </div>
            </div>

            <div class="analysis-grid">
                <div class="panel-card">
                    <div class="panel-title">当前最优版本</div>
                    <p class="evidence-text">${escapeHtml(bestFit.resume_name || "暂无")}</p>
                </div>
                <div class="panel-card">
                    <div class="panel-title">共有优势</div>
                    ${listToChips(data.shared_skills, "skill-chip", "暂无明显共有优势")}
                </div>
                <div class="panel-card">
                    <div class="panel-title">共性缺口</div>
                    ${listToChips(data.common_gaps, "gap-chip", "暂无明显共性缺口")}
                </div>
                <div class="panel-card">
                    <div class="panel-title">统一优化动作</div>
                    ${listToCards(data.recommendations, "暂无统一优化动作")}
                </div>
            </div>

            <div class="suggestion-list">
                ${ranking.length ? ranking.map(renderCompareRow).join("") : '<div class="empty-muted">暂无对比结果</div>'}
            </div>
        </div>
    `;
}

function setLoading(targetMode, placeholder, resultBox, text, mode) {
    setMode(targetMode, mode);
    placeholder.classList.remove("d-none");
    placeholder.textContent = text;
    resultBox.classList.add("d-none");
    resultBox.innerHTML = "";
}

async function uploadResumeFile(file) {
    const formData = new FormData();
    formData.append("file", file);

    const response = await fetch("/api/extract-text", {
        method: "POST",
        body: formData,
    });
    const data = await response.json();

    if (!response.ok) {
        throw new Error(data.detail || "文件解析失败");
    }

    return data;
}

async function fillTextFromUpload(file, nameInput, textInput, modeElement, successPrefix) {
    const payload = await uploadResumeFile(file);
    textInput.value = payload.text || "";
    if (!nameInput.value.trim()) {
        const sourceName = payload.filename || file.name || "简历";
        nameInput.value = sourceName.replace(/\.[^.]+$/, "");
    }

    const charCount = textInput.value.trim().length;
    setMode(modeElement, "idle");
    showNotice(`${successPrefix}，已提取 ${charCount} 个字符。`, "success");
}

resumeFileInput.addEventListener("change", async () => {
    const file = resumeFileInput.files?.[0];
    if (!file) {
        return;
    }

    try {
        hideNotice();
        resumeFileInput.disabled = true;
        setMode(analysisMode, "parsing");
        await fillTextFromUpload(file, resumeNameInput, resumeTextInput, analysisMode, "简历文件解析完成");
    } catch (error) {
        setMode(analysisMode, "failed");
        showNotice(error.message, "error");
        analysisPlaceholder.classList.remove("d-none");
        analysisPlaceholder.textContent = error.message;
        analysisResult.classList.add("d-none");
    } finally {
        resumeFileInput.disabled = false;
    }
});

fillDemoButton.addEventListener("click", () => {
    resumeNameInput.value = "软件工程硕士-RAG项目版";
    resumeTextInput.value = `雷宇帆
电子科技大学 软件工程硕士

教育经历
电子科技大学 软件工程硕士

项目经历
- AI 简历优化与岗位匹配系统：基于 Python、FastAPI、Bootstrap 搭建可部署的简历分析平台，支持上传文档、岗位匹配和结果展示。
- 引入 ChromaDB 与 Sentence-BERT 构建 RAG 检索链路，对简历文本进行分块、向量化存储和证据回溯，降低生成式建议偏题问题。
- 设计多版本简历对比模块，对技能覆盖、匹配分数和优化方向做横向分析，并输出结构化改写建议。
- 完成异常处理、日志记录和部署脚本整理，将核心分析流程耗时控制在 3 秒内。

技能栈
Python、FastAPI、MySQL、Redis、Docker、Linux、Git、RAG、ChromaDB、Sentence-BERT、Bootstrap`;

    jobDescriptionInput.value = `岗位职责：
1. 负责 AI 应用后端开发与 RAG 系统建设；
2. 优化简历分析、检索召回和岗位匹配策略；
3. 完成服务部署、日志监控和性能优化。

任职要求：
1. 熟悉 Python、FastAPI、Docker、Linux、MySQL；
2. 了解向量检索、RAG、Embedding、Prompt Engineering；
3. 有完整项目落地与部署经验者优先。`;

    showNotice("已填入一份更适合演示“简历优化版本”的示例内容。", "success");
});

analyzeForm.addEventListener("submit", async (event) => {
    event.preventDefault();

    const resumeText = resumeTextInput.value.trim();
    if (!resumeText) {
        showNotice("请先输入或上传简历内容。", "error");
        return;
    }

    hideNotice();
    setLoading(
        analysisMode,
        analysisPlaceholder,
        analysisResult,
        "正在认真分析这份简历的内容，并生成更适合投递的新版本，请稍等...",
        "analyzing"
    );

    try {
        const response = await fetch("/api/analyze", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                resume_name: resumeNameInput.value.trim() || "这份简历",
                resume_text: resumeText,
                job_description: jobDescriptionInput.value.trim(),
            }),
        });
        const data = await response.json();
        if (!response.ok) {
            throw new Error(data.detail || "分析失败");
        }

        renderAnalysis(data);
        showNotice("已经生成新的分析结果和一版简历优化草稿。", "success");
    } catch (error) {
        setMode(analysisMode, "failed");
        analysisPlaceholder.classList.remove("d-none");
        analysisPlaceholder.textContent = error.message;
        analysisResult.classList.add("d-none");
        showNotice(error.message, "error");
    }
});

function addCompareCard(defaultName = "") {
    const node = compareCardTemplate.content.firstElementChild.cloneNode(true);
    const nameInput = node.querySelector(".compare-name");
    const fileInput = node.querySelector(".compare-file");
    const textInput = node.querySelector(".compare-text");
    const removeButton = node.querySelector(".remove-resume-btn");

    nameInput.value = defaultName;

    fileInput.addEventListener("change", async () => {
        const file = fileInput.files?.[0];
        if (!file) {
            return;
        }

        try {
            hideNotice();
            fileInput.disabled = true;
            setMode(compareMode, "parsing");
            await fillTextFromUpload(file, nameInput, textInput, compareMode, `版本「${file.name}」解析完成`);
        } catch (error) {
            setMode(compareMode, "failed");
            showNotice(error.message, "error");
        } finally {
            fileInput.disabled = false;
        }
    });

    removeButton.addEventListener("click", () => {
        if (compareInputs.children.length <= 2) {
            showNotice("至少保留两份完整简历才能做版本对比。", "error");
            return;
        }
        node.remove();
        showNotice("已移除一个简历版本。", "success");
    });

    compareInputs.appendChild(node);
}

addResumeButton.addEventListener("click", () => {
    addCompareCard(`简历版本 ${compareInputs.children.length + 1}`);
    showNotice("已新增一个简历版本输入卡片。", "success");
});

compareButton.addEventListener("click", async () => {
    const cards = [...compareInputs.querySelectorAll(".compare-card")];
    const resumes = cards
        .map((card) => ({
            resume_name: card.querySelector(".compare-name").value.trim(),
            resume_text: card.querySelector(".compare-text").value.trim(),
        }))
        .filter((item) => item.resume_name && item.resume_text);

    if (resumes.length < 2) {
        showNotice("至少准备两份有内容的简历版本，再开始对比。", "error");
        return;
    }

    hideNotice();
    setLoading(
        compareMode,
        comparePlaceholder,
        compareResult,
        "正在比较这些简历版本的结构、亮点和岗位贴合度...",
        "comparing"
    );

    try {
        const response = await fetch("/api/compare", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                resumes,
                job_description: compareJobDescriptionInput.value.trim(),
            }),
        });
        const data = await response.json();
        if (!response.ok) {
            throw new Error(data.detail || "对比失败");
        }

        renderCompareResult(data);
        showNotice("多版本简历对比已完成。", "success");
    } catch (error) {
        setMode(compareMode, "failed");
        comparePlaceholder.classList.remove("d-none");
        comparePlaceholder.textContent = error.message;
        compareResult.classList.add("d-none");
        showNotice(error.message, "error");
    }
});

setMode(analysisMode, "idle");
setMode(compareMode, "idle");
addCompareCard("后端投递版");
addCompareCard("算法/RAG 投递版");
