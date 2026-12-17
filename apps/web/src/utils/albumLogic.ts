import type { DiaryEntry, GrowthAlbum, HandwritingMode, PageSizeId } from '../types/album';

export const STORAGE_KEY = 'sk-web-child-growth-album-v1';

export interface PageSizeSpec {
  id: PageSizeId;
  label: string;
  shortLabel: string;
  dimensionsMm: string;
  printCssSize: string;
  printCssWidth: string;
  printCssMinHeight: string;
  printCssPadding: string;
  /** Word OOXML dimensions in twips (1mm ≈ 56.6929 twips) */
  widthTwips: number;
  heightTwips: number;
  marginTopTwips: number;
  marginBottomTwips: number;
  marginLeftTwips: number;
  marginRightTwips: number;
  /** Preview dimensions at 96dpi CSS px */
  previewWidthPx: number;
  previewHeightPx: number;
  previewPaddingCss: string;
  /** 四号 handwriting line tuning per paper width/height */
  ruledLineMaxUnits: number;
  ruledLineHeightTwips: number;
  ruledLineHeightCss: string;
  /** Photo max bounds on Page 1 */
  wordPhotoMaxWidth: number;
  wordPhotoMaxHeight: number;
  previewPhotoSizes: Record<'4:3' | '3:2' | '1:1', { width: number; height: number }>;
  /** Diary pagination bounds for preview */
  diaryCharsPerLine: number;
  diaryMaxContentHeightPx: number;
}

export const PAGE_SIZE_CONFIGS: Record<PageSizeId, PageSizeSpec> = {
  A4: {
    id: 'A4',
    label: 'A4 标准纸',
    shortLabel: 'A4',
    dimensionsMm: '210 × 297 mm',
    printCssSize: 'A4 portrait',
    printCssWidth: '210mm',
    printCssMinHeight: '297mm',
    printCssPadding: '20mm 25.4mm',
    widthTwips: 11906,
    heightTwips: 16838,
    marginTopTwips: 1134,
    marginBottomTwips: 1134,
    marginLeftTwips: 1440,
    marginRightTwips: 1440,
    previewWidthPx: 794,
    previewHeightPx: 1123,
    previewPaddingCss: '72px 92px 68px 92px',
    ruledLineMaxUnits: 31,
    ruledLineHeightTwips: 440,
    ruledLineHeightCss: '28pt',
    wordPhotoMaxWidth: 265,
    wordPhotoMaxHeight: 185,
    previewPhotoSizes: {
      '4:3': { width: 280, height: 210 },
      '3:2': { width: 300, height: 200 },
      '1:1': { width: 220, height: 220 },
    },
    diaryCharsPerLine: 37,
    diaryMaxContentHeightPx: 920,
  },
  B5: {
    id: 'B5',
    label: 'B5 标准（ISO）',
    shortLabel: 'B5',
    dimensionsMm: '176 × 250 mm',
    printCssSize: '176mm 250mm',
    printCssWidth: '176mm',
    printCssMinHeight: '250mm',
    printCssPadding: '15mm 19mm',
    widthTwips: 9978,
    heightTwips: 14173,
    marginTopTwips: 850,
    marginBottomTwips: 850,
    marginLeftTwips: 1077,
    marginRightTwips: 1077,
    previewWidthPx: 665,
    previewHeightPx: 945,
    previewPaddingCss: '50px 70px 46px 70px',
    ruledLineMaxUnits: 26,
    ruledLineHeightTwips: 380,
    ruledLineHeightCss: '23.5pt',
    wordPhotoMaxWidth: 205,
    wordPhotoMaxHeight: 148,
    previewPhotoSizes: {
      '4:3': { width: 212, height: 159 },
      '3:2': { width: 231, height: 154 },
      '1:1': { width: 162, height: 162 },
    },
    diaryCharsPerLine: 31,
    diaryMaxContentHeightPx: 785,
  },
  B5_JIS: {
    id: 'B5_JIS',
    label: 'B5（JIS / Word 常用）',
    shortLabel: 'B5(JIS)',
    dimensionsMm: '182 × 257 mm',
    printCssSize: '182mm 257mm',
    printCssWidth: '182mm',
    printCssMinHeight: '257mm',
    printCssPadding: '15.5mm 20mm',
    widthTwips: 10318,
    heightTwips: 14570,
    marginTopTwips: 879,
    marginBottomTwips: 879,
    marginLeftTwips: 1134,
    marginRightTwips: 1134,
    previewWidthPx: 688,
    previewHeightPx: 971,
    previewPaddingCss: '54px 74px 48px 74px',
    ruledLineMaxUnits: 27,
    ruledLineHeightTwips: 390,
    ruledLineHeightCss: '24.5pt',
    wordPhotoMaxWidth: 215,
    wordPhotoMaxHeight: 156,
    previewPhotoSizes: {
      '4:3': { width: 224, height: 168 },
      '3:2': { width: 240, height: 160 },
      '1:1': { width: 170, height: 170 },
    },
    diaryCharsPerLine: 32,
    diaryMaxContentHeightPx: 810,
  },
};

