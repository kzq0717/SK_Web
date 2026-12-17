import { useState } from 'react';
import { Eraser, RotateCcw } from 'lucide-react';
import type { GrowthAlbum, PageSizeId } from '../../types/album';
import { PAGE_SIZE_CONFIGS, createDefaultAlbum, getPageSizeSpec } from '../../utils/albumLogic';

interface PageSettingsPanelProps {
  album: GrowthAlbum;
  defaultPhotoUrl: string;
  onChange: (updater: (prev: GrowthAlbum) => GrowthAlbum) => void;
  onNotify: (message: string) => void;
}

const PAGE_SIZE_OPTIONS: PageSizeId[] = ['A4', 'B5', 'B5_JIS'];

const SPEC_ROWS = [
  { item: '全文字体', rule: '仿宋（西文与中文均锁定 仿宋 / FangSong）' },
  { item: '第一页结构', rule: '个人生活照、自我介绍、家长寄语三部分' },
  { item: '自我介绍 / 家长寄语', rule: '四号仿宋，逐行带标准底部手写线' },
  { item: '日记起始页', rule: '从第 2 页起自动分页，默认一页顺排多篇日记' },
  { item: '日记题目', rule: '居中对齐，三号仿宋 (16pt)' },
  { item: '日记小题目', rule: '居中对齐，四号仿宋 (14pt)' },
  { item: '日记正文', rule: '小四号仿宋 (12pt)、1.5 倍行距、首行缩进 2 字符、两端对齐' },
];

