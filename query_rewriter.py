"""
Query rewriter & HyDE expander using Qwen2.5-1.5B-Instruct.
- rewrite: 追问补全（有历史时）
- expand:  HyDE 假设文档生成（独立短问时）
"""
from typing import List


REWRITE_SYSTEM = """根据对话历史，把用户的追问补全为完整、自包含的问题。

规则：
1. 【当前主题】是历史中最后一条消息。补全时优先匹配最后一条的主题
2. 只有遇到"下一轮/上一轮"等融资轮次追问时，才从更早的历史中找融资信息
3. 如果追问已经完整，直接返回原句
4. 只输出改写后的问题，不要解释

示例：
当前主题: 2025年智能手机收入是多少？
历史: D轮融资什么时候完成？ → 2025年智能手机收入是多少？
追问: 2024年呢
改写: 2024年智能手机收入是多少？

当前主题: 公司什么时候IPO？目标估值多少？
历史: D轮融资什么时候完成？ → 公司什么时候IPO？
追问: 下一轮呢
改写: E轮融资什么时候进行？

当前主题: 2025年净利润是多少？
历史: 2024年营收目标是多少？ → 2025年净利润是多少？
追问: 毛利率呢
改写: 2025年毛利率是多少？

当前主题: D轮融资什么时候完成？融资金额多少？
历史: D轮融资什么时候完成？融资金额多少？
追问: 对公司有什么影响？
改写: D轮融资对公司有什么影响？"""

HYDE_SYSTEM = """你是一个企业文档内容生成器。根据用户的问题，生成一段简短的、假设性的文档片段，
这个片段看起来像是从公司内部文档中摘录的2-4句话，包含了可能回答该问题的信息。

规则：
1. 生成的内容要像真实的公司文档——用陈述句、包含具体细节
2. 不需要保证100%准确，只要"看起来像"就行
3. 用中文，2-4句话，不超过100字
4. 不要用"根据""假设""可能"等词——直接写，像真实文档一样

示例：
问题: 公司高管有谁？
生成: 晖境科技管理团队成员包括CEO沈晖、CFO陈丽华、CTO林浩宇。各产品线设有VP岗位，手机产品线VP为何雪梅，硬件部总监为陈志鹏。公司法定代表人及董事长为沈晖。

问题: 东南亚市场策略是什么？
生成: 东南亚市场以智能手机为核心产品线，占比约65%。泰国、越南、印尼为重点国家，通过Shopee和Lazada平台进行销售。2025年目标出货量420万部，优先推进中端产品境行系列。

问题: 公司员工福利有哪些？
生成: 公司提供五险一金、补充商业保险、年度体检。设有员工持股平台ESOP，占比12%。核心管理层及关键技术员工可获限制性股票激励。办公地点位于上海浦东张江高科技园区。

现在生成以下问题的假设文档片段："""


class QueryRewriter:
    """Local query rewriter using Qwen2.5-1.5B-Instruct (downloaded via ModelScope for speed)."""

    def __init__(self, model_name: str = "Qwen/Qwen2.5-1.5B-Instruct"):
        self.model_name = model_name
        self._model = None
        self._tokenizer = None

    def _load(self):
        if self._model is not None:
            return
        from transformers import AutoModelForCausalLM, AutoTokenizer
        import torch

        # Try ModelScope first (fast in China), fall back to HuggingFace
        model_dir = None
        try:
            from modelscope import snapshot_download
            model_dir = snapshot_download("Qwen/Qwen2.5-1.5B-Instruct")
            print(f"ModelScope 模型路径: {model_dir}")
        except Exception:
            model_dir = self.model_name
            print(f"ModelScope 不可用，使用 HuggingFace: {model_dir}")

        print(f"加载问题改写模型...")
        self._tokenizer = AutoTokenizer.from_pretrained(model_dir, trust_remote_code=True)
        self._model = AutoModelForCausalLM.from_pretrained(
            model_dir,
            torch_dtype=torch.float16,
            device_map="auto",
            trust_remote_code=True,
        )
        print("问题改写模型就绪")

    def rewrite(self, current_query: str, history: List[str]) -> str:
        """Rewrite current_query using recent conversation history."""
        # Quick gate: no ellipsis/coreference signals → already complete, pass through
        if not self._needs_rewrite(current_query):
            return current_query

        self._load()

        # Build prompt: last item as "current topic", full history for context
        last_topic = history[-1] if history else current_query
        history_text = " → ".join(history) if history else "(无)"
        prompt = f"{REWRITE_SYSTEM}\n\n当前主题: {last_topic}\n历史: {history_text}\n追问: {current_query}\n改写:"

        inputs = self._tokenizer(prompt, return_tensors="pt").to(self._model.device)
        outputs = self._model.generate(
            **inputs,
            max_new_tokens=60,
            temperature=0.0,
            do_sample=False,
            pad_token_id=self._tokenizer.eos_token_id,
        )
        result = self._tokenizer.decode(outputs[0][inputs.input_ids.shape[1]:], skip_special_tokens=True).strip()

        # Clean up: take first line, remove quotes
        result = result.split("\n")[0].strip().strip('"').strip("'").strip("。")
        if not result or len(result) < 3:
            return current_query

        print(f"  问题改写: '{current_query}' → '{result}'")
        return result

    def expand(self, query: str) -> str:
        """Generate a HyDE hypothetical document snippet for short standalone queries."""
        self._load()

        prompt = f"{HYDE_SYSTEM}\n\n问题: {query}\n生成:"

        inputs = self._tokenizer(prompt, return_tensors="pt").to(self._model.device)
        outputs = self._model.generate(
            **inputs,
            max_new_tokens=60,
            temperature=0.3,
            do_sample=True,
            top_p=0.9,
            pad_token_id=self._tokenizer.eos_token_id,
        )
        result = self._tokenizer.decode(outputs[0][inputs.input_ids.shape[1]:], skip_special_tokens=True).strip()
        result = result.split("\n")[0].strip()

        if result and len(result) > 10:
            print(f"  HyDE 扩展: '{query[:30]}...' → '{result[:60]}...'")
            return result
        return ""

    @staticmethod
    def _needs_rewrite(query: str) -> bool:
        """Gate for rewrite: only follow-ups with ellipsis/coreference signals
        (or ultra-short subject-less queries) need history to be standalone.
        Complete questions pass through untouched — rewriting distorts them.
        """
        indicators = ["呢", "那", "它", "这个", "那个", "也", "还", "他", "她"]
        if any(w in query for w in indicators):
            return True
        stripped = query.strip("？? 。．！! ")
        if len(stripped) <= 4:  # "什么时候？" "多少钱？" "为什么？"
            return True
        return False

    @staticmethod
    def _needs_hyde(query: str) -> bool:
        """Check if a query could benefit from HyDE expansion.
        Only for genuinely short/ambiguous queries, not complete questions.
        """
        # Remove common complete-question markers
        stripped = query.strip("？? ")
        if len(stripped) <= 8:
            return True  # very short: "公司高管有谁？"
        # Short queries with vague question words (no specific subject detail)
        if len(stripped) <= 15 and any(w in stripped for w in ["谁", "哪些", "是什么", "怎么办", "怎么样"]):
            return True
        return False