export function getPageSizeSpec(pageSize?: PageSizeId): PageSizeSpec {
  if (pageSize && pageSize in PAGE_SIZE_CONFIGS) {
    return PAGE_SIZE_CONFIGS[pageSize];
  }
  return PAGE_SIZE_CONFIGS.A4;
}

export const WORD_TYPOGRAPHY_SPEC = {
  fontFamily: '仿宋',
  sanhaoPt: 16,
  sanhaoHalfPt: 32,
  sihaoPt: 14,
  sihaoHalfPt: 28,
  xiaosiPt: 12,
  xiaosiHalfPt: 24,
  bodyLineSpacingMultiplier: 1.5,
  bodyLineSpacingTwips: 360,
  firstLineIndentChars: 2,
  firstLineIndentWordChars: 200,
  firstLineIndentTwips: 480,
  ruledLineMaxUnits: 31,
  pageWidthTwips: 11906,
  pageHeightTwips: 16838,
} as const;

export function createDefaultAlbum(defaultPhotoUrl = ''): GrowthAlbum {
  return {
    albumTitle: '成长纪念册',
    childName: '林知夏',
    childMeta: '二年级 · 8岁 · 2026学年',
    photo: {
      imageUrl: defaultPhotoUrl,
      caption: '秋日午后，在公园梧桐树下读完一整本绘本',
      aspect: '4:3',
    },
    selfIntro: {
      mode: 'typed',
      text: '大家好，我叫林知夏，今年八岁了，是一名热爱观察大自然的小学生。我最喜欢画画、骑自行车和在晴朗的周末去公园读绘本。新的一年里，我希望自己能学会弹一首完整的钢琴曲，多读二十本好书，成为一个勇敢、善良、乐于分享的小朋友。',
      lineCount: 5,
    },
    parentMessage: {
      mode: 'typed',
      text: '亲爱的知夏：看着你一天天长高，从蹒跚学步到如今能独立记录生活点滴，爸爸妈妈心里满是欣慰。愿你永远保持对世界的好奇心与善意，不慌不忙地长大，勇敢去探索属于你的星辰大海，我们永远是你最温暖的后盾。',
      lineCount: 5,
      signature: '爱你的爸爸、妈妈  2026年秋',
    },
    diaries: [
      {
        id: 'diary-1',
        title: '第一次学会骑两轮自行车',
        subtitle: '2026年4月18日  星期六  晴',
        body: '今天上午，爸爸带我来到小区旁边的林荫广场练习骑两轮自行车。刚开始拆掉辅助轮的时候，车把像一条不听话的小鱼，左右摇晃得厉害，我刚踩了两下脚踏板就差点摔倒，心里有点打退堂鼓。\n爸爸笑着扶住车座后面，轻声告诉我：“眼睛要看向前方的路，不要一直盯着脚下，身体放松，脚下保持节奏。”深吸一口气后，我重新跨上车座，目视前方用力一蹬。风轻轻吹过我的耳边，车轮发出沙沙的声响。骑出二十多米后，我回头一看，爸爸竟然早就松开了手，正站在原地为我鼓掌！\n原来只要克服心里的害怕，多试几次就能收获意想不到的快乐。今天晚上的晚风特别甜，我把这次成功记在成长纪念册的第一篇日记里。',
      },
      {
        id: 'diary-2',
        title: '阳台上的小向日葵发芽了',
        subtitle: '2026年5月9日  星期六  多云转晴',
        body: '上个星期天，我在阳台的小陶盆里埋下了三颗饱满的向日葵种子，每天放学回家的第一件事，就是拎着小喷壶去看看泥土湿不湿润。前几天花盆里一直安安静静的，我还有点担心是不是自己浇水太少了。\n今天清晨拉开窗帘，惊喜地发现泥土表面顶出了两片嫩绿色的小芽！它们还带着一层晶莹的小水珠，像一对刚睡醒的小耳朵，怯生生地打量着这个明亮的世界。我赶紧拿来直尺量了量，虽然只有一厘米高，却透着满满的生机。\n妈妈说，植物生长需要阳光、水分和耐心，小朋友的成长也是一样。我要坚持每天给它写观察记录，等夏天到来时，看它开出金灿灿的大花盘。',
      },
      {
        id: 'diary-3',
        title: '和同学一起完成科学小实验',
        subtitle: '2026年6月3日  星期三  微风',
        body: '下午的科学实践课上，老师让我们分小组制作“彩虹密度塔”。我和同桌负责调配不同浓度的糖水，分别滴入红、黄、蓝三色食用色素，再沿着玻璃杯壁用滴管慢慢注入。\n第一次尝试时，我们因为太心急，水流滴得太快，红黄两种颜色立刻混成了橘色。大家没有互相埋怨，而是认真讨论原因，决定调整滴管角度，让每一滴液体紧贴杯壁缓慢滑落。第二次实验终于成功了，三种颜色像彩虹一样稳稳地分成了三层，在阳光下闪闪发亮。\n放学回家的路上，我一直在回想课上的情景。原来认真倾听伙伴的想法、一起从失败里找办法，比自己一个人完成任务更有成就感。',
      },
    ],
    options: {
      pageSize: 'A4',
      pageBreakBetweenDiaries: false,
      showPageNumbers: true,
    },
  };
}

