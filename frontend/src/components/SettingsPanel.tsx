import { useState } from 'react';
import { useSettings, VENDOR_PRESETS } from '@/hooks/settings';

// ------------------------------------------------------------------
// Settings modal — optional LLM overrides (API key / vendor / base URL / model).
// Centered popup, no routing; click the backdrop to close. Empty fields fall
// back to the backend .env defaults.
// ------------------------------------------------------------------
export default function SettingsPanel() {
  const [open, setOpen] = useState(false);
  const s = useSettings();
  const preset = VENDOR_PRESETS.find((p) => p.key === s.vendor);

  return (
    <>
      <button
        onClick={() => setOpen(true)}
        className="btn-ghost text-xs flex items-center gap-1"
      >
        设置
      </button>

      {open && (
        <div className="fixed inset-0 z-40 flex items-center justify-center" onClick={() => setOpen(false)}>
          {/* Backdrop — clicking outside closes */}
          <div className="absolute inset-0 bg-black/40 backdrop-blur-sm" />

          <div
            onClick={(e) => e.stopPropagation()}
            className="relative w-[400px] max-w-[92vw] bg-eclipse border border-twilight rounded-xl shadow-2xl p-5 space-y-3"
          >
            <div className="flex items-center justify-between">
              <h3 className="font-display text-sm text-mist">模型配置</h3>
              <span className="text-[10px] text-stone/50">保存后对之后的问题生效</span>
            </div>

            <div>
              <label className="block text-xs text-stone mb-1">厂商</label>
              <select
                value={s.vendor}
                onChange={(e) => s.loadPreset(e.target.value)}
                className="glow-input w-full text-sm bg-eclipse"
              >
                {VENDOR_PRESETS.map((p) => (
                  <option key={p.key} value={p.key}>
                    {p.label}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <label className="block text-xs text-stone mb-1">API Key</label>
              <input
                type="password"
                value={s.apiKey}
                onChange={(e) => s.setApiKey(e.target.value)}
                placeholder="留空则使用后端 .env 配置"
                className="glow-input w-full text-sm"
              />
            </div>

            <div>
              <label className="block text-xs text-stone mb-1">Base URL</label>
              <input
                value={s.baseUrl}
                onChange={(e) => s.setBaseUrl(e.target.value)}
                placeholder={preset?.baseUrl ?? 'https://api.deepseek.com/v1'}
                className="glow-input w-full text-sm"
              />
            </div>

            <div>
              <label className="block text-xs text-stone mb-1">模型</label>
              <input
                value={s.model}
                onChange={(e) => s.setModel(e.target.value)}
                placeholder={preset?.model ?? 'deepseek-v4-flash'}
                className="glow-input w-full text-sm"
              />
            </div>

            <div className="flex items-center gap-2 pt-1">
              <button onClick={() => setOpen(false)} className="btn-gold text-xs flex-1">
                完成
              </button>
              <button onClick={() => s.reset()} className="btn-ghost text-xs">
                恢复默认
              </button>
            </div>

            <p className="text-[10px] text-stone/40 leading-relaxed">
              状态栏的 Milvus / LLM 指示灯反映后端 .env 配置；此处配置仅对本页面生效。
            </p>
          </div>
        </div>
      )}
    </>
  );
}
