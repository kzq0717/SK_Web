import { Routes, Route, Navigate } from 'react-router-dom'
import Layout from './components/Layout'
import ConvertPage from './pages/ConvertPage'
import TranslatePage from './pages/TranslatePage'
import QuizPage from './pages/QuizPage'
import GrowthAlbumPage from './pages/GrowthAlbumPage'

export default function App() {
  return (
    <Layout>
      <Routes>
        <Route path="/" element={<Navigate to="/convert" replace />} />
        <Route path="/convert" element={<ConvertPage />} />
        <Route path="/translate" element={<TranslatePage />} />
        <Route path="/quiz" element={<QuizPage />} />
        <Route path="/growth-album" element={<GrowthAlbumPage />} />
      </Routes>
    </Layout>
  )
}