export function getCharVisualUnits(ch: string): number {
  const code = ch.codePointAt(0) ?? 0;
  if (code <= 0x007f) {
    return 0.52;
  }
  return 1;
}

const LINE_START_FORBIDDEN = new Set([
  '，', '。', '、', '！', '？', '；', '：', '》', '）', '】', '」', '』', '”', '’',
  ',', '.', '!', '?', ';', ':', ')', ']', '}',
]);

export function splitTextIntoRuledLines(
  text: string,
  maxUnitsPerLine: number = WORD_TYPOGRAPHY_SPEC.ruledLineMaxUnits,
  minLines: number = 5,
  mode: HandwritingMode = 'typed',
): string[] {
  const safeMinLines = Math.max(1, Math.min(12, Math.round(minLines)));
  if (mode === 'blank') {
    return Array.from({ length: safeMinLines }, () => '');
  }

  const lines: string[] = [];
  const rawParagraphs = text.replace(/\r\n/g, '\n').split('\n');

  for (const para of rawParagraphs) {
    if (para.length === 0) {
      if (lines.length > 0) {
        lines.push('');
      }
      continue;
    }

    let currentLine = '';
    let currentUnits = 0;

    for (const ch of para) {
      const units = getCharVisualUnits(ch);
      const isForbiddenStart = LINE_START_FORBIDDEN.has(ch);

      if (currentUnits + units > maxUnitsPerLine && currentLine.length > 0) {
        if (isForbiddenStart && currentUnits <= maxUnitsPerLine + 0.5) {
          currentLine += ch;
          lines.push(currentLine);
          currentLine = '';
          currentUnits = 0;
        } else {
          lines.push(currentLine);
          currentLine = ch;
          currentUnits = units;
        }
      } else {
        currentLine += ch;
        currentUnits += units;
      }
    }

    if (currentLine.length > 0) {
      lines.push(currentLine);
    }
  }

  while (lines.length < safeMinLines) {
    lines.push('');
  }

  return lines;
}

export function splitParagraphs(body: string): string[] {
  return body
    .replace(/\r\n/g, '\n')
    .split('\n')
    .map((p) => p.trim())
    .filter((p) => p.length > 0);
}

