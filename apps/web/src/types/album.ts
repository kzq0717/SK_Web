export type HandwritingMode = 'typed' | 'blank';

export interface PhotoSection {
  /** Data URL (uploaded) or bundled asset URL; empty string if removed */
  imageUrl: string;
  /** Optional caption shown below the lifestyle photo */
  caption: string;
  /** Photo frame aspect ratio */
  aspect: '4:3' | '3:2' | '1:1';
}

export interface RuledSection {
  mode: HandwritingMode;
  text: string;
  lineCount: number;
  signature?: string;
}

export interface DiaryEntry {
  id: string;
  title: string;
  subtitle: string;
  body: string;
}

export type PageSizeId = 'A4' | 'B5' | 'B5_JIS';

export interface AlbumLayoutOptions {
  /** Paper size for preview, printing, and Word (.docx) export */
  pageSize: PageSizeId;
  /** Start each diary on a fresh page (Diary 1 always starts on Page 2) */
  pageBreakBetweenDiaries: boolean;
  /** Show subtle page numbers in footer */
  showPageNumbers: boolean;
}

export interface GrowthAlbum {
  albumTitle: string;
  childName: string;
  childMeta: string;
  photo: PhotoSection;
  selfIntro: RuledSection;
  parentMessage: RuledSection;
  diaries: DiaryEntry[];
  options: AlbumLayoutOptions;
}

export type ActiveTab = 'page1' | 'diaries' | 'spec';

export interface EmbeddedImagePayload {
  bytes: Uint8Array;
  type: 'jpg' | 'png' | 'gif' | 'bmp';
  width: number;
  height: number;
}
