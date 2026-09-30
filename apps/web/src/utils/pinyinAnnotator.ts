import { pinyin } from 'pinyin-pro'

export interface AnnotatedChar {
  id: string
  char: string
  pinyin: string
  isZh: boolean
  isPolyphonic: boolean
  polyphonicList: string[]
  isCustom: boolean
  originalPinyin: string
  isErhua?: boolean
  isToneSandhi?: boolean
  isNeutralTone?: boolean
}

export interface AnnotatedParagraph {
  id: string
  chars: AnnotatedChar[]
}

export interface AnnotatorOptions {
  toneSandhi: boolean // 一/不变调
  neutralTone: boolean // 常用轻声不标调
  erhuaMode: 'char' | 'standard' // 逐字(huā er) vs 标准(huār)
  showHighlight: boolean // 易错点高亮
  phoneticType: 'pinyin' | 'zhuyin' // 拼音 vs 注音(ㄅㄆㄇ)
}

// 常见轻声词典映射（后字轻声无声调）
const NEUTRAL_WORDS: Record<string, string[]> = {
  妈妈: ['mā', 'ma'],
  爸爸: ['bà', 'ba'],
  爷爷: ['yé', 'ye'],
  奶奶: ['nǎi', 'nai'],
  哥哥: ['gē', 'ge'],
  弟弟: ['dì', 'di'],
  姐姐: ['jiě', 'jie'],
  妹妹: ['mèi', 'mei'],
  叔叔: ['shū', 'shu'],
  姑姑: ['gū', 'gu'],
  椅子: ['yǐ', 'zi'],
  桌子: ['zhuō', 'zi'],
  房子: ['fáng', 'zi'],
  木头: ['mù', 'tou'],
  石头: ['shí', 'tou'],
  东西: ['dōng', 'xi'],
  明白: ['míng', 'bai'],
  清楚: ['qīng', 'chu'],
  喜欢: ['xǐ', 'huan'],
  认识: ['rèn', 'shi'],
  漂亮: ['piào', 'liang'],
  舒服: ['shū', 'fu'],
  热闹: ['rè', 'nao'],
  便宜: ['pián', 'yi'],
  狐狸: ['hú', 'li'],
  萝卜: ['luó', 'bo'],
  眼睛: ['yǎn', 'jing'],
  耳朵: ['ěr', 'duo'],
  招呼: ['zhāo', 'hu'],
  商量: ['shāng', 'liang'],
}

// 拼音声母韵母到注音符号(Bopomofo ㄅㄆㄇㄈ)的基本映射表
const PINYIN_TO_ZHUYIN_MAP: Record<string, string> = {
  b: 'ㄅ', p: 'ㄆ', m: 'ㄇ', f: 'ㄈ',
  d: 'ㄉ', t: 'ㄊ', n: 'ㄋ', l: 'ㄌ',
  g: 'ㄍ', k: 'ㄎ', h: 'ㄏ',
  j: 'ㄐ', q: 'ㄑ', x: 'ㄒ',
  zh: 'ㄓ', ch: 'ㄔ', sh: 'ㄕ', r: 'ㄖ',
  z: 'ㄗ', c: 'ㄘ', s: 'ㄙ',
  a: 'ㄚ', o: 'ㄛ', e: 'ㄜ', eh: 'ㄝ',
  ai: 'ㄞ', ei: 'ㄟ', ao: 'ㄠ', ou: 'ㄡ',
  an: 'ㄢ', en: 'ㄣ', ang: 'ㄤ', eng: 'ㄥ', er: 'ㄦ',
  i: 'ㄧ', u: 'ㄨ', v: 'ㄩ', ü: 'ㄩ',
  ia: 'ㄧㄚ', io: 'ㄧㄛ', ie: 'ㄧㄝ', iai: 'ㄧㄞ',
  iao: 'ㄧㄠ', iu: 'ㄧㄡ', ian: 'ㄧㄢ', in: 'ㄧㄣ', iang: 'ㄧㄤ', ing: 'ㄧㄥ',
  ua: 'ㄨㄚ', uo: 'ㄨㄛ', uai: 'ㄨㄞ', ui: 'ㄨㄟ', uan: 'ㄨㄢ', un: 'ㄨㄣ', uang: 'ㄨㄤ', ong: 'ㄨㄥ',
  ue: 'ㄩㄝ', ve: 'ㄩㄝ', üe: 'ㄩㄝ', uan_v: 'ㄩㄢ', van: 'ㄩㄢ', vn: 'ㄩㄣ', un_v: 'ㄩㄣ', iong: 'ㄩㄥ',
}

