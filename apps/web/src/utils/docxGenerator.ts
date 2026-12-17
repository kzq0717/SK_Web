import {
  AlignmentType,
  BorderStyle,
  Document,
  Footer,
  ImageRun,
  LineRuleType,
  Packer,
  PageNumber,
  Paragraph,
  Table,
  TableCell,
  TableRow,
  TextRun,
  WidthType,
} from 'docx';
import type { EmbeddedImagePayload, GrowthAlbum } from '../types/album';
import {
  WORD_TYPOGRAPHY_SPEC,
  computeImageDimensions,
  getPageSizeSpec,
  splitParagraphs,
  splitTextIntoRuledLines,
} from './albumLogic';

const FANGSONG_FONT = {
  ascii: WORD_TYPOGRAPHY_SPEC.fontFamily,
  hAnsi: WORD_TYPOGRAPHY_SPEC.fontFamily,
  eastAsia: WORD_TYPOGRAPHY_SPEC.fontFamily,
  cs: WORD_TYPOGRAPHY_SPEC.fontFamily,
};

function createRuledLineParagraph(lineText: string, lineHeightTwips: number): Paragraph {
  return new Paragraph({
    alignment: AlignmentType.LEFT,
    spacing: {
      before: 30,
      after: 0,
      line: lineHeightTwips,
      lineRule: LineRuleType.EXACT,
    },
    border: {
      bottom: {
        style: BorderStyle.SINGLE,
        size: 6,
        space: 4,
        color: '555555',
      },
    },
    children: [
      new TextRun({
        text: lineText.length > 0 ? lineText : '\u00A0',
        font: FANGSONG_FONT,
        size: WORD_TYPOGRAPHY_SPEC.sihaoHalfPt, // 四号字体 = 14pt = 28 half-points
        color: '18181B',
      }),
    ],
  });
}

function createSectionHeadingParagraph(title: string, spaceBefore = 180): Paragraph {
  return new Paragraph({
    alignment: AlignmentType.LEFT,
    spacing: {
      before: spaceBefore,
      after: 60,
      line: 320,
      lineRule: LineRuleType.AUTO,
    },
    children: [
      new TextRun({
        text: title,
        font: FANGSONG_FONT,
        size: WORD_TYPOGRAPHY_SPEC.sihaoHalfPt, // 四号字体
        bold: true,
        color: '111111',
      }),
    ],
  });
}

/**
 * Pure Word OOXML Document builder (runs in both browser and Node for unit testing).
 * Enforces every typography rule:
 * 1. Entire document font = 仿宋
 * 2. Page 1 has 3 sections: 个人生活照, 自我介绍 (四号 + 手写线), 家长寄语 (四号 + 手写线)
 * 3. Page 2+ contains Diaries:
 *    - 日记题目: centered, 三号 (16pt = 32 half-pt), 仿宋
 *    - 小题目: centered, 四号 (14pt = 28 half-pt), 仿宋
 *    - 正文: 小四 (12pt = 24 half-pt), 1.5x line spacing (360), 2-char first-line indent, justified (both), 仿宋
 */
