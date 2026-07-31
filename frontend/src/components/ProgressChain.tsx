import { useState } from 'react';

export interface ProgressStep {
  stage: string;
  status: 'running' | 'done' | 'item_running' | 'item_done' | 'skipped';
  message: string;
  current?: number;
  total?: number;
  found?: number;
  sub_questions?: string[];
}

const STAGE_LABELS: Record<string, string> = {
  decompose: '分析问题',
  retrieval: '检索知识库',
  rerank: '智能排序',
  generate: '生成回答',
};

export default function ProgressChain({ steps }: { steps: ProgressStep[] }) {
  const [collapsed, setCollapsed] = useState(false);

  if (steps.length === 0) return null;

  const lastStep = steps[steps.length - 1];
  const isComplete = lastStep.stage === 'generate' && lastStep.status === 'done';

  const retrievalItems = steps.filter((s) => s.status === 'item_running' || s.status === 'item_done');
  const mainSteps = steps.filter((s) => !['item_running', 'item_done'].includes(s.status));
  const subQuestions = steps.find((s) => s.sub_questions)?.sub_questions;

  return (
    <div className="my-2">
      {/* Header: label + toggle */}
      <div className="flex items-center gap-2 text-[11px] text-stone/50 mb-1">
        <span className="text-stone/50">
          {isComplete ? '处理完成' : '处理中'}
          {subQuestions && ` · ${subQuestions.length} 个子问题`}
          {!isComplete && <span className="animate-pulse ml-1">...</span>}
        </span>
        <button
          onClick={() => setCollapsed(!collapsed)}
          className="text-stone/40 hover:text-stone/70 transition-colors"
        >
          {collapsed ? '展开' : '收起'}
        </button>
      </div>

      {!collapsed && (
        <div className="bg-twilight/20 rounded-lg px-3 py-2 space-y-0 border border-twilight/30">
          {mainSteps.map((step, i) => {
            const isRetrieval = step.stage === 'retrieval';
            // Find retrieval items that belong to this retrieval step
            // (items between this retrieval "running" and the next stage)
            const stepRetrievalItems = isRetrieval && step.status === 'done' ? retrievalItems : [];

            return (
              <div key={i}>
                <div className="flex items-center gap-2 py-0.5">
                  <span className="shrink-0 w-1" />
                  <span className="text-[11px] text-stone/70">
                    {STAGE_LABELS[step.stage] || step.stage}
                  </span>
                  <span className="text-[10px] text-stone/40 truncate">
                    {step.message}
                  </span>
                  {step.current && step.total && step.status !== 'done' && (
                    <span className="text-[10px] text-stone/50 font-mono ml-auto shrink-0">
                      {step.current}/{step.total}
                    </span>
                  )}
                </div>

                {/* Sub-items indented under retrieval */}
                {isRetrieval && stepRetrievalItems.length > 0 && (
                  <div className="ml-3 border-l border-twilight/40 pl-3 space-y-0">
                    {stepRetrievalItems.map((item, j) => (
                      <div key={j} className="flex items-center gap-1.5 text-[10px] py-0.5">
                        <span className="text-stone/50 truncate flex-1">{item.message}</span>
                        {item.found !== undefined && (
                          <span className="text-stone/40 font-mono shrink-0">{item.found}条</span>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