export function countVisibleChars(text: string): number {
  return text.replace(/\s+/g, '').length;
}

export interface DiaryValidationResult {
  valid: boolean;
  errors: {
    title?: string;
    body?: string;
  };
}

export function validateDiary(diary: Pick<DiaryEntry, 'title' | 'body'>): DiaryValidationResult {
  const errors: { title?: string; body?: string } = {};
  if (!diary.title.trim()) {
    errors.title = '请填写日记题目（将居中显示为三号仿宋）';
  }
  if (splitParagraphs(diary.body).length === 0) {
    errors.body = '请填写日记正文内容（小四仿宋、1.5倍行距）';
  }
  return {
    valid: Object.keys(errors).length === 0,
    errors,
  };
}

export function createEmptyDiary(index: number): DiaryEntry {
  const now = new Date();
  const weekdays = ['星期日', '星期一', '星期二', '星期三', '星期四', '星期五', '星期六'];
  const dateSubtitle = `${now.getFullYear()}年${now.getMonth() + 1}月${now.getDate()}日  ${weekdays[now.getDay()]}  晴`;
  return {
    id: `diary-${Date.now()}-${index}`,
    title: '',
    subtitle: dateSubtitle,
    body: '',
  };
}

export function moveDiary(
  diaries: DiaryEntry[],
  index: number,
  direction: 'up' | 'down',
): DiaryEntry[] {
  const targetIndex = direction === 'up' ? index - 1 : index + 1;
  if (index < 0 || index >= diaries.length || targetIndex < 0 || targetIndex >= diaries.length) {
    return diaries;
  }
  const next = [...diaries];
  const [moved] = next.splice(index, 1);
  next.splice(targetIndex, 0, moved);
  return next;
}

export function computeImageDimensions(
  naturalWidth: number,
  naturalHeight: number,
  maxWidth: number,
  maxHeight: number,
): { width: number; height: number } {
  const safeW = naturalWidth > 0 ? naturalWidth : 4;
  const safeH = naturalHeight > 0 ? naturalHeight : 3;
  const ratio = Math.min(maxWidth / safeW, maxHeight / safeH);
  return {
    width: Math.max(1, Math.round(safeW * ratio)),
    height: Math.max(1, Math.round(safeH * ratio)),
  };
}

export function estimateDiaryPreviewHeight(
  diary: DiaryEntry,
  pageSize: PageSizeId = 'A4',
): number {
  const spec = getPageSizeSpec(pageSize);
  const titleCharsPerLine = Math.max(16, Math.round(spec.diaryCharsPerLine * 0.65));
  const titleLines = Math.max(1, Math.ceil(Math.max(1, diary.title.trim().length) / titleCharsPerLine));
  const titleHeight = titleLines * 32 + 8;
  const subtitleHeight = diary.subtitle.trim() ? 28 + 16 : 8;

  const paragraphs = splitParagraphs(diary.body);
  let bodyLines = 0;
  if (paragraphs.length === 0) {
    bodyLines = 2;
  } else {
    for (const para of paragraphs) {
      let units = 2;
      for (const ch of para) {
        units += getCharVisualUnits(ch);
      }
      bodyLines += Math.max(1, Math.ceil(units / spec.diaryCharsPerLine));
    }
  }
  const bodyHeight = bodyLines * 24;

  return titleHeight + subtitleHeight + bodyHeight;
}

export function paginateDiariesForPageSize(
  diaries: DiaryEntry[],
  pageBreakBetweenDiaries: boolean,
  pageSize: PageSizeId = 'A4',
): DiaryEntry[][] {
  if (diaries.length === 0) return [];
  if (pageBreakBetweenDiaries) {
    return diaries.map((diary) => [diary]);
  }

  const spec = getPageSizeSpec(pageSize);
  const maxPageContentHeight = spec.diaryMaxContentHeightPx;
  const diaryGap = 32;
  const pages: DiaryEntry[][] = [];
  let currentPage: DiaryEntry[] = [];
  let currentHeight = 0;

  for (const diary of diaries) {
    const entryHeight = estimateDiaryPreviewHeight(diary, pageSize);
    const additionalHeight = currentPage.length > 0 ? diaryGap + entryHeight : entryHeight;

    if (currentPage.length > 0 && currentHeight + additionalHeight > maxPageContentHeight) {
      pages.push(currentPage);
      currentPage = [diary];
      currentHeight = entryHeight;
    } else {
      currentPage.push(diary);
      currentHeight += additionalHeight;
    }
  }

  if (currentPage.length > 0) {
    pages.push(currentPage);
  }

  return pages;
}

