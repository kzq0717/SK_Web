import { useEffect, useMemo, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import {
  Catalog,
  fetchQuizCatalog,
  fetchPdfBlobUrl,
  fetchQuizFonts,
  fetchStrokeData,
  generateQuiz,
  listQuizSets,
  pdfUrl,
  printUrl,
  QuizSet,
  QuizSetListItem,
  StrokeData,
  SystemFont,
  TextbookData,
  AIQueryResult,
  fetchTextbookVocab,
  queryAIWords,
} from '../api/quiz'
import './QuizPage.css'

export default function QuizPage() {
  const [searchParams] = useSearchParams()
  const [catalog, setCatalog] = useState<Catalog | null>(null)
  const [subject, setSubject] = useState('math')
  const [grade, setGrade] = useState('g2')
  const [skillCode, setSkillCode] = useState('add_sub_within_100')
  const [count, setCount] = useState(30)
  const [columns, setColumns] = useState(2)
  const [noSeq, setNoSeq] = useState(true)
  const [zitieContent, setZitieContent] = useState('春眠不觉晓，处处闻啼鸟。')
  const [gridType, setGridType] = useState('tian')
  const [trace, setTrace] = useState(true)
  const [cellsPerRow, setCellsPerRow] = useState(10)
  const [fonts, setFonts] = useState<SystemFont[]>([])
  const [fontPath, setFontPath] = useState('')
  const [zitieStyle, setZitieStyle] = useState<'trace' | 'stroke' | 'copy' | 'blank'>('trace')
  const [dedup, setDedup] = useState(false)
  const [sortByStrokes, setSortByStrokes] = useState(false)
  const [gridColor, setGridColor] = useState<'red' | 'green' | 'black' | 'blue'>('red')
  const [fontColor, setFontColor] = useState('#18181a')
  const [fontSizeScale, setFontSizeScale] = useState(0.82)
  const [publisher, setPublisher] = useState('pep')
  const [semester, setSemester] = useState('term2')
  const [textbookData, setTextbookData] = useState<TextbookData | null>(null)
  const [toastMsg, setToastMsg] = useState('')
  const [aiQuery, setAiQuery] = useState('')
  const [aiLoading, setAiLoading] = useState(false)
  const [aiResult, setAiResult] = useState<AIQueryResult | null>(null)
  const [aiModalOpen, setAiModalOpen] = useState(false)
  const [layoutFormat, setLayoutFormat] = useState<'free' | 'single_char' | 'dual_char'>('free')
  const [fillPage, setFillPage] = useState<'none' | 'repeat' | 'blank'>('none')
  const [activeZitieTab, setActiveZitieTab] = useState<'source' | 'layout' | 'style'>('source')
  const [selectedMathCategory, setSelectedMathCategory] = useState<string>('all')
  const [customApiKey, setCustomApiKey] = useState(() => localStorage.getItem('sk_llm_api_key') || '')
  const [customBaseUrl, setCustomBaseUrl] = useState(() => localStorage.getItem('sk_llm_base_url') || '')
  const [customModel, setCustomModel] = useState(() => localStorage.getItem('sk_llm_model') || '')

  useEffect(() => {
    const handleAiApply = (e: any) => {
      const detail = e.detail
      if (!detail) return
      if (detail.type === 'fill_zitie') {
        setSubject('chinese')
        setSkillCode('zitie')
        setZitieContent(detail.content)
        setActiveZitieTab('source')
        showToast('✨ 已成功将 AI 推荐词汇填入字帖！')
      } else if (detail.type === 'fill_math') {
        setSubject('math')
        showToast('🧮 已接收 AI 数学题目提示！')
      }
    }

    const handleConfigChange = (e: any) => {
      if (e.detail) {
        setCustomApiKey(e.detail.apiKey || '')
        setCustomBaseUrl(e.detail.baseUrl || '')
        setCustomModel(e.detail.model || '')
      }
    }

    window.addEventListener('sk-ai-apply', handleAiApply)
    window.addEventListener('sk-ai-config-changed', handleConfigChange)

    return () => {
      window.removeEventListener('sk-ai-apply', handleAiApply)
      window.removeEventListener('sk-ai-config-changed', handleConfigChange)
    }
  }, [])

  // 响应 URL 参数中的 tab 切换 (?tab=math 或 ?tab=zitie)
  useEffect(() => {
    const tabParam = searchParams.get('tab')
    if (tabParam === 'zitie') {
      setSubject('chinese')
      setSkillCode('zitie')
    } else if (tabParam === 'math') {
      setSubject('math')
      setSkillCode('add_sub_within_100')
    }
  }, [searchParams])

  // 跨模块导入：检查文章注音模块是否有一键导入生字
  useEffect(() => {
    const prefill = localStorage.getItem('sk_zitie_prefill')
    if (prefill) {
      localStorage.removeItem('sk_zitie_prefill')
      setSubject('chinese')
      setSkillCode('zitie')
      setZitieContent(prefill)
      setActiveZitieTab('source')
      showToast('✨ 已成功从【文章注音读物】导入生字！')
    }
  }, [])
  const [copyReps, setCopyReps] = useState(5)
  const [ignorePunctuation, setIgnorePunctuation] = useState(true)
  const [strokeMap, setStrokeMap] = useState<Record<string, StrokeData | null>>({})
  const [poemTitle, setPoemTitle] = useState('')
  const [poemAuthor, setPoemAuthor] = useState('')
  const [layoutMode, setLayoutMode] = useState<'normal' | 'poem_5' | 'poem_7' | 'poem_copy'>('normal')
  const [bgStyle, setBgStyle] = useState<'none' | 'spring_willow' | 'green_mountain' | 'ink_paper'>('none')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [result, setResult] = useState<QuizSet | null>(null)
  const [history, setHistory] = useState<QuizSetListItem[]>([])
  const [showAnswers, setShowAnswers] = useState(false)
  const [previewSrc, setPreviewSrc] = useState<string | null>(null)
  const [previewMode, setPreviewMode] = useState<'html' | 'pdf'>('html')

  type BlockId = 'all' | 'title' | 'grid' | 'copyGrid' | 'footer'
  interface BlockLayout {
    x: number
    y: number
    scale: number
  }
  interface ZitieLayoutConfig {
    globalScale: number
    title: BlockLayout
    grid: BlockLayout
    copyGrid: BlockLayout
    footer: BlockLayout
  }

  const initialLayoutConfig: ZitieLayoutConfig = {
    globalScale: 1.0,
    title: { x: 0, y: 0, scale: 1.0 },
    grid: { x: 0, y: 0, scale: 1.0 },
    copyGrid: { x: 0, y: 0, scale: 1.0 },
    footer: { x: 0, y: 0, scale: 1.0 },
  }

  const [layoutConfig, setLayoutConfig] = useState<ZitieLayoutConfig>(initialLayoutConfig)
  const [activeBlock, setActiveBlock] = useState<BlockId>('all')
  const [isDragging, setIsDragging] = useState(false)
  const dragStartRef = useRef<{ clientX: number; clientY: number; block: BlockId; startLayout: ZitieLayoutConfig } | null>(null)

  const handleBlockMouseDown = (e: React.MouseEvent, blockId: BlockId) => {
    if (e.button !== 0) return
    setActiveBlock(blockId)
    setIsDragging(true)
    dragStartRef.current = {
      clientX: e.clientX,
      clientY: e.clientY,
      block: blockId,
      startLayout: JSON.parse(JSON.stringify(layoutConfig)),
    }
    e.stopPropagation()
    e.preventDefault()
  }

  const handleMouseMove = (e: React.MouseEvent) => {
    if (!isDragging || !dragStartRef.current) return
    const dx = (e.clientX - dragStartRef.current.clientX) / 3.7795
    const dy = (e.clientY - dragStartRef.current.clientY) / 3.7795
    const { block, startLayout } = dragStartRef.current

    setLayoutConfig((prev) => {
      const next = { ...prev }
      if (block === 'all') {
        const keys: (keyof Omit<ZitieLayoutConfig, 'globalScale'>)[] = ['title', 'grid', 'copyGrid', 'footer']
        keys.forEach((k) => {
          next[k] = {
            ...next[k],
            x: Math.round(Math.max(-80, Math.min(80, startLayout[k].x + dx))),
            y: Math.round(Math.max(-100, Math.min(100, startLayout[k].y + dy))),
          }
        })
      } else {
        next[block] = {
          ...next[block],
          x: Math.round(Math.max(-80, Math.min(80, startLayout[block].x + dx))),
          y: Math.round(Math.max(-100, Math.min(100, startLayout[block].y + dy))),
        }
      }
      return next
    })
  }

  const handleMouseUp = () => {
    setIsDragging(false)
    dragStartRef.current = null
  }

  const handleScaleChange = (delta: number) => {
    setLayoutConfig((prev) => {
      if (activeBlock === 'all') {
        return {
          ...prev,
          globalScale: Math.max(0.5, Math.min(1.8, Math.round((prev.globalScale + delta) * 100) / 100)),
        }
      } else {
        return {
          ...prev,
          [activeBlock]: {
            ...prev[activeBlock],
            scale: Math.max(0.5, Math.min(2.0, Math.round((prev[activeBlock].scale + delta) * 100) / 100)),
          },
        }
      }
    })
  }

  const handleGlobalScaleChange = (delta: number) => {
    setLayoutConfig((prev) => ({
      ...prev,
      globalScale: Math.max(0.5, Math.min(1.8, Math.round((prev.globalScale + delta) * 100) / 100)),
    }))
  }

  const handleResetActiveBlock = () => {
    if (activeBlock === 'all') {
      setLayoutConfig(initialLayoutConfig)
    } else {
      setLayoutConfig((prev) => ({
        ...prev,
        [activeBlock]: { x: 0, y: 0, scale: 1.0 },
      }))
    }
  }

  const handleResetAll = () => {
    setLayoutConfig(initialLayoutConfig)
  }

  const applyTemplate = (type: 'pinyin' | 'cici' | 'strokes' | 'poem_5' | 'poem_7' | 'poem_copy' | 'essay') => {
    setLayoutConfig(initialLayoutConfig)
    setActiveBlock('all')
    setLayoutFormat('free')
    setFillPage('none')
    if (type === 'pinyin') {
      setGridType('pinyin')
      setZitieStyle('trace')
      setCellsPerRow(8)
      setTrace(true)
      setIgnorePunctuation(true)
      setLayoutMode('normal')
      setBgStyle('none')
      setPoemTitle('')
      setPoemAuthor('')
      setZitieContent('春眠不觉晓，处处闻啼鸟。夜来风雨声，花落知多少。')
    } else if (type === 'cici') {
      setGridType('tian')
      setZitieStyle('copy')
      setLayoutFormat('dual_char')
      setFillPage('repeat')
      setCopyReps(5)
      setCellsPerRow(10)
      setIgnorePunctuation(true)
      setLayoutMode('normal')
      setBgStyle('none')
      setPoemTitle('')
      setPoemAuthor('')
      setZitieContent('天地人日月金木水火土')
    } else if (type === 'strokes') {
      setGridType('mi')
      setZitieStyle('stroke')
      setCellsPerRow(8)
      setIgnorePunctuation(true)
      setLayoutMode('normal')
      setBgStyle('none')
      setPoemTitle('')
      setPoemAuthor('')
      setZitieContent('一丨丿丶乀㇀乙十人八刀小山儿心水门月木火')
    } else if (type === 'poem_5') {
      setGridType('mi')
      setZitieStyle('trace')
      setCellsPerRow(5)
      setTrace(true)
      setIgnorePunctuation(true)
      setLayoutMode('poem_5')
      setBgStyle('spring_willow')
      setPoemTitle('悯农')
      setPoemAuthor('[唐] 李绅')
      setZitieContent('锄禾日当午，汗滴禾下土。谁知盘中餐，粒粒皆辛苦。')
    } else if (type === 'poem_7') {
      setGridType('mi')
      setZitieStyle('trace')
      setCellsPerRow(7)
      setTrace(true)
      setIgnorePunctuation(true)
      setLayoutMode('poem_7')
      setBgStyle('green_mountain')
      setPoemTitle('山行')
      setPoemAuthor('[唐] 杜牧')
      setZitieContent('远上寒山石径斜，白云生处有人家。停车坐爱枫林晚，霜叶红于二月花。')
    } else if (type === 'poem_copy') {
      setGridType('tian')
      setZitieStyle('trace')
      setCellsPerRow(5)
      setTrace(true)
      setIgnorePunctuation(true)
      setLayoutMode('poem_copy')
      setBgStyle('ink_paper')
      setPoemTitle('悯农')
      setPoemAuthor('[唐] 李绅')
      setZitieContent('锄禾日当午，汗滴禾下土。谁知盘中餐，粒粒皆辛苦。')
    } else if (type === 'essay') {
      setGridType('fang')
      setZitieStyle('blank')
      setCellsPerRow(10)
      setIgnorePunctuation(true)
      setLayoutMode('normal')
      setBgStyle('none')
      setPoemTitle('')
      setPoemAuthor('')
      setZitieContent('一二三四五六七八九十')
    }
  }

  const applyAdventureTheme = (theme: 'space' | 'dinosaur' | 'detective' | 'nature' | 'future_ai') => {
    setLayoutConfig(initialLayoutConfig)
    setActiveBlock('all')
    setLayoutFormat('dual_char')
    setFillPage('repeat')
    setCopyReps(5)
    setCellsPerRow(10)
    setIgnorePunctuation(true)
    setLayoutMode('normal')

    if (theme === 'space') {
      setGridType('mi')
      setZitieStyle('trace')
      setBgStyle('ink_paper')
      setPoemTitle('🚀 少年航天员·星际特训字帖')
      setPoemAuthor('【任务简报】探索未知星系与空间站')
      setZitieContent('空间站 推进器 引力波 宇航员 火箭 轨道 舱外 行星 银河 探索 晨曦 星云')
      showToast('✨ 已开启【航天星际探险】特训字帖！点燃少年太空梦想！')
    } else if (theme === 'dinosaur') {
      setGridType('tian')
      setZitieStyle('trace')
      setBgStyle('green_mountain')
      setPoemTitle('🦖 侏罗纪化石考古探险记')
      setPoemAuthor('【探险日记】古生物化石与森林猎手')
      setZitieContent('霸王龙 三角龙 剑龙 翼龙 迅猛龙 化石 侏罗纪 猎食 巨兽 丛林 遗迹 坚硬')
      showToast('🦖 已载入【恐龙时代考古】字帖！带孩子穿越亿年时空！')
    } else if (theme === 'detective') {
      setGridType('mi')
      setZitieStyle('trace')
      setBgStyle('ink_paper')
      setPoemTitle('🔍 少年福尔摩斯·推理密室手札')
      setPoemAuthor('【解密线索】细致观察与严谨逻辑')
      setZitieContent('蛛丝马迹 逻辑推理 显微镜 破案 解密 线索 密室 证据 观察 追查 智慧 真相')
      showToast('🔍 已启动【少年大侦探】破案手札！培养敏锐观察力与专注力！')
    } else if (theme === 'nature') {
      setGridType('mi')
      setZitieStyle('trace')
      setBgStyle('spring_willow')
      setPoemTitle('🍃 大自然精灵·森林探秘写生集')
      setPoemAuthor('【植物日记】发现微小生命之美')
      setZitieContent('银杏 松鼠 晨曦 萤火虫 森林 露珠 溪流 奇遇 嫩芽 盛开 蜜蜂 宁静 芬芳')
      showToast('🍃 已就绪【神奇自然王国】写生字帖！感受万物生长的诗意！')
    } else if (theme === 'future_ai') {
      setGridType('fang')
      setZitieStyle('trace')
      setBgStyle('none')
      setPoemTitle('⚡ 超级智能大脑·代码与星际图谱')
      setPoemAuthor('【先锋创想】科技浪潮与未来工程师')
      setZitieContent('智能 算法 量子 算力 微型 芯片 超级 大脑 传感器 飞船 探索 矩阵 联结 进化')
      showToast('⚡ 已载入【未来人工智能】探险字帖！激发对前沿科技的好奇心！')
    }
  }

  useEffect(() => {
    fetchQuizCatalog()
      .then((c) => {
        setCatalog(c)
        const mathSkills = c.skills.math || []
        const fit = mathSkills.find((s) => s.grades.includes('g2'))
        if (fit) {
          setSkillCode(fit.code)
          setCount(fit.default_count)
        }
      })
      .catch((e) => setError(e.message || '加载目录失败'))
    listQuizSets()
      .then(setHistory)
      .catch(() => {})
    fetchQuizFonts()
      .then((list) => {
        setFonts(list)
        const cjk = list.filter((f) => f.cjk)
        const prefer =
          cjk.find((f) => /楷体|simkai|kai/i.test(f.name + f.path)) ||
          cjk.find((f) => /宋体|simsun|song/i.test(f.name + f.path)) ||
          cjk.find((f) => /微软雅黑|msyh|yahei/i.test(f.name + f.path)) ||
          cjk[0] ||
          list[0]
        if (prefer) setFontPath(prefer.path)
      })
      .catch(() => {})
  }, [])

  const skills = useMemo(() => {
    if (!catalog) return []
    return (catalog.skills[subject] || []).filter((s) => s.grades.includes(grade))
  }, [catalog, subject, grade])

  const isZitie = skillCode === 'zitie'
  const isChinese = subject === 'chinese'

  const mathCategories = useMemo(() => {
    const cats = new Set<string>()
    skills.forEach((s) => {
      if (s.code !== 'zitie' && s.category) {
        cats.add(s.category)
      }
    })
    return Array.from(cats)
  }, [skills])

  const filteredSkills = useMemo(() => {
    if (isZitie) return skills
    if (selectedMathCategory === 'all') return skills.filter((s) => s.code !== 'zitie')
    return skills.filter((s) => s.code !== 'zitie' && s.category === selectedMathCategory)
  }, [skills, isZitie, selectedMathCategory])

  useEffect(() => {
    if (skills.length && !skills.find((s) => s.code === skillCode)) {
      setSkillCode(skills[0].code)
      setCount(skills[0].default_count)
    }
  }, [skills, skillCode])

  // 当生成字帖后，拉取所有汉字的笔画数据（供 SVG 渲染）
  useEffect(() => {
    if (result && result.skill_code === 'zitie') {
      const chars = Array.from(new Set(result.items.map((it) => it.prompt).filter(Boolean))).join('')
      if (chars) {
        fetchStrokeData(chars)
          .then((data) => {
            setStrokeMap((prev) => ({ ...prev, ...data }))
          })
          .catch(() => {})
      }
    }
  }, [result])

  const showToast = (msg: string) => {
    setToastMsg(msg)
    setTimeout(() => setToastMsg(''), 3500)
  }

  useEffect(() => {
    fetchTextbookVocab(publisher, grade, semester)
      .then((data) => {
        setTextbookData(data)
      })
      .catch(() => {})
  }, [publisher, grade, semester])

  const loadTextbookChars = (type: 'recognize' | 'write' | 'unit' | 'poem', val?: any) => {
    if (!textbookData) return
    let content = ''
    let label = ''
    if (type === 'recognize') {
      content = textbookData.recognize_text
      label = `已载入【${textbookData.title}】必识字（识字表 共 ${textbookData.total_recognize} 字）`
    } else if (type === 'write') {
      content = textbookData.write_text
      label = `已载入【${textbookData.title}】必写字（写字表 共 ${textbookData.total_write} 字）`
    } else if (type === 'unit' && val) {
      content = val.chars || ''
      label = `已载入【${val.name}】（共 ${content.length} 字）`
    } else if (type === 'poem' && val) {
      content = val.content || ''
      setPoemTitle(val.title || '')
      setPoemAuthor(val.author || '')
      label = `已载入课本古诗《${val.title}》`
    }
    if (content) {
      setZitieContent(content)
      showToast(label)
    }
  }

  const handleGradeChange = (newGrade: string) => {
    setGrade(newGrade)
    if (isZitie) {
      fetchTextbookVocab(publisher, newGrade, semester)
        .then((data) => {
          setTextbookData(data)
          if (data.recognize_text) {
            setZitieContent(data.recognize_text)
            showToast(`已自动切换并载入【${data.title}】必识字`)
          }
        })
        .catch(() => {})
    }
  }

  const handleSemesterChange = (newSemester: string) => {
    setSemester(newSemester)
    if (isZitie) {
      fetchTextbookVocab(publisher, grade, newSemester)
        .then((data) => {
          setTextbookData(data)
          if (data.recognize_text) {
            setZitieContent(data.recognize_text)
            showToast(`已自动切换并载入【${data.title}】必识字`)
          }
        })
        .catch(() => {})
    }
  }

  const handlePublisherChange = (newPublisher: string) => {
    setPublisher(newPublisher)
    if (isZitie) {
      fetchTextbookVocab(newPublisher, grade, semester)
        .then((data) => {
          setTextbookData(data)
          if (data.recognize_text) {
            setZitieContent(data.recognize_text)
            showToast(`已切换至【${data.publisher_name}】教材词源`)
          }
        })
        .catch(() => {})
    }
  }

  const handleAISearch = async (queryText?: string) => {
    const q = (queryText !== undefined ? queryText : aiQuery).trim()
    if (!q) return
    setAiLoading(true)
    setError('')
    try {
      const res = await queryAIWords({
        query: q,
        grade,
        publisher,
        semester,
        api_key: customApiKey || undefined,
        base_url: customBaseUrl || undefined,
        model: customModel || undefined,
      })
      setAiResult(res)
      if (res.recommended_grid && ['tian', 'mi', 'pinyin', 'fang'].includes(res.recommended_grid)) {
        setGridType(res.recommended_grid)
      }
      if (res.recommended_style && ['trace', 'copy', 'stroke'].includes(res.recommended_style)) {
        setZitieStyle(res.recommended_style as any)
      }
    } catch (err: any) {
      setError(err?.message || 'AI 智能生成失败')
    } finally {
      setAiLoading(false)
    }
  }

  const applyAIWords = (mode: 'replace' | 'append') => {
    if (!aiResult) return
    if (mode === 'replace') {
      setZitieContent(aiResult.content)
      showToast('已替换填入 AI 生成字词')
    } else {
      setZitieContent((prev) => (prev ? `${prev} ${aiResult.content}` : aiResult.content))
      showToast('已追加 AI 生成字词')
    }
  }

  const saveAIConfig = (key: string, url: string, mdl: string) => {
    setCustomApiKey(key)
    setCustomBaseUrl(url)
    setCustomModel(mdl)
    localStorage.setItem('sk_llm_api_key', key)
    localStorage.setItem('sk_llm_base_url', url)
    localStorage.setItem('sk_llm_model', mdl)
    setAiModalOpen(false)
    showToast('大模型配置已保存至本地')
  }

  const onGenerate = async () => {
    setLoading(true)
    setError('')
    try {
      const payload = isZitie
        ? {
            subject,
            grade,
            skill_code: 'zitie',
            count: Math.max(1, (zitieContent || '').replace(/\s/g, '').length || 1),
            columns: Math.min(12, Math.max(4, cellsPerRow || 10)),
            content: zitieContent || '',
            grid_type: gridType || 'tian',
            trace: trace !== false,
            font_path: fontPath || undefined,
            style: zitieStyle || 'trace',
            dedup,
            sort_by_strokes: sortByStrokes,
            color: gridColor,
            font_color: fontColor,
            font_size_scale: fontSizeScale,
            publisher,
            semester,
            copy_reps: copyReps,
            ignore_punctuation: ignorePunctuation,
            poem_title: poemTitle || undefined,
            poem_author: poemAuthor || undefined,
            layout_mode: layoutMode,
            bg_style: bgStyle,
            layout_format: layoutFormat,
            fill_page: fillPage,
          }
        : {
            subject,
            grade,
            skill_code: skillCode,
            count: Math.max(1, count || 30),
            columns: Math.min(4, Math.max(1, columns || 2)),
          }
      const res = await generateQuiz(payload)
      setResult(res)
      setShowAnswers(false)
      const list = await listQuizSets()
      setHistory(list)
    } catch (e: any) {
      const d = e?.response?.data?.detail
      const msg = Array.isArray(d)
        ? d.map((x: any) => (x.loc ? x.loc.join('.') + ': ' : '') + (x.msg || JSON.stringify(x))).join('; ')
        : typeof d === 'string'
          ? d
          : e.message || '生成失败'
      setError(msg)
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="quiz-page">
      {/* 统一学习中心模式导航栏 */}
      <div className="learning-center-nav">
        <button
          type="button"
          className={`lc-tab-btn ${!isChinese ? 'active' : ''}`}
          onClick={() => {
            setSubject('math')
            setSkillCode('add_sub_within_100')
          }}
        >
          <span>🧮 数学口算练习</span>
        </button>
        <button
          type="button"
          className={`lc-tab-btn ${isChinese ? 'active' : ''}`}
          onClick={() => {
            setSubject('chinese')
            setSkillCode('zitie')
          }}
        >
          <span>✍️ 语文字帖排版</span>
        </button>
        <Link to="/annotator" className="lc-tab-btn">
          <span>📖 文章注音读物</span>
          <span className="lc-badge">全新</span>
        </Link>
      </div>

      <section className="hero">
        <h1>{isChinese ? '语文字帖排版生成' : '数学口算练习生成'}</h1>
        <p>{isChinese ? '田字格 / 米字格 / 拼音格 → 课本生字库与AI扩充 → 描红临摹与A4打印' : '小学口算 / 混合运算 → 自动生成题卡 → 存档 → A4 打印或导出 PDF'}</p>
      </section>

      <section className="card wizard">
        <div className="card-header">
          <h2>① 选题配置</h2>
          <span className="badge">{isChinese ? "语文字帖" : "数学习题"}</span>
        </div>

        <div className="field-row">
          <label>科目</label>
          <div className="chip-group">
            {(catalog?.subjects || []).map((s) => (
              <button
                key={s.code}
                type="button"
                className={`chip ${subject === s.code ? 'active' : ''} ${!s.enabled ? 'disabled' : ''}`}
                disabled={!s.enabled}
                onClick={() => {
                  if (!s.enabled) return
                  setSubject(s.code)
                  if (s.code === 'chinese') setSkillCode('zitie')
                  if (s.code === 'math') setSkillCode('add_sub_within_100')
                }}
                title={s.enabled ? s.label : '即将支持'}
              >
                {s.icon} {s.label}
                {!s.enabled && <em>即将推出</em>}
              </button>
            ))}
          </div>
        </div>

        <div className="field-row">
          <label>年级</label>
          <div className="chip-group">
            {(catalog?.grades || []).map((g) => (
              <button
                key={g.code}
                type="button"
                className={`chip ${grade === g.code ? 'active' : ''}`}
                onClick={() => (isZitie ? handleGradeChange(g.code) : setGrade(g.code))}
              >
                {g.label}
              </button>
            ))}
          </div>
        </div>

        {!isZitie && (
          <div className="field-row math-category-section">
            <div className="math-cat-header">
              <label>技能大分类</label>
              <div className="category-nav-chips">
                <button
                  type="button"
                  className={`chip sm ${selectedMathCategory === 'all' ? 'active' : ''}`}
                  onClick={() => setSelectedMathCategory('all')}
                >
                  全部 ({skills.filter((s) => s.code !== 'zitie').length})
                </button>
                {mathCategories.map((cat) => {
                  const cnt = skills.filter((s) => s.code !== 'zitie' && s.category === cat).length
                  return (
                    <button
                      key={cat}
                      type="button"
                      className={`chip sm ${selectedMathCategory === cat ? 'active' : ''}`}
                      onClick={() => setSelectedMathCategory(cat)}
                    >
                      {cat} ({cnt})
                    </button>
                  )
                })}
                <button
                  type="button"
                  className="chip sm"
                  style={{
                    marginLeft: 'auto',
                    background: 'linear-gradient(135deg, rgba(99, 102, 241, 0.15), rgba(168, 85, 247, 0.15))',
                    border: '1px solid rgba(129, 140, 248, 0.4)',
                    color: '#818cf8',
                    fontWeight: 600,
                  }}
                  onClick={() => window.dispatchEvent(new CustomEvent('sk-ai-open'))}
                  title="唤起 AI 智脑助手，提供数学出题与教学建议"
                >
                  ✨ 询问 AI 智脑出题
                </button>
              </div>
            </div>

            <div className="math-skill-grid">
              {filteredSkills.length === 0 && <p className="hint">该分类下暂无可用题型</p>}
              {filteredSkills.map((sk) => {
                const isSelected = skillCode === sk.code
                return (
                  <div
                    key={sk.code}
                    className={`math-skill-card ${isSelected ? 'selected' : ''}`}
                    onClick={() => {
                      setSkillCode(sk.code)
                      setCount(sk.default_count)
                    }}
                  >
                    <div className="m-card-top">
                      <input
                        type="radio"
                        name="skill"
                        checked={isSelected}
                        onChange={() => {
                          setSkillCode(sk.code)
                          setCount(sk.default_count)
                        }}
                      />
                      <span className="m-skill-label">{sk.label}</span>
                    </div>
                    <div className="m-card-meta">
                      {sk.category && <span className="m-cat-badge">{sk.category}</span>}
                      <span className="m-cnt-badge">默认 {sk.default_count} 题</span>
                    </div>
                  </div>
                )
              })}
            </div>
          </div>
        )}


        {isZitie && (
          <>
            {/* 趣味探险主题字帖 - 激发孩子兴趣与内驱力 */}
            <div className="field-row adventure-theme-box">
              <div className="adv-header">
                <span className="adv-badge">🔥 强烈推荐 · 点燃孩子内驱力</span>
                <span className="adv-title">🚀 激发兴趣 · 趣味探险主题字帖</span>
                <span className="adv-desc">告别死记硬背，将练字融入故事探险！一键填充主题词库与精选版式：</span>
              </div>
              <div className="adventure-presets">
                <button
                  type="button"
                  className="adv-card adv-space"
                  onClick={() => applyAdventureTheme('space')}
                >
                  <span className="adv-icon">🌌</span>
                  <div className="adv-card-content">
                    <strong className="adv-card-title">航天星际探险</strong>
                    <span className="adv-card-desc">宇航员 · 空间站 · 引力波</span>
                  </div>
                </button>
                <button
                  type="button"
                  className="adv-card adv-dinosaur"
                  onClick={() => applyAdventureTheme('dinosaur')}
                >
                  <span className="adv-icon">🦖</span>
                  <div className="adv-card-content">
                    <strong className="adv-card-title">远古恐龙时代</strong>
                    <span className="adv-card-desc">霸王龙 · 化石 · 侏罗纪</span>
                  </div>
                </button>
                <button
                  type="button"
                  className="adv-card adv-detective"
                  onClick={() => applyAdventureTheme('detective')}
                >
                  <span className="adv-icon">🔍</span>
                  <div className="adv-card-content">
                    <strong className="adv-card-title">少年大侦探</strong>
                    <span className="adv-card-desc">蛛丝马迹 · 逻辑推理 · 破案</span>
                  </div>
                </button>
                <button
                  type="button"
                  className="adv-card adv-nature"
                  onClick={() => applyAdventureTheme('nature')}
                >
                  <span className="adv-icon">🍃</span>
                  <div className="adv-card-content">
                    <strong className="adv-card-title">神奇自然王国</strong>
                    <span className="adv-card-desc">银杏松鼠 · 萤火虫 · 露珠</span>
                  </div>
                </button>
                <button
                  type="button"
                  className="adv-card adv-ai"
                  onClick={() => applyAdventureTheme('future_ai')}
                >
                  <span className="adv-icon">⚡</span>
                  <div className="adv-card-content">
                    <strong className="adv-card-title">未来人工智能</strong>
                    <span className="adv-card-desc">超级算力 · 算法 · 芯片</span>
                  </div>
                </button>
              </div>
            </div>

            <div className="field-row">
              <label>经典字帖模板（点击一键应用）</label>
              <div className="template-presets">
                <button type="button" className="tpl-btn" onClick={() => applyTemplate('pinyin')}>
                  🔤 拼音田字格
                </button>
                <button type="button" className="tpl-btn" onClick={() => applyTemplate('cici')}>
                  📝 生字组词·双字临摹
                </button>
                <button type="button" className="tpl-btn" onClick={() => applyTemplate('strokes')}>
                  ✍️ 28种基础笔画
                </button>
                <button type="button" className="tpl-btn" onClick={() => applyTemplate('poem_5')}>
                  📜 五言古诗书法
                </button>
                <button type="button" className="tpl-btn" onClick={() => applyTemplate('poem_7')}>
                  🏔️ 七言诗词书法
                </button>
                <button type="button" className="tpl-btn" onClick={() => applyTemplate('poem_copy')}>
                  🎋 五言古诗抄写
                </button>
                <button type="button" className="tpl-btn" onClick={() => applyTemplate('essay')}>
                  📄 作文稿纸格
                </button>
              </div>
            </div>

            {/* 字帖大分类选项卡导航 */}
            <div className="zitie-cat-nav">
              <button
                type="button"
                className={`zcat-btn ${activeZitieTab === 'source' ? 'active' : ''}`}
                onClick={() => setActiveZitieTab('source')}
              >
                <span className="zcat-icon">📖</span>
                <div className="zcat-text">
                  <strong>① 词源与内容</strong>
                  <span>教材必识字 · AI智能搜词 · 自定义文字</span>
                </div>
              </button>
              <button
                type="button"
                className={`zcat-btn ${activeZitieTab === 'layout' ? 'active' : ''}`}
                onClick={() => setActiveZitieTab('layout')}
              >
                <span className="zcat-icon">📐</span>
                <div className="zcat-text">
                  <strong>② 格线与排版</strong>
                  <span>双字临摹 · 整行单字 · A4整页填满 · 格型</span>
                </div>
              </button>
              <button
                type="button"
                className={`zcat-btn ${activeZitieTab === 'style' ? 'active' : ''}`}
                onClick={() => setActiveZitieTab('style')}
              >
                <span className="zcat-icon">🎨</span>
                <div className="zcat-text">
                  <strong>③ 字体与样式</strong>
                  <span>字体颜色 · 字号缩放 · 笔画笔顺 · 中国风背景</span>
                </div>
              </button>
            </div>

            {/* 板块 1: 词源与内容 */}
            {activeZitieTab === 'source' && (
              <div className="zitie-section-box">
                <div className="zsec-header">
                  <span className="zsec-title">📖 板块 1：词源与练字内容</span>
                  <span className="zsec-badge">同步官方课本生字库与 AI 智能创作</span>
                </div>

                {/* 教材版本与学期必识字词源 */}
                <div className="field-row textbook-row">
                  <div className="textbook-controls">
                    <div className="tb-group">
                      <label>教材版本</label>
                      <div className="chip-group sm">
                        {[
                          { code: 'pep', label: '人教版/部编' },
                          { code: 'bnu', label: '北师大版' },
                          { code: 'sujiao', label: '苏教版' },
                          { code: 'jiajiao', label: '冀教版' },
                        ].map((p) => (
                          <button
                            key={p.code}
                            type="button"
                            className={`chip ${publisher === p.code ? 'active' : ''}`}
                            onClick={() => handlePublisherChange(p.code)}
                          >
                            {p.label}
                          </button>
                        ))}
                      </div>
                    </div>

                    <div className="tb-group">
                      <label>学期</label>
                      <div className="chip-group sm">
                        {[
                          { code: 't1', label: '上学期' },
                          { code: 't2', label: '下学期' },
                        ].map((t) => (
                          <button
                            key={t.code}
                            type="button"
                            className={`chip ${semester === t.code ? 'active' : ''}`}
                            onClick={() => handleSemesterChange(t.code)}
                          >
                            {t.label}
                          </button>
                        ))}
                      </div>
                    </div>
                  </div>

                  {textbookData && (
                    <div className="textbook-quick-actions">
                      <span className="tb-title">📚 {textbookData.title}：</span>
                      <button
                        type="button"
                        className="tb-btn primary"
                        onClick={() => loadTextbookChars('recognize')}
                        title="将本学期识字表全部汉字载入字帖"
                      >
                        📖 载入必识字 ({textbookData.total_recognize}字)
                      </button>
                      <button
                        type="button"
                        className="tb-btn"
                        onClick={() => loadTextbookChars('write')}
                        title="将本学期写字表全部汉字载入字帖"
                      >
                        ✏️ 载入必写字 ({textbookData.total_write}字)
                      </button>

                      {textbookData.units && textbookData.units.length > 0 && (
                        <select
                          className="tb-unit-select"
                          onChange={(e) => {
                            const u = textbookData.units.find((x) => x.name === e.target.value)
                            if (u) loadTextbookChars('unit', u)
                          }}
                          defaultValue=""
                        >
                          <option value="" disabled>按单元精选生字...</option>
                          {textbookData.units.map((u) => (
                            <option key={u.name} value={u.name}>
                              {u.name} ({u.chars.length}字)
                            </option>
                          ))}
                        </select>
                      )}

                      {textbookData.poems && textbookData.poems.length > 0 && (
                        <select
                          className="tb-unit-select"
                          onChange={(e) => {
                            const p = textbookData.poems.find((x) => x.title === e.target.value)
                            if (p) loadTextbookChars('poem', p)
                          }}
                          defaultValue=""
                        >
                          <option value="" disabled>课本古诗词...</option>
                          {textbookData.poems.map((p) => (
                            <option key={p.title} value={p.title}>
                              《{p.title}》 {p.author}
                            </option>
                          ))}
                        </select>
                      )}
                    </div>
                  )}
                </div>

                {/* AI 智能搜词与生成栏 */}
                <div className="field-row ai-query-row">
                  <div className="ai-input-wrap">
                    <span className="ai-icon">✨</span>
                    <input
                      type="text"
                      className="ai-input"
                      placeholder="AI 智能搜词（例：二年级描写春天的四字词语 / 带有木字旁的生字 / 李白思乡诗句）"
                      value={aiQuery}
                      onChange={(e) => setAiQuery(e.target.value)}
                      onKeyDown={(e) => {
                        if (e.key === 'Enter') {
                          e.preventDefault()
                          handleAISearch()
                        }
                      }}
                    />
                    <button
                      type="button"
                      className="ai-query-btn"
                      onClick={() => handleAISearch()}
                      disabled={aiLoading || !aiQuery.trim()}
                    >
                      {aiLoading ? '生成中…' : 'AI 智能生成'}
                    </button>
                    <button
                      type="button"
                      className="ai-config-btn"
                      onClick={() => window.dispatchEvent(new CustomEvent('sk-ai-open-settings'))}
                      title="配置全局大模型 API Key / Base URL / 模型"
                    >
                      ⚙️
                    </button>
                    <button
                      type="button"
                      className="ai-chat-btn"
                      style={{
                        padding: '6px 14px',
                        borderRadius: '8px',
                        border: '1px solid rgba(99, 102, 241, 0.3)',
                        background: 'linear-gradient(135deg, rgba(99, 102, 241, 0.12), rgba(168, 85, 247, 0.12))',
                        color: '#6366f1',
                        fontSize: '13px',
                        fontWeight: 600,
                        cursor: 'pointer',
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: '4px',
                      }}
                      onClick={() => window.dispatchEvent(new CustomEvent('sk-ai-open'))}
                      title="打开全站通用 AI 智脑对话抽屉"
                    >
                      🤖 打开 AI 对话
                    </button>
                  </div>

                  <div className="ai-chips">
                    <span className="ai-chip-label">快捷搜索：</span>
                    {[
                      '描写春天的四字成语',
                      '二年级重点生字词',
                      '三点水旁的必识生字',
                      '五言绝句古诗',
                      '励志成语八个',
                    ].map((s) => (
                      <button
                        key={s}
                        type="button"
                        className="ai-chip"
                        onClick={() => {
                          setAiQuery(s)
                          handleAISearch(s)
                        }}
                      >
                        {s}
                      </button>
                    ))}
                  </div>

                  {aiResult && (
                    <div className="ai-result-card">
                      <div className="ai-result-header">
                        <span className="ai-badge">AI 推荐词库 · {aiResult.source === 'llm' ? '大模型实时生成' : '智能词库匹配'}</span>
                        <div className="ai-apply-btns">
                          <button
                            type="button"
                            className="btn-sm primary"
                            onClick={() => applyAIWords('replace')}
                          >
                            一键替换填入
                          </button>
                          <button
                            type="button"
                            className="btn-sm"
                            onClick={() => applyAIWords('append')}
                          >
                            追加到末尾
                          </button>
                        </div>
                      </div>
                      <div className="ai-result-content">{aiResult.content}</div>
                      {aiResult.explanation && (
                        <div className="ai-result-hint">💡 {aiResult.explanation}</div>
                      )}
                    </div>
                  )}
                </div>

                <div className="field-row">
                  <label>练习文字内容</label>
                  <textarea
                    className="zitie-input"
                    rows={3}
                    value={zitieContent}
                    onChange={(e) => setZitieContent(e.target.value)}
                    placeholder="输入要练习的汉字、词语或古诗，将按字生成田字格字帖"
                  />
                  <p className="hint">将按字符生成格子；空格与换行会忽略。支持去重与笔画排序。</p>
                </div>

                <div className="field-row inline">
                  <div>
                    <label>古诗标题（可选）</label>
                    <input
                      type="text"
                      placeholder="如：悯农"
                      value={poemTitle}
                      onChange={(e) => setPoemTitle(e.target.value)}
                    />
                  </div>
                  <div>
                    <label>朝代与作者（可选）</label>
                    <input
                      type="text"
                      placeholder="如：[唐] 李绅"
                      value={poemAuthor}
                      onChange={(e) => setPoemAuthor(e.target.value)}
                    />
                  </div>
                </div>
              </div>
            )}

            {/* 板块 2: 格线与排版 */}
            {activeZitieTab === 'layout' && (
              <div className="zitie-section-box">
                <div className="zsec-header">
                  <span className="zsec-title">📐 板块 2：格线与排版格式</span>
                  <span className="zsec-badge">支持多种临摹排版及 A4 页面全自动铺满</span>
                </div>

                <div className="field-row">
                  <label>汉字排版格式 (多种教学布局)</label>
                  <div className="layout-format-group">
                    <label className={`fmt-card ${layoutFormat === 'dual_char' ? 'active' : ''}`}>
                      <input
                        type="radio"
                        name="layoutFormat"
                        value="dual_char"
                        checked={layoutFormat === 'dual_char'}
                        onChange={() => setLayoutFormat('dual_char')}
                      />
                      <div className="fmt-info">
                        <span className="fmt-title">🎯 双字临摹 (整行两字)</span>
                        <span className="fmt-desc">10格时第1、6列为范字，后4格临摹；8格时第1、5列为范字</span>
                      </div>
                    </label>

                    <label className={`fmt-card ${layoutFormat === 'single_char' ? 'active' : ''}`}>
                      <input
                        type="radio"
                        name="layoutFormat"
                        value="single_char"
                        checked={layoutFormat === 'single_char'}
                        onChange={() => setLayoutFormat('single_char')}
                      />
                      <div className="fmt-info">
                        <span className="fmt-title">📝 单字整行 (深度巩固)</span>
                        <span className="fmt-desc">整行集中精练1个字，首格范字，整行其余全为临摹格</span>
                      </div>
                    </label>

                    <label className={`fmt-card ${layoutFormat === 'free' ? 'active' : ''}`}>
                      <input
                        type="radio"
                        name="layoutFormat"
                        value="free"
                        checked={layoutFormat === 'free'}
                        onChange={() => setLayoutFormat('free')}
                      />
                      <div className="fmt-info">
                        <span className="fmt-title">📜 自由连续流 (标准排列)</span>
                        <span className="fmt-desc">依字序紧凑铺排，适合篇章、成语与多字连续练习</span>
                      </div>
                    </label>
                  </div>
                </div>

                <div className="field-row">
                  <label>A4 整页填满优化</label>
                  <div className="chip-group">
                    <button
                      type="button"
                      className={`chip ${fillPage === 'repeat' ? 'active' : ''}`}
                      onClick={() => setFillPage('repeat')}
                      title="根据当前格数列数自动循环练习，填满整张 A4 纸不留底部大片空白"
                    >
                      🔄 循环练习铺满整页 (推荐·满幅A4)
                    </button>
                    <button
                      type="button"
                      className={`chip ${fillPage === 'blank' ? 'active' : ''}`}
                      onClick={() => setFillPage('blank')}
                      title="字数练完后，自动补足空白格直到填满整页 A4"
                    >
                      ⬜ 空白格补齐整页
                    </button>
                    <button
                      type="button"
                      className={`chip ${fillPage === 'none' ? 'active' : ''}`}
                      onClick={() => setFillPage('none')}
                      title="仅生成输入字数，不额外补充"
                    >
                      ⏸️ 仅生成输入字数
                    </button>
                  </div>
                  <p className="hint">
                    {fillPage === 'repeat'
                      ? '已启用「循环铺满整页」：如 10 列排版时，将自动循环文字填满 140 格，A4 打印整齐饱满！'
                      : fillPage === 'blank'
                        ? '已启用「空白格补齐」：在输入字练完后，自动在下方补充空白练习格铺满 A4 整页。'
                        : '仅按输入字数生成对应的格子数量。'}
                  </p>
                </div>

                <div className="field-row inline">
                  <div>
                    <label>格子类型</label>
                    <select value={gridType} onChange={(e) => setGridType(e.target.value)}>
                      <option value="tian">田字格</option>
                      <option value="mi">米字格</option>
                      <option value="pinyin">拼音田字格（四线三格+田字格）</option>
                      <option value="hui">回字格（回宫格）</option>
                      <option value="jiugong">九宫格</option>
                      <option value="fang">方格（无内线）</option>
                      <option value="line">横线格</option>
                    </select>
                  </div>
                  <div>
                    <label>每行格数 (列数)</label>
                    <select value={cellsPerRow} onChange={(e) => setCellsPerRow(Number(e.target.value))}>
                      {[5, 6, 7, 8, 9, 10, 11, 12].map((n) => (
                        <option key={n} value={n}>{n} 格 / 行</option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label>排版样式</label>
                    <select
                      value={layoutMode}
                      onChange={(e) => {
                        const m = e.target.value as any
                        setLayoutMode(m)
                        if (m === 'poem_5' || m === 'poem_copy') setCellsPerRow(5)
                        if (m === 'poem_7') setCellsPerRow(7)
                      }}
                    >
                      <option value="normal">标准排版</option>
                      <option value="poem_5">五言古诗（5列对齐）</option>
                      <option value="poem_7">七言古诗（7列对齐）</option>
                      <option value="poem_copy">五言古诗抄写（上下对照）</option>
                    </select>
                  </div>
                </div>
              </div>
            )}

            {/* 板块 3: 字体与样式 */}
            {activeZitieTab === 'style' && (
              <div className="zitie-section-box">
                <div className="zsec-header">
                  <span className="zsec-title">🎨 板块 3：字体、颜色与样式</span>
                  <span className="zsec-badge">书法字体 · 色彩 · 字号缩放 · 水墨背景</span>
                </div>

                <div className="field-row inline">
                  <div>
                    <label>字体（本机中文字体）</label>
                    <select
                      className="font-select"
                      value={fontPath}
                      onChange={(e) => setFontPath(e.target.value)}
                    >
                      <option value="">系统默认</option>
                      {(fonts.filter((f) => f.cjk).length ? fonts.filter((f) => f.cjk) : fonts).map((f) => (
                        <option key={f.id} value={f.path}>
                          {f.name}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label>字体颜色</label>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                      <select value={fontColor} onChange={(e) => setFontColor(e.target.value)}>
                        <option value="#18181a">雅致墨黑</option>
                        <option value="#b71c1c">传统朱砂</option>
                        <option value="#1a365d">典雅藏青</option>
                        <option value="#4a2f13">沉香茶褐</option>
                        <option value="#1b4332">黛青竹绿</option>
                      </select>
                      <input
                        type="color"
                        value={fontColor}
                        onChange={(e) => setFontColor(e.target.value)}
                        style={{ width: '28px', height: '28px', padding: 0, border: 'none', cursor: 'pointer', borderRadius: '4px' }}
                        title="自定义字体颜色"
                      />
                    </div>
                  </div>
                  <div>
                    <label>格线颜色</label>
                    <select value={gridColor} onChange={(e) => setGridColor(e.target.value as any)}>
                      <option value="red">经典朱砂红</option>
                      <option value="green">护眼竹绿</option>
                      <option value="black">雅致墨黑</option>
                      <option value="blue">典雅青蓝</option>
                    </select>
                  </div>
                </div>

                <div className="field-row inline">
                  <div>
                    <label>字号大小 (限田字格内)</label>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                      <input
                        type="range"
                        min={0.5}
                        max={0.95}
                        step={0.05}
                        value={fontSizeScale}
                        onChange={(e) => setFontSizeScale(Number(e.target.value))}
                        style={{ width: '90px' }}
                        title="调整字号大小，上限95%严格限定不超出田字格外框"
                      />
                      <select
                        value={fontSizeScale}
                        onChange={(e) => setFontSizeScale(Number(e.target.value))}
                        style={{ minWidth: '70px' }}
                      >
                        <option value={0.65}>较小 (65%)</option>
                        <option value={0.75}>标准 (75%)</option>
                        <option value={0.85}>适中 (85%)</option>
                        <option value={0.9}>饱满 (90%)</option>
                        <option value={0.95}>最大 (95%)</option>
                      </select>
                    </div>
                  </div>
                  <div>
                    <label>练习模式</label>
                    <select value={zitieStyle} onChange={(e) => setZitieStyle(e.target.value as any)}>
                      <option value="trace">全格描红（浅灰范字）</option>
                      <option value="stroke">笔顺分解（按笔画逐步展开）</option>
                      <option value="copy">范字临摹（首格深色范字+描红+空格）</option>
                      <option value="blank">空白练字格（纯练习纸）</option>
                    </select>
                  </div>
                  <div>
                    <label>中国风宣纸背景</label>
                    <select value={bgStyle} onChange={(e) => setBgStyle(e.target.value as any)}>
                      <option value="none">素雅纯白（省墨）</option>
                      <option value="spring_willow">柳燕春晓（水墨柳燕）</option>
                      <option value="green_mountain">青绿山水（翠竹青山）</option>
                      <option value="ink_paper">水墨宣纸（宣纸雅韵）</option>
                    </select>
                  </div>
                </div>

                <div className="field-row">
                  <div className="check-row">
                    <label className="check-label">
                      <input
                        type="checkbox"
                        checked={ignorePunctuation}
                        onChange={(e) => setIgnorePunctuation(e.target.checked)}
                      />
                      自动过滤标点符号
                    </label>
                    <label className="check-label">
                      <input
                        type="checkbox"
                        checked={dedup}
                        onChange={(e) => setDedup(e.target.checked)}
                      />
                      自动去重
                    </label>
                    <label className="check-label">
                      <input
                        type="checkbox"
                        checked={sortByStrokes}
                        onChange={(e) => setSortByStrokes(e.target.checked)}
                      />
                      按笔画数排序（由少到多）
                    </label>
                    {zitieStyle === 'trace' && (
                      <label className="check-label">
                        <input
                          type="checkbox"
                          checked={trace}
                          onChange={(e) => setTrace(e.target.checked)}
                        />
                        描红（浅灰范字）
                      </label>
                    )}
                  </div>
                  <p className="hint">
                    {zitieStyle === 'stroke'
                      ? '「笔顺分解」为每个字生成多格：第 1 笔 → 前 2 笔 → … → 完整字（当前笔画高亮标红）。'
                      : zitieStyle === 'copy'
                        ? '「范字临摹」每个字一组：首格深色范字对照，后跟浅灰描红与自主临写空格。'
                        : '勾选「按笔画数排序」可让汉字从简单笔画到复杂笔画循序渐进练习。'}
                  </p>
                </div>
              </div>
            )}
          </>
        )}

        {!isZitie && (
        <div className="field-row inline">
          <div>
            <label>题量</label>
            <input
              type="number"
              min={1}
              max={200}
              value={count}
              onChange={(e) => setCount(Number(e.target.value) || 10)}
            />
          </div>
          <div>
            <label>A4 分栏</label>
            <select value={columns} onChange={(e) => setColumns(Number(e.target.value))}>
              <option value={1}>1 栏</option>
              <option value={2}>2 栏</option>
              <option value={3}>3 栏</option>
              <option value={4}>4 栏</option>
            </select>
          </div>
          <div className="check-row">
            <label className="check-label">
              <input
                type="checkbox"
                checked={noSeq}
                onChange={(e) => setNoSeq(e.target.checked)}
              />
              不需要序号
            </label>
          </div>
        </div>
        )}

        {error && <div className="error-box">{error}</div>}

        <button className="btn-primary" onClick={onGenerate} disabled={loading || !skills.length}>
          {loading ? '生成中…' : isZitie ? '生成字帖' : '生成练习题'}
        </button>
      </section>

      {result && (
        <section className="card">
          <div className="card-header">
            <h2>② 预览 · {result.title}</h2>
            <span className="badge">{result.set_id}</span>
          </div>
          <p className="meta-line">
            {result.skill_label} · 共 {result.count} 题 · 已写入数据库
          </p>
          <div className="actions">
            {result.skill_code !== 'zitie' && (
              <button className="btn-ghost" onClick={() => setShowAnswers((v) => !v)}>
                {showAnswers ? '隐藏答案' : '显示答案'}
              </button>
            )}
            <button
              className="btn-primary"
              type="button"
              onClick={() => {
                setPreviewMode('html')
                setPreviewSrc(printUrl(result.set_id, false, !noSeq, layoutConfig.grid.x, layoutConfig.grid.y, fontColor, JSON.stringify(layoutConfig), fontSizeScale))
              }}
            >
              打印预览
            </button>
            {result.skill_code !== 'zitie' && (
              <>
                <a className="btn-primary outline" href={printUrl(result.set_id, false, !noSeq, layoutConfig.grid.x, layoutConfig.grid.y, fontColor, JSON.stringify(layoutConfig), fontSizeScale)} target="_blank" rel="noreferrer">
                  打印练习卷
                </a>
                <a className="btn-primary outline" href={printUrl(result.set_id, true, !noSeq, layoutConfig.grid.x, layoutConfig.grid.y, fontColor, JSON.stringify(layoutConfig), fontSizeScale)} target="_blank" rel="noreferrer">
                  打印答案卷
                </a>
              </>
            )}
            <a
              className="btn-primary"
              href={pdfUrl(result.set_id, false, !noSeq, false, layoutConfig.grid.x, layoutConfig.grid.y, fontColor, JSON.stringify(layoutConfig), fontSizeScale)}
              target="_blank"
              rel="noreferrer"
            >
              {result.skill_code === 'zitie' ? '导出字帖 PDF' : '导出 PDF 练习卷'}
            </a>
            {result.skill_code !== 'zitie' && (
              <a className="btn-primary outline" href={pdfUrl(result.set_id, true, !noSeq, false, layoutConfig.grid.x, layoutConfig.grid.y, fontColor, JSON.stringify(layoutConfig), fontSizeScale)} target="_blank" rel="noreferrer">
                导出 PDF 答案卷
              </a>
            )}
          </div>
          {result.skill_code === 'zitie' ? (() => {
            const firstMeta = Object.fromEntries(
              (result.items[0]?.analysis || '')
                .split(';')
                .filter(Boolean)
                .map((p) => {
                  const i = p.indexOf('=')
                  return i >= 0 ? [p.slice(0, i), p.slice(i + 1)] : [p, '']
                }),
            )
            const previewBg = firstMeta.bg_style || bgStyle
            const previewPoemTitle = firstMeta.poem_title || poemTitle
            const previewPoemAuthor = firstMeta.poem_author || poemAuthor
            const previewLayout = firstMeta.layout_mode || layoutMode
            const isPreviewPoem = Boolean(previewPoemTitle || previewLayout !== 'normal')
            const isCopyLayout = previewLayout === 'poem_copy'
            const currentGridColor = firstMeta.color || gridColor

            const renderCell = (it: any) => {
              const meta = Object.fromEntries(
                (it.analysis || '')
                  .split(';')
                  .filter(Boolean)
                  .map((p: string) => {
                    const i = p.indexOf('=')
                    return i >= 0 ? [p.slice(0, i), p.slice(i + 1)] : [p, '']
                  }),
              )
              const isStroke = meta.style === 'stroke'
              const isCopy = meta.style === 'copy'
              const isTrace = meta.style === 'trace'
              const stepNum = meta.step ? Number(meta.step) : 0
              const strokeData = it.prompt ? strokeMap[it.prompt] : null
              const gtype = meta.grid || 'tian'

              return (
                <div key={it.seq} className={`zitie-cell grid-${gtype}`}>
                  {gtype === 'tian' && (
                    <svg className="grid-bg" viewBox="0 0 100 100">
                      <line x1="50" y1="0" x2="50" y2="100" stroke="currentColor" strokeDasharray="3,3" />
                      <line x1="0" y1="50" x2="100" y2="50" stroke="currentColor" strokeDasharray="3,3" />
                    </svg>
                  )}
                  {gtype === 'pinyin' && (
                    <svg className="grid-bg" viewBox="0 0 100 100">
                      <line x1="0" y1="0" x2="100" y2="0" stroke="currentColor" strokeWidth="1" />
                      <line x1="0" y1="9.3" x2="100" y2="9.3" stroke="currentColor" strokeDasharray="2,2" strokeWidth="0.8" />
                      <line x1="0" y1="18.6" x2="100" y2="18.6" stroke="currentColor" strokeDasharray="2,2" strokeWidth="0.8" />
                      <line x1="0" y1="28" x2="100" y2="28" stroke="currentColor" strokeWidth="1" />
                      <line x1="50" y1="28" x2="50" y2="100" stroke="currentColor" strokeDasharray="3,3" strokeWidth="0.8" />
                      <line x1="0" y1="64" x2="100" y2="64" stroke="currentColor" strokeDasharray="3,3" strokeWidth="0.8" />
                    </svg>
                  )}
                  {gtype === 'mi' && (
                    <svg className="grid-bg" viewBox="0 0 100 100">
                      <line x1="50" y1="0" x2="50" y2="100" stroke="currentColor" strokeDasharray="3,3" />
                      <line x1="0" y1="50" x2="100" y2="50" stroke="currentColor" strokeDasharray="3,3" />
                      <line x1="0" y1="0" x2="100" y2="100" stroke="currentColor" strokeDasharray="3,3" />
                      <line x1="100" y1="0" x2="0" y2="100" stroke="currentColor" strokeDasharray="3,3" />
                    </svg>
                  )}
                  {gtype === 'hui' && (
                    <svg className="grid-bg" viewBox="0 0 100 100">
                      <rect x="22" y="22" width="56" height="56" fill="none" stroke="currentColor" strokeDasharray="3,3" />
                    </svg>
                  )}
                  {gtype === 'jiugong' && (
                    <svg className="grid-bg" viewBox="0 0 100 100">
                      <line x1="33.3" y1="0" x2="33.3" y2="100" stroke="currentColor" strokeDasharray="3,3" />
                      <line x1="66.6" y1="0" x2="66.6" y2="100" stroke="currentColor" strokeDasharray="3,3" />
                      <line x1="0" y1="33.3" x2="100" y2="33.3" stroke="currentColor" strokeDasharray="3,3" />
                      <line x1="0" y1="66.6" x2="100" y2="66.6" stroke="currentColor" strokeDasharray="3,3" />
                    </svg>
                  )}

                  {isStroke && it.prompt && strokeData && strokeData.strokes && stepNum > 0 ? (
                    <>
                      <svg className="zitie-stroke-svg" viewBox="0 0 1024 1024">
                        <g transform="scale(1, -1) translate(0, -900)">
                          {strokeData.strokes.slice(stepNum).map((d: string, i: number) => (
                            <path key={`f-${i}`} d={d} fill="#444b58" />
                          ))}
                          {strokeData.strokes.slice(0, stepNum - 1).map((d: string, i: number) => (
                            <path key={`p-${i}`} d={d} fill="#d0d4dc" />
                          ))}
                          {stepNum <= strokeData.strokes.length && (
                            <path d={strokeData.strokes[stepNum - 1]} fill="#ff5252" />
                          )}
                        </g>
                      </svg>
                      <span className="zitie-step">{stepNum}/{meta.total || strokeData.strokes.length}</span>
                    </>
                  ) : isStroke && it.prompt ? (
                    <>
                      <span className="zitie-char trace">{it.prompt}</span>
                      {meta.step ? <span className="zitie-step">{meta.step}/{meta.total || ''}</span> : null}
                    </>
                  ) : meta.step === 'ref' && it.prompt ? (
                    <span className="zitie-char ref">{it.prompt}</span>
                  ) : meta.step === 'trace' && it.prompt ? (
                    <span className="zitie-char trace">{it.prompt}</span>
                  ) : meta.step === 'blank' ? (
                    null
                  ) : isCopy ? (
                    null
                  ) : (isTrace || isPreviewPoem) && it.prompt && meta.trace !== '0' ? (
                    <span className="zitie-char trace">{it.prompt}</span>
                  ) : null}
                </div>
              )
            }

            const posToolbar = (previewBg !== 'none' || isPreviewPoem) && (
              <div className="zitie-pos-toolbar">
                <div className="pos-tools-left">
                  <span className="pos-hint">💡 鼠标点击各模块可自由拖动与缩放组合</span>
                  <label className="pos-select-label">
                    模块：
                    <select
                      value={activeBlock}
                      onChange={(e) => setActiveBlock(e.target.value as BlockId)}
                    >
                      <option value="all">整体/全部</option>
                      <option value="title">题名牌</option>
                      <option value="grid">诗词表格</option>
                      {isCopyLayout && <option value="copyGrid">抄写表格</option>}
                      <option value="footer">姓名/日期</option>
                    </select>
                  </label>
                  <div className="pos-scale-group">
                    <span className="scale-label">模块缩放:</span>
                    <button type="button" className="scale-btn" onClick={() => handleScaleChange(-0.05)}>-</button>
                    <span className="scale-val">
                      {activeBlock === 'all'
                        ? `${Math.round(layoutConfig.globalScale * 100)}%`
                        : `${Math.round(layoutConfig[activeBlock].scale * 100)}%`}
                    </span>
                    <button type="button" className="scale-btn" onClick={() => handleScaleChange(0.05)}>+</button>
                  </div>
                  <div className="pos-scale-group">
                    <span className="scale-label">全局:</span>
                    <button type="button" className="scale-btn" onClick={() => handleGlobalScaleChange(-0.05)}>-</button>
                    <span className="scale-val">{Math.round(layoutConfig.globalScale * 100)}%</span>
                    <button type="button" className="scale-btn" onClick={() => handleGlobalScaleChange(0.05)}>+</button>
                  </div>
                  <span className="pos-coords">
                    {activeBlock === 'all'
                      ? '位移: 整体'
                      : `${activeBlock}: X ${layoutConfig[activeBlock].x >= 0 ? '+' : ''}${layoutConfig[activeBlock].x}mm, Y ${layoutConfig[activeBlock].y >= 0 ? '+' : ''}${layoutConfig[activeBlock].y}mm`}
                  </span>
                </div>
                <div className="pos-tools-right">
                  <button
                    type="button"
                    className="pos-reset-btn"
                    onClick={handleResetActiveBlock}
                    title="复位当前选中模块"
                  >
                    ↺ 选中复位
                  </button>
                  <button
                    type="button"
                    className="pos-reset-btn danger"
                    onClick={handleResetAll}
                    title="全部模块复位"
                  >
                    ↺ 全部复位
                  </button>
                </div>
              </div>
            )

            if (isCopyLayout) {
              const refItems = result.items.filter((it) => it.analysis?.includes('section=ref'))
              const copyItems = result.items.filter((it) => it.analysis?.includes('section=copy'))
              const displayRefs = refItems.length ? refItems : result.items.slice(0, 20)
              const displayCopies = copyItems.length ? copyItems : result.items.slice(20)

              return (
                <div>
                  {posToolbar}
                  <div
                    className={`zitie-preview color-${currentGridColor} ${previewBg !== 'none' ? `has-bg bg-${previewBg}` : ''}`}
                    style={{ '--font-color': fontColor, '--font-size-scale': fontSizeScale } as any}
                    onMouseMove={handleMouseMove}
                    onMouseUp={handleMouseUp}
                    onMouseLeave={handleMouseUp}
                  >
                    <div className="chinese-preview-frame">
                      <div className="poem-content-wrap">
                        <div
                          className={`preview-poem-card draggable-block ${activeBlock === 'grid' || activeBlock === 'all' ? 'is-active' : ''} ${isDragging && (dragStartRef.current?.block === 'grid' || dragStartRef.current?.block === 'all') ? 'is-dragging' : ''}`}
                          style={{
                            transform: `translate(${layoutConfig.grid.x}mm, ${layoutConfig.grid.y}mm) scale(${layoutConfig.grid.scale * layoutConfig.globalScale})`,
                          }}
                          onMouseDown={(e) => handleBlockMouseDown(e, 'grid')}
                        >
                          <div
                            className={`preview-poem-badge draggable-block ${activeBlock === 'title' ? 'is-active' : ''} ${isDragging && dragStartRef.current?.block === 'title' ? 'is-dragging' : ''}`}
                            style={{
                              transform: `translate(${layoutConfig.title.x}mm, ${layoutConfig.title.y}mm) scale(${layoutConfig.title.scale * layoutConfig.globalScale})`,
                            }}
                            onMouseDown={(e) => handleBlockMouseDown(e, 'title')}
                          >
                            <span className="badge-title" style={{ color: fontColor }}>【  {previewPoemTitle || '五言古诗'}  】</span>
                            {previewPoemAuthor && <span className="badge-author" style={{ color: fontColor }}>{previewPoemAuthor}</span>}
                          </div>
                          <div className="preview-poem-grid cols-5">
                            {displayRefs.map(renderCell)}
                          </div>
                        </div>

                        <div
                          className={`preview-poem-card draggable-block ${activeBlock === 'copyGrid' || activeBlock === 'all' ? 'is-active' : ''} ${isDragging && (dragStartRef.current?.block === 'copyGrid' || dragStartRef.current?.block === 'all') ? 'is-dragging' : ''}`}
                          style={{
                            transform: `translate(${layoutConfig.copyGrid.x}mm, ${layoutConfig.copyGrid.y}mm) scale(${layoutConfig.copyGrid.scale * layoutConfig.globalScale})`,
                          }}
                          onMouseDown={(e) => handleBlockMouseDown(e, 'copyGrid')}
                        >
                          <div className="preview-section-badge">【  自 主 抄 写  】</div>
                          <div className="preview-poem-grid cols-5">
                            {displayCopies.map(renderCell)}
                          </div>
                        </div>

                        <div
                          className={`preview-poem-footer draggable-block ${activeBlock === 'footer' || activeBlock === 'all' ? 'is-active' : ''} ${isDragging && (dragStartRef.current?.block === 'footer' || dragStartRef.current?.block === 'all') ? 'is-dragging' : ''}`}
                          style={{
                            transform: `translate(${layoutConfig.footer.x}mm, ${layoutConfig.footer.y}mm) scale(${layoutConfig.footer.scale * layoutConfig.globalScale})`,
                            color: fontColor,
                          }}
                          onMouseDown={(e) => handleBlockMouseDown(e, 'footer')}
                        >
                          <span>姓名：______________</span>
                          <span>日期：______________</span>
                          <span>得分：________</span>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              )
            }

            if (isPreviewPoem) {
              return (
                <div>
                  {posToolbar}
                  <div
                    className={`zitie-preview color-${currentGridColor} ${previewBg !== 'none' ? `has-bg bg-${previewBg}` : ''}`}
                    style={{ '--font-color': fontColor, '--font-size-scale': fontSizeScale } as any}
                    onMouseMove={handleMouseMove}
                    onMouseUp={handleMouseUp}
                    onMouseLeave={handleMouseUp}
                  >
                    <div className="chinese-preview-frame">
                      <div className="poem-content-wrap">
                        <div
                          className={`preview-poem-badge draggable-block ${activeBlock === 'title' || activeBlock === 'all' ? 'is-active' : ''} ${isDragging && (dragStartRef.current?.block === 'title' || dragStartRef.current?.block === 'all') ? 'is-dragging' : ''}`}
                          style={{
                            transform: `translate(${layoutConfig.title.x}mm, ${layoutConfig.title.y}mm) scale(${layoutConfig.title.scale * layoutConfig.globalScale})`,
                          }}
                          onMouseDown={(e) => handleBlockMouseDown(e, 'title')}
                        >
                          <span className="badge-title" style={{ color: fontColor }}>【  {previewPoemTitle || '古诗书法'}  】</span>
                          {previewPoemAuthor && <span className="badge-author" style={{ color: fontColor }}>{previewPoemAuthor}</span>}
                        </div>
                        <div
                          className={`preview-poem-grid-wrap draggable-block ${activeBlock === 'grid' || activeBlock === 'all' ? 'is-active' : ''} ${isDragging && (dragStartRef.current?.block === 'grid' || dragStartRef.current?.block === 'all') ? 'is-dragging' : ''}`}
                          style={{
                            transform: `translate(${layoutConfig.grid.x}mm, ${layoutConfig.grid.y}mm) scale(${layoutConfig.grid.scale * layoutConfig.globalScale})`,
                          }}
                          onMouseDown={(e) => handleBlockMouseDown(e, 'grid')}
                        >
                          <div className={`preview-poem-grid cols-${result.columns || 5}`}>
                            {result.items.map(renderCell)}
                          </div>
                        </div>
                        <div
                          className={`preview-poem-footer draggable-block ${activeBlock === 'footer' || activeBlock === 'all' ? 'is-active' : ''} ${isDragging && (dragStartRef.current?.block === 'footer' || dragStartRef.current?.block === 'all') ? 'is-dragging' : ''}`}
                          style={{
                            transform: `translate(${layoutConfig.footer.x}mm, ${layoutConfig.footer.y}mm) scale(${layoutConfig.footer.scale * layoutConfig.globalScale})`,
                            color: fontColor,
                          }}
                          onMouseDown={(e) => handleBlockMouseDown(e, 'footer')}
                        >
                          <span>姓名：______________</span>
                          <span>日期：______________</span>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              )
            }

            return (
              <div
                className={`zitie-preview color-${currentGridColor} ${previewBg !== 'none' ? `has-bg bg-${previewBg}` : ''}`}
                style={{ gridTemplateColumns: `repeat(${result.columns || 10}, 1fr)`, '--font-color': fontColor, '--font-size-scale': fontSizeScale } as any}
              >
                {result.items.map(renderCell)}
              </div>
            )
          })() : (
          <div className={`preview-grid cols-${result.columns}`}>
            {result.items.map((it) => (
              <div key={it.seq} className="q-item">
                {!noSeq ? <span className="q-no">{it.seq}.</span> : null}
                <span>{it.prompt}</span>
                {showAnswers && <span className="q-ans">→ {it.answer}</span>}
              </div>
            ))}
          </div>
          )}
        </section>
      )}

      {history.length > 0 && (
        <section className="card">
          <div className="card-header">
            <h2>③ 历史练习</h2>
            <span className="badge">共 {history.length} 条记录</span>
          </div>
          <div className="history-scroll-wrap">
            <ul className="history-list">
              {history.map((h) => (
                <li key={h.set_id}>
                  <div>
                    <strong>{h.title}</strong>
                    <span className="sub">
                      {h.skill_label} · {h.count} 题 · {new Date(h.created_at).toLocaleString()}
                    </span>
                  </div>
                  <div className="hist-actions">
                    <a href={printUrl(h.set_id, false, !noSeq)} target="_blank" rel="noreferrer">
                      打印
                    </a>
                    <a href={pdfUrl(h.set_id, false, !noSeq)} target="_blank" rel="noreferrer">
                      PDF
                    </a>
                    {h.skill_label?.indexOf('字帖') === -1 && (
                      <a href={pdfUrl(h.set_id, true, !noSeq)} target="_blank" rel="noreferrer">
                        答案PDF
                      </a>
                    )}
                  </div>
                </li>
              ))}
            </ul>
          </div>
        </section>
      )}

      {previewSrc && (
        <div
          className="preview-modal"
          onClick={() => {
            if (previewSrc && previewSrc.startsWith('blob:')) {
              URL.revokeObjectURL(previewSrc)
            }
            setPreviewSrc(null)
          }}
        >
          <div className="preview-dialog" onClick={(e) => e.stopPropagation()}>
            <div className="preview-toolbar">
              <div className="preview-tabs">
                <button
                  type="button"
                  className={previewMode === 'html' ? 'active' : ''}
                  onClick={() => {
                    setPreviewMode('html')
                    if (result) setPreviewSrc(printUrl(result.set_id, false, !noSeq, layoutConfig.grid.x, layoutConfig.grid.y, fontColor, JSON.stringify(layoutConfig), fontSizeScale))
                  }}
                >
                  网页打印预览
                </button>
                <button
                  type="button"
                  className={previewMode === 'pdf' ? 'active' : ''}
                  onClick={async () => {
                    setPreviewMode('pdf')
                    if (result) {
                      try {
                        const blobUrl = await fetchPdfBlobUrl(result.set_id, false, !noSeq, layoutConfig.grid.x, layoutConfig.grid.y, fontColor, JSON.stringify(layoutConfig), fontSizeScale)
                        setPreviewSrc(blobUrl)
                      } catch (e: any) {
                        setError(e?.message || 'PDF 加载失败')
                      }
                    }
                  }}
                >
                  PDF 预览
                </button>
              </div>

              <div className="preview-toolbar-actions">
                <button
                  type="button"
                  className="btn-primary"
                  onClick={() => {
                    const frame = document.getElementById('sk-print-frame') as HTMLIFrameElement | null
                    try {
                      if (frame?.contentWindow) {
                        frame.contentWindow.focus()
                        frame.contentWindow.print()
                        return
                      }
                    } catch {
                      /* ignore */
                    }
                    window.open(previewSrc || '', '_blank')
                  }}
                >
                  立即打印
                </button>
                <a className="btn-primary outline" href={previewSrc || '#'} target="_blank" rel="noreferrer">
                  新窗口打开
                </a>
                <button
                  type="button"
                  className="btn-ghost"
                  onClick={() => {
                    if (previewSrc && previewSrc.startsWith('blob:')) {
                      URL.revokeObjectURL(previewSrc)
                    }
                    setPreviewSrc(null)
                  }}
                >
                  关闭
                </button>
              </div>
            </div>

            <iframe
              id="sk-print-frame"
              title="print-preview"
              src={previewSrc || undefined}
              className="preview-frame"
            />
          </div>
        </div>
      )}

      {aiModalOpen && (
        <div className="preview-modal" onClick={() => setAiModalOpen(false)}>
          <div className="preview-dialog ai-config-dialog" onClick={(e) => e.stopPropagation()}>
            <div className="card-header">
              <h2>⚙️ 大模型配置 (OpenAI 协议兼容)</h2>
              <button type="button" className="btn-ghost" onClick={() => setAiModalOpen(false)}>✕</button>
            </div>
            <div className="ai-modal-body">
              <p className="hint">
                可接入 DeepSeek、通义千问、OpenAI 或本地 Ollama 等兼容 OpenAI 格式的接口。未配置时将使用系统默认配置或本地智能词库。
              </p>
              <div className="field-row">
                <label>API Key (密钥)</label>
                <input
                  type="password"
                  placeholder="sk-..."
                  defaultValue={customApiKey}
                  id="sk-cfg-apikey"
                />
              </div>
              <div className="field-row">
                <label>Base URL (接口地址)</label>
                <input
                  type="text"
                  placeholder="https://api.deepseek.com/v1"
                  defaultValue={customBaseUrl}
                  id="sk-cfg-baseurl"
                />
              </div>
              <div className="field-row">
                <label>Model (模型名称)</label>
                <input
                  type="text"
                  placeholder="deepseek-chat"
                  defaultValue={customModel}
                  id="sk-cfg-model"
                />
              </div>
            </div>
            <div className="ai-modal-actions">
              <button
                type="button"
                className="btn-ghost"
                onClick={() => {
                  saveAIConfig('', '', '')
                }}
              >
                清除/恢复默认
              </button>
              <button
                type="button"
                className="btn-primary"
                onClick={() => {
                  const k = (document.getElementById('sk-cfg-apikey') as HTMLInputElement)?.value || ''
                  const u = (document.getElementById('sk-cfg-baseurl') as HTMLInputElement)?.value || ''
                  const m = (document.getElementById('sk-cfg-model') as HTMLInputElement)?.value || ''
                  saveAIConfig(k, u, m)
                }}
              >
                保存配置
              </button>
            </div>
          </div>
        </div>
      )}

      {toastMsg && (
        <div className="zitie-toast">
          <span>{toastMsg}</span>
        </div>
      )}
    </div>
  )
}
