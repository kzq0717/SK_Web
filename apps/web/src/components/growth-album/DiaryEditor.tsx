import { ArrowDown, ArrowUp, Plus, Trash2 } from 'lucide-react';
import type { DiaryEntry, GrowthAlbum } from '../../types/album';
import {
  countVisibleChars,
  createEmptyDiary,
  moveDiary,
  splitParagraphs,
  validateDiary,
} from '../../utils/albumLogic';

interface DiaryEditorProps {
  album: GrowthAlbum;
  selectedDiaryId: string | null;
  onSelectDiary: (id: string | null) => void;
  onChange: (updater: (prev: GrowthAlbum) => GrowthAlbum) => void;
}

export function DiaryEditor({
  album,
  selectedDiaryId,
  onSelectDiary,
  onChange,
}: DiaryEditorProps) {
  const activeDiary =
    album.diaries.find((d) => d.id === selectedDiaryId) ?? album.diaries[0] ?? null;

  const handleAddDiary = () => {
    const newDiary = createEmptyDiary(album.diaries.length + 1);
    onChange((prev) => ({ ...prev, diaries: [...prev.diaries, newDiary] }));
    onSelectDiary(newDiary.id);
  };

  const handleDeleteDiary = (id: string) => {
    const remaining = album.diaries.filter((d) => d.id !== id);
    onChange((prev) => ({ ...prev, diaries: remaining }));
    if (selectedDiaryId === id) {
      onSelectDiary(remaining[0]?.id ?? null);
    }
  };

  const handleMoveDiary = (index: number, direction: 'up' | 'down') => {
    onChange((prev) => ({
      ...prev,
      diaries: moveDiary(prev.diaries, index, direction),
    }));
  };

  const updateActiveDiary = (patch: Partial<DiaryEntry>) => {
    if (!activeDiary) return;
    onChange((prev) => ({
      ...prev,
      diaries: prev.diaries.map((d) => (d.id === activeDiary.id ? { ...d, ...patch } : d)),
    }));
  };

  const validation = activeDiary ? validateDiary(activeDiary) : null;
  const paragraphs = activeDiary ? splitParagraphs(activeDiary.body) : [];

  return (
    <div>
      <section className="ga-section" aria-labelledby="ga-diary-list-head">
        <div className="ga-field-row">
          <div>
            <h2 id="ga-diary-list-head" style={{ fontSize: '0.98rem', color: 'var(--neon)', margin: 0 }}>
              成长日记目录
            </h2>
            <p className="ga-section-hint" style={{ marginTop: 3 }}>
              {album.options.pageBreakBetweenDiaries
                ? '每篇独立成页'
                : '从第 2 页起一页多篇顺排'}
              {' · '}共 {album.diaries.length} 篇
            </p>
          </div>
          <button type="button" className="ga-btn ga-btn-primary" onClick={handleAddDiary}>
            <Plus size={14} aria-hidden="true" />
            <span>新增日记</span>
          </button>
        </div>

        <label className="ga-toggle-card">
          <span>每篇日记单独占一页（关闭时自动一页顺排多篇）</span>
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

        {album.diaries.length === 0 ? (
          <div style={{ padding: '1.5rem', textAlign: 'center', border: '1px dashed var(--border)', borderRadius: 9 }}>
            <p className="ga-help-text" style={{ marginBottom: '0.75rem' }}>还没有添加成长日记</p>
            <button type="button" className="ga-btn ga-btn-secondary" onClick={handleAddDiary}>
              <Plus size={14} aria-hidden="true" />
              <span>写下第一篇日记</span>
            </button>
          </div>
        ) : (
          <ul className="ga-diary-list">
            {album.diaries.map((diary, index) => {
              const isSelected = activeDiary?.id === diary.id;
              const displayTitle = diary.title.trim() || '未命名日记';
              return (
                <li
                  key={diary.id}
                  className={`ga-diary-item ${isSelected ? 'selected' : ''}`}
                >
                  <button
                    type="button"
                    className="ga-diary-select-btn"
                    onClick={() => onSelectDiary(diary.id)}
                  >
                    <div className="ga-diary-item-title">
                      {String(index + 1).padStart(2, '0')}. {displayTitle}
                    </div>
                    <div className="ga-diary-item-sub">
                      {diary.subtitle.trim() || '未填写小题目'}
                    </div>
                  </button>

                  <div className="ga-icon-actions">
                    <button
                      type="button"
                      className="ga-icon-btn"
                      onClick={() => handleMoveDiary(index, 'up')}
                      disabled={index === 0}
                      aria-label={`上移日记：${displayTitle}`}
                    >
                      <ArrowUp size={14} aria-hidden="true" />
                    </button>
                    <button
                      type="button"
                      className="ga-icon-btn"
                      onClick={() => handleMoveDiary(index, 'down')}
                      disabled={index === album.diaries.length - 1}
                      aria-label={`下移日记：${displayTitle}`}
                    >
                      <ArrowDown size={14} aria-hidden="true" />
                    </button>
                    <button
                      type="button"
                      className="ga-icon-btn danger"
                      onClick={() => handleDeleteDiary(diary.id)}
                      aria-label={`删除日记：${displayTitle}`}
                    >
                      <Trash2 size={14} aria-hidden="true" />
                    </button>
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </section>

      {activeDiary && (
        <>
          <hr className="ga-divider" />
          <section className="ga-section" aria-labelledby="ga-active-diary-head">
            <div className="ga-section-head">
              <h3 id="ga-active-diary-head">编辑当前日记</h3>
              <span className="ga-section-hint">
                {paragraphs.length} 段 · {countVisibleChars(activeDiary.body)} 字
              </span>
            </div>

            <div className="ga-field">
              <div className="ga-field-row">
                <label htmlFor="ga-diary-title" className="ga-label">日记题目</label>
                <span className="ga-section-hint">居中 · 三号仿宋 (16pt)</span>
              </div>
              <input
                id="ga-diary-title"
                type="text"
                className={`ga-input ${validation?.errors.title ? 'invalid' : ''}`}
                value={activeDiary.title}
                onChange={(e) => updateActiveDiary({ title: e.target.value })}
                placeholder="例如：第一次学会骑两轮自行车"
              />
              {validation?.errors.title && (
                <p role="alert" className="ga-error-text">{validation.errors.title}</p>
              )}
            </div>

            <div className="ga-field">
              <div className="ga-field-row">
                <label htmlFor="ga-diary-sub" className="ga-label">小题目（日期 / 天气 / 副标题）</label>
                <span className="ga-section-hint">居中 · 四号仿宋 (14pt)</span>
              </div>
              <input
                id="ga-diary-sub"
                type="text"
                className="ga-input"
                value={activeDiary.subtitle}
                onChange={(e) => updateActiveDiary({ subtitle: e.target.value })}
                placeholder="例如：2026年4月18日  星期六  晴"
              />
            </div>

            <div className="ga-field">
              <div className="ga-field-row">
                <label htmlFor="ga-diary-body" className="ga-label">日记正文（回车分段，自动首行缩进 2 字符）</label>
                <span className="ga-section-hint">小四 · 1.5倍行距</span>
              </div>
              <textarea
                id="ga-diary-body"
                rows={10}
                className={`ga-textarea ${validation?.errors.body ? 'invalid' : ''}`}
                value={activeDiary.body}
                onChange={(e) => updateActiveDiary({ body: e.target.value })}
                placeholder="在这里输入日记正文，按回车键自动开启新的缩进段落..."
              />
              {validation?.errors.body && (
                <p role="alert" className="ga-error-text">{validation.errors.body}</p>
              )}
              <p className="ga-help-text">
                排版规则：小四号仿宋（12pt）、1.5 倍行距、每段首行缩进 2 个汉字字符、两端对齐。
              </p>
            </div>
          </section>
        </>
      )}
    </div>
  );
}