export function loadAlbumFromStorage(defaultPhotoUrl = ''): GrowthAlbum {
  if (typeof window === 'undefined' || !window.localStorage) {
    return createDefaultAlbum(defaultPhotoUrl);
  }
  try {
    const raw = window.localStorage.getItem(STORAGE_KEY);
    if (!raw) return createDefaultAlbum(defaultPhotoUrl);
    const parsed = JSON.parse(raw) as Partial<GrowthAlbum>;
    const defaults = createDefaultAlbum(defaultPhotoUrl);
    if (!parsed || typeof parsed !== 'object') return defaults;
    return {
      albumTitle: typeof parsed.albumTitle === 'string' ? parsed.albumTitle : defaults.albumTitle,
      childName: typeof parsed.childName === 'string' ? parsed.childName : defaults.childName,
      childMeta: typeof parsed.childMeta === 'string' ? parsed.childMeta : defaults.childMeta,
      photo: {
        imageUrl: typeof parsed.photo?.imageUrl === 'string' ? parsed.photo.imageUrl : defaults.photo.imageUrl,
        caption: typeof parsed.photo?.caption === 'string' ? parsed.photo.caption : defaults.photo.caption,
        aspect:
          parsed.photo?.aspect === '3:2' || parsed.photo?.aspect === '1:1' || parsed.photo?.aspect === '4:3'
            ? parsed.photo.aspect
            : defaults.photo.aspect,
      },
      selfIntro: {
        mode: parsed.selfIntro?.mode === 'blank' ? 'blank' : 'typed',
        text: typeof parsed.selfIntro?.text === 'string' ? parsed.selfIntro.text : defaults.selfIntro.text,
        lineCount:
          typeof parsed.selfIntro?.lineCount === 'number'
            ? Math.max(3, Math.min(10, parsed.selfIntro.lineCount))
            : defaults.selfIntro.lineCount,
      },
      parentMessage: {
        mode: parsed.parentMessage?.mode === 'blank' ? 'blank' : 'typed',
        text: typeof parsed.parentMessage?.text === 'string' ? parsed.parentMessage.text : defaults.parentMessage.text,
        lineCount:
          typeof parsed.parentMessage?.lineCount === 'number'
            ? Math.max(3, Math.min(10, parsed.parentMessage.lineCount))
            : defaults.parentMessage.lineCount,
        signature:
          typeof parsed.parentMessage?.signature === 'string'
            ? parsed.parentMessage.signature
            : defaults.parentMessage.signature,
      },
      diaries: Array.isArray(parsed.diaries)
        ? parsed.diaries.filter(
            (d): d is DiaryEntry =>
              Boolean(d) &&
              typeof d.id === 'string' &&
              typeof d.title === 'string' &&
              typeof d.subtitle === 'string' &&
              typeof d.body === 'string',
          )
        : defaults.diaries,
      options: {
        pageSize:
          parsed.options?.pageSize === 'B5' ||
          parsed.options?.pageSize === 'B5_JIS' ||
          parsed.options?.pageSize === 'A4'
            ? parsed.options.pageSize
            : defaults.options.pageSize,
        pageBreakBetweenDiaries:
          typeof parsed.options?.pageBreakBetweenDiaries === 'boolean'
            ? parsed.options.pageBreakBetweenDiaries
            : defaults.options.pageBreakBetweenDiaries,
        showPageNumbers:
          typeof parsed.options?.showPageNumbers === 'boolean'
            ? parsed.options.showPageNumbers
            : defaults.options.showPageNumbers,
      },
    };
  } catch {
    return createDefaultAlbum(defaultPhotoUrl);
  }
}

export function saveAlbumToStorage(album: GrowthAlbum): void {
  if (typeof window === 'undefined' || !window.localStorage) return;
  try {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(album));
  } catch {
    // Ignore storage quota errors
  }
}
