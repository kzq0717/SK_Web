import { Routes, Route, Navigate } from 'react-router-dom'
import Layout from './components/Layout'
import ConvertPage from './pages/ConvertPage'

export default function App() {
  return (
    <Layout>
      <Routes>
        <Route path="/" element={<Navigate to="/convert" replace />} />
        <Route path="/convert" element={<ConvertPage />} />
      </Routes>
    </Layout>
  )
}