export function PageSettingsPanel({
  album,
  defaultPhotoUrl,
  onChange,
  onNotify,
}: PageSettingsPanelProps) {
  const [confirmMode, setConfirmMode] = useState<'blank' | 'restore' | null>(null);
  const currentSpec = getPageSizeSpec(album.options.pageSize);

  return (
    <div>
      <section className="ga-section" aria-labelledby="ga-page-settings-head">
        <div>
          <h2 id="ga-page-settings-head" style={{ fontSize: '0.98rem', color: 'var(--neon)', margin: 0 }}>
            页面设置
          </h2>
          <p className="ga-help-text" style={{ marginTop: 4 }}>
            支持 A4 与 B5（ISO 标准 / JIS Word 常用）纸张，切换后实时预览、打印与导出 Word 同步生效。
          </p>
        </div>

        <div role="radiogroup" aria-label="选择纪念册纸张尺寸" className="ga-section">
          {PAGE_SIZE_OPTIONS.map((sizeId) => {
            const cfg = PAGE_SIZE_CONFIGS[sizeId];
            const selected = currentSpec.id === sizeId;
            return (
              <button
                key={sizeId}
                type="button"
                role="radio"
                aria-checked={selected}
                className={`ga-radio-card ${selected ? 'selected' : ''}`}
                onClick={() =>
                  onChange((prev) => ({
                    ...prev,
                    options: { ...prev.options, pageSize: sizeId },
                  }))
                }
              >
                <div>
                  <div style={{ fontSize: '0.88rem', fontWeight: 500 }}>{cfg.label}</div>
                  <div className="ga-section-hint" style={{ marginTop: 2 }}>{cfg.dimensionsMm}</div>
                </div>
                <span style={{ fontSize: '0.78rem', color: selected ? 'var(--neon)' : 'var(--text-dim)' }}>
                  {selected ? '当前使用' : '选择'}
                </span>
              </button>
            );
          })}
        </div>

        <label className="ga-toggle-card">
          <span>页脚居中显示「第 X 页」（仿宋）</span>
          <input
            type="checkbox"
            checked={album.options.showPageNumbers}
            onChange={(e) =>
              onChange((prev) => ({
                ...prev,
                options: { ...prev.options, showPageNumbers: e.target.checked },
              }))
            }
          />
        </label>

        <label className="ga-toggle-card">
          <span>每篇日记单独占一页（默认关闭，一页可放多篇）</span>
          <input
            type="checkbox"
            checked={album.options.pageBreakBetweenDiaries}
            onChange={(e) =>
              onChange((prev) => ({
                ...prev,
                options: { ...prev.options, pageBreakBetweenDiaries: e.target.checked },
              }))
            }
          />
        </label>
      </section>

      <hr className="ga-divider" />

      <section className="ga-section" aria-labelledby="ga-spec-head">
        <div className="ga-section-head">
          <h3 id="ga-spec-head">Word (.docx) 排版规范</h3>
          <span className="ga-section-hint">{currentSpec.shortLabel}</span>
        </div>

        <table className="ga-spec-table">
          <thead>
            <tr>
              <th style={{ width: '36%' }}>项目</th>
              <th>排版要求</th>
            </tr>
          </thead>
          <tbody>
            {SPEC_ROWS.map((row) => (
              <tr key={row.item}>
                <td style={{ fontWeight: 500 }}>{row.item}</td>
                <td style={{ color: 'var(--text-dim)', lineHeight: 1.5 }}>{row.rule}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <hr className="ga-divider" />

      <section className="ga-section" aria-labelledby="ga-template-head">
        <h3 id="ga-template-head" style={{ fontSize: '0.95rem', color: 'var(--neon)', margin: 0 }}>
          快捷模板操作
        </h3>

        {confirmMode === 'blank' ? (
          <div style={{ padding: '0.75rem', border: '1px solid var(--border)', borderRadius: 9 }}>
            <p className="ga-help-text" style={{ marginBottom: '0.6rem' }}>
              确认将「自我介绍」与「家长寄语」切换为 6 行空白手写线？（原有文字会保留，随时可切回）
            </p>
            <div className="ga-btn-group-wrap">
              <button
                type="button"
                className="ga-btn ga-btn-primary"
                onClick={() => {
                  onChange((prev) => ({
                    ...prev,
                    selfIntro: { ...prev.selfIntro, mode: 'blank', lineCount: 6 },
                    parentMessage: { ...prev.parentMessage, mode: 'blank', lineCount: 6 },
                  }));
                  setConfirmMode(null);
                  onNotify('已切换为空白手写线模板');
                }}
              >
                确认切换
              </button>
              <button
                type="button"
                className="ga-btn ga-btn-secondary"
                onClick={() => setConfirmMode(null)}
              >
                取消
              </button>
            </div>
          </div>
        ) : (
          <button
            type="button"
            className="ga-btn ga-btn-secondary"
            onClick={() => setConfirmMode('blank')}
          >
            <Eraser size={14} aria-hidden="true" />
            <span>一键设为「打印手写空白线」首页</span>
          </button>
        )}

        {confirmMode === 'restore' ? (
          <div style={{ padding: '0.75rem', border: '1px solid var(--border)', borderRadius: 9 }}>
            <p className="ga-help-text" style={{ marginBottom: '0.6rem' }}>
              确定恢复默认示例内容？当前尚未导出的修改将被重置。
            </p>
            <div className="ga-btn-group-wrap">
              <button
                type="button"
                className="ga-btn ga-btn-danger"
                onClick={() => {
                  onChange(() => createDefaultAlbum(defaultPhotoUrl));
                  setConfirmMode(null);
                  onNotify('已恢复完整示例成长纪念册');
                }}
              >
                确认恢复
              </button>
              <button
                type="button"
                className="ga-btn ga-btn-secondary"
                onClick={() => setConfirmMode(null)}
              >
                取消
              </button>
            </div>
          </div>
        ) : (
          <button
            type="button"
            className="ga-btn ga-btn-secondary"
            onClick={() => setConfirmMode('restore')}
          >
            <RotateCcw size={14} aria-hidden="true" />
            <span>恢复完整示例数据</span>
          </button>
        )}
      </section>
    </div>
  );
}
