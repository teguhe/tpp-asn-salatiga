import { StrictMode } from 'react';

import { createRoot } from 'react-dom/client';

// --- Fonts (self-hosted, tanpa CDN eksternal) ---
import '@fontsource/plus-jakarta-sans/400.css';
import '@fontsource/plus-jakarta-sans/500.css';
import '@fontsource/plus-jakarta-sans/600.css';
import '@fontsource/plus-jakarta-sans/700.css';
import '@fontsource/inter/400.css';
import '@fontsource/jetbrains-mono/400.css';
import '@fontsource/jetbrains-mono/500.css';

// --- Styles (urutan penting: token → global → print) ---
import '@/styles/tokens.css';
import '@/styles/global.css';
import '@/styles/print.css';

// --- i18n (inisialisasi sebelum render) ---
import '@/i18n';

import App from '@/App';

const container = document.getElementById('root');

if (!container) {
  throw new Error('Elemen #root tidak ditemukan pada index.html.');
}

createRoot(container).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
