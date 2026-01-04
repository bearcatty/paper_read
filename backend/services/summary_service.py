import json
import httpx
import re
from typing import Optional, Dict, Any
from backend.database import get_paper_summary, save_paper_summary, get_setting
from backend.services.paper_service import get_paper_service

LM_STUDIO_URL = "http://localhost:1234/v1"

RESEARCH_PROMPT = """你是一名从事大模型系统与算法联合优化的研究员，请对这篇论文进行深度摘要。

请将论文总结为唯一的 JSON 对象，不要包含任何额外解释或 Markdown 代码块外的文字，JSON 字段定义如下：
{
  "type": "standard",
  "problem": "问题定义：输入/输出、约束、目标及其现实意义",
  "core_idea": "核心思想：1–2 句话概括关键洞察",
  "method_modules": "方法分解：模块化描述各组件作用及与主流方案差异",
  "innovation_type": "创新性评估：concept-level or engineering",
  "key_metrics": "核心指标与实验结果解读",
  "strengths": "主要优点",
  "limitations": "局限性与风险",
  "reuse_potential": "可复用价值与启发",
  "one_sentence_takeaway": "核心洞察（一句话）",
  "worth_reproducing": "是否值得复现（是/否/有条件）及理由",
  "reader_profile": "适合的读者画像（研究/infra/产品）",
  "comparison_table": "Markdown 格式的对比表（方法 × 优缺点 × 适用场景）"
}
"""

SURVEY_PROMPT = """你是一名从事大模型系统与算法联合优化的研究员，请从“技术演进路线”的角度总结这篇论文。

请将论文总结为唯一的 JSON 对象，不要包含任何额外解释或 Markdown 代码块外的文字，JSON 字段定义如下：
{
  "type": "survey",
  "problem": "领域背景与现状",
  "core_idea": "技术演进核心逻辑",
  "method_modules": "主要技术路线分类",
  "innovation_type": "评价指标分析",
  "key_metrics": "尚未解决的关键问题 (Open Problems)",
  "strengths": "不同路线的优缺点对比",
  "limitations": "领域当前的局限性",
  "reuse_potential": "未来 1-2 年最可能的突破方向",
  "one_sentence_takeaway": "该领域最核心的趋势/结论",
  "worth_reproducing": "不适用",
  "reader_profile": "适合的读者画像",
  "comparison_table": "Markdown 格式的详细对比表（方法 × 优缺点 × 适用场景）"
}
"""

async def generate_deep_summary_service(paper_id: str, force: bool = False) -> Dict[str, Any]:
    # Check cache unless forced
    if not force:
        cached = get_paper_summary(paper_id)
        if cached:
            try:
                # If cached value is string, parse it. If already dict, return it.
                if isinstance(cached.get('summary_json'), str):
                    return json.loads(cached['summary_json'])
                return cached
            except:
                pass

    paper = get_paper_service(paper_id)
    if not paper:
        raise Exception("Paper not found")

    # Construct paper content for LLM
    sections = paper.get('sections', [])
    full_text = f"Title: {paper['title']}\n\n"
    
    context_sections = []
    if len(sections) <= 12:
        context_sections = sections
    else:
        context_sections.append(sections[0]) # Abstract/Intro
        if len(sections) > 1: context_sections.append(sections[1])
        mid_count = len(sections) - 4
        if mid_count > 0:
            step = max(1, mid_count // 3)
            for i in range(2, len(sections) - 2, step):
                context_sections.append(sections[i])
        context_sections.append(sections[-2]) # Discussion/Results
        context_sections.append(sections[-1]) # Conclusion
    
    for s in context_sections:
        content_snippet = s['content'][:2500] 
        full_text += f"## {s['section_name']}\n{content_snippet}\n\n"

    title_lower = paper['title'].lower()
    is_survey = any(word in title_lower for word in ["survey", "review", "state-of-the-art", "landscape", "advancement", "comparative study", "evolution"])
    
    if not is_survey and sections:
        intro_text = sections[0]['content'].lower()
        is_survey = any(word in intro_text for word in ["survey of", "comprehensive review", "review of", "this paper reviews", "we categorize"])

    prompt = SURVEY_PROMPT if is_survey else RESEARCH_PROMPT
    model = get_setting('default_model', 'gpt-oss-20b')

    async with httpx.AsyncClient() as client:
        payload = {
            "model": model,
            "messages": [
                { "role": "system", "content": "You are an expert AI researcher. Output ONLY valid JSON." },
                { "role": "user", "content": f"{prompt}\n\nPaper Content:\n{full_text}" }
            ],
            "temperature": 0.3
        }
        
        resp = await client.post(f"{LM_STUDIO_URL}/chat/completions", json=payload, timeout=240.0)
        resp.raise_for_status()
        data = resp.json()
        
        content = data['choices'][0]['message']['content'].strip()
        
        # Try to parse JSON directly
        try:
            # Strip markdown code blocks if present
            if content.startswith("```json"):
                content = content.replace("```json", "", 1).rstrip("```").strip()
            elif content.startswith("```"):
                content = content.replace("```", "", 1).rstrip("```").strip()
                
            summary_json = json.loads(content)
            if 'type' not in summary_json:
                summary_json['type'] = 'survey' if is_survey else 'standard'
            
            save_paper_summary(paper_id, json.dumps(summary_json))
            return summary_json
        except json.JSONDecodeError:
            # Fallback: try to extract JSON with regex
            match = re.search(r'(\{.*\})', content, re.DOTALL)
            if match:
                clean_json_str = match.group(1)
                summary_json = json.loads(clean_json_str)
                if 'type' not in summary_json:
                    summary_json['type'] = 'survey' if is_survey else 'standard'
                save_paper_summary(paper_id, json.dumps(summary_json))
                return summary_json
            raise Exception(f"LLM failed to generate valid JSON. Raw content: {content[:200]}...")

async def get_deep_summary_service(paper_id: str) -> Optional[Dict[str, Any]]:
    return get_paper_summary(paper_id)
