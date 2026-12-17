import { useRef, useState, type ChangeEvent } from 'react';
import { Image as ImageIcon, ImagePlus, RotateCcw, Trash2 } from 'lucide-react';
import type { GrowthAlbum, HandwritingMode, PhotoSection, RuledSection } from '../../types/album';
import { countVisibleChars } from '../../utils/albumLogic';

interface PageOneEditorProps {
  album: GrowthAlbum;
  defaultPhotoUrl: string;
  onChange: (updater: (prev: GrowthAlbum) => GrowthAlbum) => void;
}

export function PageOneEditor({ album, defaultPhotoUrl, onChange }: PageOneEditorProps) {
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [uploadError, setUploadError] = useState('');
  const [photoLoadFailed, setPhotoLoadFailed] = useState(false);

  const handlePhotoUpload = (e: ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (!file) return;
    if (!file.type.startsWith('image/')) {
      setUploadError('请选择常见图片格式（JPG、PNG、WebP）');
      return;
    }
    if (file.size > 12 * 1024 * 1024) {
      setUploadError('图片大小请控制在 12MB 以内');
      return;
    }

    setUploadError('');
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result === 'string') {
        setPhotoLoadFailed(false);
        onChange((prev) => ({
          ...prev,
          photo: { ...prev.photo, imageUrl: reader.result as string },
        }));
      }
    };
    reader.onerror = () => setUploadError('读取图片失败，请重试');
    reader.readAsDataURL(file);
    e.target.value = '';
  };

  const updatePhoto = (patch: Partial<PhotoSection>) => {
    onChange((prev) => ({ ...prev, photo: { ...prev.photo, ...patch } }));
  };

  const updateRuledSection = (field: 'selfIntro' | 'parentMessage', patch: Partial<RuledSection>) => {
    onChange((prev) => ({ ...prev, [field]: { ...prev[field], ...patch } }));
  };

  const renderModeSwitch = (
    label: string,
    mode: HandwritingMode,
    onSelect: (nextMode: HandwritingMode) => void,
  ) => (
    <div role="group" aria-label={`${label}手写线模式`} className="ga-segmented">
      <button
        type="button"
        aria-pressed={mode === 'typed'}
        className={mode === 'typed' ? 'active' : ''}
        onClick={() => onSelect('typed')}
      >
        填入文字（带手写线）
      </button>
      <button
        type="button"
        aria-pressed={mode === 'blank'}
        className={mode === 'blank' ? 'active' : ''}
        onClick={() => onSelect('blank')}
      >
        留空手写线（打印手写）
      </button>
    </div>
  );

  return (
    <div>
      <section className="ga-section" aria-labelledby="ga-basic-head">
        <div className="ga-section-head">
          <h2 id="ga-basic-head">纪念册首页信息</h2>
          <span className="ga-section-hint">全文字体 · 仿宋</span>
        </div>

        <div className="ga-grid-2">
          <div className="ga-field">
            <label htmlFor="ga-album-title" className="ga-label">纪念册标题</label>
            <input
              id="ga-album-title"
              type="text"
              className="ga-input"
              value={album.albumTitle}
              onChange={(e) => onChange((prev) => ({ ...prev, albumTitle: e.target.value }))}
              placeholder="例如：成长纪念册"
            />
          </div>
          <div className="ga-field">
            <label htmlFor="ga-child-name" className="ga-label">孩子姓名</label>
            <input
              id="ga-child-name"
              type="text"
              className="ga-input"
              value={album.childName}
              onChange={(e) => onChange((prev) => ({ ...prev, childName: e.target.value }))}
              placeholder="例如：林知夏"
            />
          </div>
        </div>

        <div className="ga-field">
          <label htmlFor="ga-child-meta" className="ga-label">年级与学年（可选）</label>
          <input
            id="ga-child-meta"
            type="text"
            className="ga-input"
            value={album.childMeta}
            onChange={(e) => onChange((prev) => ({ ...prev, childMeta: e.target.value }))}
            placeholder="例如：二年级 · 8岁 · 2026学年"
          />
        </div>
      </section>

      <hr className="ga-divider" />

      <section className="ga-section" aria-labelledby="ga-photo-head">
        <div className="ga-section-head">
          <h2 id="ga-photo-head">一、个人生活照</h2>
          <span className="ga-section-hint">第一页 · 上部居中</span>
        </div>

        <div className="ga-photo-row">
          <div className="ga-photo-thumb">
            {album.photo.imageUrl && !photoLoadFailed ? (
              <img
                src={album.photo.imageUrl}
                alt={album.photo.caption || '孩子个人生活照'}
                onError={() => setPhotoLoadFailed(true)}
              />
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: 4 }}>
                <ImageIcon size={18} aria-hidden="true" />
                <span>留白贴照框</span>
              </div>
            )}
          </div>

          <div className="ga-photo-controls">
            <input
              ref={fileInputRef}
              type="file"
              accept="image/*"
              onChange={handlePhotoUpload}
              style={{ display: 'none' }}
              aria-label="上传个人生活照"
            />
            <div className="ga-btn-group-wrap">
              <button
                type="button"
                className="ga-btn ga-btn-secondary"
                onClick={() => fileInputRef.current?.click()}
              >
                <ImagePlus size={14} aria-hidden="true" />
                <span>上传生活照</span>
              </button>

              {defaultPhotoUrl && album.photo.imageUrl !== defaultPhotoUrl && (
                <button
                  type="button"
                  className="ga-btn ga-btn-secondary"
                  onClick={() => {
                    setPhotoLoadFailed(false);
                    updatePhoto({ imageUrl: defaultPhotoUrl });
                  }}
                >
                  <RotateCcw size={14} aria-hidden="true" />
                  <span>示例照</span>
                </button>
              )}

              {album.photo.imageUrl && (
                <button
                  type="button"
                  className="ga-btn ga-btn-danger"
                  onClick={() => updatePhoto({ imageUrl: '' })}
                >
                  <Trash2 size={14} aria-hidden="true" />
                  <span>留空贴照</span>
                </button>
              )}
            </div>
            <p className="ga-help-text">支持 JPG、PNG、WebP；留空后将保留虚线贴照框方便打印后粘贴照片。</p>
            {uploadError && <p role="alert" className="ga-error-text">{uploadError}</p>}
          </div>
        </div>

        <div className="ga-grid-2">
          <div className="ga-field">
            <label htmlFor="ga-photo-caption" className="ga-label">照片说明（可选）</label>
            <input
              id="ga-photo-caption"
              type="text"
              className="ga-input"
              value={album.photo.caption}
              onChange={(e) => updatePhoto({ caption: e.target.value })}
              placeholder="记录拍摄时间或场景"
            />
          </div>
          <div className="ga-field">
            <label htmlFor="ga-photo-aspect" className="ga-label">画幅比例</label>
            <select
              id="ga-photo-aspect"
              className="ga-select"
              value={album.photo.aspect}
              onChange={(e) => updatePhoto({ aspect: e.target.value as PhotoSection['aspect'] })}
            >
              <option value="4:3">4 : 3 经典横幅</option>
              <option value="3:2">3 : 2 胶片横幅</option>
              <option value="1:1">1 : 1 方形相框</option>
            </select>
          </div>
        </div>
      </section>

      <hr className="ga-divider" />

      <section className="ga-section" aria-labelledby="ga-intro-head">
        <div className="ga-section-head">
          <h2 id="ga-intro-head">二、自我介绍</h2>
          <span className="ga-section-hint">四号仿宋 · 14pt · 手写线</span>
        </div>

        {renderModeSwitch('自我介绍', album.selfIntro.mode, (mode) =>
          updateRuledSection('selfIntro', { mode }),
        )}

        <div className="ga-range-row">
          <label htmlFor="ga-intro-lines" className="ga-label">最少手写行数</label>
          <div className="ga-range-controls">
            <input
              id="ga-intro-lines"
              type="range"
              min={3}
              max={8}
              value={album.selfIntro.lineCount}
              onChange={(e) => updateRuledSection('selfIntro', { lineCount: Number(e.target.value) })}
            />
            <span className="ga-label">{album.selfIntro.lineCount} 行</span>
          </div>
        </div>

        {album.selfIntro.mode === 'typed' ? (
          <div className="ga-field">
            <div className="ga-field-row">
              <label htmlFor="ga-intro-text" className="ga-label">自我介绍内容</label>
              <span className="ga-section-hint">{countVisibleChars(album.selfIntro.text)} 字</span>
            </div>
            <textarea
              id="ga-intro-text"
              rows={4}
              className="ga-textarea"
              value={album.selfIntro.text}
              onChange={(e) => updateRuledSection('selfIntro', { text: e.target.value })}
              placeholder="写下孩子的姓名、兴趣爱好与新学年心愿..."
            />
          </div>
        ) : (
          <p className="ga-help-text">
            当前为空白手写线模式：导出 Word 将在「自我介绍」下方生成 {album.selfIntro.lineCount} 条四号行距标准下划线。
          </p>
        )}
      </section>

      <hr className="ga-divider" />

      <section className="ga-section" aria-labelledby="ga-parent-head">
        <div className="ga-section-head">
          <h2 id="ga-parent-head">三、家长寄语</h2>
          <span className="ga-section-hint">四号仿宋 · 14pt · 手写线</span>
        </div>

        {renderModeSwitch('家长寄语', album.parentMessage.mode, (mode) =>
          updateRuledSection('parentMessage', { mode }),
        )}

        <div className="ga-range-row">
          <label htmlFor="ga-parent-lines" className="ga-label">最少手写行数</label>
          <div className="ga-range-controls">
            <input
              id="ga-parent-lines"
              type="range"
              min={3}
              max={8}
              value={album.parentMessage.lineCount}
              onChange={(e) => updateRuledSection('parentMessage', { lineCount: Number(e.target.value) })}
            />
            <span className="ga-label">{album.parentMessage.lineCount} 行</span>
          </div>
        </div>

        {album.parentMessage.mode === 'typed' ? (
          <div className="ga-field">
            <div className="ga-field-row">
              <label htmlFor="ga-parent-text" className="ga-label">寄语正文</label>
              <span className="ga-section-hint">{countVisibleChars(album.parentMessage.text)} 字</span>
            </div>
            <textarea
              id="ga-parent-text"
              rows={4}
              className="ga-textarea"
              value={album.parentMessage.text}
              onChange={(e) => updateRuledSection('parentMessage', { text: e.target.value })}
              placeholder="写下爸爸妈妈对孩子的祝福与期许..."
            />
          </div>
        ) : (
          <p className="ga-help-text">
            当前为空白手写线模式：导出 Word 将在「家长寄语」下方生成 {album.parentMessage.lineCount} 条四号行距标准下划线。
          </p>
        )}

        <div className="ga-field">
          <label htmlFor="ga-parent-sign" className="ga-label">家长落款（可选，右对齐四号仿宋）</label>
          <input
            id="ga-parent-sign"
            type="text"
            className="ga-input"
            value={album.parentMessage.signature ?? ''}
            onChange={(e) => updateRuledSection('parentMessage', { signature: e.target.value })}
            placeholder="例如：爱你的爸爸、妈妈  2026年秋"
          />
        </div>
      </section>
    </div>
  );
}