// 拼音转纯无声调字母与音调数值
export function splitPinyinTone(py: string): { base: string; tone: number } {
  if (!py) return { base: '', tone: 0 }
  const toneMap: Record<string, { letter: string; tone: number }> = {
    ā: { letter: 'a', tone: 1 }, á: { letter: 'a', tone: 2 }, ǎ: { letter: 'a', tone: 3 }, à: { letter: 'a', tone: 4 },
    ō: { letter: 'o', tone: 1 }, ó: { letter: 'o', tone: 2 }, ǒ: { letter: 'o', tone: 3 }, ò: { letter: 'o', tone: 4 },
    ē: { letter: 'e', tone: 1 }, é: { letter: 'e', tone: 2 }, ě: { letter: 'e', tone: 3 }, è: { letter: 'e', tone: 4 },
    ī: { letter: 'i', tone: 1 }, í: { letter: 'i', tone: 2 }, ǐ: { letter: 'i', tone: 3 }, ì: { letter: 'i', tone: 4 },
    ū: { letter: 'u', tone: 1 }, ú: { letter: 'u', tone: 2 }, ǔ: { letter: 'u', tone: 3 }, ù: { letter: 'u', tone: 4 },
    ǖ: { letter: 'v', tone: 1 }, ǘ: { letter: 'v', tone: 2 }, ǚ: { letter: 'v', tone: 3 }, ǜ: { letter: 'v', tone: 4 },
    ü: { letter: 'v', tone: 0 },
  }

  let tone = 0
  let base = ''
  for (const ch of py) {
    if (toneMap[ch]) {
      base += toneMap[ch].letter
      tone = toneMap[ch].tone
    } else {
      base += ch
    }
  }
  return { base, tone }
}

// 拼音转换为注音符号
export function pinyinToZhuyin(py: string): string {
  if (!py) return ''
  const { base, tone } = splitPinyinTone(py.toLowerCase())
  if (!base) return ''

  // 简易注音映射匹配
  let zy = PINYIN_TO_ZHUYIN_MAP[base] || base
  const toneMarks: Record<number, string> = {
    1: '', // 一声不标
    2: 'ˊ', // 二声
    3: 'ˇ', // 三声
    4: 'ˋ', // 四声
    0: '˙', // 轻声
  }
  const tMark = toneMarks[tone] || ''
  return tone === 0 ? tMark + zy : zy + tMark
}

/**
 * 解析并生成带拼音/注音的段落结构
 */
