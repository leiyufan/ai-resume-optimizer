# AI 简历智能优化与岗位匹配系统（RAG 增强版）

这是一个基于 `Python + FastAPI + HTML + Bootstrap` 的 AI 简历优化项目，加入了 `ChromaDB + Sentence-BERT` 的 RAG 检索增强能力，支持：

- 单份简历的优化建议生成
- 岗位匹配打分与维度分析
- 检索依据展示，降低纯生成式回答的幻觉感
- 多份简历横向对比，找出最佳版本和共性缺口
- Web 页面直接运行，可继续公网部署

## 技术栈

- 后端：FastAPI
- 前端：HTML + Bootstrap + Vanilla JS
- 向量数据库：ChromaDB
- 向量模型：Sentence-BERT（默认使用轻量模型 `paraphrase-MiniLM-L3-v2`）
- 离线兜底：若首次无法下载 Sentence-BERT 模型，系统会自动切换到本地哈希向量，保证演示可运行
- 可选生成增强：OpenAI 兼容接口（未配置 API Key 时自动退化为本地规则分析）

默认会优先使用本地已缓存的嵌入模型；如果你希望服务端首次启动时自动联网下载模型，可将 `EMBEDDING_LOCAL_ONLY=0`。

## 项目结构

```text
ai_resume_optimizer_rag/
├── main.py
├── ai_service.py
├── rag_service.py
├── requirements.txt
├── .env.example
├── README.md
├── data/
├── templates/
│   └── index.html
└── static/
    ├── app.js
    └── styles.css
```

## 运行方式

### 1. 安装依赖

```bash
pip install -r requirements.txt
```

### 2. 配置环境变量

如果你想启用真正的大模型生成，可以把 `.env.example` 复制成 `.env`，然后填写对应变量。

最少需要：

```bash
OPENAI_API_KEY=你的APIKey
OPENAI_MODEL=gpt-4o-mini
```

如果暂时没有 API Key，也可以直接运行。系统会使用本地规则 + RAG 证据给出结果，便于你先做页面演示和功能联调。

### 3. 启动项目

开发环境：

```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

浏览器访问：

```text
http://127.0.0.1:8000
```

## 部署建议

你现在还没买服务器，所以这里先把最关键的建议写清楚：

### 推荐服务器规格

- 如果只开 `1` 个 worker：建议 `2核2G`
- 如果想开 `2` 个 worker：建议至少 `2核4G`

原因很简单：Sentence-BERT 模型会在每个 worker 里各加载一份，`2` 个 worker 会明显增加内存占用。

### 生产启动命令

内存更稳妥的启动方式：

```bash
uvicorn main:app --host 0.0.0.0 --port 8000 --workers 1
```

如果你后面买了 `2核4G` 或更高配置，可以改成：

```bash
uvicorn main:app --host 0.0.0.0 --port 80 --workers 2
```

### 上云后的标准步骤

1. 购买 Ubuntu 22.04/24.04 云服务器
2. 安装 Python 3.11 或 3.12
3. 上传项目代码
4. 执行 `pip install -r requirements.txt`
5. 配置 `OPENAI_API_KEY` 等环境变量
6. 启动 `uvicorn`
7. 可选增加 Nginx 反向代理与 systemd 守护

## 功能说明

### 单份简历分析

- 输入简历文本和岗位描述
- 系统先将简历分块、向量化并写入 ChromaDB
- 再基于岗位描述做检索，返回：
  - 综合结论
  - 岗位匹配分
  - 技能/工程/算法/交付四个维度评分
  - 优化建议
  - 改写示例
  - 检索依据

### 多份简历对比

- 至少提供两份简历
- 对同一岗位进行统一打分
- 输出：
  - 最优简历版本
  - 共有技能
  - 普遍缺口
  - 每份简历的独有技能、风险和下一步修改建议

## 面试可讲的技术点

- 为什么要做 RAG：减少幻觉、增强建议可解释性
- 为什么选择 ChromaDB：轻量、易部署、适合中小型简历知识库
- 为什么做简历分块：提升检索粒度，避免整份简历直接喂给模型
- 为什么保留 FastAPI Web 外壳：兼顾工程落地与可演示性
- 为什么支持多简历对比：更贴近真实投递场景

## 后续建议

等你买好服务器后，我可以继续帮你做：

- Linux 服务器一键部署步骤
- Nginx 反向代理配置
- systemd 服务脚本
- 域名绑定与 HTTPS
- 页面文案和 UI 再润色一版
