import { useEffect, useState, useMemo } from 'react'
import { useSearchParams } from 'react-router-dom'
import {
  fetchTaxonomyMeta,
  fetchTaxonomyTopics,
  MetaResponse,
  TopicSummary,
} from '../api/taxonomy'
import KnowledgeGraphView from '../components/knowledge/KnowledgeGraphView'
import KnowledgeDetailPanel from '../components/knowledge/KnowledgeDetailPanel'
import './KnowledgePage.css'

export default function KnowledgePage() {
  const [searchParams, setSearchParams] = useSearchParams()

  // URL state sync
  const querySubject = searchParams.get('subject') || 'math'
  const queryEdition = searchParams.get('edition') || 'renjiao_math'
  const queryTopicId = searchParams.get('topic') || ''

  // Metadata & topics list
  const [meta, setMeta] = useState<MetaResponse | null>(null)
  const [subject, setSubject] = useState<string>(querySubject)
  const [edition, setEdition] = useState<string>(queryEdition)
  const [stage, setStage] = useState<string>('all')
  const [grade, setGrade] = useState<number | undefined>(undefined)
  const [domain, setDomain] = useState<string>('')
  const [searchKeyword, setSearchKeyword] = useState<string>('')

  const [topics, setTopics] = useState<TopicSummary[]>([])
  const [loadingTopics, setLoadingTopics] = useState<boolean>(true)
  const [selectedTopicId, setSelectedTopicId] = useState<string>(queryTopicId || 'cnm_221') // Center of graph
  const [inspectedTopicId, setInspectedTopicId] = useState<string>(queryTopicId || 'cnm_221') // Inspected topic for detail panel & callout

  // Load Meta
  useEffect(() => {
    fetchTaxonomyMeta()
      .then((data) => {
        setMeta(data)
      })
      .catch((err) => console.error('Failed to fetch taxonomy meta', err))
  }, [])

  // Sync state to URL params
  useEffect(() => {
    const params = new URLSearchParams()
    params.set('subject', subject)
    params.set('edition', edition)
    if (selectedTopicId) {
      params.set('topic', selectedTopicId)
    }
    setSearchParams(params, { replace: true })
  }, [subject, edition, selectedTopicId, setSearchParams])

  // Handle switching subject cleanly
  const handleSubjectChange = (newSubject: string) => {
    if (newSubject === subject) return
    setSubject(newSubject)
    setStage('all')
    setGrade(undefined)
    setDomain('')
    setSearchKeyword('')
    setSelectedTopicId('') // Immediately reset topic so previous subject's graph doesn't linger
    setInspectedTopicId('')

    // Ensure edition is valid for new subject
    if (meta) {
      const isCompat = meta.editions.some(
        (ed) => ed.id === edition && (ed.subject === 'all' || ed.subject === newSubject)
      )
      if (!isCompat) {
        setEdition('renjiao_math')
      }
    }
  }

  // Load Topics list whenever filters change
  useEffect(() => {
    setLoadingTopics(true)
    fetchTaxonomyTopics({
      subject,
      stage: stage === 'all' ? undefined : stage,
      grade,
      domain: domain || undefined,
      keyword: searchKeyword || undefined,
      edition,
      limit: 1500,
    })
      .then((data) => {
        setTopics(data)
        // If current selected topic not in list or empty, select first topic of current subject
        if (data.length > 0) {
          const exists = data.some((t) => t.id === selectedTopicId)
          if (!exists) {
            setSelectedTopicId(data[0].id)
            setInspectedTopicId(data[0].id)
          }
        } else {
          setSelectedTopicId('')
          setInspectedTopicId('')
        }
      })
      .catch((err) => {
        console.error('Failed to load topics', err)
        setTopics([])
        setSelectedTopicId('')
        setInspectedTopicId('')
      })
      .finally(() => setLoadingTopics(false))
  }, [subject, stage, grade, domain, searchKeyword, edition])

  // Grades available for current subject
  const gradeOptions = useMemo(() => {
    if (subject === 'chinese') {
      return [
        { label: '一年级', value: 1 },
        { label: '二年级', value: 2 },
        { label: '三年级', value: 3 },
        { label: '四年级', value: 4 },
        { label: '五年级', value: 5 },
        { label: '六年级', value: 6 },
      ]
    }
    if (subject === 'physics') {
      return [
        { label: '八年级 (初二)', value: 8 },
        { label: '九年级 (初三)', value: 9 },
        { label: '高一 (必修)', value: 10 },
        { label: '高二 (选修)', value: 11 },
      ]
    }
    // Math & English
    return [
      { label: '一年级', value: 1 },
      { label: '二年级', value: 2 },
      { label: '三年级', value: 3 },
      { label: '四年级', value: 4 },
      { label: '五年级', value: 5 },
      { label: '六年级', value: 6 },
      { label: '七年级 (初一)', value: 7 },
      { label: '八年级 (初二)', value: 8 },
      { label: '九年级 (初三)', value: 9 },
      { label: '高一 (必修一)', value: 10 },
      { label: '高二 (必修二)', value: 11 },
      { label: '选必一', value: 12 },
      { label: '选必二', value: 13 },
      { label: '选必三', value: 14 },
    ]
  }, [subject])

  const domainOptions = useMemo(() => {
    if (!meta || !meta.domains_by_subject[subject]) return []
    return meta.domains_by_subject[subject]
  }, [meta, subject])

  const availableEditions = useMemo(() => {
    if (!meta) return []
    return meta.editions.filter((ed) => ed.subject === 'all' || ed.subject === subject)
  }, [meta, subject])

  return (
    <div className="kp-container">
      {/* 3-Column Layout: Left Directory | Center Graph Canvas | Right Detail & AI Expand */}
      <div className="kp-layout">
        {/* Left Column: Subject, Edition, Stage & Topics Directory */}
        <aside className="kp-sidebar">
          {/* Subject Switcher Tabs */}
          <div className="kp-subject-tabs" role="tablist">
            {[
              { id: 'math', label: '数学', icon: '📐' },
              { id: 'chinese', label: '语文', icon: '📖' },
              { id: 'english', label: '英语', icon: '🔤' },
              { id: 'physics', label: '物理', icon: '⚡' },
            ].map((s) => (
              <button
                key={s.id}
                type="button"
                className={`kp-subject-tab ${subject === s.id ? 'active' : ''}`}
                onClick={() => handleSubjectChange(s.id)}
              >
                <span>{s.icon}</span>
                <span>{s.label}</span>
              </button>
            ))}
          </div>

          {/* Textbook Edition Switcher */}
          <div className="kp-edition-picker">
            <div className="kp-ed-picker-label">
              <span>教材版本：</span>
              <span className="kp-ed-tip">智能映射年级与单元</span>
            </div>
            <select
              value={edition}
              onChange={(e) => setEdition(e.target.value)}
              className="kp-edition-select"
            >
              {availableEditions.map((ed) => (
                <option key={ed.id} value={ed.id}>
                  {ed.label}
                </option>
              ))}
            </select>
          </div>

          {/* Filter Bar */}
          <div className="kp-filters">
            {/* Search Input */}
            <div className="kp-search-box">
              <span className="kp-search-icon">🔍</span>
              <input
                type="text"
                placeholder="搜索名称、章节或编号..."
                value={searchKeyword}
                onChange={(e) => setSearchKeyword(e.target.value)}
              />
              {searchKeyword && (
                <button
                  type="button"
                  className="kp-clear-search"
                  onClick={() => setSearchKeyword('')}
                >
                  ✕
                </button>
              )}
            </div>

            {/* Stage Tabs */}
            <div className="kp-stage-tabs">
              {[
                { id: 'all', label: '全部' },
                { id: 'p', label: '小学' },
                { id: 'j', label: '初中' },
                { id: 'h', label: '高中' },
              ].map((st) => (
                <button
                  key={st.id}
                  type="button"
                  className={`kp-stage-tab ${stage === st.id ? 'active' : ''}`}
                  onClick={() => setStage(st.id)}
                >
                  {st.label}
                </button>
              ))}
            </div>

            {/* Grade & Domain Selectors */}
            <div className="kp-select-row">
              <select
                value={grade ?? ''}
                onChange={(e) => setGrade(e.target.value ? Number(e.target.value) : undefined)}
                className="kp-filter-select"
              >
                <option value="">全部年级</option>
                {gradeOptions.map((g) => (
                  <option key={g.value} value={g.value}>
                    {g.label}
                  </option>
                ))}
              </select>

              <select
                value={domain}
                onChange={(e) => setDomain(e.target.value)}
                className="kp-filter-select"
              >
                <option value="">全部领域</option>
                {domainOptions.map((d) => (
                  <option key={d} value={d}>
                    {d}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* Topic Count Status */}
          <div className="kp-topic-count">
            共找到 <strong>{topics.length}</strong> 个知识点
          </div>

          {/* Topics List */}
          <div className="kp-topic-list">
            {loadingTopics ? (
              <div className="kp-loading-topics">
                <div className="kg-spinner" />
                <span>检索知识点目录...</span>
              </div>
            ) : topics.length === 0 ? (
              <div className="kp-empty-topics">未找到匹配的知识点</div>
            ) : (
              topics.map((t) => (
                <div
                  key={t.id}
                  className={`kp-topic-item ${selectedTopicId === t.id ? 'selected' : ''}`}
                  onClick={() => {
                    setSelectedTopicId(t.id)
                    setInspectedTopicId(t.id)
                  }}
                >
                  <div className="kp-ti-top">
                    <span className="kp-ti-name">{t.name}</span>
                    <span className={`kp-ti-stage stage-${t.stage}`}>
                      {t.stage === 'p' ? '小学' : t.stage === 'j' ? '初中' : '高中'}
                    </span>
                  </div>
                  <div className="kp-ti-bottom">
                    <span className="kp-ti-chapter">{t.chapter}</span>
                    <span className="kp-ti-deps" title="先修依赖数">
                      🔗 {t.prerequisite_count}
                    </span>
                  </div>
                </div>
              ))
            )}
          </div>
        </aside>

        {/* Center Column: Cytoscape Knowledge Graph Viewer */}
        <main className="kp-graph-section">
          {selectedTopicId ? (
            <KnowledgeGraphView
              topicId={selectedTopicId}
              edition={edition}
              onSelectTopic={(id) => setInspectedTopicId(id)}
              onCenterTopic={(id) => {
                setSelectedTopicId(id)
                setInspectedTopicId(id)
              }}
            />
          ) : (
            <div className="kp-no-topic-placeholder">
              <span className="p-icon">🌐</span>
              <p>请在左侧目录选择知识点，查看局部先修脉络与依赖拓扑</p>
            </div>
          )}
        </main>

        {/* Right Column: Knowledge Point Detail & LLM-Powered Expansion */}
        <aside className="kp-detail-section">
          {inspectedTopicId || selectedTopicId ? (
            <KnowledgeDetailPanel
              topicId={inspectedTopicId || selectedTopicId}
              edition={edition}
              onSelectTopic={(id) => {
                setSelectedTopicId(id)
                setInspectedTopicId(id)
              }}
            />
          ) : (
            <div className="kp-no-detail-placeholder">
              <p>知识点详细信息将在此呈现</p>
            </div>
          )}
        </aside>
      </div>
    </div>
  )
}
