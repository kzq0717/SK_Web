import { Routes, Route, Navigate } from 'react-router-dom'
import { AuthProvider } from './context/AuthContext'
import { KnowledgeProvider } from './context/KnowledgeContext'
import Layout from './components/Layout'
import KnowledgeModal from './components/knowledge/KnowledgeModal'
import ConvertPage from './pages/ConvertPage'
import TranslatePage from './pages/TranslatePage'
import QuizPage from './pages/QuizPage'
import SolverPage from './pages/SolverPage'
import CommunityPage from './pages/CommunityPage'
import AnnotatorPage from './pages/AnnotatorPage'
import KnowledgePage from './pages/KnowledgePage'
import GrowthAlbumPage from './pages/GrowthAlbumPage'

export default function App() {
  return (
    <AuthProvider>
      <KnowledgeProvider>
        <Layout>
          <Routes>
            <Route path="/" element={<Navigate to="/quiz" replace />} />
            <Route path="/quiz" element={<QuizPage />} />
            <Route path="/knowledge" element={<KnowledgePage />} />
            <Route path="/annotator" element={<AnnotatorPage />} />
            <Route path="/pinyin" element={<Navigate to="/annotator" replace />} />
            <Route path="/community" element={<CommunityPage />} />
            <Route path="/solver" element={<SolverPage />} />
            <Route path="/convert" element={<ConvertPage />} />
            <Route path="/translate" element={<TranslatePage />} />
            <Route path="/growth-album" element={<GrowthAlbumPage />} />
          </Routes>
        </Layout>
        <KnowledgeModal />
      </KnowledgeProvider>
    </AuthProvider>
  )
}
