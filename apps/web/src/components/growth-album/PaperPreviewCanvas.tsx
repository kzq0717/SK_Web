import { useEffect, useRef, useState, type CSSProperties } from 'react';
import { Image as ImageIcon, Printer } from 'lucide-react';
import type { DiaryEntry, GrowthAlbum, PageSizeId } from '../../types/album';
import {
  PAGE_SIZE_CONFIGS,
  getPageSizeSpec,
  paginateDiariesForPageSize,
  splitParagraphs,
  splitTextIntoRuledLines,
} from '../../utils/albumLogic';

interface PaperPreviewCanvasProps {
  album: GrowthAlbum;
  onSelectDiaryFromPreview: (diaryId: string) => void;
  onChangePageSize: (pageSize: PageSizeId) => void;
}

type ZoomLevel = 0.75 | 0.9 | 1;
const PAGE_SIZE_ORDER: PageSizeId[] = ['A4', 'B5', 'B5_JIS'];

export function PaperPreviewCanvas({
  album,
  onSelectDiaryFromPreview,
  onChangePageSize,
}: PaperPreviewCanvasProps) {
  const containerRef = useRef<HTMLDivElement>(null);
  const [zoom, setZoom] = useState<ZoomLevel>(0.9);
  const [containerWidth, setContainerWidth] = useState(820);
  const [photoError, setPhotoError] = useState(false);

  const pageSpec = getPageSizeSpec(album.options.pageSize);
  const isCompactB5 = pageSpec.id !== 'A4';

  useEffect(() => {
    setPhotoError(false);
  }, [album.photo.imageUrl]);

  useEffect(() => {
    const el = containerRef.current;
    if (!el || typeof ResizeObserver === 'undefined') return;
    const updateWidth = () => setContainerWidth(el.clientWidth);
    updateWidth();
    const observer = new ResizeObserver(updateWidth);
    observer.observe(el);
    return () => observer.disconnect();
  }, []);

  const availableWidth = Math.max(280, containerWidth - 32);
  const fitScale = Math.min(1, availableWidth / pageSpec.previewWidthPx);
  const effectiveScale = Math.min(zoom, fitScale);

  const selfIntroLines = splitTextIntoRuledLines(
    album.selfIntro.text,
    pageSpec.ruledLineMaxUnits,
    album.selfIntro.lineCount,
    album.selfIntro.mode,
  );
  const parentMessageLines = splitTextIntoRuledLines(
    album.parentMessage.text,
    pageSpec.ruledLineMaxUnits,
    album.parentMessage.lineCount,
    album.parentMessage.mode,
  );

  const diaryPages: DiaryEntry[][] = paginateDiariesForPageSize(
    album.diaries,
    album.options.pageBreakBetweenDiaries,
    pageSpec.id,
  );

  const totalPages = 1 + diaryPages.length;
  const photoDims = pageSpec.previewPhotoSizes[album.photo.aspect];

  const sheetCssVars = {
    '--paper-width': `${pageSpec.previewWidthPx}px`,
    '--paper-min-height': `${pageSpec.previewHeightPx}px`,
    '--paper-padding': pageSpec.previewPaddingCss,
    '--ruled-line-height': pageSpec.ruledLineHeightCss,
    '--print-width': pageSpec.printCssWidth,
    '--print-min-height': pageSpec.printCssMinHeight,
    '--print-padding': pageSpec.printCssPadding,
  } as CSSProperties;

  const scrollToPage = (pageNum: number) => {
    document.getElementById(`ga-page-${pageNum}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
  };

  return (
    <div ref={containerRef} className="ga-preview-panel">
      <style>{`@media print { @page { size: ${pageSpec.printCssSize}; margin: 0; } }`}</style>

      <div className="ga-preview-toolbar ga-no-print">
        <div className="ga-preview-meta">
          <span>{pageSpec.shortLabel} 实时预览</span>
          <span>·</span>
          <span>共 {totalPages} 页</span>
          <span>·</span>
          <span>{pageSpec.dimensionsMm}</span>
        </div>

        <div className="ga-preview-tools">
          <div role="group" aria-label="页面纸张尺寸" className="ga-pill-switch">
            {PAGE_SIZE_ORDER.map((sizeId) => {
              const cfg = PAGE_SIZE_CONFIGS[sizeId];
              const isActive = pageSpec.id === sizeId;
              return (
                <button
                  key={sizeId}
                  type="button"
                  aria-pressed={isActive}
                  className={isActive ? 'active' : ''}
                  onClick={() => onChangePageSize(sizeId)}
                  title={`${cfg.label}（${cfg.dimensionsMm}）`}
                >
                  {cfg.shortLabel}
                </button>
              );
            })}
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: 2 }}>
            {Array.from({ length: totalPages }, (_, idx) => {
              const p = idx + 1;
              return (
                <button
                  key={p}
                  type="button"
                  className="ga-jump-btn"
                  onClick={() => scrollToPage(p)}
                >
                  第{p}页
                </button>
              );
            })}
          </div>

          <div role="group" aria-label="预览缩放比例" className="ga-pill-switch">
            {([0.75, 0.9, 1] as ZoomLevel[]).map((level) => (
              <button
                key={level}
                type="button"
                aria-pressed={zoom === level}
                className={zoom === level ? 'active' : ''}
                onClick={() => setZoom(level)}
              >
                {Math.round(level * 100)}%
              </button>
            ))}
          </div>

          <button type="button" className="ga-btn ga-btn-secondary" onClick={() => window.print()}>
            <Printer size={14} aria-hidden="true" />
            <span>打印 / PDF</span>
          </button>
        </div>
      </div>

      <div className="ga-sheets-scroll">
        {/* Page 1 */}
        <div id="ga-page-1" style={{ display: 'flex', flexDirection: 'column', alignItems: 'center' }}>
          <div
            className="ga-sheet-caption ga-no-print"
            style={{ maxWidth: `${Math.round(pageSpec.previewWidthPx * effectiveScale)}px` }}
          >
            <span>第 1 页 · 首页（照片 / 自我介绍 / 寄语）</span>
            <span>{pageSpec.shortLabel} · 仿宋 · 四号手写线</span>
          </div>

          <div
            className="ga-scale-wrapper"
            style={{
              width: `${Math.round(pageSpec.previewWidthPx * effectiveScale)}px`,
              height: `${Math.round(pageSpec.previewHeightPx * effectiveScale)}px`,
            }}
          >
            <article
              aria-label="成长纪念册第一页"
              className="ga-paper-sheet"
              style={{
                ...sheetCssVars,
                transform: `scale(${effectiveScale})`,
              }}
            >
              <div>
                <header className={`ga-paper-header ${isCompactB5 ? 'compact' : ''}`}>
                  <h1 className="ga-paper-title">{album.albumTitle.trim() || '成长纪念册'}</h1>
                  {(album.childName.trim() || album.childMeta.trim()) && (
                    <p className="ga-paper-meta">
                      {[album.childName.trim(), album.childMeta.trim()].filter(Boolean).join('  ·  ')}
                    </p>
                  )}
                </header>

                <section className={`ga-paper-section ${isCompactB5 ? 'compact' : ''}`}>
                  <h2 className="ga-paper-h2">一、个人生活照</h2>
                  <div className="ga-photo-center">
                    <div
                      className="ga-photo-frame"
                      style={{ width: `${photoDims.width}px`, height: `${photoDims.height}px` }}
                    >
                      {album.photo.imageUrl && !photoError ? (
                        <img
                          src={album.photo.imageUrl}
                          alt={album.photo.caption || '孩子个人生活照'}
                          onError={() => setPhotoError(true)}
                        />
                      ) : (
                        <div className="ga-photo-placeholder">
                          <ImageIcon size={24} style={{ marginBottom: 6 }} aria-hidden="true" />
                          <span>（此处粘贴个人生活照）</span>
                        </div>
                      )}
                    </div>
                    {album.photo.caption.trim() && (
                      <p className="ga-photo-caption">{album.photo.caption.trim()}</p>
                    )}
                  </div>
                </section>

                <section className={`ga-paper-section ${isCompactB5 ? 'compact' : ''}`}>
                  <h2 className="ga-paper-h2">二、自我介绍</h2>
                  <div>
                    {selfIntroLines.map((line, idx) => (
                      <div key={idx} className="ga-ruled-line">
                        {line || '\u00A0'}
                      </div>
                    ))}
                  </div>
                </section>

                <section>
                  <h2 className="ga-paper-h2">三、家长寄语</h2>
                  <div>
                    {parentMessageLines.map((line, idx) => (
                      <div key={idx} className="ga-ruled-line">
                        {line || '\u00A0'}
                      </div>
                    ))}
                  </div>
                  {album.parentMessage.signature && album.parentMessage.signature.trim() && (
                    <p className="ga-signature">{album.parentMessage.signature.trim()}</p>
                  )}
                </section>
              </div>

              {album.options.showPageNumbers && (
                <footer className="ga-paper-footer">第 1 页</footer>
              )}
            </article>
          </div>
        </div>

        {/* Page 2+: Diaries */}
        {diaryPages.map((pageDiaries, pageIdx) => {
          const pageNumber = pageIdx + 2;
          return (
            <div
              key={`page-${pageNumber}`}
              id={`ga-page-${pageNumber}`}
              style={{ display: 'flex', flexDirection: 'column', alignItems: 'center' }}
            >
              <div
                className="ga-sheet-caption ga-no-print"
                style={{ maxWidth: `${Math.round(pageSpec.previewWidthPx * effectiveScale)}px` }}
              >
                <span>
                  第 {pageNumber} 页 · 成长日记
                  {pageDiaries.length > 1 ? `（本页 ${pageDiaries.length} 篇）` : ''}
                </span>
                <span>{pageSpec.shortLabel} · 题目三号居中 · 小题目四号居中 · 正文小四 1.5倍行距</span>
              </div>

              <div
                className="ga-scale-wrapper"
                style={{
                  width: `${Math.round(pageSpec.previewWidthPx * effectiveScale)}px`,
                  minHeight: `${Math.round(pageSpec.previewHeightPx * effectiveScale)}px`,
                }}
              >
                <article
                  aria-label={`成长纪念册第 ${pageNumber} 页`}
                  className="ga-paper-sheet"
                  style={{
                    ...sheetCssVars,
                    transform: `scale(${effectiveScale})`,
                  }}
                >
                  <div className="ga-diary-stack">
                    {pageDiaries.map((diary) => {
                      const paragraphs = splitParagraphs(diary.body);
                      return (
                        <section
                          key={diary.id}
                          className="ga-diary-entry"
                          onClick={() => onSelectDiaryFromPreview(diary.id)}
                        >
                          <h2 className="ga-diary-title">
                            {diary.title.trim() || '（待填写日记题目）'}
                          </h2>

                          {diary.subtitle.trim() && (
                            <p className="ga-diary-subtitle">{diary.subtitle.trim()}</p>
                          )}

                          <div>
                            {paragraphs.length > 0 ? (
                              paragraphs.map((para, pIdx) => (
                                <p key={pIdx} className="ga-diary-body">
                                  {para}
                                </p>
                              ))
                            ) : (
                              <p className="ga-diary-body" style={{ color: '#a1a1aa' }}>
                                （请在左侧输入日记正文，将自动按小四号仿宋、1.5 倍行距、首行缩进 2 字符与两端对齐排版。）
                              </p>
                            )}
                          </div>
                        </section>
                      );
                    })}
                  </div>

                  {album.options.showPageNumbers && (
                    <footer className="ga-paper-footer">第 {pageNumber} 页</footer>
                  )}
                </article>
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
}