export function annotateText(
  rawText: string,
  options: AnnotatorOptions,
  customOverrides: Record<string, string> = {},
): AnnotatedParagraph[] {
  if (!rawText.trim()) return []

  const paragraphs = rawText.split(/\r?\n/)
  const result: AnnotatedParagraph[] = []

  let charGlobalIndex = 0

  for (let pIdx = 0; pIdx < paragraphs.length; pIdx++) {
    const pText = paragraphs[pIdx]
    if (!pText) {
      // 空行保持
      result.push({ id: `p-${pIdx}`, chars: [] })
      continue
    }

    // 1. 使用 pinyin-pro 对整段进行上下文解析（词组消歧 + 一/不变调）
    const pinyinList = pinyin(pText, {
      type: 'all',
      toneSandhi: options.toneSandhi,
      nonZh: 'consecutive',
    })

    const chars: AnnotatedChar[] = []

    for (let cIdx = 0; cIdx < pinyinList.length; cIdx++) {
      const item = pinyinList[cIdx]
      const origin = item.origin
      const id = `c-${charGlobalIndex++}`

      if (!item.isZh) {
        // 非汉字（标点、英文、数字、空格）
        chars.push({
          id,
          char: origin,
          pinyin: '',
          isZh: false,
          isPolyphonic: false,
          polyphonicList: [],
          isCustom: false,
          originalPinyin: '',
        })
        continue
      }

      let py = item.pinyin || ''
      const originalPy = py
      const polyList = item.polyphonic && item.polyphonic.length > 0 ? item.polyphonic : [py]
      const isPoly = polyList.length > 1

      // 判定儿化音
      let isErhua = false
      if (origin === '儿' && cIdx > 0 && pinyinList[cIdx - 1].isZh) {
        const prevChar = pinyinList[cIdx - 1].origin
        if (!['女', '儿', '少', '孤', '胎', '健'].includes(prevChar)) {
          isErhua = true
          if (options.erhuaMode === 'standard') {
            py = 'r'
          }
        }
      }

      // 判定轻声词匹配（若开启轻声）
      let isNeutral = false
      if (options.neutralTone && cIdx > 0 && pinyinList[cIdx - 1].isZh) {
        const twoCharWord = pinyinList[cIdx - 1].origin + origin
        if (NEUTRAL_WORDS[twoCharWord]) {
          const expected = NEUTRAL_WORDS[twoCharWord][1]
          if (expected) {
            py = expected
            isNeutral = true
          }
        }
      }

      // 检查用户是否有手动点选修改此字
      const customKey = `${origin}_${id}`
      const isCustom = Boolean(customOverrides[customKey] || customOverrides[id])
      if (isCustom) {
        py = customOverrides[customKey] || customOverrides[id]
      }

      // 检查一/不变调标记
      const isToneSandhi =
        options.toneSandhi &&
        (origin === '一' || origin === '不') &&
        ((origin === '一' && py !== 'yī') || (origin === '不' && py !== 'bù'))

      chars.push({
        id,
        char: origin,
        pinyin: py,
        isZh: true,
        isPolyphonic: isPoly,
        polyphonicList: polyList,
        isCustom,
        originalPinyin: originalPy,
        isErhua,
        isToneSandhi,
        isNeutralTone: isNeutral,
      })
    }

    result.push({
      id: `p-${pIdx}`,
      chars,
    })
  }

  return result
}

/**
 * 生成复制到 Word / WPS 的富文本 HTML (含 <ruby>)
 */
export function generateWordHtml(
  paragraphs: AnnotatedParagraph[],
  options: AnnotatorOptions,
  fontSize: number = 24,
  fontFamily: string = '楷体, STKaiti, serif',
): string {
  let html = `<div style="font-family:${fontFamily};font-size:${fontSize}px;line-height:2.4;color:#18181a;">`

  for (const para of paragraphs) {
    if (para.chars.length === 0) {
      html += `<p style="margin:0 0 12px 0;">&nbsp;</p>`
      continue
    }

    html += `<p style="margin:0 0 14px 0;line-height:2.4;">`
    for (const c of para.chars) {
      if (!c.isZh) {
        html += c.char
        continue
      }
      const displayPy =
        options.phoneticType === 'zhuyin' ? pinyinToZhuyin(c.pinyin) : c.pinyin
      html += `<ruby style="ruby-position:over;-webkit-ruby-position:over;"><rb>${c.char}</rb><rt style="font-size:0.5em;color:#555;font-weight:normal;letter-spacing:0.5px;">${displayPy}</rt></ruby>`
    }
    html += `</p>`
  }

  html += `</div>`
  return html
}

/**
 * 生成字音对照格式 (如: 小[xiǎo] 蝌[kē] 蚪[dǒu])
 */
export function generatePairText(
  paragraphs: AnnotatedParagraph[],
  options: AnnotatorOptions,
): string {
  return paragraphs
    .map((p) =>
      p.chars
        .map((c) => {
          if (!c.isZh) return c.char
          const displayPy =
            options.phoneticType === 'zhuyin' ? pinyinToZhuyin(c.pinyin) : c.pinyin
          return `${c.char}[${displayPy}]`
        })
        .join(''),
    )
    .join('\n')
}

/**
 * 生成纯拼音格式 (保留标点与分段，用于出题)
 */
export function generatePurePinyinText(
  paragraphs: AnnotatedParagraph[],
  options: AnnotatorOptions,
): string {
  return paragraphs
    .map((p) =>
      p.chars
        .map((c) => {
          if (!c.isZh) return c.char
          const displayPy =
            options.phoneticType === 'zhuyin' ? pinyinToZhuyin(c.pinyin) : c.pinyin
          return displayPy + ' '
        })
        .join('')
        .replace(/\s+([，。！？；：、“”‘’（）《》])/g, '$1'),
    )
    .join('\n')
}

