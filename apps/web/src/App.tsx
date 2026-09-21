import { Routes, Route, Navigate } from 'react-router-dom'
import { AuthProvider } from './context/AuthContext'
import Layout from './components/Layout'
import ConvertPage from './pages/ConvertPage'
import TranslatePage from './pages/TranslatePage'
import QuizPage from './pages/QuizPage'
import SolverPage from './pages/SolverPage'
import CommunityPage from './pages/CommunityPage'

export default function App() {
  return (
    <AuthProvider>
      <Layout>
        <Routes>
          <Route path="/" element={<Navigate to="/convert" replace />} />
          <Route path="/convert" element={<ConvertPage />} />
          <Route path="/translate" element={<TranslatePage />} />
          <Route path="/quiz" element={<QuizPage />} />
          <Route path="/solver" element={<SolverPage />} />
          <Route path="/community" element={<CommunityPage />} />
        </Routes>
      </Layout>
    </AuthProvider>
  )
}