export function buildGrowthAlbumDocument(
  album: GrowthAlbum,
  imagePayload?: EmbeddedImagePayload | null,
): Document {
  const pageSpec = getPageSizeSpec(album.options.pageSize);
  const isCompactB5 = pageSpec.id !== 'A4';
  const pageOneChildren: Array<Paragraph | Table> = [];

  // Album header on Page 1
  const headerTitle = album.albumTitle.trim() || '成长纪念册';
  pageOneChildren.push(
    new Paragraph({
      alignment: AlignmentType.CENTER,
      spacing: { before: 0, after: isCompactB5 ? 50 : 80, line: 340, lineRule: LineRuleType.AUTO },
      children: [
        new TextRun({
          text: headerTitle,
          font: FANGSONG_FONT,
          size: WORD_TYPOGRAPHY_SPEC.sanhaoHalfPt, // 三号 16pt
          bold: true,
          color: '111111',
        }),
      ],
    }),
  );

  const metaLine = [album.childName.trim(), album.childMeta.trim()].filter(Boolean).join('  ·  ');
  if (metaLine) {
    pageOneChildren.push(
      new Paragraph({
        alignment: AlignmentType.CENTER,
        spacing: { before: 0, after: isCompactB5 ? 100 : 140, line: 300, lineRule: LineRuleType.AUTO },
        children: [
          new TextRun({
            text: metaLine,
            font: FANGSONG_FONT,
            size: WORD_TYPOGRAPHY_SPEC.xiaosiHalfPt,
            color: '52525B',
          }),
        ],
      }),
    );
  }

  // --- Part 1: 个人生活照 ---
  pageOneChildren.push(createSectionHeadingParagraph('一、个人生活照', isCompactB5 ? 40 : 60));

  if (imagePayload) {
    const fitted = computeImageDimensions(
      imagePayload.width,
      imagePayload.height,
      pageSpec.wordPhotoMaxWidth,
      pageSpec.wordPhotoMaxHeight,
    );
    pageOneChildren.push(
      new Paragraph({
        alignment: AlignmentType.CENTER,
        spacing: { before: 40, after: 50 },
        children: [
          new ImageRun({
            type: imagePayload.type,
            data: imagePayload.bytes,
            transformation: {
              width: fitted.width,
              height: fitted.height,
            },
          }),
        ],
      }),
    );
  } else {
    // Clean photo paste frame table when no photo is uploaded
    pageOneChildren.push(
      new Table({
        alignment: AlignmentType.CENTER,
        width: { size: isCompactB5 ? 3400 : 4200, type: WidthType.DXA },
        rows: [
          new TableRow({
            height: { value: isCompactB5 ? 1900 : 2400, rule: 'atLeast' },
            children: [
              new TableCell({
                verticalAlign: 'center',
                borders: {
                  top: { style: BorderStyle.DASHED, size: 6, color: '888888' },
                  bottom: { style: BorderStyle.DASHED, size: 6, color: '888888' },
                  left: { style: BorderStyle.DASHED, size: 6, color: '888888' },
                  right: { style: BorderStyle.DASHED, size: 6, color: '888888' },
                },
                children: [
                  new Paragraph({
                    alignment: AlignmentType.CENTER,
                    children: [
                      new TextRun({
                        text: '（此处粘贴个人生活照）',
                        font: FANGSONG_FONT,
                        size: WORD_TYPOGRAPHY_SPEC.sihaoHalfPt,
                        color: '71717A',
                      }),
                    ],
                  }),
                ],
              }),
            ],
          }),
        ],
      }),
    );
  }

  if (album.photo.caption.trim()) {
    pageOneChildren.push(
      new Paragraph({
        alignment: AlignmentType.CENTER,
        spacing: { before: 30, after: isCompactB5 ? 70 : 100 },
        children: [
          new TextRun({
            text: album.photo.caption.trim(),
            font: FANGSONG_FONT,
            size: WORD_TYPOGRAPHY_SPEC.xiaosiHalfPt,
            color: '52525B',
          }),
        ],
      }),
    );
  }

  // --- Part 2: 自我介绍（四号仿宋 + 手写线） ---
  pageOneChildren.push(createSectionHeadingParagraph('二、自我介绍', isCompactB5 ? 100 : 160));
  const selfIntroLines = splitTextIntoRuledLines(
    album.selfIntro.text,
    pageSpec.ruledLineMaxUnits,
    album.selfIntro.lineCount,
    album.selfIntro.mode,
  );
  for (const line of selfIntroLines) {
    pageOneChildren.push(createRuledLineParagraph(line, pageSpec.ruledLineHeightTwips));
  }

  // --- Part 3: 家长寄语（四号仿宋 + 手写线） ---
  pageOneChildren.push(createSectionHeadingParagraph('三、家长寄语', isCompactB5 ? 120 : 200));
  const parentLines = splitTextIntoRuledLines(
    album.parentMessage.text,
    pageSpec.ruledLineMaxUnits,
    album.parentMessage.lineCount,
    album.parentMessage.mode,
  );
  for (const line of parentLines) {
    pageOneChildren.push(createRuledLineParagraph(line, pageSpec.ruledLineHeightTwips));
  }

  if (album.parentMessage.signature && album.parentMessage.signature.trim()) {
    pageOneChildren.push(
      new Paragraph({
        alignment: AlignmentType.RIGHT,
        spacing: { before: isCompactB5 ? 70 : 100, after: 0 },
        children: [
          new TextRun({
            text: album.parentMessage.signature.trim(),
            font: FANGSONG_FONT,
            size: WORD_TYPOGRAPHY_SPEC.sihaoHalfPt, // 四号仿宋
            color: '27272A',
          }),
        ],
      }),
    );
  }

  // --- Page 2+: 成长日记 ---
  const diaryChildren: Paragraph[] = [];
  const validDiaries = album.diaries.filter(
    (d) => d.title.trim().length > 0 || d.subtitle.trim().length > 0 || d.body.trim().length > 0,
  );

  validDiaries.forEach((diary, idx) => {
    const startNewPage = idx === 0 || album.options.pageBreakBetweenDiaries;

    // 日记题目：居中，三号字（16pt = 32 half-pt），仿宋
    diaryChildren.push(
      new Paragraph({
        alignment: AlignmentType.CENTER,
        ...(startNewPage ? { pageBreakBefore: true } : {}),
        spacing: {
          before: idx > 0 && !album.options.pageBreakBetweenDiaries ? 360 : 0,
          after: 100,
          line: 360,
          lineRule: LineRuleType.AUTO,
        },
        children: [
          new TextRun({
            text: diary.title.trim() || `成长日记 ${idx + 1}`,
            font: FANGSONG_FONT,
            size: WORD_TYPOGRAPHY_SPEC.sanhaoHalfPt, // 三号字
            bold: true,
            color: '111111',
          }),
        ],
      }),
    );

    // 小题目：居中，四号字（14pt = 28 half-pt），仿宋
    if (diary.subtitle.trim()) {
      diaryChildren.push(
        new Paragraph({
          alignment: AlignmentType.CENTER,
          spacing: {
            before: 0,
            after: 180,
            line: 360,
            lineRule: LineRuleType.AUTO,
          },
          children: [
            new TextRun({
              text: diary.subtitle.trim(),
              font: FANGSONG_FONT,
              size: WORD_TYPOGRAPHY_SPEC.sihaoHalfPt, // 四号字
              color: '27272A',
            }),
          ],
        }),
      );
    }

    // 正文：小四号字（12pt = 24 half-pt），1.5倍行距（360），首行缩进2字符（firstLineChars: 200 & firstLine: 480），两端对齐（BOTH）
    const paragraphs = splitParagraphs(diary.body);
    for (const paraText of paragraphs) {
      diaryChildren.push(
        new Paragraph({
          alignment: AlignmentType.BOTH,
          indent: {
            firstLine: WORD_TYPOGRAPHY_SPEC.firstLineIndentTwips,
            firstLineChars: WORD_TYPOGRAPHY_SPEC.firstLineIndentWordChars,
          },
          spacing: {
            before: 0,
            after: 0,
            line: WORD_TYPOGRAPHY_SPEC.bodyLineSpacingTwips,
            lineRule: LineRuleType.AUTO,
          },
          children: [
            new TextRun({
              text: paraText,
              font: FANGSONG_FONT,
              size: WORD_TYPOGRAPHY_SPEC.xiaosiHalfPt, // 小四号字
              color: '18181B',
            }),
          ],
        }),
      );
    }
  });

  const footer = album.options.showPageNumbers
    ? {
        default: new Footer({
          children: [
            new Paragraph({
              alignment: AlignmentType.CENTER,
              children: [
                new TextRun({
                  text: '第 ',
                  font: FANGSONG_FONT,
                  size: 20, // 五号 10pt
                  color: '71717A',
                }),
                new TextRun({
                  children: [PageNumber.CURRENT],
                  font: FANGSONG_FONT,
                  size: 20,
                  color: '71717A',
                }),
                new TextRun({
                  text: ' 页',
                  font: FANGSONG_FONT,
                  size: 20,
                  color: '71717A',
                }),
              ],
            }),
          ],
        }),
      }
    : undefined;

  return new Document({
    creator: album.childName.trim() || '成长纪念册',
    title: headerTitle,
    description: '孩子成长纪念册（仿宋标准排版）',
    styles: {
      default: {
        document: {
          run: {
            font: FANGSONG_FONT,
            size: WORD_TYPOGRAPHY_SPEC.xiaosiHalfPt,
            color: '18181B',
          },
        },
      },
    },
    sections: [
      {
        properties: {
          page: {
            size: {
              width: pageSpec.widthTwips,
              height: pageSpec.heightTwips,
            },
            margin: {
              top: pageSpec.marginTopTwips,
              bottom: pageSpec.marginBottomTwips,
              left: pageSpec.marginLeftTwips,
              right: pageSpec.marginRightTwips,
            },
          },
        },
        footers: footer,
        children: [...pageOneChildren, ...diaryChildren],
      },
    ],
  });
}

