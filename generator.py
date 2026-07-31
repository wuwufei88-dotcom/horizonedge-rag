from typing import List, Tuple, Optional
from dataclasses import dataclass, field
import json
from openai import OpenAI
from retriever import RetrievalResult

DEFAULT_SYSTEM_PROMPT = """你是一个企业知识库问答助手。请严格基于以下检索到的上下文回答问题。

重要：如果上下文中没有相关信息，直接说"根据现有知识库无法回答该问题"。不要猜测、不要推演、不要用已有信息去推断可能的结果。查不到就说查不到。

上下文中的表格数据（用 | 分隔的文本）包含了企业财务、运营等关键信息，请仔细解读。

上下文：
{context}

要求：
1. 回答准确、简洁，用中文
2. 如果涉及数字数据，保留原始数值和单位
3. 不要编造上下文中没有的信息
4. 如果上下文完全不包含相关信息，说"根据现有知识库无法回答该问题"，不要强行引用无关文件
5. 如果多个来源对同一问题给出了矛盾或不同的数据，请在回答中逐一列出不同来源的说法及其差异，并说明可能的原因（如：时间不同、口径不同、预算vs实际等），不要只选一个来回答
6. 引用文件时使用文件名，不要用"文档1""文档2"等编号，因为用户看不到编号"""

DECOMPOSE_PROMPT = """你是一个查询分解器。将用户的复合问题拆分为独立的子问题，每个子问题只包含一个核心提问点。

规则：
1. 如果用户只问了单一问题，返回只包含一个元素的数组
2. 每个子问题必须完整、独立、可单独检索，包含必要的上下文
3. 不要添加用户没问的内容
4. 用 JSON 数组格式返回，不要输出其他文字

示例：
用户: "2024年营收目标和2025年净利润分别是多少？"
返回: ["2024年营收目标是多少？", "2025年净利润是多少？"]

用户: "D轮融资什么时候完成？融资金额多少？"
返回: ["D轮融资什么时候完成？", "D轮融资金额是多少？"]

用户: "公司IPO计划"
返回: ["公司IPO计划是什么？什么时候？目标估值多少？"]

现在分解以下问题，只返回 JSON 数组："""



@dataclass
class GenerationResult:
    answer: str
    sources: List[str]
    model: str
    usage: dict = field(default_factory=dict)


class Generator:
    def __init__(self, api_key: str, base_url: str, model: str,
                 temperature: float = 0.0, max_tokens: int = 2048):
        self.client = OpenAI(api_key=api_key, base_url=base_url)
        self.model = model
        self.temperature = temperature
        self.max_tokens = max_tokens

    def decompose_query(self, question: str) -> List[str]:
        """Split a compound question into independent sub-questions."""
        # Quick heuristic: if it's a short single question, don't bother decomposing
        if len(question) < 20 and question.count("？") <= 1:
            return [question]

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": DECOMPOSE_PROMPT},
                    {"role": "user", "content": question},
                ],
                temperature=0.0,
                max_tokens=500,
            )
            raw = response.choices[0].message.content.strip()
            # Extract JSON array from response (handle markdown code blocks)
            if raw.startswith("```"):
                raw = raw.split("\n", 1)[1]
                if raw.endswith("```"):
                    raw = raw[:-3]
            sub_questions = json.loads(raw)
            if isinstance(sub_questions, list) and len(sub_questions) > 0:
                return sub_questions
        except Exception:
            pass
        return [question]

    def format_context(self, ranked_chunks: List[Tuple[RetrievalResult, float]]) -> str:
        parts = []
        for i, (chunk, score) in enumerate(ranked_chunks, 1):
            parts.append(
                f"[文档{i}] 来源: {chunk.source_file} (相关度: {score:.3f})\n"
                f"{chunk.text}"
            )
        return "\n\n".join(parts)

    def _build_prompt(self, query: str, ranked_chunks: List[Tuple[RetrievalResult, float]],
                      system_prompt: Optional[str] = None) -> tuple[str, str]:
        """Build system and user messages from chunks and query."""
        context = self.format_context(ranked_chunks)
        system = (system_prompt or DEFAULT_SYSTEM_PROMPT).format(context=context)
        return system, query

    def generate(self, query: str, ranked_chunks: List[Tuple[RetrievalResult, float]],
                 system_prompt: Optional[str] = None) -> GenerationResult:
        system, user = self._build_prompt(query, ranked_chunks, system_prompt)

        response = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=self.temperature,
            max_tokens=self.max_tokens,
        )

        choice = response.choices[0]
        sources = list({chunk.source_file for chunk, _ in ranked_chunks})

        return GenerationResult(
            answer=choice.message.content,
            sources=sources,
            model=self.model,
            usage={
                "prompt_tokens": response.usage.prompt_tokens if response.usage else 0,
                "completion_tokens": response.usage.completion_tokens if response.usage else 0,
                "total_tokens": response.usage.total_tokens if response.usage else 0,
            },
        )

    def generate_stream(self, query: str, ranked_chunks: List[Tuple[RetrievalResult, float]],
                        system_prompt: Optional[str] = None):
        system, user = self._build_prompt(query, ranked_chunks, system_prompt)

        stream = self.client.chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            temperature=self.temperature,
            max_tokens=self.max_tokens,
            stream=True,
        )

        for chunk in stream:
            if chunk.choices[0].delta.content:
                yield chunk.choices[0].delta.content
