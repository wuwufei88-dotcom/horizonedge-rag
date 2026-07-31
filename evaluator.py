import json
from pathlib import Path
from typing import List, Dict, Optional
from dataclasses import dataclass, field

from config import settings
from pipeline import RAGPipeline

try:
    from ragas.testset import TestsetGenerator
    from ragas.llms import LangchainLLMWrapper
    from ragas import evaluate
    from ragas.metrics import (
        faithfulness,
        context_recall,
        context_precision,
        answer_relevancy,
    )
    from ragas.dataset_schema import SingleTurnSample
    _RAGAS_AVAILABLE = True
except ImportError:
    _RAGAS_AVAILABLE = False

try:
    from langchain_openai import ChatOpenAI
    _LANGCHAIN_OPENAI_AVAILABLE = True
except ImportError:
    _LANGCHAIN_OPENAI_AVAILABLE = False


@dataclass
class EvalQA:
    question: str
    ground_truth: str
    answer: str = ""
    contexts: List[str] = field(default_factory=list)


class RagasEvaluator:
    def __init__(self, pipeline: RAGPipeline, output_dir: Optional[str] = None):
        self.pipeline = pipeline
        self.output_dir = Path(output_dir or "evaluation")
        self.output_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def _check_ragas():
        if not _RAGAS_AVAILABLE:
            raise ImportError(
                "ragas is required for evaluation. Install it with: pip install ragas"
            )
        if not _LANGCHAIN_OPENAI_AVAILABLE:
            raise ImportError(
                "langchain-openai is required for evaluation. "
                "Install it with: pip install langchain-openai"
            )

    def generate_qa_pairs(self, sample_texts: List[str], n: int = 50) -> List[EvalQA]:
        self._check_ragas()

        llm = self._make_eval_llm(temperature=0.3)
        generator = TestsetGenerator(llm=llm)

        docs = [{"page_content": t} for t in sample_texts if len(t) > 100]
        if len(docs) > n * 3:
            docs = docs[: n * 3]

        print(f"基于 {len(docs)} 个文本片段生成 {n} 个问答对...")
        dataset = generator.generate_with_langchain_docs(docs, testset_size=n)

        qa_pairs = []
        for row in dataset.to_pandas().itertuples():
            qa_pairs.append(EvalQA(
                question=row.question,
                ground_truth=row.ground_truth,
            ))

        with open(self.output_dir / "qa_pairs.json", "w", encoding="utf-8") as f:
            json.dump(
                [{"question": q.question, "ground_truth": q.ground_truth} for q in qa_pairs],
                f, ensure_ascii=False, indent=2,
            )

        print(f"已生成 {len(qa_pairs)} 个问答对 → {self.output_dir / 'qa_pairs.json'}")
        return qa_pairs

    def load_qa_pairs(self, filepath: str) -> List[EvalQA]:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
        return [EvalQA(question=d["question"], ground_truth=d["ground_truth"]) for d in data]

    def run_evaluation(self, qa_pairs: List[EvalQA]) -> Dict[str, float]:
        self._check_ragas()

        samples = []
        print(f"运行评估 ({len(qa_pairs)} 个问题)...")

        for i, qa in enumerate(qa_pairs):
            result = self.pipeline.query(qa.question)
            qa.answer = result["answer"]
            qa.contexts = [ctx["text"] for ctx in result["contexts"]]

            samples.append(SingleTurnSample(
                user_input=qa.question,
                response=qa.answer,
                retrieved_contexts=qa.contexts,
                reference=qa.ground_truth,
            ))

            if (i + 1) % 10 == 0:
                print(f"  进度: {i + 1}/{len(qa_pairs)}")

        metrics = [faithfulness, context_recall, context_precision, answer_relevancy]
        result = evaluate(
            dataset=samples,
            metrics=metrics,
            llm=self._make_eval_llm(temperature=0.0),
        )

        scores = {name: float(val) for name, val in result.items()}
        self._print_report(scores)
        return scores

    def save_results(self, qa_pairs: List[EvalQA], scores: Dict[str, float],
                     run_name: str = "default") -> None:
        output = {
            "run_name": run_name,
            "scores": scores,
            "details": [
                {
                    "question": q.question,
                    "ground_truth": q.ground_truth,
                    "answer": q.answer,
                    "contexts": q.contexts,
                }
                for q in qa_pairs
            ],
        }
        path = self.output_dir / f"eval_{run_name}.json"
        with open(path, "w", encoding="utf-8") as f:
            json.dump(output, f, ensure_ascii=False, indent=2)
        print(f"评估结果已保存 → {path}")

    def _print_report(self, scores: Dict[str, float]) -> None:
        print(f"\n{'=' * 50}")
        print("Ragas 评估报告")
        print("=" * 50)
        labels = {
            "faithfulness": "忠实度 (Faithfulness)",
            "context_recall": "上下文召回 (Context Recall)",
            "context_precision": "上下文精确度 (Context Precision)",
            "answer_relevancy": "答案相关性 (Answer Relevancy)",
        }
        for key, val in scores.items():
            label = labels.get(key, key)
            bar = "█" * int(val * 20) + "░" * (20 - int(val * 20))
            print(f"  {label:<20}  {bar}  {val:.3f}")
        avg = sum(scores.values()) / len(scores) if scores else 0
        print(f"  {'平均':<20}  {'─' * 20}  {avg:.3f}")
        print("=" * 50)

    def _make_eval_llm(self, temperature: float = 0.0):
        """Build a LangchainLLMWrapper for Ragas evaluation."""
        self._check_ragas()
        llm = ChatOpenAI(
            model=settings.llm_model,
            openai_api_key=settings.llm_api_key,
            openai_api_base=settings.llm_base_url,
            temperature=temperature,
        )
        return LangchainLLMWrapper(llm)


if __name__ == "__main__":
    import sys
    pipeline = RAGPipeline()

    if len(sys.argv) > 1 and sys.argv[1] == "--generate":
        print("收集文档片段用于生成评估集...")
        docs, _ = pipeline.loader.load_all()
        texts = [doc.content[:2000] for doc in docs if len(doc.content) > 200]
        evaluator = RagasEvaluator(pipeline)
        qa_pairs = evaluator.generate_qa_pairs(texts, n=settings.eval_sample_size)
        print(f"已生成 {len(qa_pairs)} 个问答对")
    elif len(sys.argv) > 1 and sys.argv[1] == "--evaluate":
        qa_file = sys.argv[2] if len(sys.argv) > 2 else "evaluation/qa_pairs.json"
        evaluator = RagasEvaluator(pipeline)
        qa_pairs = evaluator.load_qa_pairs(qa_file)
        scores = evaluator.run_evaluation(qa_pairs)
        evaluator.save_results(qa_pairs, scores)
    else:
        print("用法: python evaluator.py --generate | --evaluate [qa_pairs.json]")

    pipeline.close()
