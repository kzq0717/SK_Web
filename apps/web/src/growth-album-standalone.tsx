import React from 'react';
import ReactDOM from 'react-dom/client';
import GrowthAlbumPage from './pages/GrowthAlbumPage';
import './styles/global.css';

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <main className="ga-standalone-shell">
      <GrowthAlbumPage />
    </main>
  </React.StrictMode>,
);