/**
 * Browser-only helper: converts an image URL or DataURL into JPEG/PNG bytes + natural dimensions
 * so Word embedding works reliably across JPEG, PNG, and WebP inputs.
 */
async function resolveImageForWord(imageUrl: string): Promise<EmbeddedImagePayload | null> {
  if (!imageUrl) return null;

  try {
    const img = await new Promise<HTMLImageElement>((resolve, reject) => {
      const el = new Image();
      el.crossOrigin = 'anonymous';
      el.onload = () => resolve(el);
      el.onerror = () => reject(new Error('图片加载失败'));
      el.src = imageUrl;
    });

    const width = img.naturalWidth || 800;
    const height = img.naturalHeight || 600;

    // Normalize via canvas to high-quality JPEG (max 1200px wide) for crisp, universal Word support
    const maxEdge = 1200;
    const scale = Math.min(1, maxEdge / Math.max(width, height));
    const canvas = document.createElement('canvas');
    canvas.width = Math.max(1, Math.round(width * scale));
    canvas.height = Math.max(1, Math.round(height * scale));
    const ctx = canvas.getContext('2d');
    if (!ctx) return null;
    ctx.fillStyle = '#FFFFFF';
    ctx.fillRect(0, 0, canvas.width, canvas.height);
    ctx.drawImage(img, 0, 0, canvas.width, canvas.height);

    const blob = await new Promise<Blob | null>((resolve) =>
      canvas.toBlob((b) => resolve(b), 'image/jpeg', 0.92),
    );
    if (!blob) return null;

    const buffer = await blob.arrayBuffer();
    return {
      bytes: new Uint8Array(buffer),
      type: 'jpg',
      width: canvas.width,
      height: canvas.height,
    };
  } catch {
    return null;
  }
}

/**
 * Builds and downloads the finished Word (.docx) keepsake album in the browser.
 * Returns the exported filename.
 */
export async function exportAlbumToDocx(album: GrowthAlbum): Promise<string> {
  const imagePayload = await resolveImageForWord(album.photo.imageUrl);
  const doc = buildGrowthAlbumDocument(album, imagePayload);
  const blob = await Packer.toBlob(doc);

  const safeName = (album.childName.trim() || '孩子').replace(/[\\/:*?"<>|]/g, '');
  const safeTitle = (album.albumTitle.trim() || '成长纪念册').replace(/[\\/:*?"<>|]/g, '');
  const fileName = `${safeName}-${safeTitle}.docx`;

  const url = URL.createObjectURL(blob);
  const anchor = document.createElement('a');
  anchor.href = url;
  anchor.download = fileName;
  document.body.appendChild(anchor);
  anchor.click();
  document.body.removeChild(anchor);
  window.setTimeout(() => URL.revokeObjectURL(url), 5000);

  return fileName;
}
