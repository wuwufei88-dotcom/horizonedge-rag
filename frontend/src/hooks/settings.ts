import { create } from 'zustand';
import { persist } from 'zustand/middleware';

// ------------------------------------------------------------------
// LLM settings (optional, persisted separately from chat history)
// ------------------------------------------------------------------
export interface LlmSettings {
  vendor: string;
  apiKey: string;
  baseUrl: string;
  model: string;
}

export interface VendorPreset {
  key: string;
  label: string;
  baseUrl: string;
  model: string;
}

export const VENDOR_PRESETS: VendorPreset[] = [
  { key: 'deepseek', label: 'DeepSeek', baseUrl: 'https://api.deepseek.com/v1', model: 'deepseek-v4-flash' },
  { key: 'openai', label: 'OpenAI', baseUrl: 'https://api.openai.com/v1', model: 'gpt-4o-mini' },
  { key: 'moonshot', label: 'Moonshot (Kimi)', baseUrl: 'https://api.moonshot.cn/v1', model: 'moonshot-v1-8k' },
  { key: 'qwen', label: '通义千问 (DashScope)', baseUrl: 'https://dashscope.aliyuncs.com/compatible-mode/v1', model: 'qwen-plus' },
  { key: 'ollama', label: 'Ollama (本地)', baseUrl: 'http://localhost:11434/v1', model: 'qwen2.5:7b' },
];

interface SettingsState extends LlmSettings {
  setVendor: (v: string) => void;
  setApiKey: (k: string) => void;
  setBaseUrl: (b: string) => void;
  setModel: (m: string) => void;
  loadPreset: (key: string) => void;
  reset: () => void;
}

export const useSettings = create<SettingsState>()(
  persist(
    (set) => ({
      vendor: 'deepseek',
      apiKey: '',
      baseUrl: '',
      model: '',
      setVendor: (v) => set({ vendor: v }),
      setApiKey: (k) => set({ apiKey: k }),
      setBaseUrl: (b) => set({ baseUrl: b }),
      setModel: (m) => set({ model: m }),
      loadPreset: (key) => {
        const p = VENDOR_PRESETS.find((x) => x.key === key);
        if (p) set({ vendor: key, baseUrl: p.baseUrl, model: p.model });
      },
      reset: () => set({ vendor: 'deepseek', apiKey: '', baseUrl: '', model: '' }),
    }),
    { name: 'horizonedge-llm-settings', version: 1 },
  ),
);

/** Effective per-request config — only non-empty fields override the backend .env. */
export function effectiveLlmConfig(s: LlmSettings): { api_key?: string; base_url?: string; model?: string } {
  const cfg: { api_key?: string; base_url?: string; model?: string } = {};
  if (s.apiKey.trim()) cfg.api_key = s.apiKey.trim();
  if (s.baseUrl.trim()) cfg.base_url = s.baseUrl.trim();
  if (s.model.trim()) cfg.model = s.model.trim();
  return cfg;
}