/**
 * 提取文章中所有不重复的汉字（过滤掉标点与符号），用于跨模块一键导入字帖练习
 */
export function extractUniqueChineseChars(paragraphs: AnnotatedParagraph[]): string {
  const seen = new Set<string>()
  const list: string[] = []

  for (const p of paragraphs) {
    for (const c of p.chars) {
      if (c.isZh && !seen.has(c.char)) {
        seen.add(c.char)
        list.push(c.char)
      }
    }
  }

  return list.join('')
}

/**
 * 经典教材与经典寓言故事预设
 */
export const SAMPLE_STORIES = [
  {
    id: 'tadpole',
    title: '🦆 小蝌蚪找妈妈（部编二年级上册）',
    category: '小学课文',
    content: `池塘里有一群小蝌蚪，大大的脑袋，黑灰色的身子，甩着长长的尾巴，快活地游来游去。
小蝌蚪游哇游，过了几天，长出了两条后腿。他们看见鲤鱼妈妈在教小鲤鱼捕食，就迎上去，问：“鲤鱼阿姨，我们的妈妈在哪里？”鲤鱼妈妈说：“你们的妈妈四条腿，宽嘴巴。你们到那边去找吧！”
小蝌蚪游哇游，过了几天，长出了两条前腿。他们看见一只乌龟在水里游，连忙追上去，叫着：“妈妈，妈妈！”乌龟笑着说：“我不是你们的妈妈。你们的妈妈头顶上有两只大眼睛，披着绿衣裳。你们到那边去找吧！”
小蝌蚪游哇游，过了几天，尾巴变短了。他们游到荷花旁边，看见荷叶上蹲着一只大青蛙，披着碧绿的衣裳，露着雪白的肚皮，鼓着一对大眼睛。
小蝌蚪游过去，叫着：“妈妈，妈妈！”青蛙妈妈低头一看，笑着说：“好孩子，你们已经长成青蛙了，快跳上来吧！”他们后腿一蹬，向前一跳，蹦到了荷叶上。`,
  },
  {
    id: 'fox',
    title: '🦊 狐狸和乌鸦（经典寓言）',
    category: '经典寓言',
    content: `森林里有一棵高大的大树，树上住着乌鸦一家，树下住着一只狡猾的狐狸。
有一天，乌鸦找到了一块香喷喷的肉，高兴地叼着它站在树枝上。
狐狸闻到了香味，馋得直流口水。他眼珠一转，走过来对乌鸦说：“亲爱的乌鸦，您的羽毛真美丽，麻雀和喜鹊都比不上您！”
乌鸦没有说话。狐狸又摇着尾巴说：“大家都说您的嗓音最动听，您能为我唱一首歌吗？”
乌鸦听了得意极了，张开嘴刚要“哇哇”大叫，嘴里的肉一下子掉落下来。狐狸一口接住肉，钻进洞里吃掉了。`,
  },
  {
    id: 'poetry',
    title: '🌸 古诗两首（春晓 & 静夜思）',
    category: '古诗名篇',
    content: `春晓
[唐] 孟浩然
春眠不觉晓，处处闻啼鸟。
夜来风雨声，花落知多少。

静夜思
[唐] 李白
床前明月光，疑是地上霜。
举头望明月，低头思故乡。`,
  },
  {
    id: 'dinosaur',
    title: '🦖 霸王龙与小翼龙的冒险',
    category: '趣味探险',
    content: `在遥远的侏罗纪森林里，生活着一只威武的霸王龙。
虽然它长着尖锐的牙齿和强壮的尾巴，但它的内心非常善良，最喜欢观察树叶上的露珠。
一天清晨，一只受伤的小翼龙从悬崖上跌落下来。霸王龙用宽大的后背稳稳接住了它，还找来新鲜的浆果给它吃。
小翼龙感动地说：“谢谢你，大英雄！”从此，它们成了最好的森林探险伙伴，一起迎着晨曦奔向远方的绿色山谷。`,
  },
]
