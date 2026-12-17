import { useEffect, useState } from 'react';
import { Download, Loader2 } from 'lucide-react';
import defaultPhotoUrl from '../assets/child_lifestyle_photo.jpg';
import type { ActiveTab, GrowthAlbum } from '../types/album';
import { loadAlbumFromStorage, saveAlbumToStorage } from '../utils/albumLogic';
import { exportAlbumToDocx } from '../utils/docxGenerator';
import { PageOneEditor } from '../components/growth-album/PageOneEditor';
import { DiaryEditor } from '../components/growth-album/DiaryEditor';
import { PageSettingsPanel } from '../components/growth-album/PageSettingsPanel';
import { PaperPreviewCanvas } from '../components/growth-album/PaperPreviewCanvas';
import './GrowthAlbumPage.css';

interface ToastState {
  type: 'success' | 'error';
  message: string;
}

export default function GrowthAlbumPage() {
  const [album, setAlbum] = useState<GrowthAlbum>(() => loadAlbumFromStorage(defaultPhotoUrl));
  const [activeTab, setActiveTab] = useState<ActiveTab>('page1');
  const [selectedDiaryId, setSelectedDiaryId] = useState<string | null>(
    () => loadAlbumFromStorage(defaultPhotoUrl).diaries[0]?.id ?? null,
  );
  const [mobilePane, setMobilePane] = useState<'editor' | 'preview'>('editor');
  const [isExporting, setIsExporting] = useState(false);
  const [toast, setToast] = useState<ToastState | null>(null);

  useEffect(() => {
    saveAlbumToStorage(album);
  }, [album]);

  useEffect(() => {
    if (!toast) return;
    const timer = window.setTimeout(() => setToast(null), 4500);
    return () => window.clearTimeout(timer);
  }, [toast]);

  const handleExportWord = async () => {
    setIsExporting(true);
    setToast(null);
    try {
      const fileName = await exportAlbumToDocx(album);
      setToast({ type: 'success', message: `已导出 Word 文档：${fileName}` });
    } catch {
      setToast({ type: 'error', message: '生成 Word 文档失败，请检查照片格式后重试。' });
    } finally {
      setIsExporting(false);
    }
  };

  return (
    <div className="ga-page">
      <div className="ga-topbar ga-no-print">
        <div className="ga-topbar-title">
          <h1>成长纪念册 · Word 排版工坊</h1>
          <div className="ga-topbar-sub">
            全文仿宋 · 首页生活照与四号手写线 · 第2页起一页多篇日记 · 支持 A4 / B5
          </div>
        </div>

        <div className="ga-tabs" role="tablist" aria-label="纪念册编辑模块">
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'page1'}
            className={`ga-tab-btn ${activeTab === 'page1' ? 'active' : ''}`}
            onClick={() => setActiveTab('page1')}
          >
            第一页 · 首页
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'diaries'}
            className={`ga-tab-btn ${activeTab === 'diaries' ? 'active' : ''}`}
            onClick={() => setActiveTab('diaries')}
          >
            成长日记
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === 'spec'}
            className={`ga-tab-btn ${activeTab === 'spec' ? 'active' : ''}`}
            onClick={() => setActiveTab('spec')}
          >
            页面设置
          </button>
        </div>

        <div className="ga-actions">
          <button
            type="button"
            className="ga-btn ga-btn-primary"
            onClick={handleExportWord}
            disabled={isExporting}
          >
            {isExporting ? (
              <Loader2 size={15} className="spin" aria-hidden="true" />
            ) : (
              <Download size={15} aria-hidden="true" />
            )}
            <span>{isExporting ? '正在生成...' : '导出 Word (.docx)'}</span>
          </button>
        </div>
      </div>

      <div className="ga-mobile-switch ga-no-print" role="group" aria-label="移动端视图切换">
        <button
          type="button"
          className={mobilePane === 'editor' ? 'active' : ''}
          onClick={() => setMobilePane('editor')}
        >
          编辑内容
        </button>
        <button
          type="button"
          className={mobilePane === 'preview' ? 'active' : ''}
          onClick={() => setMobilePane('preview')}
        >
          实时预览
        </button>
      </div>

      {toast && (
        <div
          role="status"
          aria-live="polite"
          className={`ga-toast ga-no-print ${toast.type === 'error' ? 'error' : ''}`}
        >
          {toast.message}
        </div>
      )}

      <div className="ga-workspace">
        <aside
          aria-label="纪念册内容编辑区"
          className={`ga-editor-panel ga-no-print ${mobilePane === 'preview' ? 'ga-hidden-mobile' : ''}`}
        >
          {activeTab === 'page1' && (
            <PageOneEditor
              album={album}
              defaultPhotoUrl={defaultPhotoUrl}
              onChange={setAlbum}
            />
          )}
          {activeTab === 'diaries' && (
            <DiaryEditor
              album={album}
              selectedDiaryId={selectedDiaryId}
              onSelectDiary={setSelectedDiaryId}
              onChange={setAlbum}
            />
          )}
          {activeTab === 'spec' && (
            <PageSettingsPanel
              album={album}
              defaultPhotoUrl={defaultPhotoUrl}
              onChange={setAlbum}
              onNotify={(msg) => setToast({ type: 'success', message: msg })}
            />
          )}
        </aside>

        <section
          aria-label="文档实时预览区"
          className={mobilePane === 'editor' ? 'ga-hidden-mobile' : ''}
        >
          <PaperPreviewCanvas
            album={album}
            onSelectDiaryFromPreview={(diaryId) => {
              setSelectedDiaryId(diaryId);
              setActiveTab('diaries');
            }}
            onChangePageSize={(pageSize) =>
              setAlbum((prev) => ({
                ...prev,
                options: { ...prev.options, pageSize },
              }))
            }
          />
        </section>
      </div>
    </div>
  );
}
