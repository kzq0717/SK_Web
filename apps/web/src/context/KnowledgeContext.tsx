import { createContext, useContext, useState, useCallback, ReactNode } from 'react'

interface KnowledgeContextType {
  isModalOpen: boolean
  currentTopicId: string | null
  currentEdition: string
  openKnowledge: (topicId: string, edition?: string) => void
  closeKnowledge: () => void
  setEdition: (edition: string) => void
}

const KnowledgeContext = createContext<KnowledgeContextType | undefined>(undefined)

export function KnowledgeProvider({ children }: { children: ReactNode }) {
  const [isModalOpen, setIsModalOpen] = useState(false)
  const [currentTopicId, setCurrentTopicId] = useState<string | null>(null)
  const [currentEdition, setCurrentEdition] = useState<string>('renjiao_math')

  const openKnowledge = useCallback((topicId: string, edition?: string) => {
    setCurrentTopicId(topicId)
    if (edition) {
      setCurrentEdition(edition)
    }
    setIsModalOpen(true)
  }, [])

  const closeKnowledge = useCallback(() => {
    setIsModalOpen(false)
  }, [])

  const setEdition = useCallback((edition: string) => {
    setCurrentEdition(edition)
  }, [])

  return (
    <KnowledgeContext.Provider
      value={{
        isModalOpen,
        currentTopicId,
        currentEdition,
        openKnowledge,
        closeKnowledge,
        setEdition,
      }}
    >
      {children}
    </KnowledgeContext.Provider>
  )
}

export function useKnowledgeGraph(): KnowledgeContextType {
  const context = useContext(KnowledgeContext)
  if (!context) {
    throw new Error('useKnowledgeGraph must be used within KnowledgeProvider')
  }
  return context
}
